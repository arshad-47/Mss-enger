from pydantic import BaseModel
from typing import List, Optional, Any, Dict, Union
from datetime import datetime



from uuid import UUID

# Form Schemas
class FormFieldBase(BaseModel):
    label: str
    tag: Optional[str] = None
    field_type: str
    options: Optional[List[str]] = None
    next: Optional[Union[str, Dict[str, str]]] = None
    order: int = 0

class FormFieldCreate(FormFieldBase):
    pass

class FormField(FormFieldBase):
    id: UUID
    form_id: str
    class Config:
        orm_mode = True

class FormBase(BaseModel):
    title: str
    description: Optional[str] = None

class FormCreate(FormBase):
    fields: List[FormFieldCreate]
    instance_name: str
    created_by: Optional[str] = "admin"

class FormUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    updated_by: Optional[str] = "admin"

class Form(FormBase):
    id: str
    instance_id: UUID
    created_by: Optional[str] = None
    updated_by: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    response_data: List[Dict[str, Any]] = []
    fields: List[FormField]
    class Config:
        orm_mode = True

# Response Schemas
class FormResponseCreate(BaseModel):
    response: Dict[str, Any]
    from_number: Optional[str] = None

class FormResponse(BaseModel):
    id: UUID
    form_id: str
    response: Dict[str, Any]
    from_number: Optional[str] = None
    submitted_at: datetime
    class Config:
        orm_mode = True

# Group Batch Schemas
class GroupBatchBase(BaseModel):
    name: str
    description: Optional[str] = None
    group_ids: List[str]

class GroupBatchCreate(GroupBatchBase):
    instance_name: str

class GroupBatchUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    group_ids: Optional[List[str]] = None

class GroupBatch(GroupBatchBase):
    id: int
    instance_id: UUID
    created_at: datetime
    updated_at: datetime
    class Config:
        orm_mode = True

# Contact Schemas
class ContactBase(BaseModel):
    name: str
    phone: str
    email: Optional[str] = None
    attributes: Optional[Dict[str, Any]] = None

class ContactCreate(ContactBase):
    pass

class Contact(ContactBase):
    id: int
    created_at: datetime
    class Config:
        orm_mode = True

# Group Schemas
class GroupBase(BaseModel):
    name: str
    description: Optional[str] = None

class GroupCreate(GroupBase):
    pass

class Group(GroupBase):
    id: int
    created_at: datetime
    members: List[Contact] = []
    class Config:
        orm_mode = True

class GroupCreateWithMembers(GroupBase):
    contact_ids: List[int] = []

class BulkMessageRequest(BaseModel):
    instance: str
    numbers: List[str]
    message: str
    form_id: Optional[str] = None

class BulkMessageSchedule(BulkMessageRequest):
    scheduled_time: datetime # ISO format

# Dashboard Schemas
class FormResponseDistribution(BaseModel):
    form_id: str
    title: str
    response_count: int

class RecentActivity(BaseModel):
    form_id: str
    form_title: str
    from_number: Optional[str]
    submitted_at: datetime

class DashboardStats(BaseModel):
    total_forms: int
    total_responses: int
    total_contacts: int
    total_groups: int
    total_messages_sent: int
    total_incoming_messages: int
    active_forms: int
    connected_instances: int
    recent_activity: List[RecentActivity]
    form_stats: List[Dict[str, Any]] # For Sent vs Received


