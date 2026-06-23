import pyodbc
from sqlalchemy import create_engine
import models
from database import SQLALCHEMY_DATABASE_URL, engine

def create_database():
    print("Attempting to connect to master database to check/create 'collectionapp' DB...")
    # Change Driver name if you have a different version (e.g., 'SQL Server', 'ODBC Driver 18 for SQL Server')
    master_conn_str = 'Driver={ODBC Driver 17 for SQL Server};Server=localhost;Database=master;Trusted_Connection=yes'
    
    try:
        conn = pyodbc.connect(master_conn_str, autocommit=True)
        cursor = conn.cursor()
        
        # Check if database exists
        cursor.execute("SELECT name FROM sys.databases WHERE name = 'collectionapp'")
        exists = cursor.fetchone()
        
        if not exists:
            print("Database 'collectionapp' does not exist. Creating...")
            cursor.execute("CREATE DATABASE collectionapp")
            print("Database 'collectionapp' created successfully.")
        else:
            print("Database 'collectionapp' already exists.")
            
        cursor.close()
        conn.close()
        
        print("Creating tables if they do not exist...")
        # Now create tables using SQLAlchemy connected to 'collectionapp'
        models.Base.metadata.create_all(bind=engine)
        print("Tables verified/created successfully.")
        
    except Exception as e:
        print(f"Error initializing database: {e}")
        print("Tip: Ensure SQL Server is running locally and the ODBC driver matches.")

if __name__ == "__main__":
    create_database()
