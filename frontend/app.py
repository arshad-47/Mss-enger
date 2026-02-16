import streamlit as st
import requests
import pandas as pd
from datetime import datetime
import json
import os
import time
import base64

# --- CONFIG ---
st.set_page_config(page_title="MSS'engerr", page_icon="assets/mantra_icon_64.png", layout="wide")

# Backend URL (Docker service name)
# Default to localhost for local development, Docker Compose will override this
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")

# --- HELPER FUNCTIONS ---
def get_forms(instance_name):
    try:
        res = requests.get(f"{BACKEND_URL}/forms/", params={"instance_name": instance_name})
        return res.json() if res.ok else []
    except: return []

def create_form(payload, instance_name, created_by="admin"):
    try:
        payload["created_by"] = created_by
        payload["instance_name"] = instance_name
        res = requests.post(f"{BACKEND_URL}/forms/", json=payload)
        try:
            return res.json()
        except:
            return {"error": f"Status {res.status_code}: {res.text}"}
    except Exception as e: return {"error": str(e)}

def get_form_details(form_id, instance_name):
    try:
        res = requests.get(f"{BACKEND_URL}/forms/{form_id}", params={"instance_name": instance_name})
        return res.json() if res.ok else None
    except: return None

def update_form(form_id, title, description, instance_name=None, updated_by="admin"):
    try:
        params = {"updated_by": updated_by}
        if instance_name:
            params["instance_name"] = instance_name
        res = requests.put(f"{BACKEND_URL}/forms/{form_id}", json={"title": title, "description": description, "updated_by": updated_by}, params=params)
        return res.json()
    except Exception as e: return {"error": str(e)}

def delete_form(form_id, instance_name=None, updated_by="admin"):
    try:
        params = {"updated_by": updated_by}
        if instance_name:
            params["instance_name"] = instance_name
        requests.delete(f"{BACKEND_URL}/forms/{form_id}", params=params)
        return True
    except: return False

def submit_form_response(form_id, data, from_number=None):
    try:
        payload = {"response": data}
        if from_number:
            payload["from_number"] = from_number
        res = requests.post(f"{BACKEND_URL}/forms/{form_id}/submit", json=payload)
        return res.json()
    except Exception as e: return {"error": str(e)}

def get_form_stats(form_id):
    try:
        res = requests.get(f"{BACKEND_URL}/forms/{form_id}/stats")
        return res.json() if res.ok else {}
    except: return {}

# WhatsApp Helpers (Proxy)
def fetch_instances():
    try:
        res = requests.get(f"{BACKEND_URL}/whatsapp/instances")
        return res.json() if res.ok else []
    except: return []

def create_instance(name):
    try:
        payload = {
            "instanceName": name, 
            "integration": "WHATSAPP-BAILEYS",
            "groups_ignore": False,
            "always_online": True,
            "read_messages": False,
            "read_status": False,
        }
        res = requests.post(f"{BACKEND_URL}/whatsapp/instance/create", json=payload)
        return res.json()
    except Exception as e: return {"error": str(e)}

def delete_instance(name):
    try:
        requests.delete(f"{BACKEND_URL}/whatsapp/instance/{name}")
        return True
    except: return False

def get_connection_state(name):
    try:
        res = requests.get(f"{BACKEND_URL}/whatsapp/instance/{name}/connection")
        if res.ok: return res.json().get("instance", {}).get("state", "unknown")
    except: pass
    return "unknown"

def connect_instance(name):
    try:
        res = requests.get(f"{BACKEND_URL}/whatsapp/instance/{name}/connect")
        return res.json()
    except Exception as e: return {"error": str(e)}

def send_message(instance_name, number, text):
    url = f"{BACKEND_URL}/whatsapp/message/send/{instance_name}"
    payload = {
        "number": number,
        "textMessage": {"text": text}
    }
    try:
        res = requests.post(url, json=payload)
        return res.json()
    except Exception as e: return {"error": str(e)}

def fetch_groups(instance_name):
    """Fetch groups without caching to ensure fresh data"""
    try:
        res = requests.get(f"{BACKEND_URL}/whatsapp/group/fetchAllGroups/{instance_name}")
        return res.json() if res.ok else []
    except: return []

def fetch_contacts(instance_name):
    """Fetch contacts without caching to ensure fresh data"""
    try:
        res = requests.post(f"{BACKEND_URL}/whatsapp/chat/findContacts/{instance_name}")
        return res.json() if res.ok else []
    except: return []

# Group Batch Helpers
def create_batch(name, description, group_ids, instance_name):
    try:
        res = requests.post(f"{BACKEND_URL}/group-batches/", json={
            "name": name,
            "description": description,
            "group_ids": group_ids,
            "instance_name": instance_name
        })
        if res.ok:
            return res.json()
        else:
            return {"error": f"{res.status_code} - {res.text}"}
    except Exception as e: return {"error": str(e)}

def get_batches(instance_name):
    try:
        res = requests.get(f"{BACKEND_URL}/group-batches/", params={"instance_name": instance_name})
        return res.json() if res.ok else []
    except: return []

def get_batch(batch_id, instance_name):
    try:
        res = requests.get(f"{BACKEND_URL}/group-batches/{batch_id}", params={"instance_name": instance_name})
        return res.json() if res.ok else None
    except: return None

def update_batch(batch_id, name=None, description=None, group_ids=None, instance_name=None):
    try:
        payload = {}
        if name is not None:
            payload["name"] = name
        if description is not None:
            payload["description"] = description
        if group_ids is not None:
            payload["group_ids"] = group_ids
        
        params = {}
        if instance_name:
            params["instance_name"] = instance_name
        
        res = requests.put(f"{BACKEND_URL}/group-batches/{batch_id}", json=payload, params=params)
        return res.json() if res.ok else None
    except: return None

def delete_batch(batch_id, instance_name=None):
    try:
        params = {}
        if instance_name:
            params["instance_name"] = instance_name
        res = requests.delete(f"{BACKEND_URL}/group-batches/{batch_id}", params=params)
        return res.ok
    except: return False

def get_templates(instance_name):
    try:
        res = requests.get(f"{BACKEND_URL}/templates/", params={"instance_name": instance_name})
        return res.json() if res.ok else []
    except: return []

def create_template(name, content, instance_name, created_by="admin"):
    try:
        res = requests.post(f"{BACKEND_URL}/templates/", json={"name": name, "content": content, "instance_name": instance_name, "created_by": created_by})
        if res.ok:
            return res.json()
        else:
            try:
                return {"error": res.json()}
            except:
                return {"error": f"Status {res.status_code}: {res.text}"}
    except Exception as e: return {"error": str(e)}

def create_campaign(name, messages, instance_name, created_by="admin"):
    try:
        payload = {
            "name": name,
            "messages": messages,
            "instance_name": instance_name,
            "created_by": created_by
        }
        res = requests.post(f"{BACKEND_URL}/templates/campaigns", json=payload)
        return res.json()
    except Exception as e: return {"error": str(e)}

def get_campaigns(instance_name):
    try:
        res = requests.get(f"{BACKEND_URL}/templates/campaigns", params={"instance_name": instance_name})
        return res.json() if res.ok else []
    except: return []

def delete_campaign(cid, instance_name=None):
    try:
        params = {}
        if instance_name:
            params["instance_name"] = instance_name
        requests.delete(f"{BACKEND_URL}/templates/campaigns/{cid}", params=params)
        return True
    except: return False

def delete_template(tid, instance_name=None):
    try:
        params = {}
        if instance_name:
            params["instance_name"] = instance_name
        requests.delete(f"{BACKEND_URL}/templates/{tid}", params=params)
        return True
    except: return False

def update_template(tid, name, content, instance_name=None, updated_by="admin"):
    try:
        params = {}
        if instance_name:
            params["instance_name"] = instance_name
        res = requests.put(f"{BACKEND_URL}/templates/{tid}", json={"name": name, "content": content, "updated_by": updated_by}, params=params)
        return res.json()
    except Exception as e: return {"error": str(e)}

def update_settings(instance_name):
    try:
        requests.post(f"{BACKEND_URL}/whatsapp/instance/updateSettings/{instance_name}")
        return True
    except: return False

def create_whatsapp_group(instance_name, subject, description, participants):
    try:
        payload = {
            "subject": subject,
            "description": description,
            "participants": participants
        }
        res = requests.post(f"{BACKEND_URL}/whatsapp/group/create/{instance_name}", json=payload)
        return res.json()
    except Exception as e: return {"error": str(e)}

def send_bulk_messages(instance_name, numbers, message=None, campaign_messages=None, form_id=None):
    url = f"{BACKEND_URL}/bulk/send"
    payload = {
        "instance": instance_name,
        "numbers": numbers,
        "form_id": form_id
    }
    if message:
        payload["message"] = message
    if campaign_messages:
        payload["campaign_messages"] = campaign_messages
        
    try:
        res = requests.post(url, json=payload)
        return res.json()
    except Exception as e: return {"error": str(e)}

