import requests
import os
import json
import logging
from datetime import datetime
from database import SessionLocal
import models

# Logger
logger = logging.getLogger(__name__)

EVOLUTION_API_URL = os.getenv("EVOLUTION_API_URL", "http://evolution_api:8080")
EVOLUTION_API_KEY = os.getenv("EVOLUTION_API_KEY", "supersecret123")

def send_scheduled_message(instance_name, numbers, message, job_id=None, form_id=None):
    """
    Job to send scheduled messages.
    """
    logger.info(f"Executing scheduled job {job_id} for {len(numbers)} numbers")
    
    headers = {
        "apikey": EVOLUTION_API_KEY,
        "Content-Type": "application/json"
    }
    
    db = SessionLocal()
    
    try:
        results = []
        for number in numbers:
            # Determine if group or number
            # If number length < 15 and no @, assume individual
            # If has @g.us, it's a group
            
            jid = number
            if "@" not in jid:
                jid = f"{jid}@s.whatsapp.net"
            
            payload = {
                "number": jid,
                "textMessage": {"text": message},
                "options": {"delay": 1200, "presence": "composing"}
            }
            
            url = f"{EVOLUTION_API_URL}/message/sendText/{instance_name}"
            
            try:
                response = requests.post(url, json=payload, headers=headers, timeout=10)
                if response.status_code == 201 or response.status_code == 200:
                    status = "sent"
                    results.append({"number": number, "status": "success"})
                else:
                    status = "failed"
                    results.append({"number": number, "status": "failed", "error": response.text})
            except Exception as e:
                status = "failed"
                results.append({"number": number, "status": "failed", "error": str(e)})
            
            # Log to DB
            # Try to find instance_id if possible, otherwise leave null
            # instance = db.query(models.Instance).filter(models.Instance.instance_name == instance_name).first()
            
            log = models.MessageSend(
                to_number=number,
                message_type="scheduled",
                status=status,
                sent_at=datetime.utcnow(),
                reference_id=form_id
            )
            db.add(log)
            
        db.commit()
        logger.info(f"Job {job_id} completed")
        return results
        
    except Exception as e:
        logger.error(f"Job {job_id} failed: {e}")
    finally:
        db.close()
