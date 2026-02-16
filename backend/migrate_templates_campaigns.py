import models
from database import engine, Base
from sqlalchemy import text, inspect

def migrate():
    inspector = inspect(engine)
    with engine.connect() as conn:
        # 1. Update message_templates
        columns = [c['name'] for c in inspector.get_columns("message_templates")]
        
        if "type" not in columns:
            print("Adding 'type' column to message_templates...")
            conn.execute(text("ALTER TABLE message_templates ADD COLUMN type VARCHAR DEFAULT 'text'"))
        
        if "media_url" not in columns:
            print("Adding 'media_url' column to message_templates...")
            conn.execute(text("ALTER TABLE message_templates ADD COLUMN media_url VARCHAR"))

        if "content" in columns:
            # Check if nullable
            pass # In SQLite/PG altering nullability is complex, but adding columns is fine. 
                 # We just made it nullable in model, so code handles None.

        # 2. Create campaign_templates if not exists
        if not inspector.has_table("campaign_templates"):
            print("Creating 'campaign_templates' table...")
            models.CampaignTemplate.__table__.create(engine)

        conn.commit()
    print("Migration complete.")

if __name__ == "__main__":
    migrate()