def update_contact_group(group_id, name, description):
    url = f"{BACKEND_URL}/groups/{group_id}"
    payload = {"name": name, "description": description}
    try:
        res = requests.put(url, json=payload)
        return res.json()
    except Exception as e: return {"error": str(e)}

def remove_group_member(group_id, contact_id):
    url = f"{BACKEND_URL}/groups/{group_id}/members/{contact_id}"
    try:
        res = requests.delete(url)
        return res.json()
    except Exception as e: return {"error": str(e)}

def schedule_bulk_messages(instance_name, numbers, message=None, scheduled_time=None, campaign_messages=None, form_id=None):
    url = f"{BACKEND_URL}/bulk/schedule"
    payload = {
        "instance": instance_name,
        "numbers": numbers,
        "scheduled_time": scheduled_time,
        "form_id": form_id
    }
    if message:
        payload["message"] = message
    if campaign_messages:
        payload["campaign_messages"] = campaign_messages
    try:
        res = requests.post(url, json=payload)
        return res.json()
    except Exception as e: return {"error": str(e)}

def get_batch_results(batch_id):
    try:
        res = requests.get(f"{BACKEND_URL}/bulk/results/{batch_id}")
        return res.json() if res.ok else None
    except: return None

def get_dashboard_stats():
    try:
        res = requests.get(f"{BACKEND_URL}/dashboard/stats")
        return res.json() if res.ok else {}
    except: return {}

# Contact Group Helpers
def create_contact_group(name, description):
    try:
        res = requests.post(f"{BACKEND_URL}/groups/", json={"name": name, "description": description})
        return res.json()
    except Exception as e: return {"error": str(e)}

def get_contact_groups():
    try:
        res = requests.get(f"{BACKEND_URL}/groups/")
        return res.json() if res.ok else []
    except: return []

def upload_group_csv(name, description, file_obj):
    try:
        files = {'file': ('contacts.csv', file_obj, 'text/csv')}
        res = requests.post(
            f"{BACKEND_URL}/groups/upload-csv", 
            params={"name": name, "description": description or ""},
            files=files
        )
        return res.json()
    except Exception as e: return {"error": str(e)}

def upload_media(file_obj):
    try:
        files = {'file': (file_obj.name, file_obj, file_obj.type)}
        res = requests.post(f"{BACKEND_URL}/media/upload", files=files)
        return res.json() if res.ok else None
    except Exception as e: return None

# --- FORM FILLING MODE ---
# Check query params for form_id
query_params = st.query_params
form_id_param = query_params.get("form_id")

def determine_next_question(form_data, current_tag, answer):
    # Simple client-side implementation of the logic
    fields = form_data.get("fields", [])
    q_def = next((f for f in fields if f.get("tag") == current_tag), None)
    if not q_def: return None
    
    nxt = q_def.get("next")
    if not nxt: return None
    
    if isinstance(nxt, str): return nxt
    if isinstance(nxt, dict):
        # Exact match
        if str(answer) in nxt: return nxt[str(answer)]
        # Case insensitive
        for k, v in nxt.items():
            if k.lower() == str(answer).lower(): return v
        return nxt.get("default")
    return None

if form_id_param:
    form_id = form_id_param
    form_data = get_form_details(form_id)
    
    if not form_data:
        st.error("Form not found.")
        st.stop()
        
    st.title(form_data.get("title", "Untitled Form"))
    
    # Sender identification (from URL only)
    sender_phone = st.query_params.get("phone", "Anonymous")

    if form_data.get("description"):
        st.markdown(form_data.get("description"))

    # Session state for wizard
    if "current_q_idx" not in st.session_state:
        st.session_state["current_q_idx"] = 0
        st.session_state["form_answers"] = {}
        st.session_state["history"] = [] # Stack of visited question tags

    fields = form_data.get("fields", [])
    if not fields:
        st.warning("This form has no questions.")
        st.stop()

    # Sort fields by order just in case, though we rely on tags for branching
    # If no branching, we follow order.
    sorted_fields = sorted(fields, key=lambda x: x.get("order", 0))
    
    # Determine current question
    # If we are at start (idx 0), we show first question
    # If we are navigating, we look up by tag
    
    current_q = None
    if st.session_state["current_q_idx"] < len(sorted_fields):
        # If we are following linear order (fallback)
        current_q = sorted_fields[st.session_state["current_q_idx"]]
        
        # But if we have a history, we might be jumping around. 
        # Actually, let's track "current_tag" instead of index for branching support.
        if "current_q_tag" not in st.session_state:
             st.session_state["current_q_tag"] = sorted_fields[0].get("tag")
        
        # Find question by tag
        current_q = next((f for f in sorted_fields if f.get("tag") == st.session_state["current_q_tag"]), None)
    

        # Render Question
        with st.form("wizard_form"):
            label = current_q.get("label")
            tag = current_q.get("tag")
            ftype = current_q.get("field_type")
            options = current_q.get("options")
            
            st.subheader(label)
            
            answer = None
            if ftype == "text":
                answer = st.text_input("Answer")
            elif ftype == "number":
                answer = st.number_input("Answer", step=1)
            elif ftype == "multiselect":
                answer = st.multiselect("Select options", options or [])
            elif ftype == "radio":
                answer = st.radio("Select one", options or [])
            
            submitted = st.form_submit_button("Next" if st.session_state["current_q_idx"] < len(fields) -1 else "Submit") # Logic is tricky with branching, just say Next/Submit
            
            if submitted:
                # Save answer
                st.session_state["form_answers"][label] = answer
                
                # Determine next
                next_tag = determine_next_question(form_data, tag, answer)
                
                if next_tag:
                    st.session_state["history"].append(tag)
                    st.session_state["current_q_tag"] = next_tag
                    st.session_state["current_q_idx"] += 1 # Just to advance progress bar if we had one
                    st.rerun()
                else:
                    # No next defined. 
                    # If linear, go to next index?
                    # The user logic says: No next -> End.
                    # But if user didn't define 'next', maybe they want linear?
                    # Let's check if there is a next question in sorted list
                    current_idx = sorted_fields.index(current_q)
                    if current_idx + 1 < len(sorted_fields) and not current_q.get("next"):
                         # Linear fallback
                        st.session_state["history"].append(tag)
                        st.session_state["current_q_tag"] = sorted_fields[current_idx + 1].get("tag")
                        st.session_state["current_q_idx"] += 1
                        st.rerun()
                    else:
                        # End of form
                        # Capture sender from query params or session
                        final_sender = sender_phone
                        
                        res = submit_form_response(form_id, st.session_state["form_answers"], from_number=final_sender)
                        if "id" in res:
                            st.success("Thank you! Your response has been recorded.")
                            st.session_state["form_answers"] = {}
                            st.session_state["current_q_idx"] = 0
                            if "current_q_tag" in st.session_state: del st.session_state["current_q_tag"]
                            if "user_identity" in st.session_state: del st.session_state["user_identity"]
                        else:
                            st.error("Submission failed.")
    else:
        st.error("Invalid form state. Restarting.")
        st.session_state["current_q_idx"] = 0
        if "current_q_tag" in st.session_state: del st.session_state["current_q_tag"]
        st.rerun()

    st.stop() # Stop here for form fillers

# --- ADMIN MODE ---

# --- SESSION STATE & AUTH ---
if "logged_in" not in st.session_state:
    st.session_state["logged_in"] = False

if not st.session_state["logged_in"]:
    col1, col2, col3 = st.columns([1, 1, 1])
    with col2:
        st.title("MSS'engerr Login")
        with st.form("login_form"):
            user = st.text_input("Username")
            pw = st.text_input("Password", type="password")
            if st.form_submit_button("Login"):
                if user == "admin" and pw == "admin":
                    st.session_state["logged_in"] = True
                    st.rerun()
                else:
                    st.error("Invalid credentials")
    st.stop()

# --- MAIN APP ---
st.sidebar.title("Instances")

# Backend Health Check
try:
    if requests.get(f"{BACKEND_URL}/", timeout=5).ok:
        st.sidebar.success(f"Backend Connected: {BACKEND_URL}")
    else:
        st.sidebar.error(f"Backend Error: {BACKEND_URL}")
except Exception as e:
    st.sidebar.error(f"Backend Offline: {BACKEND_URL}")
    st.sidebar.caption(f"{e}")

# Global Settings
with st.sidebar.expander("⚙️ Configuration"):
    if "public_url" not in st.session_state:
        st.session_state["public_url"] = "http://localhost:8501"
    
    st.info("Run `./start_tunnel.sh` to get a public URL.")
    public_url = st.text_input("Public URL", value=st.session_state["public_url"], help="Paste the Ngrok URL here (e.g. https://xyz.ngrok-free.app)")
    
    # Clean URL if user pastes with extra spaces
    if public_url:
        public_url = public_url.strip()
        
    if public_url != st.session_state["public_url"]:
        st.session_state["public_url"] = public_url
        st.rerun()

st.sidebar.markdown("---")

# Fetch Instances
instances = fetch_instances()
instance_names = [i.get("instance", {}).get("instanceName") or i.get("instanceName") or i.get("name") for i in instances]
instance_names = [n for n in instance_names if n] # Filter Nones
selected_instance = None

