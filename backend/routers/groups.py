from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session
from typing import List
import models, schemas, database
import csv
import io

router = APIRouter(
    prefix="/groups",
    tags=["groups"]
)

@router.post("/", response_model=schemas.Group)
def create_group(group: schemas.GroupCreate, db: Session = Depends(database.get_db)):
    """Create a new group"""
    db_group = models.Group(name=group.name, description=group.description)
    db.add(db_group)
    db.commit()
    db.refresh(db_group)
    return db_group

@router.get("/", response_model=List[schemas.Group])
def get_groups(skip: int = 0, limit: int = 100, db: Session = Depends(database.get_db)):
    """Get all groups"""
    groups = db.query(models.Group).offset(skip).limit(limit).all()
    return groups

@router.get("/{group_id}", response_model=schemas.Group)
def get_group(group_id: int, db: Session = Depends(database.get_db)):
    """Get a specific group"""
    group = db.query(models.Group).filter(models.Group.id == group_id).first()
    if group is None:
        raise HTTPException(status_code=404, detail="Group not found")
    return group

@router.post("/{group_id}/members", response_model=schemas.Group)
def add_members(group_id: int, contact_ids: List[int], db: Session = Depends(database.get_db)):
    """Add members to a group"""
    group = db.query(models.Group).filter(models.Group.id == group_id).first()
    if group is None:
        raise HTTPException(status_code=404, detail="Group not found")
    
    contacts = db.query(models.Contact).filter(models.Contact.id.in_(contact_ids)).all()
    for contact in contacts:
        if contact not in group.members:
            group.members.append(contact)
    
    db.commit()
    db.refresh(group)
    return group

@router.post("/upload-csv", response_model=schemas.Group)
async def upload_csv_group(
    name: str, 
    description: str = None, 
    file: UploadFile = File(...), 
    db: Session = Depends(database.get_db)
):
    """Create a group from CSV upload"""
    # Create Group
    db_group = models.Group(name=name, description=description)
    db.add(db_group)
    db.commit()
    db.refresh(db_group)
    
    # Parse CSV
    content = await file.read()
    decoded_content = content.decode('utf-8')
    csv_reader = csv.DictReader(io.StringIO(decoded_content))
    
    for row in csv_reader:
        # Expected columns: Name, Phone
        # Normalize keys to lowercase
        row_lower = {k.lower(): v for k, v in row.items()}
        name = row_lower.get('name')
        phone = row_lower.get('phone') or row_lower.get('mobile') or row_lower.get('number')
        
        if not phone:
            continue
            
        # Check if contact exists
        contact = db.query(models.Contact).filter(models.Contact.phone == phone).first()
        if not contact:
            contact = models.Contact(name=name or phone, phone=phone)
            db.add(contact)
            db.commit()
            db.refresh(contact)
        
        # Add to group
        if contact not in db_group.members:
            db_group.members.append(contact)
            
    db.commit()
    db.refresh(db_group)
    return db_group

@router.put("/{group_id}", response_model=schemas.Group)
def update_group(group_id: int, group_update: schemas.GroupCreate, db: Session = Depends(database.get_db)):
    """Update group details"""
    db_group = db.query(models.Group).filter(models.Group.id == group_id).first()
    if not db_group:
        raise HTTPException(status_code=404, detail="Group not found")
    
    db_group.name = group_update.name
    db_group.description = group_update.description
    db.commit()
    db.refresh(db_group)
    return db_group

@router.delete("/{group_id}/members/{contact_id}")
def remove_member(group_id: int, contact_id: int, db: Session = Depends(database.get_db)):
    """Remove a member from a group"""
    group = db.query(models.Group).filter(models.Group.id == group_id).first()
    if not group:
        raise HTTPException(status_code=404, detail="Group not found")
    
    contact = db.query(models.Contact).filter(models.Contact.id == contact_id).first()
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")
        
    if contact in group.members:
        group.members.remove(contact)
        db.commit()
        
    return {"ok": True}
