from fastapi import APIRouter, HTTPException, Body
import httpx
import re
import os
import asyncio
import time
from datetime import datetime
import models
from database import SessionLocal
from sqlalchemy.orm import Session

router = APIRouter(
    prefix="/whatsapp",
    tags=["whatsapp"]
)

# Evolution API Config (v2.3.6)
EVOLUTION_API_URL = os.getenv("EVOLUTION_API_URL", "http://evolution_api:8080")
EVOLUTION_API_KEY = os.getenv("EVOLUTION_API_KEY", "supersecret123")

# Global HTTP Client
http_client = httpx.AsyncClient(
    timeout=httpx.Timeout(120.0, connect=60.0),
    limits=httpx.Limits(max_keepalive_connections=20, max_connections=100)
)

def get_headers():
    return {
        "apikey": EVOLUTION_API_KEY,
        "Content-Type": "application/json"
    }

@router.on_event("shutdown")
async def shutdown_event():
    await http_client.aclose()

@router.get("/instances")
async def get_instances():
    try:
        res = await http_client.get(f"{EVOLUTION_API_URL}/instance/fetchInstances", headers=get_headers())
        if res.is_success:
            data = res.json()
            instances_list = []
            if isinstance(data, dict) and "data" in data:
                instances_list = data["data"]
            else:
                instances_list = data
            
            # Sync to DB
            try:
                db = SessionLocal()
                for inst in instances_list:
                    name = inst.get("instance", {}).get("instanceName") or inst.get("instanceName") or inst.get("name")
                    if name:
                        db_inst = db.query(models.Instance).filter(models.Instance.instance_name == name).first()
                        status = inst.get("instance", {}).get("status") or inst.get("status") or inst.get("connectionStatus") or "unknown"
                        if not db_inst:
                            print(f"DEBUG: Syncing instance {name} to DB", flush=True)
                            new_inst = models.Instance(
                                instance_name=name,
                                status=status,
                                instance_apikey=inst.get("hash", {}).get("apikey", "")
                            )
                            db.add(new_inst)
                        else:
                            # Update existing instance status
                            db_inst.status = status
                            if inst.get("hash", {}).get("apikey"):
                                db_inst.instance_apikey = inst.get("hash", {}).get("apikey")
                db.commit()
                db.close()
            except Exception as e:
                print(f"DEBUG: Failed to sync instances to DB: {e}", flush=True)

            return instances_list
        return []
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/instance/create")
async def create_instance(payload: dict = Body(...)):
    try:
        print(f"DEBUG: Creating instance with payload: {payload}", flush=True)
        
        url = f"{EVOLUTION_API_URL}/instance/create"
        print(f"DEBUG: Calling Evolution API at: {url}", flush=True)
        
        res = await http_client.post(url, headers=get_headers(), json=payload)
        print(f"DEBUG: Evolution API Response Status: {res.status_code}", flush=True)
        print(f"DEBUG: Evolution API Response Body: {res.text}", flush=True)
        
        if res.is_success:
            # Force update settings immediately because create ignores them
            instance_name = payload.get("instanceName")
            if instance_name:
                print(f"DEBUG: Force updating settings for new instance {instance_name}", flush=True)
                await update_settings(instance_name)
                
                # Track Instance in DB
                try:
                    db = SessionLocal()
                    # Check if exists
                    db_instance = db.query(models.Instance).filter(models.Instance.instance_name == instance_name).first()
                    if not db_instance:
                        db_instance = models.Instance(
                            instance_name=instance_name,
                            instance_apikey=res.json().get("hash", {}).get("apikey", ""), # Try to get API key if returned
                            status="created"
                        )
                        db.add(db_instance)
                        db.commit()
                    db.close()
                except Exception as e:
                    print(f"DEBUG: Failed to track instance in DB: {e}", flush=True)
        
        try:
            data = res.json()
            if isinstance(data, dict) and "data" in data:
                return data["data"]
            return data
        except:
            return {"error": f"Status {res.status_code}: {res.text}"}
            
    except Exception as e:
        print(f"DEBUG: Exception in create_instance: {e}", flush=True)
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/instance/{name}")
async def delete_instance(name: str):
    try:
        await http_client.delete(f"{EVOLUTION_API_URL}/instance/delete/{name}", headers=get_headers())
        return {"ok": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/instance/{name}/connection")
async def get_connection_state(name: str):
    try:
        res = await http_client.get(f"{EVOLUTION_API_URL}/instance/connectionState/{name}", headers=get_headers())
        data = res.json()
        if isinstance(data, dict) and "data" in data:
            return data["data"]
        return data
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/instance/{name}/connect")
async def connect_instance(name: str):
    try:
        res = await http_client.get(f"{EVOLUTION_API_URL}/instance/connect/{name}", headers=get_headers())
        data = res.json()
        if isinstance(data, dict) and "data" in data:
            return data["data"]
        return data
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/message/send/{instance}")
async def send_message(instance: str, payload: dict = Body(...)):
    try:
        # Step 0: Check connection state first
        try:
            connection_res = await http_client.get(f"{EVOLUTION_API_URL}/instance/connectionState/{instance}", headers=get_headers())
            if connection_res.is_success:
                state_data = connection_res.json()
                state = state_data.get("instance", {}).get("state")
                if state != "open":
                    print(f"DEBUG: Instance {instance} is not connected (State: {state}). Aborting send.", flush=True)
                    raise HTTPException(status_code=400, detail=f"Instance {instance} is not connected (State: {state}). Please connect first.")
        except HTTPException:
            raise
        except Exception as e:
            print(f"DEBUG: Failed to check connection state: {e}", flush=True)
            # Proceed with caution or fail? Let's fail to be safe.
            raise HTTPException(status_code=500, detail=f"Failed to check instance connection: {str(e)}")

        url = f"{EVOLUTION_API_URL}/message/sendText/{instance}"
        print(f"DEBUG: Sending message to {url}", flush=True)
        print(f"DEBUG: Payload: {payload}", flush=True)
        
        # Force linkPreview to False to avoid hangs
        if "options" not in payload:
            payload["options"] = {}
        payload["options"]["linkPreview"] = False
        
        try:
            res = await http_client.post(url, headers=get_headers(), json=payload)
        except httpx.ReadTimeout:
             # If timeout, try retry without options if not already tried
             if "options" in payload:
                 print("DEBUG: Timeout occurred. Retrying without options...", flush=True)
                 payload_no_opts = payload.copy()
                 del payload_no_opts["options"]
                 try:
                    res = await http_client.post(url, headers=get_headers(), json=payload_no_opts)
                 except Exception as e2:
                     print(f"DEBUG: Exception in retry: {e2}", flush=True)
                    # Final attempt: Try using 'remoteJid' instead of 'number'
                     print("DEBUG: Retrying with remoteJid...", flush=True)
                     payload_jid = {"remoteJid": payload["number"], "text": payload.get("textMessage", {}).get("text", "")}
                     if "options" in payload:
                         payload_jid["options"] = payload["options"]
                     
                     res = await http_client.post(url, headers=get_headers(), json=payload_jid, timeout=60)
                     if not res.is_success:
                         raise HTTPException(status_code=res.status_code, detail=res.text)
                     return res.json()

        print(f"DEBUG: Evolution API Response Status: {res.status_code}", flush=True)
        print(f"DEBUG: Evolution API Response Body: {res.text}", flush=True)
        
        if res.is_success:
            print(f"DEBUG: Message sent successfully to {payload.get('number')}", flush=True)
            status = "sent"
        else:
            print(f"DEBUG: Message sending failed: {res.text}", flush=True)
            status = "failed"
            
        # Track Message Send in DB
        try:
            db = SessionLocal()
            # Find instance
            db_instance = db.query(models.Instance).filter(models.Instance.instance_name == instance).first()
            instance_id = db_instance.id if db_instance else None
            
            msg_send = models.MessageSend(
                instance_id=instance_id,
                to_number=payload.get("number"),
                message_type="text",
                status=status,
                sent_at=datetime.utcnow(),
                evolution_message_id=res.json().get("key", {}).get("id") if res.is_success else None
            )
            db.add(msg_send)
            db.commit()
            db.close()
        except Exception as e:
            print(f"DEBUG: Failed to track message send in DB: {e}", flush=True)
        
        if not res.is_success:
            if "Cannot read properties of undefined" in res.text:
                print(f"DEBUG: sendText failed with common group error. Trying retry without options...", flush=True)
                if "options" in payload:
                    print("DEBUG: Retrying without options...", flush=True)
                    payload_no_opts = payload.copy()
                    del payload_no_opts["options"]
                    res = await http_client.post(url, headers=get_headers(), json=payload_no_opts)
                    print(f"DEBUG: Retry Status: {res.status_code}", flush=True)
                    print(f"DEBUG: Retry Body: {res.text}", flush=True)
            
            # If still not success, raise HTTPException
            if not res.is_success:
                 raise HTTPException(status_code=res.status_code, detail=res.json() if res.headers.get("content-type") == "application/json" else res.text)

        if res.is_success:
            data = res.json()
            if isinstance(data, dict) and "data" in data:
                return data["data"]
            return data
        return res.json()
    except HTTPException:
        raise
    except Exception as e:
        print(f"DEBUG: Exception in send_message: {e}", flush=True)
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/message/sendMedia/{instance}")
async def send_media(instance: str, payload: dict = Body(...)):
    try:
        # Step 0: Check connection state
        try:
            connection_res = await http_client.get(f"{EVOLUTION_API_URL}/instance/connectionState/{instance}", headers=get_headers())
            if connection_res.is_success:
                state_data = connection_res.json()
                state = state_data.get("instance", {}).get("state")
                if state != "open":
                    print(f"DEBUG: Instance {instance} is not connected (State: {state}). Aborting media send.", flush=True)
                    raise HTTPException(status_code=400, detail=f"Instance {instance} is not connected.")
        except HTTPException:
            raise
        except Exception as e:
            # warn but proceed?
            pass

        url = f"{EVOLUTION_API_URL}/message/sendMedia/{instance}"
        print(f"DEBUG: Sending MEDIA to {url} - Type: {payload.get('mediatype')}", flush=True)
        
        # Payload validation handled by Evolution usually, but ensure 'media' or 'url' is present
        # Evolution v2 expects: { number, mediatype: "image", media: "http://...", caption: "..." }
        
        res = await http_client.post(url, headers=get_headers(), json=payload)
        
        if res.is_success:
            print(f"DEBUG: Media sent successfully to {payload.get('number')}", flush=True)
            status = "sent"
        else:
            print(f"DEBUG: Media sending failed: {res.text}", flush=True)
            status = "failed"
            
        # Track in DB
        try:
            db = SessionLocal()
            db_instance = db.query(models.Instance).filter(models.Instance.instance_name == instance).first()
            instance_id = db_instance.id if db_instance else None
            
            msg_send = models.MessageSend(
                instance_id=instance_id,
                to_number=payload.get("number"),
                message_type=payload.get("mediatype", "media"),
                status=status,
                sent_at=datetime.utcnow(),
                evolution_message_id=res.json().get("key", {}).get("id") if res.is_success else None
            )
            db.add(msg_send)
            db.commit()
            db.close()
        except Exception as e:
            print(f"DEBUG: Failed to track media send in DB: {e}", flush=True)

        if not res.is_success:
             raise HTTPException(status_code=res.status_code, detail=res.text)

        data = res.json()
        if isinstance(data, dict) and "data" in data:
            return data["data"]
        return data

    except HTTPException:
        raise
    except Exception as e:
        print(f"DEBUG: Exception in send_media: {e}", flush=True)
        raise HTTPException(status_code=500, detail=str(e))

# In-memory cache for groups
GROUP_CACHE = {}
CACHE_TTL = 300  # 5 minutes

# Helper for safe API requests with rate limit handling
async def safe_api_request(method, url, **kwargs):
    max_retries = 3
    for attempt in range(max_retries):
        try:
            if method.lower() == "get":
                res = await http_client.get(url, **kwargs)
            elif method.lower() == "post":
                res = await http_client.post(url, **kwargs)
            elif method.lower() == "delete":
                res = await http_client.delete(url, **kwargs)
            else:
                raise ValueError(f"Unsupported method: {method}")
            
            # Check for rate limit
            if res.status_code == 429 or "rate-overlimit" in res.text:
                wait_time = 10 * (attempt + 1) # Exponential backoff: 10s, 20s, 30s
                print(f"DEBUG: Rate limit detected! Waiting {wait_time}s before retry...", flush=True)
                await asyncio.sleep(wait_time)
                continue
            
            return res
        except Exception as e:
            print(f"DEBUG: Exception in safe_api_request (Attempt {attempt+1}): {e}", flush=True)
            if attempt < max_retries - 1:
                await asyncio.sleep(2)
                continue
            raise e
    return None

@router.get("/group/fetchAllGroups/{instance}")
async def fetch_groups(instance: str, force_refresh: bool = False):
    try:
        # Check cache
        current_time = time.time()
        if not force_refresh and instance in GROUP_CACHE:
            cached_data, timestamp = GROUP_CACHE[instance]
            if current_time - timestamp < CACHE_TTL:
                print(f"DEBUG: Serving groups for {instance} from cache", flush=True)
                return cached_data

        # Fetch Groups with Retry
        url = f"{EVOLUTION_API_URL}/group/fetchAllGroups/{instance}?getParticipants=false"
        print(f"DEBUG: Fetching groups from {url}", flush=True)
        
        res = await safe_api_request("get", url, headers=get_headers(), timeout=30)
        
        if res and res.is_success:
            try:
                data = res.json()
                final_data = data
                if isinstance(data, dict) and "data" in data:
                    final_data = data["data"]
                
                # Update Cache
                GROUP_CACHE[instance] = (final_data, current_time)
                return final_data
            except:
                print(f"DEBUG: Failed to decode JSON from group fetch", flush=True)
        else:
             if res:
                print(f"DEBUG: Group Fetch Failed: {res.status_code} - {res.text}", flush=True)
            
    except Exception as e:
        print(f"DEBUG: Exception in fetch_groups: {e}", flush=True)
        
    # Fallback to fetch_chats if fetch_groups fails
    print(f"DEBUG: Falling back to fetch_chats", flush=True)
    try:
        chats = await fetch_chats(instance)
        groups = []
        if chats and isinstance(chats, list):
            for c in chats:
                if "@g.us" in c.get("id", ""):
                    subject = c.get("pushName") or c.get("name") or f"Group {c.get('id').split('@')[0]}"
                    groups.append({
                        "id": c.get("id"),
                        "subject": subject,
                        "participants": [] 
                    })
        return groups
    except Exception as e2:
        print(f"DEBUG: Exception in fallback fetch_chats: {e2}", flush=True)
        return []

@router.post("/chat/findContacts/{instance}")
async def fetch_contacts(instance: str):
    try:
        # Fetch Contacts
        url = f"{EVOLUTION_API_URL}/chat/findContacts/{instance}"
        contacts_res = await safe_api_request("post", url, headers=get_headers(), json={}, timeout=30)
        
        # Fetch Chats (to find unsaved numbers or recent convos)
        chats_url = f"{EVOLUTION_API_URL}/chat/findChats/{instance}"
        chats_res = await safe_api_request("post", chats_url, headers=get_headers(), json={}, timeout=30)

        all_items = []
        
        # Process Contacts
        if contacts_res and contacts_res.is_success:
            c_data = contacts_res.json()
            if isinstance(c_data, dict) and "data" in c_data: c_data = c_data["data"]
            all_items.extend(c_data)
            
        # Process Chats
        if chats_res and chats_res.is_success:
            ch_data = chats_res.json()
            if isinstance(ch_data, dict) and "data" in ch_data: ch_data = ch_data["data"]
            all_items.extend(ch_data)

        print(f"DEBUG: Raw items count (contacts + chats): {len(all_items)}", flush=True)
        
        contacts = []
        seen_ids = set()
        
        for item in all_items:
            contact_id = item.get("remoteJid") or item.get("id", "")
            
            if not contact_id: continue
            if contact_id in seen_ids: continue
            
            # Filter valid users
            if ("@s.whatsapp.net" in contact_id or "@lid" in contact_id) and "@g.us" not in contact_id and "broadcast" not in contact_id:
                
                # Debug: Print first few items to see structure
                if len(contacts) < 3:
                    print(f"DEBUG: Processing Item: {item}", flush=True)

                # Try to find a name
                name = item.get("name") or item.get("pushName") or item.get("verifiedName") or item.get("notify") or item.get("subject")
                if not name:
                     name = contact_id.split("@")[0]
                
                contacts.append({
                    "id": contact_id,
                    "remoteJid": contact_id,
                    "name": name,
                    "pushName": name,
                    "profilePictureUrl": item.get("profilePictureUrl")
                })
                seen_ids.add(contact_id)
        
        print(f"DEBUG: Found {len(contacts)} unique contacts after merging", flush=True)
        return contacts

    except Exception as e:
        print(f"DEBUG: Exception in fetch_contacts: {e}", flush=True)
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/chat/findChats/{instance}")
async def fetch_chats(instance: str):
    try:
        url = f"{EVOLUTION_API_URL}/chat/findChats/{instance}"
        print(f"DEBUG: Fetching chats from {url}", flush=True)
        # Changed to POST as per Evolution API v2 requirements for findChats/findContacts consistency
        res = await safe_api_request("post", url, headers=get_headers(), json={}, timeout=30)
        
        if res and res.is_success:
            data = res.json()
            if isinstance(data, dict) and "data" in data:
                return data["data"] or []
            return data if isinstance(data, list) else []
        return []
    except Exception as e:
        print(f"DEBUG: Exception in fetch_chats: {e}", flush=True)
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/message/sendButtons/{instance}")
async def send_buttons(instance: str, payload: dict = Body(...)):
    try:
        url = f"{EVOLUTION_API_URL}/message/sendButtons/{instance}"
        print(f"DEBUG: Sending buttons to {url} with payload {payload}", flush=True)
        res = await http_client.post(url, headers=get_headers(), json=payload)
        print(f"DEBUG: Send Buttons Status: {res.status_code}", flush=True)
        if not res.is_success:
            print(f"DEBUG: Send Buttons Error: {res.text}", flush=True)
        
        data = res.json()
        if isinstance(data, dict) and "data" in data:
            return data["data"]
        return data
    except Exception as e:
        print(f"DEBUG: Exception in send_buttons: {e}", flush=True)
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/instance/updateSettings/{name}")
async def update_settings(name: str):
    try:
        url = f"{EVOLUTION_API_URL}/settings/set/{name}"
        # Payload to force enable groups and set other defaults
        payload = {
            "rejectCall": False,
            "msgCall": "",
            "groupsIgnore": False,
            "alwaysOnline": True,
            "readMessages": False,
            "readStatus": False,
            "syncFullHistory": True
        }
        print(f"DEBUG: Updating settings for {name} with payload {payload}", flush=True)
        res = await http_client.post(url, headers=get_headers(), json=payload)
        print(f"DEBUG: Update Settings Status: {res.status_code}", flush=True)
        data = res.json()
        if isinstance(data, dict) and "data" in data:
            return data["data"]
        return data
    except Exception as e:
        print(f"DEBUG: Exception in update_settings: {e}", flush=True)
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/group/create/{instance}")
async def create_group(instance: str, payload: dict = Body(...)):
    try:
        url = f"{EVOLUTION_API_URL}/group/create/{instance}"
        print(f"DEBUG: Creating group on {url} with payload {payload}", flush=True)
        res = await http_client.post(url, headers=get_headers(), json=payload)
        print(f"DEBUG: Create Group Status: {res.status_code}", flush=True)
        if not res.is_success:
            print(f"DEBUG: Create Group Error: {res.text}", flush=True)
        
        data = res.json()
        if isinstance(data, dict) and "data" in data:
            return data["data"]
        return data
    except Exception as e:
        print(f"DEBUG: Exception in create_group: {e}", flush=True)
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/webhook")
async def webhook(payload: dict = Body(...)):
    """
    Handle incoming webhooks from Evolution API
    """
    try:
        event_type = payload.get("type")
        data = payload.get("data", {})
        
        print(f"DEBUG: Received webhook: {event_type}", flush=True)
        
        if event_type == "MESSAGES_UPSERT":
            # Handle incoming message
            msg = data.get("message", {})
            key = data.get("key", {})
            remote_jid = key.get("remoteJid")
            from_me = key.get("fromMe", False)
            
            if not from_me and remote_jid:
                # Extract text
                text = ""
                if "conversation" in msg:
                    text = msg["conversation"]
                elif "extendedTextMessage" in msg:
                    text = msg["extendedTextMessage"].get("text", "")
                
                if text:
                    db = SessionLocal()
                    try:
                        # Find instance (assuming instance name is in payload or we default)
                        # Evolution webhook usually contains 'instance' field at top level
                        instance_name = payload.get("instance")
                        instance_id = None
                        if instance_name:
                            db_instance = db.query(models.Instance).filter(models.Instance.instance_name == instance_name).first()
                            if db_instance:
                                instance_id = db_instance.id
                        
                        incoming = models.IncomingMessage(
                            instance_id=instance_id,
                            from_number=remote_jid,
                            message_text=text,
                            received_at=datetime.utcnow(),
                            raw_payload=payload
                        )
                        db.add(incoming)
                        db.commit()
                        print(f"DEBUG: Saved incoming message from {remote_jid}", flush=True)

                        # --- CONVERSATIONAL FORM LOGIC ---
                        
                        # Global session store (in-memory for MVP)
                        # Structure: { remote_jid: { "form_id": str, "step": int, "answers": {}, "fields": [] } }
                        if "form_sessions" not in globals():
                            globals()["form_sessions"] = {}
                        
                        sessions = globals()["form_sessions"]
                        clean_text = text.strip()
                        clean_text = text.strip()
                        
                        # 1. START FORM TRIGGER
                        target_form_id = None
                        if clean_text.lower().startswith("start form ") or clean_text.lower().startswith("get form "):
                            target_form_id = clean_text.split(" ", 2)[2].strip()
                        else:
                            # Check for URL param
                            match = re.search(r"form_id=([^&\s]+)", clean_text)
                            if match:
                                target_form_id = match.group(1)

                                target_form_id = match.group(1)

                        if target_form_id:
                            try:
                                form_id = target_form_id
                                form = db.query(models.Form).filter(models.Form.id == form_id, models.Form.is_active == True).first()
                                
                                if form:
                                    # Initialize Session
                                    fields_data = []
                                    if form.fields:
                                        for f in form.fields:
                                            fields_data.append({
                                                "label": f.label,
                                                "tag": f.tag,
                                                "field_type": f.field_type,
                                                "options": f.options,
                                                "next": f.next,
                                                "order": f.order_no
                                            })

                                    # Sort fields by order
                                    fields = sorted(fields_data, key=lambda x: x.get("order", 0))
                                    
                                    if not fields:
                                        await send_message(instance_name, {
                                            "number": remote_jid,
                                            "textMessage": {"text": f"Form '{form.title}' has no questions."}
                                        })
                                    else:
                                        sessions[remote_jid] = {
                                            "form_id": form.id,
                                            "form_title": form.title,
                                            "step": 0,
                                            "answers": {},
                                            "fields": fields
                                        }
                                        
                                        # Send Question 1
                                        q1 = fields[0]
                                        q_text = f"*{form.title}*\n\nQuestion 1/{len(fields)}:\n{q1['label']}"
                                        
                                        # Append options if applicable
                                        if q1['field_type'] in ['radio', 'multiselect'] and q1.get('options'):
                                            opts = q1['options']
                                            opt_text = "\n".join([f"{i+1}. {opt}" for i, opt in enumerate(opts)])
                                            q_text += f"\n\nReply with the number:\n{opt_text}"
                                            
                                        await send_message(instance_name, {
                                            "number": remote_jid,
                                            "textMessage": {"text": q_text}
                                        })
                                        print(f"DEBUG: Started form session for {remote_jid}", flush=True)
                                else:
                                    await send_message(instance_name, {
                                        "number": remote_jid,
                                        "textMessage": {"text": f"Form ID '{form_id}' not found."}
                                    })
                            except Exception as e:
                                print(f"DEBUG: Error starting form: {e}", flush=True)

                        # 2. HANDLE ANSWERS (Active Session)
                        elif remote_jid in sessions:
                            session = sessions[remote_jid]
                            step = session["step"]
                            fields = session["fields"]
                            
                            if step < len(fields):
                                current_q = fields[step]
                                answer = clean_text
                                
                                # Validate/Parse Options
                                if current_q['field_type'] in ['radio', 'multiselect'] and current_q.get('options'):
                                    try:
                                        # User might reply "1" or "1,2"
                                        # Simple single choice logic for now
                                        choice_idx = int(clean_text) - 1
                                        if 0 <= choice_idx < len(current_q['options']):
                                            answer = current_q['options'][choice_idx]
                                        else:
                                            # Invalid choice, ask again? Or just accept text?
                                            # Let's accept text if it doesn't match, but ideally we warn.
                                            pass
                                    except:
                                        # Not a number, keep text
                                        pass
                                
                                # Store Answer
                                session["answers"][current_q['label']] = answer
                                
                                # Move to Next
                                session["step"] += 1
                                next_step = session["step"]
                                
                                if next_step < len(fields):
                                    # Send Next Question
                                    next_q = fields[next_step]
                                    q_text = f"Question {next_step+1}/{len(fields)}:\n{next_q['label']}"
                                    
                                    if next_q['field_type'] in ['radio', 'multiselect'] and next_q.get('options'):
                                        opts = next_q['options']
                                        opt_text = "\n".join([f"{i+1}. {opt}" for i, opt in enumerate(opts)])
                                        q_text += f"\n\nReply with the number:\n{opt_text}"
                                    
                                    await send_message(instance_name, {
                                        "number": remote_jid,
                                        "textMessage": {"text": q_text}
                                    })
                                else:
                                    # FORM COMPLETE
                                    # Save to DB
                                    try:
                                        # 1. Create FormResponse
                                        db_response = models.FormResponse(
                                            form_id=session["form_id"],
                                            response=session["answers"],
                                            from_number=remote_jid.replace("@s.whatsapp.net", "")
                                        )
                                        db.add(db_response)
                                        
                                        # 2. Append to Form.response_data
                                        form = db.query(models.Form).filter(models.Form.id == session["form_id"]).first()
                                        if form:
                                            current_responses = list(form.response_data) if form.response_data else []
                                            enriched_response = {
                                                "response": session["answers"],
                                                "from_number": remote_jid.replace("@s.whatsapp.net", ""),
                                                "submitted_at": datetime.utcnow().isoformat(),
                                                "channel": "whatsapp_chat"
                                            }
                                            current_responses.append(enriched_response)
                                            form.response_data = current_responses
                                            # Force update flag if needed, usually SQLAlchemy handles JSON mutation if reassigned
                                            
                                        db.commit()
                                        
                                        await send_message(instance_name, {
                                            "number": remote_jid,
                                            "textMessage": {"text": f"✅ Thank you! Your response to '{session['form_title']}' has been saved."}
                                        })
                                        print(f"DEBUG: Completed form session for {remote_jid}", flush=True)
                                    except Exception as e:
                                        print(f"DEBUG: Error saving response: {e}", flush=True)
                                        await send_message(instance_name, {
                                            "number": remote_jid,
                                            "textMessage": {"text": "⚠️ Error saving response. Please try again."}
                                        })
                                    
                                    # Clear Session
                                    del sessions[remote_jid]
                        
                        # ------------------------

                    except Exception as e:
                        print(f"DEBUG: Failed to save incoming message: {e}", flush=True)
                    finally:
                        db.close()
                        
        return {"ok": True}
    except Exception as e:
        print(f"DEBUG: Webhook error: {e}", flush=True)
        return {"ok": False}