# Instance Management
with st.sidebar.expander("📱 Instance Manager", expanded=True):
    if not instance_names:
        st.warning("No instances found.")
    else:
        selected_instance = st.selectbox("Select Instance", instance_names)
        if st.button("🗑️ Delete Instance"):
            delete_instance(selected_instance)
            st.rerun()
            
    new_name = st.text_input("New Instance Name")
    if st.button("➕ Create Instance"):
        if new_name:
            res = create_instance(new_name)
            if "instance" in res or "hash" in res or "instanceName" in res:
                st.success(f"Created '{new_name}'!")
                time.sleep(1)
                st.rerun()

st.sidebar.markdown("---")
st.sidebar.link_button("🌐 Open WhatsApp Web", "https://web.whatsapp.com", help="Open WhatsApp Web in a new tab")

if st.sidebar.button("🚪 Logout"):
    st.session_state["logged_in"] = False
    st.rerun()

if not selected_instance:
    st.title("MSS'engerr")
    st.info("Select an instance to begin.")
    st.stop()

st.title(f"Managing: {selected_instance}")

# --- HELPER FUNCTIONS (New) ---
def send_buttons(instance_name, number, text, buttons):
    url = f"{BACKEND_URL}/whatsapp/message/sendButtons/{instance_name}"
    payload = {
        "number": number,
        "options": {"delay": 1200, "presence": "composing"},
        "buttonMessage": {
            "text": text,
            "buttons": buttons # [{"type": "reply", "displayText": "Start"}]
        }
    }
    try:
        res = requests.post(url, json=payload)
        return res.json()
    except Exception as e: return {"error": str(e)}

# --- TABS ---
# --- TABS ---
tab_conn, tab_create, tab_templates, tab_send, tab_individuals, tab_batches, tab_view = st.tabs([
    "🔗 Connection", 
    "📝 Form Builder", 
    "📄 Templates", 
    "📤 Bulk Sender",
    "📂 Via CSV",
    "📁 Manage Groups & Batches",
    "📊 Dashboard"
])

# --- TAB 1: CONNECTION ---
with tab_conn:
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Status")
        if st.button("🔄 Refresh"): st.rerun()
        state = get_connection_state(selected_instance)
        st.metric("State", state.upper())
        
        if state == "open":
            st.success("✅ Connected")
        else:
            st.warning("⚠️ Not Connected")
            if st.button("Show QR"):
                res = connect_instance(selected_instance)
                b64 = res.get("base64")
                if b64:
                    if "data:image/png;base64," in b64: b64 = b64.replace("data:image/png;base64,", "")
                    st.image(base64.b64decode(b64), width=300)

# --- TAB 2: CREATE / EDIT FORM ---
with tab_create:
    st.header("🛠 Create / Edit Form")
    st.markdown("This builder creates **linear forms** (Q1 → Q2 → Q3 → ...).")

    # Move number input OUTSIDE the form to allow immediate updates
    # Using a key ensures state persistence, but changing it triggers rerun
    def update_q(): pass
    num_questions = st.number_input("Number of questions", min_value=1, max_value=20, value=3, step=1, key="num_q_input", on_change=update_q)

    # Removed st.form to allow dynamic updates
    # with st.form("create_form_linear"):
    f_title = st.text_input("Form Title", placeholder="e.g. Feedback 2025")
    f_desc = st.text_area("Description", placeholder="Optional description...")
    
    st.divider()
    st.subheader("Questions")
    
    fields = []
    # Ensure we iterate over the current value
    for i in range(int(num_questions)):
        st.markdown(f"**Question {i+1}**")
        c1, c2, c3 = st.columns([3, 1, 2])
        with c1:
            label = st.text_input(f"Question Text", key=f"q_lbl_{i}")
        with c2:
            ftype = st.selectbox(f"Type", ["text", "number", "multiselect", "radio"], key=f"q_type_{i}")
        with c3:
            # Enable/Disable based on type immediately
            opts = st.text_input(f"Options (comma sep)", key=f"q_opts_{i}", disabled=(ftype not in ["multiselect", "radio"]))
        
        if label:
            # Linear logic: next is next index
            # We will handle this in the backend or just implied by order
            fields.append({
                "label": label,
                "tag": f"Q{i+1}",
                "field_type": ftype,
                "options": [x.strip() for x in opts.split(",")] if ftype in ["multiselect", "radio"] else None,
                "order": i,
                "next": f"Q{i+2}" if i < num_questions - 1 else None # Explicit linear linking
            })
        st.divider()
        
    if st.button("💾 Save Form"):
            if f_title and len(fields) == num_questions:
                payload = {
                    "title": f_title,
                    "description": f_desc,
                    "fields": fields
                }
                res = create_form(payload, instance_name=selected_instance, created_by=selected_instance or "admin")
                if "id" in res:
                    st.success(f"Form '{f_title}' saved successfully!")
                    time.sleep(1)
                    st.rerun()
                else:
                    st.error(f"Error: {res}")
            else:
                st.warning("Please fill in all question texts.")

    st.divider()
    st.subheader("Existing Forms")
    existing_forms = get_forms(selected_instance)
    if existing_forms:
        for f in existing_forms:
            c1, c2 = st.columns([4, 1])
            with c1:
                st.markdown(f"**{f['title']}** (ID: `{f['id']}`)")
                status = "🟢 Active" if f.get('is_active') else "🔴 Inactive"
                st.caption(f"Status: {status}")
                if f.get('description'):
                    st.caption(f.get('description'))
                
                if f.get('created_by'):
                    st.caption(f"Created by: {f['created_by']}")
                if f.get('updated_by'):
                    st.caption(f"Updated by: {f['updated_by']} at {f.get('updated_at')}")
                
                # Copy Link
                # Copy Link
                # Display Form ID
                st.info(f"Form ID: `{f['id']}`")
                
            with c2:
                if st.button("✏️", key=f"edit_f_{f['id']}"):
                    st.session_state[f"edit_mode_f_{f['id']}"] = not st.session_state.get(f"edit_mode_f_{f['id']}", False)
                if st.button("🗑️", key=f"del_f_{f['id']}"):
                    delete_form(f['id'], instance_name=selected_instance, updated_by=selected_instance or "admin")
                    st.rerun()
            
            if st.session_state.get(f"edit_mode_f_{f['id']}", False):
                with st.form(f"edit_form_ui_{f['id']}"):
                    new_title = st.text_input("Title", value=f['title'])
                    new_desc = st.text_area("Description", value=f.get('description', ''))
                    if st.form_submit_button("Update Form"):
                        res = update_form(f['id'], new_title, new_desc, instance_name=selected_instance, updated_by=selected_instance or "admin")
                        if "id" in res:
                            st.success("Form Updated!")
                            st.session_state[f"edit_mode_f_{f['id']}"] = False
                            st.rerun()
                        else:
                            st.error(f"Error: {res}")
            st.divider()
    else:
        st.info("No forms created yet.")

