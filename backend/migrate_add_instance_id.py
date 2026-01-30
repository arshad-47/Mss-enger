"""
Database Migration Script: Add instance_id to tables

This script adds instance_id columns to forms, message_templates, group_batches,
contacts, and groups tables to enable instance-based data isolation.

Usage:
    python migrate_add_instance_id.py [--default-instance INSTANCE_NAME]

Options:
    --default-instance: Assign all existing orphaned data to this instance name
                       If not provided, orphaned data will remain inaccessible
"""

import sys
import os
from sqlalchemy import text, inspect
from database import engine, SessionLocal
import models

def check_column_exists(table_name, column_name):
    """Check if a column exists in a table"""
    inspector = inspect(engine)
    columns = [col['name'] for col in inspector.get_columns(table_name)]
    return column_name in columns

def get_or_create_default_instance(db, instance_name):
    """Get or create a default instance for migration"""
    instance = db.query(models.Instance).filter(
        models.Instance.instance_name == instance_name
    ).first()
    
    if not instance:
        print(f"Creating default instance: {instance_name}")
        instance = models.Instance(
            instance_name=instance_name,
            status="migrated"
        )
        db.add(instance)
        db.commit()
        db.refresh(instance)
    
    return instance.id

def migrate():
    """Run the migration"""
    print("=" * 60)
    print("Database Migration: Add instance_id columns")
    print("=" * 60)
    
    # Parse command line arguments
    default_instance_name = None
    if len(sys.argv) > 1:
        if sys.argv[1] == "--default-instance" and len(sys.argv) > 2:
            default_instance_name = sys.argv[2]
    
    db = SessionLocal()
    
    try:
        # Check if migration is needed
        tables_to_migrate = {
            'forms': 'instance_id',
            'message_templates': 'instance_id',
            'group_batches': 'instance_id',
            'contacts': 'instance_id',
            'groups': 'instance_id'
        }
        
        migration_needed = False
        for table, column in tables_to_migrate.items():
            if not check_column_exists(table, column):
                migration_needed = True
                print(f"✗ Table '{table}' missing column '{column}'")
            else:
                print(f"✓ Table '{table}' already has column '{column}'")
        
        if not migration_needed:
            print("\n✓ All tables already have instance_id columns. No migration needed.")
            return
        
        print("\n" + "=" * 60)
        print("Migration Strategy")
        print("=" * 60)
        
        if default_instance_name:
            print(f"Strategy: Assign all existing data to instance '{default_instance_name}'")
            default_instance_id = get_or_create_default_instance(db, default_instance_name)
        else:
            print("Strategy: Leave existing data orphaned (will not be visible in UI)")
            print("Tip: Run with --default-instance <name> to assign data to an instance")
            default_instance_id = None
        
        print("\n" + "=" * 60)
        print("Applying Migration")
        print("=" * 60)
        
        # Add columns if they don't exist
        for table, column in tables_to_migrate.items():
            if not check_column_exists(table, column):
                print(f"\nMigrating table: {table}")
                
                # Determine if column should be nullable
                nullable = "NULL" if table in ['contacts', 'groups'] else "NOT NULL"
                
                # Add column as nullable first
                print(f"  - Adding column {column} (nullable)")
                db.execute(text(f"""
                    ALTER TABLE {table} 
                    ADD COLUMN IF NOT EXISTS {column} UUID
                """))
                db.commit()
                
                # If we have a default instance, update existing rows
                if default_instance_id:
                    print(f"  - Assigning existing rows to instance '{default_instance_name}'")
                    db.execute(text(f"""
                        UPDATE {table}
                        SET {column} = :instance_id
                        WHERE {column} IS NULL
                    """), {"instance_id": str(default_instance_id)})
                    db.commit()
                
                # Add foreign key constraint
                print(f"  - Adding foreign key constraint")
                constraint_name = f"fk_{table}_{column}"
                db.execute(text(f"""
                    ALTER TABLE {table}
                    ADD CONSTRAINT {constraint_name}
                    FOREIGN KEY ({column}) REFERENCES instances(id)
                    ON DELETE CASCADE
                """))
                db.commit()
                
                # Make column NOT NULL if required
                if nullable == "NOT NULL" and default_instance_id:
                    print(f"  - Setting column to NOT NULL")
                    db.execute(text(f"""
                        ALTER TABLE {table}
                        ALTER COLUMN {column} SET NOT NULL
                    """))
                    db.commit()
                
                print(f"  ✓ Table {table} migrated successfully")
        
        print("\n" + "=" * 60)
        print("Migration Summary")
        print("=" * 60)
        
        # Count rows per table
        for table in tables_to_migrate.keys():
            result = db.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar()
            print(f"  {table}: {result} rows")
        
        print("\n✓ Migration completed successfully!")
        print("\nNext steps:")
        print("  1. Restart your backend service")
        print("  2. Test instance isolation in the UI")
        print("  3. Verify data persistence after Docker restart")
        
    except Exception as e:
        print(f"\n✗ Migration failed: {str(e)}")
        db.rollback()
        raise
    finally:
        db.close()

if __name__ == "__main__":
    migrate()
