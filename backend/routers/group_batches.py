from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
import models, schemas, database

router = APIRouter(
    prefix="/group-batches",
    tags=["group-batches"]
)

@router.post("/", response_model=schemas.GroupBatch)
def create_batch(batch: schemas.GroupBatchCreate, db: Session = Depends(database.get_db)):
    """Create a new group batch"""
    db_batch = models.GroupBatch(
        name=batch.name,
        description=batch.description,
        group_ids=batch.group_ids
    )
    db.add(db_batch)
    db.commit()
    db.refresh(db_batch)
    return db_batch

@router.get("/", response_model=List[schemas.GroupBatch])
def get_batches(skip: int = 0, limit: int = 100, db: Session = Depends(database.get_db)):
    """Get all group batches"""
    batches = db.query(models.GroupBatch).offset(skip).limit(limit).all()
    return batches

@router.get("/{batch_id}", response_model=schemas.GroupBatch)
def get_batch(batch_id: int, db: Session = Depends(database.get_db)):
    """Get a specific group batch"""
    batch = db.query(models.GroupBatch).filter(models.GroupBatch.id == batch_id).first()
    if batch is None:
        raise HTTPException(status_code=404, detail="Batch not found")
    return batch

@router.put("/{batch_id}", response_model=schemas.GroupBatch)
def update_batch(batch_id: int, batch_update: schemas.GroupBatchUpdate, db: Session = Depends(database.get_db)):
    """Update a group batch"""
    db_batch = db.query(models.GroupBatch).filter(models.GroupBatch.id == batch_id).first()
    if not db_batch:
        raise HTTPException(status_code=404, detail="Batch not found")
    
    if batch_update.name is not None:
        db_batch.name = batch_update.name
    if batch_update.description is not None:
        db_batch.description = batch_update.description
    if batch_update.group_ids is not None:
        db_batch.group_ids = batch_update.group_ids
        
    db.commit()
    db.refresh(db_batch)
    return db_batch

@router.delete("/{batch_id}")
def delete_batch(batch_id: int, db: Session = Depends(database.get_db)):
    """Delete a group batch"""
    db_batch = db.query(models.GroupBatch).filter(models.GroupBatch.id == batch_id).first()
    if not db_batch:
        raise HTTPException(status_code=404, detail="Batch not found")
    
    db.delete(db_batch)
    db.commit()
    return {"ok": True}
