# Data Persistence in ChatBlast Engine

## Overview

ChatBlast Engine uses PostgreSQL for data persistence, ensuring all your data (instances, forms, templates, batches, messages) survives Docker container restarts.

## Docker Volume Configuration

The `docker-compose.yml` file configures a Docker volume for PostgreSQL:

```yaml
postgres:
  image: postgres:15-alpine
  volumes:
    - evolution_store:/var/lib/postgresql/data

volumes:
  evolution_store:
```

This volume (`evolution_store`) stores all PostgreSQL data on the host machine, separate from the container filesystem.

## Data Persistence Guarantees

### ✅ Data Persists Through:
- **Container restarts**: `docker-compose restart`
- **Container stops/starts**: `docker-compose stop` → `docker-compose start`
- **Service updates**: `docker-compose down` → `docker-compose up`
- **System reboots**: Data remains on disk

### ❌ Data is Lost When:
- **Volumes are explicitly removed**: `docker-compose down -v` (the `-v` flag removes volumes)
- **Volume is manually deleted**: `docker volume rm evolution_store`

## Instance-Based Data Isolation

As of the latest update, all data is isolated by WhatsApp instance:

- **Forms**: Each form belongs to a specific instance
- **Templates**: Each template belongs to a specific instance  
- **Batches**: Each batch belongs to a specific instance
- **Contacts**: Contacts can be associated with instances (optional)
- **Groups**: Groups can be associated with instances (optional)

When you create data under the "arshad" instance, it will **only** be visible when that instance is selected. Switching to "shikshalokam" instance will show only data created under that instance.

## Safe Docker Operations

### Restart Services (Data Preserved)
```bash
docker-compose restart
```

### Stop and Start (Data Preserved)
```bash
docker-compose stop
docker-compose start
```

### Rebuild and Restart (Data Preserved)
```bash
docker-compose down
docker-compose up -d --build
```

### Complete Reset (⚠️ DATA LOSS)
```bash
# This will DELETE ALL DATA
docker-compose down -v
docker-compose up -d
```

## Backup and Restore

### Backup PostgreSQL Data

```bash
# Create a backup directory
mkdir -p backups

# Backup the database
docker exec evolution_postgres pg_dump -U {user} -d {DB} > backups/chatblast_backup_$(date +%Y%m%d_%H%M%S).sql
```

### Restore from Backup

```bash
# Stop the application
docker-compose down

# Start only PostgreSQL
docker-compose up -d postgres

# Wait for PostgreSQL to be ready
sleep 5

# Restore the backup
cat backups/chatblast_backup_YYYYMMDD_HHMMSS.sql | docker exec -i evolution_postgres psql -U {user} -d {DB}

# Start all services
docker-compose up -d
```

### Backup Docker Volume

```bash
# Create a backup of the entire volume
docker run --rm \
  -v evolution_store:/data \
  -v $(pwd)/backups:/backup \
  alpine tar czf /backup/evolution_store_$(date +%Y%m%d_%H%M%S).tar.gz -C /data .
```

### Restore Docker Volume

```bash
# Stop services
docker-compose down

# Restore volume from backup
docker run --rm \
  -v evolution_store:/data \
  -v $(pwd)/backups:/backup \
  alpine sh -c "cd /data && tar xzf /backup/evolution_store_YYYYMMDD_HHMMSS.tar.gz"

# Start services
docker-compose up -d
```

## Verifying Data Persistence

### Check Volume Exists
```bash
docker volume ls | grep evolution_store
```

### Inspect Volume
```bash
docker volume inspect evolution_store
```

### Connect to PostgreSQL
```bash
docker exec -it evolution_postgres psql -U {user} -d {DB}
```

### Check Tables
```sql
-- List all tables
\dt

-- Check forms with instance association
SELECT id, title, instance_id FROM forms;

-- Check templates with instance association
SELECT id, name, instance_id FROM message_templates;

-- Check batches with instance association
SELECT id, name, instance_id FROM group_batches;
```

## Troubleshooting

### Data Not Persisting
1. Verify volume exists: `docker volume ls`
2. Check volume mount in container: `docker inspect evolution_postgres`
3. Ensure you're not using `-v` flag when running `docker-compose down`

### Database Connection Issues
1. Check PostgreSQL is running: `docker ps | grep postgres`
2. Check logs: `docker logs evolution_postgres`
3. Verify connection string in `docker-compose.yml`

### Migration Issues
1. Check migration script output for errors
2. Verify all tables have `instance_id` column: `\d forms` in psql
3. Check for orphaned data (rows with NULL instance_id)

## Best Practices

1. **Regular Backups**: Schedule daily backups of your PostgreSQL database
2. **Test Restores**: Periodically test your backup restoration process
3. **Monitor Disk Space**: Ensure adequate disk space for the volume
4. **Use Named Volumes**: Always use named volumes (not bind mounts) for database data
5. **Avoid `-v` Flag**: Never use `docker-compose down -v` in production unless you intend to delete all data

## Migration to Instance-Based Isolation

If you have existing data from before the instance isolation update:

1. Run the migration script:
   ```bash
   cd backend
   python migrate_add_instance_id.py --default-instance <instance_name>
   ```

2. This will assign all existing forms, templates, and batches to the specified instance

3. Restart the backend:
   ```bash
   docker-compose restart backend
   ```

4. Verify data appears correctly in the UI under the specified instance