# --- TAB 3: TEMPLATES ---
with tab_templates:
    st.header("📝 Templates & Campaigns")
    
    subtab_single, subtab_campaign = st.tabs(["Single Templates", "Campaign Templates"])
    
    with subtab_single:
        st.subheader("Create Single Template")
        # Use a container instead of form to allow immediate feedback on upload if needed, 
        # but form is better for batching inputs.
        # However, file_uploader inside form works.
        st.subheader("Create Single Template")
        # Removed st.form to allow dynamic UI updates for file uploader
        t_name = st.text_input("Template Name", placeholder="e.g. Welcome Message")
        
        c1, c2 = st.columns([1, 3])
        with c1:
            t_type = st.selectbox("Type", ["text", "image", "video", "document"])
        with c2:
            # File Uploader ONLY
            t_file = None
            if t_type != "text":
                t_file = st.file_uploader("Upload File", type=["png", "jpg", "jpeg", "mp4", "pdf", "docx"])
            else:
                st.info("Text templates do not require media.")
            
        t_content = st.text_area("Content / Caption", placeholder="Message text...")
        
        if st.button("Save Template"):
            # Validation: If media type, file is required
            if t_type != "text" and not t_file:
                st.error(f"Please upload a file for type '{t_type}'.")
            elif t_name:
                final_media_url = None
                
                # Handle File Upload
                if t_file:
                    with st.spinner("Uploading media..."):
                        up_res = upload_media(t_file)
                        if up_res and "url" in up_res:
                            final_media_url = up_res["url"]
                        else:
                            st.error("Failed to upload file.")
                            # We can't use stop here efficiently withoutrerun? 
                            # Just don't proceed.
                            final_media_url = "ERROR"
                
                if final_media_url != "ERROR":
                    payload = {
                        "name": t_name, 
                        "content": t_content, 
                        "type": t_type,
                        "media_url": final_media_url,
                        "instance_name": selected_instance,
                        "created_by": selected_instance or "admin"
                    }
                    try:
                        r = requests.post(f"{BACKEND_URL}/templates/", json=payload)
                        if r.ok:
                            st.success("Template saved!")
                            time.sleep(1)
                            st.rerun()
                        else:
                            st.error(f"Error: {r.text}")
                    except Exception as ex:
                        st.error(str(ex))
            else:
                st.warning("Fill required fields.")
        
        st.divider()
        st.subheader("Existing Templates")
        templates = get_templates(selected_instance)
        if templates:
            for t in templates:
                c1, c2 = st.columns([4, 1])
                with c1:
                    prefix = ""
                    if t.get("type") and t.get("type") != "text":
                        prefix = f"[{t.get('type').upper()}] "
                    st.markdown(f"**{prefix}{t['name']}**")
                    st.caption(t['content'])
                    if t.get("media_url"):
                        st.caption(f"Media: {t['media_url']}")
                with c2:
                    if st.button("🗑️", key=f"del_t_{t['id']}"):
                        delete_template(t['id'], instance_name=selected_instance)
                        st.rerun()
                st.divider()
        else:
            st.info("No templates found.")

    with subtab_campaign:
        st.subheader("Create Campaign")
        
        if "camp_msgs" not in st.session_state:
            st.session_state["camp_msgs"] = []
            
        c_name = st.text_input("Campaign Name", placeholder="e.g. Onboarding Sequence")
        
        st.markdown("#### Add Messages to Campaign")
        # Use container for layout
        with st.container():
            col_a, col_b = st.columns([1, 3])
            with col_a:
                msg_type = st.selectbox("Msg Type", ["text", "image", "video", "document"], key="c_type")
            
            msg_media_url = None
            msg_file = None
            
            with col_b:
                if msg_type != "text":
                    msg_file = st.file_uploader("Upload Media", type=["png", "jpg", "jpeg", "mp4", "pdf", "docx"], key="c_file")
            
            msg_content = st.text_input("Content/Caption", key="c_content")
                
            if st.button("➕ Add Message"):
                # Validation
                if msg_type != "text" and not msg_file:
                    st.warning(f"Please upload a file for type '{msg_type}'")
                elif not msg_content and msg_type == "text":
                    # For text, content is required? Yes usually.
                    st.warning("Content is required for text messages")
                else:
                    # Upload if needed
                    final_url = None
                    if msg_file:
                        with st.spinner("Uploading..."):
                            up = upload_media(msg_file)
                            if up and "url" in up:
                                final_url = up["url"]
                            else:
                                st.error("Upload failed")
                                st.stop()
                    
                    st.session_state["camp_msgs"].append({
                        "type": msg_type,
                        "content": msg_content,
                        "media_url": final_url
                    })

            if st.session_state["camp_msgs"]:
                st.write("Preview:")
                for idx, m in enumerate(st.session_state["camp_msgs"]):
                    media_str = ""
                    if m.get('media_url'):
                        # Fix for Docker internal URL not being visible in browser
                        display_url = m.get('media_url')
                        if "backend" in display_url and "8000" in display_url:
                            display_url = display_url.replace("http://backend:8000", "http://localhost:8000")
                            display_url = display_url.replace("http://chatblast_backend:8000", "http://localhost:8000")
                        media_str = f"({display_url})"
                        
                    st.info(f"{idx+1}. [{m['type'].upper()}] {m['content']} {media_str}")
                    if m.get('media_url') and m.get('type') == 'image':
                         st.image(display_url, width=200)
                    
                if st.button("Clear Messages"):
                    st.session_state["camp_msgs"] = []
                    st.rerun()

        if st.button("💾 Save Campaign"):
            if c_name and st.session_state["camp_msgs"]:
                res = create_campaign(c_name, st.session_state["camp_msgs"], instance_name=selected_instance)
                if "id" in res:
                     st.success("Campaign created!")
                     st.session_state["camp_msgs"] = []
                     time.sleep(1)
                     st.rerun()
                else:
                    st.error(f"Error: {res}")
            else:
                st.warning("Name and at least one message required")

        st.divider()
        st.subheader("Existing Campaigns")
        campaigns = get_campaigns(selected_instance)
        if campaigns:
            for c in campaigns:
                c1, c2 = st.columns([4, 1])
                with c1:
                    st.markdown(f"**{c['name']}** ({len(c['messages'])} messages)")
                    with st.expander("View Messages"):
                        for m in c['messages']:
                            st.write(f"- [{m.get('type', 'text')}] {m.get('content')} {m.get('media_url') or ''}")
                with c2:
                    if st.button("🗑️", key=f"del_camp_{c['id']}"):
                        delete_campaign(c['id'], instance_name=selected_instance)
                        st.rerun()
                st.divider()

