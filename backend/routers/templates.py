from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel
from datetime import datetime
import models, database

router = APIRouter(
    prefix="/templates",
    tags=["templates"]
)

# Schema
class TemplateBase(BaseModel):
    name: str
    content: str

class TemplateCreate(TemplateBase):
    instance_name: str
    type: Optional[str] = "text"
    media_url: Optional[str] = None
    created_by: Optional[str] = "admin"

from uuid import UUID

class Template(TemplateBase):
    id: UUID
    type: Optional[str] = "text"
    media_url: Optional[str] = None
    created_by: Optional[str] = None
    updated_by: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    class Config:
        orm_mode = True

class CampaignCreate(BaseModel):
    name: str
    messages: List[dict] # List of {type, content, media_url}
    instance_name: str
    created_by: Optional[str] = "admin"

class Campaign(BaseModel):
    id: UUID
    name: str
    messages: List[dict]
    created_by: Optional[str] = None
    created_at: datetime
    class Config:
        orm_mode = True

@router.post("/", response_model=Template)
def create_template(template: TemplateCreate, db: Session = Depends(database.get_db)):
    # Get instance by name
    instance = db.query(models.Instance).filter(
        models.Instance.instance_name == template.instance_name
    ).first()
    if not instance:
        raise HTTPException(status_code=404, detail=f"Instance '{template.instance_name}' not found")
    
    db_template = models.MessageTemplate(
        name=template.name,
        content=template.content,
        type=template.type,
        media_url=template.media_url,
        instance_id=instance.id,
        created_by=template.created_by
    )
    db.add(db_template)
    db.commit()
    db.refresh(db_template)
    return db_template

class TemplateUpdate(BaseModel):
    name: Optional[str] = None
    content: Optional[str] = None
    type: Optional[str] = None
    media_url: Optional[str] = None
    updated_by: Optional[str] = "admin"

# --- Campaign Endpoints (Must be before {template_id} to avoid shadowing) ---

@router.post("/campaigns", response_model=Campaign)
def create_campaign(campaign: CampaignCreate, db: Session = Depends(database.get_db)):
    instance = db.query(models.Instance).filter(models.Instance.instance_name == campaign.instance_name).first()
    if not instance:
        raise HTTPException(status_code=404, detail=f"Instance '{campaign.instance_name}' not found")
    
    db_campaign = models.CampaignTemplate(
        name=campaign.name,
        messages=campaign.messages,
        instance_id=instance.id,
        created_by=campaign.created_by
    )
    db.add(db_campaign)
    db.commit()
    db.refresh(db_campaign)
    return db_campaign

@router.get("/campaigns", response_model=List[Campaign])
def read_campaigns(instance_name: str, skip: int = 0, limit: int = 100, db: Session = Depends(database.get_db)):
    instance = db.query(models.Instance).filter(models.Instance.instance_name == instance_name).first()
    if not instance:
        raise HTTPException(status_code=404, detail=f"Instance '{instance_name}' not found")
    
    campaigns = db.query(models.CampaignTemplate).filter(models.CampaignTemplate.instance_id == instance.id).offset(skip).limit(limit).all()
    return campaigns

@router.delete("/campaigns/{campaign_id}")
def delete_campaign(campaign_id: str, instance_name: str = None, db: Session = Depends(database.get_db)):
    query = db.query(models.CampaignTemplate).filter(models.CampaignTemplate.id == campaign_id)
    if instance_name:
        instance = db.query(models.Instance).filter(models.Instance.instance_name == instance_name).first()
        if not instance:
            raise HTTPException(status_code=404, detail=f"Instance '{instance_name}' not found")
        query = query.filter(models.CampaignTemplate.instance_id == instance.id)
    
    campaign = query.first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
        
    db.delete(campaign)
    db.commit()
    return {"ok": True}

@router.put("/{template_id}", response_model=Template)
def update_template(template_id: str, template: TemplateUpdate, instance_name: str = None, db: Session = Depends(database.get_db)):
    query = db.query(models.MessageTemplate).filter(models.MessageTemplate.id == template_id)
    
    # Add instance filter if provided
    if instance_name:
        instance = db.query(models.Instance).filter(
            models.Instance.instance_name == instance_name
        ).first()
        if not instance:
            raise HTTPException(status_code=404, detail=f"Instance '{instance_name}' not found")
        query = query.filter(models.MessageTemplate.instance_id == instance.id)
    
    db_template = query.first()
    if db_template is None:
        raise HTTPException(status_code=404, detail="Template not found")
    
    if template.name:
        db_template.name = template.name
    if template.content:
        db_template.content = template.content
    if template.type:
        db_template.type = template.type
    if template.media_url:
        db_template.media_url = template.media_url
    
    db_template.updated_by = template.updated_by
    # updated_at is handled by onupdate in model, but we can force it if needed
    db_template.updated_at = datetime.utcnow()
    
    db.commit()
    db.refresh(db_template)
    return db_template

@router.get("/", response_model=List[Template])
def read_templates(instance_name: str, skip: int = 0, limit: int = 100, db: Session = Depends(database.get_db)):
    # Get instance by name
    instance = db.query(models.Instance).filter(
        models.Instance.instance_name == instance_name
    ).first()
    if not instance:
        raise HTTPException(status_code=404, detail=f"Instance '{instance_name}' not found")
    
    templates = db.query(models.MessageTemplate).filter(
        models.MessageTemplate.instance_id == instance.id
    ).offset(skip).limit(limit).all()
    print(f"DEBUG: Fetched {len(templates)} templates for instance {instance_name}", flush=True)
    return templates

@router.delete("/{template_id}")
def delete_template(template_id: str, instance_name: str = None, db: Session = Depends(database.get_db)):
    query = db.query(models.MessageTemplate).filter(models.MessageTemplate.id == template_id)
    
    # Add instance filter if provided
    if instance_name:
        instance = db.query(models.Instance).filter(
            models.Instance.instance_name == instance_name
        ).first()
        if not instance:
            raise HTTPException(status_code=404, detail=f"Instance '{instance_name}' not found")
        query = query.filter(models.MessageTemplate.instance_id == instance.id)
    
    template = query.first()
    if template is None:
        raise HTTPException(status_code=404, detail="Template not found")
    db.delete(template)
    db.commit()
    return {"ok": True}

# --- Campaign Endpoints ---


