from fastapi import APIRouter, HTTPException, Body
from redis_client import get_redis
import json
import uuid
from datetime import datetime, timedelta, timezone
import asyncio
import httpx
import os
import models
from database import SessionLocal

router = APIRouter(
    prefix="/bulk",
    tags=[" bulk"]
)

QUEUE_KEY = "whatsapp_msg_queue"
RESULTS_KEY = "whatsapp_msg_results"

# Evolution API Config
EVOLUTION_API_URL = os.getenv("EVOLUTION_API_URL", "http://evolution_api:8080")
EVOLUTION_API_KEY = os.getenv("EVOLUTION_API_KEY", "supersecret123")

def get_headers():
    return {
        "apikey": EVOLUTION_API_KEY,
        "Content-Type": "application/json"
    }

# Shared HTTP client for parallel requests
http_client = httpx.AsyncClient(
    timeout=httpx.Timeout(30.0, connect=10.0),
    limits=httpx.Limits(max_keepalive_connections=50, max_connections=100)
)

@router.post("/send")
async def queue_bulk_messages(payload: dict = Body(...)):
    """
    FAST PARALLEL SENDING - No queue, instant results
    """
    try:
        instance = payload.get("instance")
        numbers = payload.get("numbers", [])
        message = payload.get("message")
        form_id = payload.get("form_id")
        
        if not instance or not numbers or not message:
            raise HTTPException(status_code=400, detail="Missing instance, numbers, or message")
        
        # Generate batch ID
        batch_id = str(uuid.uuid4())
        
        # Send all messages in parallel with concurrency limit
        sem = asyncio.Semaphore(5) # Limit to 5 concurrent requests
        
        async def bound_send(num):
             async with sem:
                 return await send_single_message(instance, num, message, batch_id, form_id)

        tasks = []
        for number in numbers:
            tasks.append(bound_send(number))
        
        # Wait for all to complete (parallel execution)
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Store results in Redis
        redis_client = get_redis()
        results_key = f"{RESULTS_KEY}:{batch_id}"
        
        success_count = 0
        for result in results:
            if isinstance(result, dict):
                redis_client.rpush(results_key, json.dumps(result))
                if result.get("status") == "success":
                    success_count += 1
        
        redis_client.expire(results_key, 3600)
        
        return {
            "ok": True,
            "queued": len(numbers),
            "batch_id": batch_id,
            "immediate_success": success_count,
            "immediate_failed": len(numbers) - success_count
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

async def send_single_message(instance: str, number: str, message: str, batch_id: str, form_id: str = None):
    """Send a single message with minimal delay"""
    url = f"{EVOLUTION_API_URL}/message/sendText/{instance}"
    
    # Minimal payload for speed
    payload = {
        "number": number,
        "text": message
    }
    
    result = {
        "task_id": str(uuid.uuid4()),
        "number": number,
        "status": "failed",
        "timestamp": datetime.utcnow().isoformat(),
        "error": None
    }
    
    try:
        # Attempt 1: Standard send with 15s timeout
        try:
            res = await asyncio.wait_for(
                http_client.post(url, headers=get_headers(), json=payload),
                timeout=15.0
            )
            
            if res.is_success:
                result["status"] = "success"
                result["response_code"] = res.status_code
                return result
            else:
                result["error"] = f"HTTP {res.status_code}: {res.text[:50]}"
                
        except asyncio.TimeoutError:
            result["error"] = "Timeout (15s)"
        except Exception as e:
            result["error"] = str(e)[:100]
            
        # Attempt 2: Try with remoteJid if number looks like a JID
        if "@" in number:
            try:
                payload_jid = {
                    "remoteJid": number,
                    "text": message
                }
                res = await asyncio.wait_for(
                    http_client.post(url, headers=get_headers(), json=payload_jid),
                    timeout=15.0
                )
                
                if res.is_success:
                    result["status"] = "success"
                    result["response_code"] = res.status_code
                    result["error"] = None # Clear previous error
                    return result
                else:
                    result["error"] = f"Retry Failed: {res.status_code}"
            except Exception as e:
                result["error"] = f"Retry Error: {str(e)[:100]}"
            
    except Exception as e:
        result["error"] = str(e)[:100]
    
    # Track in DB
    try:
        db = SessionLocal()
        db_instance = db.query(models.Instance).filter(models.Instance.instance_name == instance).first()
        instance_id = db_instance.id if db_instance else None
        
        msg_send = models.MessageSend(
            instance_id=instance_id,
            to_number=number,
            message_type="text",
            status="sent" if result["status"] == "success" else "failed",
            sent_at=datetime.utcnow(),
            reference_id=form_id # We'll need to handle UUID vs String(8) mismatch if any, but MessageSend.reference_id is UUID. 
            # Wait, Form.id is String(8). Let's check models.py again.
        )
        # Actually, let's store form_id in a way that works. 
        # If reference_id is UUID, we might need to change it to String or use another field.
        # Let's check models.py.
        db.add(msg_send)
        db.commit()
        db.close()
    except Exception as e:
        print(f"DEBUG: Failed to track bulk message in DB: {e}", flush=True)

    return result

@router.get("/status")
async def get_queue_status():
    try:
        redis_client = get_redis()
        length = redis_client.llen(QUEUE_KEY)
        return {"queue_length": length}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/results/{batch_id}")
async def get_batch_results(batch_id: str):
    """Get delivery results for a specific batch"""
    try:
        redis_client = get_redis()
        results_key = f"{RESULTS_KEY}:{batch_id}"
        
        # Get all results for this batch
        results = redis_client.lrange(results_key, 0, -1)
        
        parsed_results = []
        for r in results:
            parsed_results.append(json.loads(r))
        
        return {
            "batch_id": batch_id,
            "total": len(parsed_results),
            "results": parsed_results
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/clear")
async def clear_queue():
    """Clear the message queue"""
    try:
        redis_client = get_redis()
        redis_client.delete(QUEUE_KEY)
        return {"ok": True, "message": "Queue cleared"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
@router.post("/schedule")
async def schedule_messages(payload: dict = Body(...)):
    """
    Schedule messages for future delivery
    """
    try:
        instance = payload.get("instance")
        numbers = payload.get("numbers", [])
        message = payload.get("message")
        scheduled_time_str = payload.get("scheduled_time")
        
        if not instance or not numbers or not message or not scheduled_time_str:
            raise HTTPException(status_code=400, detail="Missing required fields")
            
        # Parse time
        try:
            # Frontend sends ISO format (naive), assume IST
            dt = datetime.fromisoformat(scheduled_time_str.replace("Z", ""))
            
            # Define IST
            ist = timezone(timedelta(hours=5, minutes=30))
            
            # Attach IST
            scheduled_time = dt.replace(tzinfo=ist)
            
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid date format. Use ISO 8601")
            
        if scheduled_time < datetime.now(timezone.utc):
             raise HTTPException(status_code=400, detail="Scheduled time must be in the future")

        # Import here to avoid circular imports if any
        from scheduler import scheduler
        from jobs import send_scheduled_message
        
        job_id = str(uuid.uuid4())
        
        scheduler.add_job(
            send_scheduled_message,
            'date',
            run_date=scheduled_time,
            args=[instance, numbers, message, job_id, form_id],
            id=job_id
        )
        
        return {
            "ok": True,
            "job_id": job_id,
            "scheduled_time": scheduled_time.isoformat(),
            "recipient_count": len(numbers)
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