# --- TAB 4: BULK SENDER ---
with tab_send:
    st.header("📨 Bulk Sender")
    
    msg_type = st.radio("Message Type", ["Form", "Template", "Campaign"], horizontal=True)
    
    selected_item = None
    
    # We will construct a 'campaign_messages' list for everything to unify sending
    final_campaign_messages = None
    final_message_text = None 
    
    if msg_type == "Form":
        forms = get_forms(selected_instance)
        if forms:
            f_map = {f['title']: f for f in forms}
            sel = st.selectbox("Select Form", list(f_map.keys()))
            selected_item = f_map[sel]
            # Form sending usually sends a text link. 
            # Existing logic expects 'message' to be the text.
            # We can prompt user for introductory text + link.
            st.info(f"Sending form: {selected_item['title']}")
            intro = st.text_area("Message w/ Link", value=f"Please fill this form: {{link}}")
            # We'll handle link replacement in backend or here? 
            # Usually frontend sends 'message' and backend appends link or replaces.
            # Legacy logic: backend bulk.py receives 'message'.
            final_message_text = intro
            
    elif msg_type == "Template":
        templates = get_templates(selected_instance)
        if templates:
            t_map = {t['name']: t for t in templates}
            sel = st.selectbox("Select Template", list(t_map.keys()))
            selected_item = t_map[sel]
            st.info(f"Selected: {selected_item['name']}")
            
            # Construct campaign list
            final_campaign_messages = [{
                "type": selected_item.get("type", "text"),
                "content": selected_item.get("content", ""),
                "media_url": selected_item.get("media_url")
            }]
            
            st.write(f"Preview: [{selected_item.get('type', 'text')}] {selected_item.get('content')}")
            
    elif msg_type == "Campaign":
        campaigns = get_campaigns(selected_instance)
        if campaigns:
            c_map = {c['name']: c for c in campaigns}
            sel = st.selectbox("Select Campaign", list(c_map.keys()))
            selected_item = c_map[sel]
            st.info(f"Selected: {selected_item['name']}")
            final_campaign_messages = selected_item["messages"]
            
            st.write(f"Contains {len(final_campaign_messages)} messages.")
            
    if selected_item:
        # Target Selection
        def on_target_change():

            # Clear cached targets when switching types to prevent stale data
            if "targets" in st.session_state:
                st.session_state["targets"] = []
            
            # If new value is Groups, force update settings
            if st.session_state.get("target_type_radio") == "Groups":
                # Use toast for visibility
                st.toast("Enabling groups...", icon="⚙️")
                if update_settings(selected_instance):
                    st.toast("Groups enabled!", icon="✅")
                else:
                    st.toast("Failed to enable groups.", icon="⚠️")
                    
        # Selection Mode: Manual or Batch
        selection_mode = st.radio(
            "Selection Mode:",
            ["Select Manually", "Use Batch"],
            horizontal=True,
            key="selection_mode"
        )
        
        if selection_mode == "Use Batch":
            # Batch Selection Mode
            batches = get_batches(selected_instance)
            if batches:
                batch_map = {f"{b['name']} ({len(b['group_ids'])} groups)": b for b in batches}
                selected_batch_name = st.selectbox(
                    "Select Batch",
                    options=list(batch_map.keys()),
                    key="batch_selector"
                )
                
                if selected_batch_name:
                    selected_batch = batch_map[selected_batch_name]
                    st.info(f"📁 Batch: {selected_batch['name']} - {len(selected_batch['group_ids'])} groups")
                    
                    if st.button("🔄 Load Batch Groups"):
                        # Load groups from batch
                        targets = fetch_groups(selected_instance)
                        # Filter to only include groups in the batch
                        batch_group_ids = set(selected_batch['group_ids'])
                        filtered_targets = [t for t in targets if t.get('id') in batch_group_ids]
                        st.session_state["targets"] = filtered_targets
                        st.session_state["target_type_radio"] = "Groups"
                        st.session_state["auto_select_batch"] = True # Flag to auto-select all
                        st.success(f"Loaded {len(filtered_targets)} groups from batch!")
            else:
                st.warning("No batches found. Create a batch in the 'Manage Batches' tab first.")
        
        else:
            # Manual Selection Mode
            target_type = st.radio(
                "Send to:", 
                ["Contacts", "Groups"], 
                horizontal=True,
                key="target_type_radio",
                on_change=on_target_change
            )
            
            # Auto-load logic
            if "targets" not in st.session_state or not st.session_state["targets"]:
                 # If empty, try load
                 with st.spinner(f"Auto-loading {target_type.lower()}..."):
                    if target_type == "Groups":
                        st.session_state["targets"] = fetch_groups(selected_instance)
                    elif target_type == "Contacts":
                        st.session_state["targets"] = fetch_contacts(selected_instance)

            targets = st.session_state.get("targets", [])
            
            if st.button("🔄 Refresh List"):
                with st.spinner(f"Refreshing {target_type.lower()}..."):
                    if target_type == "Groups":
                        st.session_state["targets"] = fetch_groups(selected_instance)
                    elif target_type == "Contacts":
                        st.session_state["targets"] = fetch_contacts(selected_instance)
                    st.rerun()
            
        targets = st.session_state.get("targets", [])
        
        # Get target_type from session state or default to "Groups"
        target_type = st.session_state.get("target_type_radio", "Groups")
        
        if targets:
            target_map = {}
            for t in targets:
                if target_type == "Groups":
                    name = t.get("subject", "Unknown")
                    tid = t.get("id")
                    target_map[f"{name} ({tid})"] = tid
                elif target_type == "Contacts":
                    tid = t.get("remoteJid") or t.get("id", "")
                    if "g.us" in tid or "broadcast" in tid: continue
                    # findContacts returns pushName, name fields
                    name = t.get("pushName") or t.get("name") or t.get("notify") or t.get("verifiedName")
                    number = tid.replace("@s.whatsapp.net", "").replace("@lid", "")
                    
                    if not name: 
                        display_key = number
                    else:
                        display_key = f"{name} ({number})"
                    
                    target_map[display_key] = tid
            
            # Auto-select if flag is set
            if st.session_state.get("auto_select_batch"):
                st.session_state["target_selector"] = list(target_map.keys())
                st.session_state["auto_select_batch"] = False
                
            selected_targets = st.multiselect(f"Select {target_type}", list(target_map.keys()), key="target_selector")
            
            # Scheduling Options
            st.divider()
            is_scheduled = st.checkbox("📅 Schedule Message")
            scheduled_time = None
            
            if is_scheduled:
                d = st.date_input("Date")
                t = st.time_input("Time")
                if d and t:
                    scheduled_time = datetime.combine(d, t).isoformat()
                    st.info(f"Scheduled for: {scheduled_time} (IST)")
            
            btn_label = f"🚀 Schedule for {len(selected_targets)} targets" if is_scheduled else f"🚀 Send to {len(selected_targets)} targets"
            
            if st.button(btn_label):
                if not selected_targets:
                    st.warning("Select at least one target.")
                else:
                    # Extract IDs
                    target_ids = [target_map[t] for t in selected_targets]
                    
                    # Create display map (ID -> Name)
                    id_to_name = {target_map[name]: name for name in selected_targets}
                    
                    message_text = ""
                    if msg_type == "Form":
                        btn_text = f"📋 {selected_item}\n\nTap below to start."
                        base_url = st.session_state.get("public_url", "http://localhost:8501").rstrip("/")
                        link = f"{base_url}/?form_id={selected_item_id}"
                        final_message_text = f"{btn_text}\n\n{link}"
                    
                    # For Templates/Campaigns, we rely on final_campaign_messages or final_message_text set above
                    # If Template (legacy text only), logic above set final_campaign_messages too.
                    # But if we want to fallback to simple text sending for simple templates?
                    # The backend handles precedence.
                    # Just ensure we don't send BOTH if they conflict.
                    
                    # If Template/Campaign, message_text is likely None, but final_campaign_messages is set.
                    
                    
                    
                    if is_scheduled and scheduled_time:
                         with st.spinner("Scheduling messages..."):
                            res = schedule_bulk_messages(selected_instance, target_ids, message=final_message_text, scheduled_time=scheduled_time, campaign_messages=final_campaign_messages)
                         
                         if "job_id" in res:
                             st.success(f"✅ Messages scheduled successfully! Job ID: {res['job_id']}")
                         else:
                             st.error(f"Failed to schedule: {res.get('error', 'Unknown')}")
                    else:
                        with st.spinner("Queuing messages..."):
                            res = send_bulk_messages(selected_instance, target_ids, message=final_message_text, campaign_messages=final_campaign_messages)
                            
                        if "queued" in res and "batch_id" in res:
                            batch_id = res['batch_id']
                            st.success(f"✅ Queued {res['queued']} messages!")
                            # st.info("📊 **Delivery Status** (updates every 3 seconds)")
                            
                            # Create placeholders for live updates
                            status_placeholder = st.empty()
                            progress_placeholder = st.empty()
                            table_placeholder = st.empty()
                            
                            # Poll for results
                            max_polls = 60  # 3 minutes max
                            poll_count = 0
                            
                            while poll_count < max_polls:
                                batch_results = get_batch_results(batch_id)
                                
                                if batch_results and "results" in batch_results:
                                    results = batch_results["results"]
                                    total = batch_results["total"]
                                    expected = res['queued']
                                    
                                    success_count = sum(1 for r in results if r.get("status") == "success")
                                    partial_count = sum(1 for r in results if r.get("status") == "partial_failure")
                                    failed_count = sum(1 for r in results if r.get("status") == "failed")
                                    
                                    # Update progress
                                    progress = total / expected if expected > 0 else 0
                                    progress_placeholder.progress(progress, text=f"Sent {total}/{expected} messages")
                                    
                                    # Update status
                                    status_placeholder.markdown(f"**✅ Success: {success_count} | ⚠️ Partial: {partial_count} | ❌ Failed: {failed_count} | ⏳ Pending: {expected - total}**")
                                    
                                    # Update table
                                    if results:
                                        display_results = []
                                        for r in results:
                                            number = r.get("number", "Unknown")
                                            name = id_to_name.get(number, number)
                                            status_icon = "✅ Sent"
                                            if r.get("status") == "partial_failure":
                                                status_icon = "⚠️ Partial"
                                            elif r.get("status") == "failed":
                                                status_icon = "❌ Failed"
                                                
                                            display_results.append({
                                                "Target": name,
                                                "Status": status_icon,
                                                "Error": r.get("error", "-") if r.get("status") in ["failed", "partial_failure"] else "-"
                                            })
                                        # table_placeholder.dataframe(pd.DataFrame(display_results), use_container_width=True)
                                        pass
                                    
                                    # If all done, break
                                    if total >= expected:
                                        if success_count == expected:
                                            st.success(f"🎉 All {expected} messages sent successfully!")
                                        else:
                                            st.warning(f"⚠️ Completed: {success_count} succeeded, {partial_count} partial, {failed_count} failed")
                                        break
                                
                                time.sleep(1)
                                poll_count += 1
                            
                            if poll_count >= max_polls:
                                st.warning("⏱️ Stopped polling. Messages may still be sending in background.")
                        else:
                            st.error(f"Failed to queue messages: {res.get('error', 'Unknown error')}")
        else:
            st.info("Load targets to proceed.")

