import os
import psycopg2
from psycopg2 import OperationalError
from dotenv import load_dotenv
import getpass

load_dotenv()

print(os.getcwd())

env_content = """
# PostgreSQL Database Credentials
PGDATABASE=airline_project
PGUSER=postgres
PGPASSWORD=Nier2A
PGHOST=localhost
PGPORT=5432
"""
with open(".env", "w") as f:
    f.write(env_content.strip())
print(".env file has been created")

print(os.listdir("."))

# Create .gitignore to protect sensitive files
gitignore_content = """
# Environment variables with secrets
.env
*.env
# Python compiled files
*.pyc
__pycache__/
# Jupyter Notebook checkpoints
.ipynb_checkpoints/
# OS generated files
.DS_Store
Thumbs.db
"""
with open(".gitignore", "w") as f:
    f.write(gitignore_content.strip())
print(".gitignore file has been created")

print("Loading credentials...")
print(f"Database: {os.environ.get('PGDATABASE')}")
print(f"Host: {os.environ.get('PGHOST')}")
print(f"Port: {os.environ.get('PGPORT')}")
print(f"User: {os.environ.get('PGUSER')}")
# Verify the password is loaded without printing it
print(f"Password: { 'Set' if os.environ.get('PGPASSWORD') else 'Not set' }")

conn_params = {
"dbname": os.environ.get('PGDATABASE'),
"user": os.environ.get('PGUSER'),
"password": os.environ.get('PGPASSWORD'),
"host": os.environ.get('PGHOST', 'localhost'), # default if unset
"port": os.environ.get('PGPORT', '5432'),
}

required_vars = ['dbname', 'user', 'password']
missing = [var for var in required_vars if not conn_params.get(var)]
if missing:
    print(f"Missing: {missing}")
else:
    print("All required credentials are present")

conn = None
try:
    conn = psycopg2.connect(**conn_params)
    print("Connection successful!")
except OperationalError as e:
    print(f"Connection failed: {e}")


cur = conn.cursor()
# Check the server version
cur.execute("SELECT version();")
version = cur.fetchone()[0]
print(f"PostgreSQL version: {version[:50]}...") # first 50 chars


# Get database info
cur.execute("""
SELECT
current_database() AS db,
current_user AS user,
inet_server_addr() AS server
""")
db_info = cur.fetchone()
print(f"Database: {db_info[0]}")
print(f"User: {db_info[1]}")
print(f"Server: {db_info[2]}")


# List all tables in the public schema
cur.execute("""
SELECT table_name
FROM information_schema.tables
""")
tables = cur.fetchall()
print(f"Tables: {len(tables)} found")



select_sql = "SELECT * FROM address"
try:
    with conn.cursor() as cursor:
        cursor.execute(select_sql)
        for row in cursor.fetchall():
             # row[0] = employee_id, row[1] = first_name, row[2] = last_name
             print(f"ID: {row[0]}, Name: {row[1]} {row[2]}")
except Exception as e:
    print("An error occurred:", e)

if conn and not conn.closed:
        conn.close()
        print("Connection closed")

else:
    print("Connection already closed or never opened")