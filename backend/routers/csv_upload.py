from fastapi import APIRouter, HTTPException, UploadFile, File
from typing import List
import csv
import io
import re

router = APIRouter(
    prefix="/csv",
    tags=["csv"]
)

def validate_phone_number(phone: str) -> str:
    """
    Validate and normalize phone number.
    Accepts formats: +1234567890, 1234567890, (123) 456-7890, etc.
    Returns normalized format suitable for WhatsApp
    """
    # Remove all non-digit characters except +
    cleaned = re.sub(r'[^\d+]', '', phone.strip())
    
    # Remove leading zeros
    cleaned = cleaned.lstrip('0')
    
    # If it doesn't start with +, it's assumed to be without country code
    if not cleaned.startswith('+'):
        # You might want to add a default country code here
        # For now, we'll just ensure it has digits
        if not cleaned:
            return None
    
    # Must have at least 10 digits (typical minimum for international numbers)
    if len(cleaned.replace('+', '')) < 10:
        return None
    
    return cleaned

@router.post("/upload")
async def upload_csv(file: UploadFile = File(...)):
    """
    Upload and parse CSV file containing contact information.
    Supports various formats:
    - Single column with phone numbers
    - Multiple columns (name, phone)
    - With or without headers
    
    Returns list of validated contacts with phone numbers
    """
    try:
        # Read file content
        content = await file.read()
        
        # Decode content
        try:
            text_content = content.decode('utf-8')
        except UnicodeDecodeError:
            # Try with different encoding
            text_content = content.decode('latin-1')
        
        # Parse CSV
        contacts = []
        csv_reader = csv.reader(io.StringIO(text_content))
        
        rows = list(csv_reader)
        if not rows:
            raise HTTPException(status_code=400, detail="CSV file is empty")
        
        # Detect if first row is header
        first_row = rows[0]
        has_header = False
        
        # Simple heuristic: if first row contains common header words, skip it
        header_keywords = ['name', 'phone', 'number', 'contact', 'mobile', 'whatsapp']
        if any(keyword in str(cell).lower() for cell in first_row for keyword in header_keywords):
            has_header = True
            rows = rows[1:]
        
        # Process rows
        for idx, row in enumerate(rows, start=1):
            if not row or all(not cell.strip() for cell in row):
                continue  # Skip empty rows
            
            name = None
            phone = None
            
            # Try to extract phone and name
            if len(row) == 1:
                # Single column - assume it's phone number
                phone = validate_phone_number(row[0])
            elif len(row) >= 2:
                # Multiple columns - try different combinations
                # Common formats: (name, phone) or (phone, name)
                
                # Try first column as phone
                potential_phone = validate_phone_number(row[0])
                if potential_phone:
                    phone = potential_phone
                    name = row[1].strip() if len(row) > 1 else None
                else:
                    # Try second column as phone
                    potential_phone = validate_phone_number(row[1])
                    if potential_phone:
                        phone = potential_phone
                        name = row[0].strip()
            
            if phone:
                # Ensure phone is in WhatsApp format (number@s.whatsapp.net)
                if '@' not in phone:
                    # Remove + for WhatsApp format
                    phone_number = phone.replace('+', '')
                    whatsapp_id = f"{phone_number}@s.whatsapp.net"
                else:
                    whatsapp_id = phone
                
                contacts.append({
                    "name": name or phone,
                    "phone": phone,
                    "id": whatsapp_id,
                    "row": idx
                })
        
        if not contacts:
            raise HTTPException(
                status_code=400, 
                detail="No valid phone numbers found in CSV. Please ensure the file contains valid phone numbers."
            )
        
        return {
            "ok": True,
            "total_rows": len(rows),
            "valid_contacts": len(contacts),
            "contacts": contacts,
            "has_header": has_header
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing CSV: {str(e)}")

@router.post("/validate")
async def validate_contacts(phone_numbers: List[str]):
    """
    Validate a list of phone numbers
    """
    results = []
    for phone in phone_numbers:
        validated = validate_phone_number(phone)
        results.append({
            "original": phone,
            "validated": validated,
            "valid": validated is not None
        })
    
    return {
        "total": len(phone_numbers),
        "valid": sum(1 for r in results if r["valid"]),
        "invalid": sum(1 for r in results if not r["valid"]),
        "results": results
    }