# --- TAB 5: VIA CSV ---
with tab_individuals:
    st.header("� Via CSV")
    st.markdown("Upload CSV files to send forms or templates to contacts or groups in bulk.")
    
    # Create subtabs
    subtab_contacts, subtab_groups = st.tabs(["👤 To Contacts", "�👥 To Groups"])
    
    # --- SUBTAB 1: TO CONTACTS ---
    with subtab_contacts:
        st.subheader("Send to Individual Contacts")
        st.markdown("Upload a CSV file with contact numbers to send forms or templates to individual contacts in bulk.")
        
        # Instructions
        with st.expander("📋 CSV Format Instructions", expanded=False):
            st.markdown("""
            **Supported CSV Formats:**
            - Two columns: Name, Phone Number
            
            **Phone Number Formats Accepted:**
            - With country code without "+" : `91 9988776600`
            
            **Example CSV:**
            ```
            Name,Phone
            Jane Smith,919988776600
            ```
        
            """)
        
        # CSV Upload
        uploaded_file = st.file_uploader(
            "Upload CSV File",
            type=['csv'],
            help="Upload a CSV file containing contact information",
            key="csv_contacts_uploader"
        )
        
        if uploaded_file is not None:
            with st.spinner("Processing CSV file..."):
                try:
                    # Send file to backend for processing
                    files = {"file": (uploaded_file.name, uploaded_file.getvalue(), "text/csv")}
                    res = requests.post(f"{BACKEND_URL}/csv/upload", files=files)
                    
                    if res.ok:
                        csv_data = res.json()
                        
                        st.success(f"✅ Successfully parsed {csv_data['valid_contacts']} contacts from {csv_data['total_rows']} rows")
                        
                        # Store in session state
                        st.session_state["csv_contacts"] = csv_data["contacts"]
                        
                        # Display preview
                        st.subheader("📊 Contact Preview")
                        
                        # Create DataFrame for display
                        preview_data = []
                        for contact in csv_data["contacts"][:100]:  # Show first 100
                            preview_data.append({
                                "Name": contact["name"],
                                "Phone": contact["phone"],
                                "WhatsApp ID": contact["id"]
                            })
                        
                        df = pd.DataFrame(preview_data)
                        st.dataframe(df, width='stretch')
                        
                        if len(csv_data["contacts"]) > 100:
                            st.info(f"Showing first 100 contacts. Total: {len(csv_data['contacts'])}")
                        
                    else:
                        st.error(f"Failed to process CSV: {res.text}")
                        
                except Exception as e:
                    st.error(f"Error uploading CSV: {str(e)}")
        
        # If contacts are loaded, show sending options
        if "csv_contacts" in st.session_state and st.session_state["csv_contacts"]:
            st.divider()
            st.subheader("📤 Send to CSV Contacts")
            
            contacts = st.session_state["csv_contacts"]
            st.info(f"📊 {len(contacts)} contacts loaded from CSV")
            
            # Message Type Selection
            msg_type = st.radio("Message Type", ["Form", "Template"], horizontal=True, key="csv_contacts_msg_type")
            
            selected_item = None
            selected_item_id = None
            
            if msg_type == "Form":
                forms = get_forms(selected_instance)
                if not forms:
                    st.error("No forms available. Create a form first in the Form Builder tab.")
                else:
                    f_map = {f['title']: f['id'] for f in forms}
                    sel_form_name = st.selectbox("Select Form", list(f_map.keys()), key="csv_contacts_form_select")
                    selected_item = sel_form_name
                    selected_item_id = f_map[sel_form_name]
                    st.info(f"Selected Form: **{sel_form_name}**")
                    
            elif msg_type == "Template":
                templates = get_templates(selected_instance)
                if not templates:
                    st.error("No templates available. Create a template first in the Templates tab.")
                else:
                    t_map = {t['name']: t for t in templates}
                    sel_temp_name = st.selectbox("Select Template", list(t_map.keys()), key="csv_contacts_template_select")
                    selected_item = t_map[sel_temp_name]
                    st.info(f"Selected Template: **{sel_temp_name}**")
                    st.text_area("Preview", value=selected_item['content'], disabled=True, key="csv_contacts_template_preview")
            
            # Send button
            if selected_item:
                col1, col2 = st.columns([3, 1])
                with col1:
                    st.markdown(f"**Ready to send to {len(contacts)} contacts**")
                with col2:
                    if st.button(f"🚀 Send to All", type="primary", key="csv_contacts_send_btn"):
                        # Extract WhatsApp IDs
                        target_ids = [c["id"] for c in contacts]
                        
                        # Create display map
                        id_to_name = {c["id"]: c["name"] for c in contacts}
                        
                        # Prepare message
                        if msg_type == "Form":
                            btn_text = f"📋 {selected_item}\n\nTap below to start."
                            base_url = st.session_state.get("public_url", "http://localhost:8501").rstrip("/")
                            link = f"{base_url}/?form_id={selected_item_id}&phone={{phone}}"
                            message_text = f"{btn_text}\n\n{link}"
                        else:
                            message_text = selected_item['content']
                        
                        with st.spinner("Queuing messages..."):
                            # Pass form_id if it's a form
                            fid = selected_item_id if msg_type == "Form" else None
                            res = send_bulk_messages(selected_instance, target_ids, message_text, form_id=fid)
                        
                        if "queued" in res and "batch_id" in res:
                            batch_id = res['batch_id']
                            st.success(f"✅ Queued {res['queued']} messages!")
                            st.info("📊 **Delivery Status** (updates every 3 seconds)")
                            
                            # Create placeholders for live updates
                            status_placeholder = st.empty()
                            progress_placeholder = st.empty()
                            table_placeholder = st.empty()
                            
                            # Poll for results
                            max_polls = 60  # 3 minutes max
                            poll_count = 0
                            
                            while poll_count < max_polls:
                                batch_results = get_batch_results(batch_id)
                                
                                if batch_results and "results" in batch_results:
                                    results = batch_results["results"]
                                    total = batch_results["total"]
                                    expected = res['queued']
                                    
                                    success_count = sum(1 for r in results if r.get("status") == "success")
                                    partial_count = sum(1 for r in results if r.get("status") == "partial_failure")
                                    failed_count = sum(1 for r in results if r.get("status") == "failed")
                                    
                                    # Update progress
                                    progress = total / expected if expected > 0 else 0
                                    progress_placeholder.progress(progress, text=f"Sent {total}/{expected} messages")
                                    
                                    # Update status
                                    status_placeholder.markdown(f"**✅ Success: {success_count} | ⚠️ Partial: {partial_count} | ❌ Failed: {failed_count} | ⏳ Pending: {expected - total}**")
                                    
                                    # Update table
                                    if results:
                                        display_results = []
                                        for r in results:
                                            number = r.get("number", "Unknown")
                                            name = id_to_name.get(number, number)
                                            status_icon = "✅ Sent"
                                            if r.get("status") == "partial_failure":
                                                status_icon = "⚠️ Partial"
                                            elif r.get("status") == "failed":
                                                status_icon = "❌ Failed"
                                                
                                            display_results.append({
                                                "Target": name,
                                                "Status": status_icon,
                                                "Error": r.get("error", "-") if r.get("status") in ["failed", "partial_failure"] else "-"
                                            })
                                        table_placeholder.dataframe(pd.DataFrame(display_results), width='stretch')
                                    
                                    # If all done, break
                                    if total >= expected:
                                        if success_count == expected:
                                            st.success(f"🎉 All {expected} messages sent successfully!")
                                        else:
                                            st.warning(f"⚠️ Completed: {success_count} succeeded, {partial_count} partial, {failed_count} failed")
                                        break
                                
                                time.sleep(3)
                                poll_count += 1
                            
                            if poll_count >= max_polls:
                                st.warning("⏱️ Stopped polling. Messages may still be sending in background.")
                        else:
                            st.error(f"Failed to queue messages: {res.get('error', 'Unknown error')}")
            
            # Clear CSV button
            st.divider()
            if st.button("🗑️ Clear CSV Data", key="clear_csv_contacts_btn"):
                if "csv_contacts" in st.session_state:
                    del st.session_state["csv_contacts"]
                st.rerun()
    
    # --- SUBTAB 2: TO GROUPS ---
    with subtab_groups:
        st.subheader("Send to Groups via Batch Creation")
        st.markdown("Upload a CSV file to create batches and send forms or templates to WhatsApp groups.")
        
        # Instructions
        with st.expander("📋 CSV Format Instructions", expanded=False):
            st.markdown("""
            **Required CSV Columns:**
            - `Batch Name` - Name of the batch to create
            - `Group_id` - WhatsApp group ID (e.g., 120363123456789012@g.us)
            - `Group Name` - Display name of the group (optional, for reference)
            
            **Example CSV:**
            ```
            Batch Name,Group_id,Group Name
            Marketing Campaign,120363123456789012@g.us,Marketing Team
            Marketing Campaign,120363123456789013@g.us,Sales Team
            Support Team,120363123456789014@g.us,Customer Support
            ```
            
            **Notes:**
            - Multiple rows with the same Batch Name will be grouped into one batch
            - Group IDs must be valid WhatsApp group IDs
            """)
        
        # CSV Upload
        uploaded_groups_file = st.file_uploader(
            "Upload Groups CSV File",
            type=['csv'],
            help="Upload a CSV file containing batch and group information",
            key="csv_groups_uploader"
        )
        
        if uploaded_groups_file is not None:
            with st.spinner("Processing CSV file..."):
                try:
                    # Parse CSV
                    import io
                    csv_content = uploaded_groups_file.getvalue().decode('utf-8')
                    df = pd.read_csv(io.StringIO(csv_content))
                    
                    # Validate columns
                    required_cols = ['Batch Name', 'Group_id']
                    if not all(col in df.columns for col in required_cols):
                        st.error(f"CSV must contain columns: {', '.join(required_cols)}")
                    else:
                        # Group by Batch Name
                        batches_data = {}
                        for _, row in df.iterrows():
                            batch_name = str(row['Batch Name']).strip()
                            group_id = str(row['Group_id']).strip()
                            group_name = str(row.get('Group Name', group_id)).strip()
                            
                            if batch_name not in batches_data:
                                batches_data[batch_name] = {
                                    'group_ids': [],
                                    'group_names': []
                                }
                            
                            batches_data[batch_name]['group_ids'].append(group_id)
                            batches_data[batch_name]['group_names'].append(group_name)
                        
                        st.success(f"✅ Parsed {len(batches_data)} batch(es) with {len(df)} group(s) total")
                        
                        # Store in session state
                        st.session_state["csv_batches_data"] = batches_data
                        
                        # Display preview
                        st.subheader("📊 Batches Preview")
                        
                        for batch_name, data in batches_data.items():
                            with st.expander(f"**{batch_name}** ({len(data['group_ids'])} groups)", expanded=True):
                                preview_df = pd.DataFrame({
                                    'Group ID': data['group_ids'],
                                    'Group Name': data['group_names']
                                })
                                st.dataframe(preview_df, width='stretch')
                        
                except Exception as e:
                    st.error(f"Error processing CSV: {str(e)}")
        
        # If batches data is loaded, show creation and sending options
        if "csv_batches_data" in st.session_state and st.session_state["csv_batches_data"]:
            st.divider()
            st.subheader("📤 Create Batches and Send")
            
            batches_data = st.session_state["csv_batches_data"]
            total_groups = sum(len(data['group_ids']) for data in batches_data.values())
            st.info(f"📊 {len(batches_data)} batch(es) with {total_groups} group(s) ready to create")
            
            # Create batches button
            if "csv_created_batches" not in st.session_state:
                if st.button("🔨 Create Batches", type="primary", key="create_batches_btn"):
                    with st.spinner("Creating batches..."):
                        created_batches = []
                        errors = []
                        
                        for batch_name, data in batches_data.items():
                            description = f"Created from CSV - {len(data['group_ids'])} groups"
                            res = create_batch(batch_name, description, data['group_ids'], selected_instance)
                            
                            if "id" in res:
                                created_batches.append({
                                    'id': res['id'],
                                    'name': batch_name,
                                    'group_ids': data['group_ids']
                                })
                                st.success(f"✅ Created batch: {batch_name}")
                            else:
                                error_msg = res.get('error', 'Unknown error')
                                errors.append(f"❌ Failed to create {batch_name}: {error_msg}")
                                st.error(f"Failed to create {batch_name}: {error_msg}")
                        
                        if created_batches:
                            st.session_state["csv_created_batches"] = created_batches
                            st.success(f"🎉 Successfully created {len(created_batches)} batch(es)!")
                        
                        if errors:
                            st.warning(f"⚠️ {len(errors)} batch(es) failed to create")
            
            # If batches are created, show sending options
            if "csv_created_batches" in st.session_state and st.session_state["csv_created_batches"]:
                st.divider()
                st.subheader("📨 Send to Created Batches")
                
                created_batches = st.session_state["csv_created_batches"]
                all_group_ids = []
                for batch in created_batches:
                    all_group_ids.extend(batch['group_ids'])
                
                st.info(f"📊 {len(created_batches)} batch(es) created with {len(all_group_ids)} total groups")
                
                # Message Type Selection
                msg_type = st.radio("Message Type", ["Form", "Template"], horizontal=True, key="csv_groups_msg_type")
                
                selected_item = None
                selected_item_id = None
                
                if msg_type == "Form":
                    forms = get_forms(selected_instance)
                    if not forms:
                        st.error("No forms available. Create a form first in the Form Builder tab.")
                    else:
                        f_map = {f['title']: f['id'] for f in forms}
                        sel_form_name = st.selectbox("Select Form", list(f_map.keys()), key="csv_groups_form_select")
                        selected_item = sel_form_name
                        selected_item_id = f_map[sel_form_name]
                        st.info(f"Selected Form: **{sel_form_name}**")
                        
                elif msg_type == "Template":
                    templates = get_templates(selected_instance)
                    if not templates:
                        st.error("No templates available. Create a template first in the Templates tab.")
                    else:
                        t_map = {t['name']: t for t in templates}
                        sel_temp_name = st.selectbox("Select Template", list(t_map.keys()), key="csv_groups_template_select")
                        selected_item = t_map[sel_temp_name]
                        st.info(f"Selected Template: **{sel_temp_name}**")
                        st.text_area("Preview", value=selected_item['content'], disabled=True, key="csv_groups_template_preview")
                
                # Send button
                if selected_item:
                    col1, col2 = st.columns([3, 1])
                    with col1:
                        st.markdown(f"**Ready to send to {len(all_group_ids)} groups**")
                    with col2:
                        if st.button(f"🚀 Send to All Groups", type="primary", key="csv_groups_send_btn"):
                            # Prepare message
                            if msg_type == "Form":
                                btn_text = f"📋 {selected_item}\n\nTap below to start."
                                base_url = st.session_state.get("public_url", "http://localhost:8501").rstrip("/")
                                link = f"{base_url}/?form_id={selected_item_id}&phone={{phone}}"
                                message_text = f"{btn_text}\n\n{link}"
                            else:
                                message_text = selected_item['content']
                            
                            with st.spinner("Sending to groups..."):
                                # Pass form_id if it's a form
                                fid = selected_item_id if msg_type == "Form" else None
                                res = send_bulk_messages(selected_instance, all_group_ids, message_text, form_id=fid)
                            
                            if "queued" in res:
                                st.success(f"✅ Queued messages to {res['queued']} groups!")
                                st.info("Messages are being sent in the background. Check the Bulk Sender tab for detailed status.")
                            else:
                                st.error(f"Failed to queue messages: {res.get('error', 'Unknown error')}")
            
            # Clear data button
            st.divider()
            if st.button("🗑️ Clear All Data", key="clear_csv_groups_btn"):
                if "csv_batches_data" in st.session_state:
                    del st.session_state["csv_batches_data"]
                if "csv_created_batches" in st.session_state:
                    del st.session_state["csv_created_batches"]
                st.rerun()

