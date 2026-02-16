from fastapi import APIRouter, UploadFile, File, HTTPException, Request
import os
import uuid
import shutil
from pathlib import Path

router = APIRouter(
    prefix="/media",
    tags=["media"]
)

# Configuration
UPLOAD_DIR = "static/uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

@router.post("/upload")
async def upload_media(request: Request, file: UploadFile = File(...)):
    try:
        # Generate unique filename
        file_ext = Path(file.filename).suffix
        unique_filename = f"{uuid.uuid4()}{file_ext}"
        file_path = os.path.join(UPLOAD_DIR, unique_filename)
        
        # Save file to disk
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
            
        # Construct public URL
        # Use request.base_url to get current server scheme/host/port
        # Note: In production with Nginx/Docker, this might need adjustment via env vars
        # but request.base_url is usually a good dynamic default.
        base_url = str(request.base_url).rstrip("/")
        file_url = f"{base_url}/static/uploads/{unique_filename}"
        
        return {
            "filename": unique_filename,
            "url": file_url,
            "content_type": file.content_type
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
