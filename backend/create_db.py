import os
import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT

def create_database():
    # Connect to the default 'postgres' database to create the new database
    # We use the same credentials as defined in docker-compose for the evolution service
    db_user = "evolution"
    db_password = "evolution"
    db_host = "postgres"
    db_port = "5432"
    default_db = "evolution" # Connect to evolution db first
    target_db = "chatblast"

    try:
        con = psycopg2.connect(
            dbname=default_db,
            user=db_user,
            password=db_password,
            host=db_host,
            port=db_port
        )
        con.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cur = con.cursor()
        
        # Check if database exists
        cur.execute(f"SELECT 1 FROM pg_catalog.pg_database WHERE datname = '{target_db}'")
        exists = cur.fetchone()
        
        if not exists:
            print(f"Creating database {target_db}...")
            cur.execute(f"CREATE DATABASE {target_db}")
            print(f"Database {target_db} created successfully.")
        else:
            print(f"Database {target_db} already exists.")
            
        cur.close()
        con.close()
        
    except Exception as e:
        print(f"Error creating database: {e}")

if __name__ == "__main__":
    create_database()
