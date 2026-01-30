from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from typing import List
from datetime import datetime
import models, schemas, database
import json

router = APIRouter(
    prefix="/forms",
    tags=["forms"]
)

templates = Jinja2Templates(directory="templates")

@router.post("/", response_model=schemas.Form)
def create_form(form: schemas.FormCreate, db: Session = Depends(database.get_db)):
    # Get instance by name
    instance = db.query(models.Instance).filter(
        models.Instance.instance_name == form.instance_name
    ).first()
    if not instance:
        raise HTTPException(status_code=404, detail=f"Instance '{form.instance_name}' not found")
    
    db_form = models.Form(
        title=form.title, 
        description=form.description,
        instance_id=instance.id,
        created_by=form.created_by
    )
    db.add(db_form)
    db.commit()
    db.refresh(db_form)
    
    for field in form.fields:
        db_field = models.FormField(
            form_id=db_form.id,
            label=field.label,
            tag=field.tag,
            field_type=field.field_type,
            options=field.options,
            next=field.next,
            order_no=field.order
        )
        db.add(db_field)
    
    db.commit()
    db.refresh(db_form)
    return db_form

@router.get("/", response_model=List[schemas.Form])
def read_forms(instance_name: str, skip: int = 0, limit: int = 100, db: Session = Depends(database.get_db)):
    # Get instance by name
    instance = db.query(models.Instance).filter(
        models.Instance.instance_name == instance_name
    ).first()
    if not instance:
        raise HTTPException(status_code=404, detail=f"Instance '{instance_name}' not found")
    
    forms = db.query(models.Form).filter(
        models.Form.is_active == True,
        models.Form.instance_id == instance.id
    ).offset(skip).limit(limit).all()
    return forms

@router.get("/{form_id}", response_model=schemas.Form)
def read_form(form_id: str, instance_name: str, db: Session = Depends(database.get_db)):
    # Get instance by name
    instance = db.query(models.Instance).filter(
        models.Instance.instance_name == instance_name
    ).first()
    if not instance:
        raise HTTPException(status_code=404, detail=f"Instance '{instance_name}' not found")
    
    form = db.query(models.Form).filter(
        models.Form.id == form_id,
        models.Form.instance_id == instance.id
    ).first()
    if form is None:
        raise HTTPException(status_code=404, detail="Form not found")
    return form

@router.put("/{form_id}", response_model=schemas.Form)
def update_form(form_id: str, form: schemas.FormUpdate, instance_name: str = None, db: Session = Depends(database.get_db)):
    query = db.query(models.Form).filter(models.Form.id == form_id)
    
    # Add instance filter if provided
    if instance_name:
        instance = db.query(models.Instance).filter(
            models.Instance.instance_name == instance_name
        ).first()
        if not instance:
            raise HTTPException(status_code=404, detail=f"Instance '{instance_name}' not found")
        query = query.filter(models.Form.instance_id == instance.id)
    
    db_form = query.first()
    if db_form is None:
        raise HTTPException(status_code=404, detail="Form not found")
    
    if form.title:
        db_form.title = form.title
    if form.description:
        db_form.description = form.description
    
    db_form.updated_by = form.updated_by
    db_form.updated_at = datetime.utcnow()
    
    db.commit()
    db.refresh(db_form)
    return db_form

@router.delete("/{form_id}")
def delete_form(form_id: str, instance_name: str = None, updated_by: str = "admin", db: Session = Depends(database.get_db)):
    query = db.query(models.Form).filter(models.Form.id == form_id)
    
    # Add instance filter if provided
    if instance_name:
        instance = db.query(models.Instance).filter(
            models.Instance.instance_name == instance_name
        ).first()
        if not instance:
            raise HTTPException(status_code=404, detail=f"Instance '{instance_name}' not found")
        query = query.filter(models.Form.instance_id == instance.id)
    
    db_form = query.first()
    if db_form is None:
        raise HTTPException(status_code=404, detail="Form not found")
    
    db_form.is_active = False
    db_form.updated_by = updated_by
    db_form.updated_at = datetime.utcnow()
    
    db.commit()
    return {"ok": True}

@router.get("/chat/{form_id}", response_class=HTMLResponse)
def read_form_chat(request: Request, form_id: str, db: Session = Depends(database.get_db)):
    form = db.query(models.Form).filter(models.Form.id == form_id).first()
    if form is None:
        raise HTTPException(status_code=404, detail="Form not found")
    
    # Convert form to dict for template
    form_data = {
        "title": form.title,
        "description": form.description,
        "fields": [
            {
                "label": f.label,
                "tag": f.tag,
                "field_type": f.field_type,
                "options": f.options,
                "next": f.next,
                "order": f.order_no
            } for f in form.fields
        ]
    }
    
    return templates.TemplateResponse("whatsapp_form.html", {"request": request, "form_id": form_id, "form_data": form_data})

@router.post("/{form_id}/submit", response_model=schemas.FormResponse)
def submit_form(form_id: str, response: schemas.FormResponseCreate, db: Session = Depends(database.get_db)):
    form = db.query(models.Form).filter(models.Form.id == form_id).first()
    if form is None:
        raise HTTPException(status_code=404, detail="Form not found")
        
    db_response = models.FormResponse(
        form_id=form_id,
        response=response.response,
        from_number=response.from_number
    )
    db.add(db_response)
    
    # Also append to Form.response_data with metadata
    current_responses = list(form.response_data) if form.response_data else []
    
    enriched_response = {
        "response": response.response,
        "from_number": response.from_number,
        "submitted_at": datetime.utcnow().isoformat()
    }
    
    current_responses.append(enriched_response)
    form.response_data = current_responses
    
    db.commit()
    db.refresh(db_response)
    return db_response

@router.get("/{form_id}/stats")
def get_form_stats(form_id: str, db: Session = Depends(database.get_db)):
    form = db.query(models.Form).filter(models.Form.id == form_id).first()
    if form is None:
        raise HTTPException(status_code=404, detail="Form not found")
    
    count = db.query(models.FormResponse).filter(models.FormResponse.form_id == form_id).count()
    return {"total_submissions": count}

@router.get("/{form_id}/responses", response_model=List[schemas.FormResponse])
def get_form_responses(form_id: str, db: Session = Depends(database.get_db)):
    form = db.query(models.Form).filter(models.Form.id == form_id).first()
    if form is None:
        raise HTTPException(status_code=404, detail="Form not found")
    
    responses = db.query(models.FormResponse).filter(models.FormResponse.form_id == form_id).order_by(models.FormResponse.submitted_at.desc()).all()
    return responses
