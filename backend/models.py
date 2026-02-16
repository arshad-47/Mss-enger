from sqlalchemy import Column, Integer, String, Text, ForeignKey, DateTime, JSON, Boolean, Table, LargeBinary
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID
import uuid
from datetime import datetime
from database import Base

# Association table for Group-Contact many-to-many relationship
# Keeping Contacts and Groups as Integer IDs for now to preserve existing logic where possible,
# unless we decide to migrate them too.
group_members = Table(
    "group_members",
    Base.metadata,
    Column("group_id", Integer, ForeignKey("groups.id")),
    Column("contact_id", Integer, ForeignKey("contacts.id"))
)

class Contact(Base):
    __tablename__ = "contacts"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    phone = Column(String, unique=True, index=True)
    email = Column(String, nullable=True)
    attributes = Column(JSON, nullable=True) # For extra fields from CSV
    instance_id = Column(UUID(as_uuid=True), ForeignKey("instances.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    groups = relationship("Group", secondary=group_members, back_populates="members")
    instance = relationship("Instance")

class Group(Base):
    __tablename__ = "groups"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True)
    description = Column(Text, nullable=True)
    instance_id = Column(UUID(as_uuid=True), ForeignKey("instances.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    members = relationship("Contact", secondary=group_members, back_populates="groups")
    instance = relationship("Instance")

# --- New/Updated Schema Models ---

class Instance(Base):
    __tablename__ = "instances"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    instance_name = Column(String, unique=True, nullable=False)
    evolution_instance_id = Column(String, nullable=True)
    instance_apikey = Column(String, nullable=True)
    status = Column(String, nullable=True)
    phone_number = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    last_connected_at = Column(DateTime, nullable=True)

class MessageTemplate(Base):
    __tablename__ = "message_templates"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String, nullable=False)
    content = Column(Text, nullable=True) # Text body / Caption
    type = Column(String, default="text") # text, image, video, document
    media_url = Column(String, nullable=True)
    instance_id = Column(UUID(as_uuid=True), ForeignKey("instances.id"), nullable=False)
    created_by = Column(String, nullable=True)
    updated_by = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=True, onupdate=datetime.utcnow)
    
    instance = relationship("Instance")

import random
import string

def generate_short_id():
    return ''.join(random.choices(string.ascii_letters + string.digits, k=8))

class Form(Base):
    __tablename__ = "forms"
    
    id = Column(String(8), primary_key=True, default=generate_short_id)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True)
    instance_id = Column(UUID(as_uuid=True), ForeignKey("instances.id"), nullable=False)
    
    created_by = Column(String, nullable=True)
    updated_by = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=True, onupdate=datetime.utcnow)
    
    response_data = Column(JSON, default=list) # Store responses as a list of JSON objects
    
    fields = relationship("FormField", back_populates="form", cascade="all, delete-orphan")
    responses = relationship("FormResponse", back_populates="form", cascade="all, delete-orphan")
    instance = relationship("Instance")

class FormField(Base):
    __tablename__ = "form_fields"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    form_id = Column(String(8), ForeignKey("forms.id", ondelete="CASCADE"))
    field_type = Column(String) # text, number, multiselect, radio
    label = Column(String)
    options = Column(JSON, nullable=True)
    order_no = Column(Integer, default=0)
    
    # Keeping these from old model as they might be useful, but making them nullable/optional
    tag = Column(String, nullable=True) 
    next = Column(JSON, nullable=True) 

    form = relationship("Form", back_populates="fields")

class MessageSend(Base):
    __tablename__ = "message_sends"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    instance_id = Column(UUID(as_uuid=True), ForeignKey("instances.id"), nullable=True)
    to_number = Column(String, nullable=True)
    message_type = Column(String, nullable=True)
    reference_id = Column(String, nullable=True) # Could link to Form ID or Template ID
    sent_at = Column(DateTime, default=datetime.utcnow)
    status = Column(String, nullable=True)
    evolution_message_id = Column(String, nullable=True)

class IncomingMessage(Base):
    __tablename__ = "incoming_messages"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    instance_id = Column(UUID(as_uuid=True), ForeignKey("instances.id"), nullable=True)
    from_number = Column(String, nullable=True)
    message_text = Column(String, nullable=True)
    received_at = Column(DateTime, default=datetime.utcnow)
    raw_payload = Column(JSON, nullable=True)

class FormResponse(Base):
    __tablename__ = "form_responses"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    form_id = Column(String(8), ForeignKey("forms.id"))
    field_id = Column(UUID(as_uuid=True), ForeignKey("form_fields.id"), nullable=True)
    instance_id = Column(UUID(as_uuid=True), ForeignKey("instances.id"), nullable=True)
    from_number = Column(String, nullable=True)
    response = Column(JSON, nullable=True)
    submitted_at = Column(DateTime, default=datetime.utcnow)
    
    form = relationship("Form", back_populates="responses")

class ScheduledJob(Base):
    __tablename__ = "scheduled_jobs"
    
    id = Column(String, primary_key=True) # Job ID from APScheduler
    name = Column(String, nullable=True)
    next_run_time = Column(DateTime, nullable=True)
    job_state = Column(LargeBinary, nullable=True)

class GroupBatch(Base):
    __tablename__ = "group_batches"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    description = Column(Text, nullable=True)
    group_ids = Column(JSON, default=list)
    instance_id = Column(UUID(as_uuid=True), ForeignKey("instances.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    instance = relationship("Instance")

class CampaignTemplate(Base):
    __tablename__ = "campaign_templates"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String, nullable=False)
    instance_id = Column(UUID(as_uuid=True), ForeignKey("instances.id"), nullable=False)
    messages = Column(JSON, default=list) # List of message objects or template IDs
    created_by = Column(String, nullable=True)
    updated_by = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=True, onupdate=datetime.utcnow)
    
    instance = relationship("Instance")