# --- TAB 6: MANAGE BATCHES ---
with tab_batches:
    st.header("📁 Manage Groups & Batches")
    
    batch_tab1, batch_tab2 = st.tabs(["Existing Batches (WA Groups)", "Create WA Group"])
    
    # --- SUBTAB 1: WA GROUP BATCHES ---
    with batch_tab1:
        st.subheader("Manage Collections of WhatsApp Groups")
        
        # Download Groups as CSV - Single Click
        col1, col2 = st.columns([3, 1])
        with col1:
            st.markdown("**Export WhatsApp Groups**")
            st.caption("Download all groups for this instance as CSV")
        with col2:
            if selected_instance:
                # Fetch groups and prepare CSV
                groups = fetch_groups(selected_instance)
                
                if groups:
                    # Create DataFrame with group_id and name
                    groups_data = []
                    for g in groups:
                        groups_data.append({
                            "group_id": g.get('id', ''),
                            "name": g.get('subject', 'Unknown')
                        })
                    
                    df = pd.DataFrame(groups_data)
                    csv = df.to_csv(index=False)
                    
                    # Single-click download button
                    st.download_button(
                        label="📥 Download Groups CSV",
                        data=csv,
                        file_name=f"{selected_instance}_groups_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                        mime="text/csv",
                        type="secondary",
                        key="download_groups_csv"
                    )
                else:
                    st.button("📥 Download Groups CSV", type="secondary", disabled=True, key="download_groups_csv_disabled")
                    st.caption("⚠️ No groups found")
            else:
                st.button("📥 Download Groups CSV", type="secondary", disabled=True, key="download_groups_csv_no_instance")
                st.caption("⚠️ Select an instance first")
        
        st.divider()
        # Create New Batch Section
        with st.expander("➕ Create New Batch", expanded=False):
            batch_name = st.text_input("Batch Name", key="new_batch_name", placeholder="e.g., Tech Groups, Marketing Teams")
            batch_desc = st.text_area("Description (Optional)", key="new_batch_desc", placeholder="Describe the purpose of this batch...")
            
            # Fetch groups for selection
            if selected_instance:
                with st.spinner("Fetching groups..."):
                    groups = fetch_groups(selected_instance)
                
                if groups:
                    group_map = {f"{g.get('subject', 'Unknown')} ({g.get('id', '')})" : g.get('id') for g in groups}
                    selected_groups = st.multiselect(
                        "Select Groups for Batch",
                        options=list(group_map.keys()),
                        key="batch_groups_select",
                        help="Select 50-60 groups for this batch"
                    )
                    
                    st.info(f"Selected: {len(selected_groups)} groups")
                    
                    if st.button("Create Batch", type="primary"):
                        if not batch_name:
                            st.error("Please enter a batch name")
                        elif len(selected_groups) == 0:
                            st.error("Please select at least one group")
                        else:
                            group_ids = [group_map[g] for g in selected_groups]
                            result = create_batch(batch_name, batch_desc, group_ids, instance_name=selected_instance)
                            if result and "error" not in result:
                                st.success(f"✅ Batch '{batch_name}' created with {len(group_ids)} groups!")
                                st.rerun()
                            else:
                                error_msg = result.get("error") if result else "Unknown error"
                                st.error(f"Failed to create batch: {error_msg}")
                else:
                    st.warning("No groups found. Please fetch groups first in the Bulk Sender tab.")
            else:
                st.info("Please select an instance in the Connection tab first.")
        
        st.divider()
        
        # View and Manage Existing Batches
        st.subheader("Existing Batches")
        batches = get_batches(selected_instance)
        
        if batches:
            for batch in batches:
                with st.expander(f"📁 {batch['name']} ({len(batch['group_ids'])} groups)"):
                    col1, col2 = st.columns([3, 1])
                    
                    with col1:
                        st.markdown(f"**Description:** {batch.get('description', 'No description')}")
                        st.markdown(f"**Created:** {batch.get('created_at', 'N/A')}")
                        st.markdown(f"**Groups:** {len(batch['group_ids'])}")
                        
                        # Show group IDs
                        if st.checkbox("Show Group IDs", key=f"show_ids_{batch['id']}"):
                            st.json(batch['group_ids'])
                    
                    with col2:
                        # Edit button
                        if st.button("✏️ Edit", key=f"edit_{batch['id']}"):
                            st.session_state[f"editing_{batch['id']}"] = True
                        
                        # Delete button
                        if st.button("🗑️ Delete", key=f"delete_{batch['id']}"):
                            if delete_batch(batch['id'], instance_name=selected_instance):
                                st.success("Batch deleted!")
                                st.rerun()
                            else:
                                st.error("Failed to delete batch")
                    
                    # Edit form (shown when edit button is clicked)
                    if st.session_state.get(f"editing_{batch['id']}", False):
                        st.divider()
                        st.subheader("Edit Batch")
                        
                        edit_name = st.text_input("Batch Name", value=batch['name'], key=f"edit_name_{batch['id']}")
                        edit_desc = st.text_area("Description", value=batch.get('description', ''), key=f"edit_desc_{batch['id']}")
                        
                        # Fetch groups for editing
                        if selected_instance:
                            groups = fetch_groups(selected_instance)
                            if groups:
                                group_map = {f"{g.get('subject', 'Unknown')} ({g.get('id', '')})" : g.get('id') for g in groups}
                                
                                # Pre-select current groups
                                current_selections = []
                                for gid in batch['group_ids']:
                                    for display_name, group_id in group_map.items():
                                        if group_id == gid:
                                            if display_name in group_map: # Double check
                                                current_selections.append(display_name)
                                            break
                                
                                edit_groups = st.multiselect(
                                    "Select Groups",
                                    options=list(group_map.keys()),
                                    default=current_selections,
                                    key=f"edit_groups_{batch['id']}"
                                )
                                
                                col_save, col_cancel = st.columns(2)
                                with col_save:
                                    if st.button("💾 Save Changes", key=f"save_{batch['id']}"):
                                        new_group_ids = [group_map[g] for g in edit_groups]
                                        result = update_batch(batch['id'], edit_name, edit_desc, new_group_ids)
                                        if result:
                                            st.success("Batch updated!")
                                            st.session_state[f"editing_{batch['id']}"] = False
                                            st.rerun()
                                        else:
                                            st.error("Failed to update batch")
                                
                                with col_cancel:
                                    if st.button("❌ Cancel", key=f"cancel_{batch['id']}"):
                                        st.session_state[f"editing_{batch['id']}"] = False
                                        st.rerun()
        else:
            st.info("No batches created yet. Create your first batch above!")

    # --- SUBTAB 2: CREATE WA GROUP ---
    with batch_tab2:
        st.subheader("➕ Create Real WhatsApp Group")
        st.markdown("Create an actual WhatsApp group on your phone with selected participants.")
        
        if not selected_instance:
            st.warning("Please select an instance first.")
        else:
            # Removed st.form to allow dynamic updates
            g_subject = st.text_input("Group Name (Subject)", max_chars=25)
            g_desc = st.text_area("Description (Optional)")
            
            st.markdown("### Add Participants")
            
            # Source selection
            source = st.radio("Add participants from:", ["Saved Contacts", "CSV Upload"], horizontal=True)
            
            selected_contacts = []
            uploaded_numbers = []
            
            if source == "Saved Contacts":
                # Fetch contacts
                contacts = fetch_contacts(selected_instance)
                if contacts:
                    # Filter out groups and broadcast lists
                    valid_contacts = [c for c in contacts if '@g.us' not in c.get('id', '') and 'broadcast' not in c.get('id', '')]
                    c_map = {f"{c.get('pushName') or c.get('name') or c.get('id')} ({c.get('id').split('@')[0]})": c.get('id').split('@')[0] for c in valid_contacts}
                    selected_c = st.multiselect("Select Contacts", list(c_map.keys()))
                    selected_contacts = [c_map[k] for k in selected_c]
                else:
                    st.info("No saved contacts found.")
            
            elif source == "CSV Upload":
                st.markdown("Upload CSV with a 'Phone' column.")
                wa_g_file = st.file_uploader("Upload CSV", type=["csv"], key="wa_group_csv")
                if wa_g_file:
                    try:
                        df = pd.read_csv(wa_g_file)
                        # Normalize columns
                        df.columns = [c.lower() for c in df.columns]
                        if 'phone' in df.columns:
                            uploaded_numbers = df['phone'].astype(str).tolist()
                            st.success(f"Found {len(uploaded_numbers)} numbers in CSV.")
                        elif 'number' in df.columns:
                            uploaded_numbers = df['number'].astype(str).tolist()
                            st.success(f"Found {len(uploaded_numbers)} numbers in CSV.")
                        else:
                            st.error("CSV must have a 'Phone' or 'Number' column.")
                    except Exception as e:
                        st.error(f"Error reading CSV: {e}")
            
            if st.button("Create Group", type="primary"):
                if not g_subject:
                    st.error("Group Name is required.")
                else:
                    all_participants = list(set(selected_contacts + uploaded_numbers))
                    if not all_participants:
                        st.error("Please select at least one participant.")
                    else:
                        with st.spinner("Creating group..."):
                            res = create_whatsapp_group(selected_instance, g_subject, g_desc, all_participants)
                            
                        if "id" in res or "gid" in res or "subject" in res:
                            st.success(f"✅ Group '{g_subject}' created successfully!")
                            st.json(res)
                        else:
                            st.error(f"Failed to create group: {res}")



