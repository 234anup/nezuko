
import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
import sys

def setup_db():
    print("Attempting to connect to local Postgres...")
    
    # Try connecting as current user (common on macOS Homebrew)
    user_candidates = ['anupthapa', 'postgres']
    conn = None
    
    for user in user_candidates:
        try:
            print(f"Trying user: {user}")
            # connect to 'postgres' or 'template1' database to create new db/user
            conn = psycopg2.connect(dbname='postgres', user=user, host='127.0.0.1', port='5532')
            conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
            print(f"Connected successfully as {user}!")
            break
        except Exception as e:
            print(f"Failed as {user}: {e}")
            
    if not conn:
        print("Could not connect to local Postgres with default credentials.")
        return False

    cursor = conn.cursor()
    
    # Create User
    try:
        cursor.execute("CREATE USER nezuko_user WITH PASSWORD 'password';")
        print("Created user 'nezuko_user'.")
    except psycopg2.errors.DuplicateObject:
        print("User 'nezuko_user' already exists.")
    except Exception as e:
        print(f"Error creating user: {e}")

    # Create Database
    try:
        cursor.execute("CREATE DATABASE nezuko_db OWNER nezuko_user;")
        print("Created database 'nezuko_db'.")
    except psycopg2.errors.DuplicateDatabase:
        print("Database 'nezuko_db' already exists.")
    except Exception as e:
        print(f"Error creating database: {e}")
        
    cursor.close()
    conn.close()
    return True

if __name__ == "__main__":
    if setup_db():
        print("Database setup complete.")
    else:
        sys.exit(1)
