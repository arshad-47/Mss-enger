from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from database import engine, Base
from routers import whatsapp, forms, templates, bulk, groups, csv_upload, group_batches, dashboard, media
import models
import os

from create_db import create_database

from scheduler import start_scheduler, shutdown_scheduler

# Ensure database exists
create_database()

# Create Tables
models.Base.metadata.create_all(bind=engine)

# Start Scheduler
start_scheduler()

app = FastAPI(title="ChatBlast Engine")

# Mount Static Files
os.makedirs("static/uploads", exist_ok=True)
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.on_event("shutdown")
def shutdown_event():
    shutdown_scheduler()

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include Routers
app.include_router(whatsapp.router)
app.include_router(forms.router)
app.include_router(templates.router)
app.include_router(bulk.router)
app.include_router(csv_upload.router)
app.include_router(media.router)

app.include_router(groups.router)
app.include_router(group_batches.router)
app.include_router(dashboard.router)

@app.get("/")
def read_root():
    return {"message": "ChatBlast Backend API"}