# --- TAB 7: DASHBOARD ---
with tab_view:
    st.header("📊 Dashboard")
    
    stats = get_dashboard_stats()
    if stats:
        # Top Row: Metrics
        m1, m2, m3, m4, m5, m6 = st.columns(6)
        m1.metric("Total Forms", stats.get("total_forms", 0))
        m2.metric("Total Responses", stats.get("total_responses", 0))
        m3.metric("Total Contacts", stats.get("total_contacts", 0))
        m4.metric("Total Groups", stats.get("total_groups", 0))
        m5.metric("Messages Sent", stats.get("total_messages_sent", 0))
        m6.metric("Incoming Msgs", stats.get("total_incoming_messages", 0))
        
        st.divider()
        
        # Middle Row: Status and Form Stats
        c1, c2 = st.columns([2, 1])
        with c1:
            st.subheader("Form Performance (Sent vs Received)")
            form_stats = stats.get("form_stats", [])
            if form_stats:
                df_fs = pd.DataFrame(form_stats)
                st.table(df_fs[["title", "sent", "received", "conversion_rate"]])
            else:
                st.info("No form tracking data yet.")
        
        with c2:
            st.subheader("System Status")
            st.metric("Connected Instances", stats.get("connected_instances", 0))
            st.write(f"**Active Forms:** {stats.get('active_forms', 0)}")
            
        st.divider()
        
        # Bottom Row: Recent Activity
        st.subheader("Recent Activity")
        recent = stats.get("recent_activity", [])
        if recent:
            df_recent = pd.DataFrame(recent)
            df_recent["submitted_at"] = pd.to_datetime(df_recent["submitted_at"]).dt.strftime('%Y-%m-%d %H:%M')
            st.table(df_recent[["form_title", "from_number", "submitted_at"]])
        else:
            st.info("No recent activity.")
            
    st.divider()
    st.subheader("Detailed Form Responses")
    
    forms = get_forms(selected_instance)
    if forms:
        f_map = {f['title']: f['id'] for f in forms}
        sel_form_name = st.selectbox("Select Form to view details", list(f_map.keys()), key="dashboard_form_selector")
        sel_form_id = f_map[sel_form_name]
        
        col1, col2 = st.columns([4, 1])
        with col1:
            stats = get_form_stats(sel_form_id)
            st.metric("Total Submissions", stats.get("total_submissions", 0))
        with col2:
            if st.button("🔄 Refresh", key="refresh_responses_dashboard"): # Changed key to avoid conflict
                st.rerun()
        
        # Fetch responses
        try:
            res = requests.get(f"{BACKEND_URL}/forms/{sel_form_id}/responses")
            if res.ok:
                responses = res.json()
                if responses:
                    st.subheader("Responses")
                    

                    # Flatten response data for display
                    flat_data = []
                    for r in responses:
                        # Check if response is enriched (dict with 'response' key) or legacy
                        if isinstance(r.get("response"), dict) and "response" not in r.get("response"):
                             # This is likely the response object itself from legacy data
                             resp_content = r.get("response")
                        else:
                             # This handles the case where r.get("response") might be the enriched structure or just data
                             # But wait, the API returns FormResponse objects which have 'response' field.
                             # The 'response' field in FormResponse IS the data.
                             # However, we also have 'from_number' in FormResponse now.
                             resp_content = r.get("response")

                        item = {
                            "Submitted At": r.get("submitted_at"),
                            "From": r.get("from_number") or "Anonymous",
                        }
                        
                        if resp_content:
                            item.update(resp_content)
                            
                        flat_data.append(item)
                    
                    st.dataframe(pd.DataFrame(flat_data))
                    st.divider()
                else:
                    st.info("No responses yet.")
            else:
                st.error(f"Failed to fetch responses: {res.status_code} - {res.text}")
        except Exception as e:
            st.error(f"Error fetching responses: {str(e)}")
    else:
        st.info("No forms.")

            
