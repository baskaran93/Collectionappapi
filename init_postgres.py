"""
Initialize PostgreSQL database with schema from MSSQL.
This script creates all tables and indexes for the collectionapp.
"""

from database import engine, Base
from models import Login, PartyDetails, LoanDetails, CollectionDetails

def init_db():
    """Create all tables in the database."""
    Base.metadata.create_all(bind=engine)
    print("Database initialized successfully!")

if __name__ == "__main__":
    init_db()

