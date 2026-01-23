from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List
import models, schemas, database
from datetime import datetime

router = APIRouter(
    prefix="/dashboard",
    tags=["dashboard"]
)

@router.get("/stats", response_model=schemas.DashboardStats)
def get_dashboard_stats(db: Session = Depends(database.get_db)):
    # Basic Counts
    total_forms = db.query(models.Form).filter(models.Form.is_active == True).count()
    total_responses = db.query(models.FormResponse).count()
    total_contacts = db.query(models.Contact).count()
    total_groups = db.query(models.Group).count()
    total_messages_sent = db.query(models.MessageSend).filter(models.MessageSend.status == "sent").count()
    total_incoming_messages = db.query(models.IncomingMessage).count()
    
    active_forms = db.query(models.Form).filter(models.Form.is_active == True).count()
    # Check status values: Evolution API uses 'open', 'connecting', 'close'
    # But we should also consider 'CONNECTED' if that's what's being saved.
    connected_instances = db.query(models.Instance).filter(models.Instance.status.in_(["open", "CONNECTED"])).count()
    
    # Recent Activity (Last 5 responses)
    recent_responses = db.query(models.FormResponse).order_by(models.FormResponse.submitted_at.desc()).limit(5).all()
    recent_activity = []
    for r in recent_responses:
        form = db.query(models.Form).filter(models.Form.id == r.form_id).first()
        recent_activity.append(schemas.RecentActivity(
            form_id=r.form_id,
            form_title=form.title if form else "Unknown Form",
            from_number=r.from_number,
            submitted_at=r.submitted_at
        ))
    
    # Form Stats (Sent vs Received)
    form_stats = []
    forms = db.query(models.Form).filter(models.Form.is_active == True).all()
    for f in forms:
        sent_count = db.query(models.MessageSend).filter(models.MessageSend.reference_id == f.id).count()
        received_count = db.query(models.FormResponse).filter(models.FormResponse.form_id == f.id).count()
        
        form_stats.append({
            "form_id": f.id,
            "title": f.title,
            "sent": sent_count,
            "received": received_count,
            "conversion_rate": round((received_count / sent_count * 100), 2) if sent_count > 0 else 0
        })
    
    return schemas.DashboardStats(
        total_forms=total_forms,
        total_responses=total_responses,
        total_contacts=total_contacts,
        total_groups=total_groups,
        total_messages_sent=total_messages_sent,
        total_incoming_messages=total_incoming_messages,
        active_forms=active_forms,
        connected_instances=connected_instances,
        recent_activity=recent_activity,
        form_stats=form_stats
    )
