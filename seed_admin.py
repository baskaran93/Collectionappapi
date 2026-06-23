import models
from database import SessionLocal

def seed_admin():
    db = SessionLocal()
    
    # Check if admin already exists
    admin_user = db.query(models.Login).filter(models.Login.Username == "admin").first()
    
    if not admin_user:
        # Create default admin user (Note: using plain text password based on current backend logic)
        new_admin = models.Login(
            Username="admin",
            PasswordHash="admin123",  # Note: Add actual hashing later
            Role="Admin"
        )
        db.add(new_admin)
        db.commit()
        print("Default admin user created successfully! (Username: admin, Password: admin123)")
    else:
        print("Admin user already exists!")
        
    db.close()

if __name__ == "__main__":
    seed_admin()
