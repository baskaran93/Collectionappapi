from sqlalchemy import func
from sqlalchemy.orm import Session
import models
import schemas
from typing import List
from decimal import Decimal
from datetime import date, datetime, timedelta
from security import hash_password, verify_password


class HasDependentRecordsError(Exception):
    """Raised when a delete is blocked because dependent rows still reference it."""
    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


# Authentication
def get_user_by_username(db: Session, username: str):
    return db.query(models.Login).filter(models.Login.Username == username).first()

def authenticate_user(db: Session, username: str, password: str):
    db_user = get_user_by_username(db, username)
    if not db_user or not verify_password(password, db_user.PasswordHash):
        return None
    return db_user

def change_password(db: Session, username: str, old_password: str, new_password: str):
    db_user = get_user_by_username(db, username)
    if not db_user or not verify_password(old_password, db_user.PasswordHash):
        return None
    db_user.PasswordHash = hash_password(new_password)
    db.commit()
    db.refresh(db_user)
    return db_user

# User Management
def get_users(db: Session):
    return db.query(models.Login).order_by(models.Login.Id).all()

def get_user(db: Session, user_id: int):
    return db.query(models.Login).filter(models.Login.Id == user_id).first()

def create_user(db: Session, user: schemas.UserCreate):
    db_user = models.Login(
        Username=user.Username,
        PasswordHash=hash_password(user.Password),
        Role=user.Role,
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

def update_user(db: Session, user_id: int, user: schemas.UserUpdate):
    db_user = db.query(models.Login).filter(models.Login.Id == user_id).first()
    if db_user:
        db_user.Username = user.Username
        db_user.Role = user.Role
        if user.Password:
            db_user.PasswordHash = hash_password(user.Password)
        db.commit()
        db.refresh(db_user)
    return db_user

# Party Management
def get_parties(db: Session, skip: int = 0, limit: int = 100) -> List[models.PartyDetails]:
    return db.query(models.PartyDetails).order_by(models.PartyDetails.Id).offset(skip).limit(limit).all()

def get_party(db: Session, party_id: int):
    return db.query(models.PartyDetails).filter(models.PartyDetails.Id == party_id).first()

def get_party_by_phone(db: Session, phone: str):
    # Party.Phone is free-typed (may include spaces/+91/etc), so compare on digits only.
    return (
        db.query(models.PartyDetails)
        .filter(func.regexp_replace(models.PartyDetails.Phone, '[^0-9]', '', 'g') == phone)
        .first()
    )

def create_party(db: Session, party: schemas.PartyCreate):
    db_party = models.PartyDetails(**party.model_dump())
    db.add(db_party)
    db.commit()
    db.refresh(db_party)
    return db_party

def update_party(db: Session, party_id: int, party: schemas.PartyCreate):
    db_party = db.query(models.PartyDetails).filter(models.PartyDetails.Id == party_id).first()
    if db_party:
        for key, value in party.model_dump(exclude_unset=True).items():
            setattr(db_party, key, value)
        db.commit()
        db.refresh(db_party)
    return db_party

def set_party_photo(db: Session, party_id: int, url: str | None):
    db_party = db.query(models.PartyDetails).filter(models.PartyDetails.Id == party_id).first()
    if db_party:
        db_party.ProfilePhotoUrl = url
        db.commit()
        db.refresh(db_party)
    return db_party

def get_party_documents(db: Session, party_id: int) -> List[models.PartyDocumentDetails]:
    return (
        db.query(models.PartyDocumentDetails)
        .filter(models.PartyDocumentDetails.PartyId == party_id)
        .order_by(models.PartyDocumentDetails.Id)
        .all()
    )

def get_party_document(db: Session, document_id: int):
    return db.query(models.PartyDocumentDetails).filter(models.PartyDocumentDetails.Id == document_id).first()

def create_party_document(db: Session, party_id: int, document_type: str | None, file_name: str, file_url: str, storage_path: str):
    db_doc = models.PartyDocumentDetails(
        PartyId=party_id,
        DocumentType=document_type,
        FileName=file_name,
        FileUrl=file_url,
        StoragePath=storage_path,
        UploadedAt=date.today(),
    )
    db.add(db_doc)
    db.commit()
    db.refresh(db_doc)
    return db_doc

def delete_party_document(db: Session, document_id: int):
    db_doc = get_party_document(db, document_id)
    if db_doc:
        db.delete(db_doc)
        db.commit()
    return db_doc

def delete_party(db: Session, party_id: int):
    db_party = db.query(models.PartyDetails).filter(models.PartyDetails.Id == party_id).first()
    if db_party:
        loan_count = db.query(models.LoanDetails).filter(models.LoanDetails.PartyId == party_id).count()
        if loan_count > 0:
            raise HasDependentRecordsError(
                f"This party has {loan_count} loan{'s' if loan_count != 1 else ''} on record and cannot be deleted. "
                "Please delete or reassign those loans first."
            )
        db.delete(db_party)
        db.commit()
    return db_party

# Customer (Party) PIN Login
# Staff sets/resets a party's PIN from the party screen; the party then logs
# in themselves with phone + PIN. Failed attempts are rate-limited per party.
PIN_MAX_ATTEMPTS = 5
PIN_LOCKOUT_MINUTES = 15

def set_party_pin(db: Session, party_id: int, pin: str):
    db_party = get_party(db, party_id)
    if db_party:
        db_party.PinHash = hash_password(pin)
        db_party.PinFailedAttempts = 0
        db_party.PinLockedUntil = None
        db.commit()
        db.refresh(db_party)
    return db_party

def authenticate_party(db: Session, phone: str, pin: str):
    """Returns (party, error_message). party is None when auth fails."""
    db_party = get_party_by_phone(db, phone)
    if db_party is None or not db_party.PinHash:
        return None, "No account found for this mobile number, or a PIN hasn't been set yet. Contact your loan officer."
    if db_party.PinLockedUntil and db_party.PinLockedUntil > datetime.utcnow():
        return None, "Too many incorrect attempts. Please try again later."
    if verify_password(pin, db_party.PinHash):
        db_party.PinFailedAttempts = 0
        db_party.PinLockedUntil = None
        db.commit()
        return db_party, None
    db_party.PinFailedAttempts = (db_party.PinFailedAttempts or 0) + 1
    if db_party.PinFailedAttempts >= PIN_MAX_ATTEMPTS:
        db_party.PinLockedUntil = datetime.utcnow() + timedelta(minutes=PIN_LOCKOUT_MINUTES)
    db.commit()
    return None, "Invalid mobile number or PIN."

def change_party_pin(db: Session, party_id: int, old_pin: str, new_pin: str) -> bool:
    db_party = get_party(db, party_id)
    if db_party is None or not db_party.PinHash:
        return False
    if not verify_password(old_pin, db_party.PinHash):
        return False
    db_party.PinHash = hash_password(new_pin)
    db.commit()
    return True

# Loan Type Management
def get_loan_types(db: Session):
    return db.query(models.LoanTypeDetails).order_by(models.LoanTypeDetails.TypeName).all()

def get_loan_type(db: Session, loan_type_id: int):
    return db.query(models.LoanTypeDetails).filter(models.LoanTypeDetails.Id == loan_type_id).first()

def create_loan_type(db: Session, loan_type: schemas.LoanTypeCreate):
    db_loan_type = models.LoanTypeDetails(**loan_type.model_dump())
    db.add(db_loan_type)
    db.commit()
    db.refresh(db_loan_type)
    return db_loan_type

def update_loan_type(db: Session, loan_type_id: int, loan_type: schemas.LoanTypeCreate):
    db_loan_type = db.query(models.LoanTypeDetails).filter(models.LoanTypeDetails.Id == loan_type_id).first()
    if db_loan_type:
        for key, value in loan_type.model_dump(exclude_unset=True).items():
            setattr(db_loan_type, key, value)
        db.commit()
        db.refresh(db_loan_type)
    return db_loan_type

def delete_loan_type(db: Session, loan_type_id: int):
    db_loan_type = db.query(models.LoanTypeDetails).filter(models.LoanTypeDetails.Id == loan_type_id).first()
    if db_loan_type:
        loan_count = db.query(models.LoanDetails).filter(models.LoanDetails.LoanTypeId == loan_type_id).count()
        if loan_count > 0:
            raise HasDependentRecordsError(
                f"This loan type is used by {loan_count} loan{'s' if loan_count != 1 else ''} and cannot be deleted."
            )
        db.delete(db_loan_type)
        db.commit()
    return db_loan_type

# Loan Management
def _financial_year_code(loan_date: date) -> str:
    """April-March Indian financial year, e.g. 2025-08-15 -> '2526'."""
    start_year = loan_date.year if loan_date.month >= 4 else loan_date.year - 1
    return f"{start_year % 100:02d}{(start_year + 1) % 100:02d}"

def generate_loan_no(db: Session, loan_start_date: date) -> str:
    fy = _financial_year_code(loan_start_date)
    mm = f"{loan_start_date.month:02d}"
    prefix = f"{fy}/{mm}/"
    existing = (
        db.query(models.LoanDetails.LoanNo)
        .filter(models.LoanDetails.LoanNo.like(f"{prefix}%"))
        .all()
    )
    max_seq = 0
    for (loan_no,) in existing:
        try:
            seq = int(loan_no.rsplit("/", 1)[-1])
            max_seq = max(max_seq, seq)
        except (ValueError, IndexError):
            continue
    return f"{prefix}{max_seq + 1:04d}"

def get_loans(db: Session, party_id: int = None, skip: int = 0, limit: int = 100):
    query = (
        db.query(models.LoanDetails, models.PartyDetails.PartyName, models.LoanTypeDetails.TypeName)
        .join(models.PartyDetails, models.LoanDetails.PartyId == models.PartyDetails.Id)
        .outerjoin(models.LoanTypeDetails, models.LoanDetails.LoanTypeId == models.LoanTypeDetails.Id)
    )
    if party_id is not None:
        query = query.filter(models.LoanDetails.PartyId == party_id)

    loans = (
        query.order_by(models.LoanDetails.Id)
        .offset(skip)
        .limit(limit)
        .all()
    )
    result = []
    for loan, party_name, loan_type_name in loans:
        item = {
            "Id": loan.Id,
            "LoanNo": loan.LoanNo,
            "PartyId": loan.PartyId,
            "PartyName": party_name,
            "LoanTypeId": loan.LoanTypeId,
            "LoanTypeName": loan_type_name,
            "LoanAmount": float(loan.LoanAmount),
            "LoanStartDate": loan.LoanStartDate,
            "NoOfInstallments": loan.NoOfInstallments,
            "InstallmentAmount": float(loan.InstallmentAmount),
            "InstallPeriod": loan.InstallPeriod,
            "InstallmentDate": loan.InstallmentDate,
            "LoanCloseDate": loan.LoanCloseDate,
            "Status": loan.Status,
        }
        result.append(item)
    return result

def get_loan(db: Session, loan_id: int):
    return db.query(models.LoanDetails).filter(models.LoanDetails.Id == loan_id).first()

def create_loan(db: Session, loan: schemas.LoanCreate):
    loan_no = generate_loan_no(db, loan.LoanStartDate)
    db_loan = models.LoanDetails(**loan.model_dump(), LoanNo=loan_no)
    db.add(db_loan)
    db_party = db.query(models.PartyDetails).filter(models.PartyDetails.Id == loan.PartyId).first()
    if db_party:
        if db_party.Balance is None:
            db_party.Balance = Decimal(0)
        db_party.Balance += Decimal(loan.LoanAmount)
    db.commit()
    db.refresh(db_loan)
    return db_loan

def update_loan(db: Session, loan_id: int, loan: schemas.LoanCreate):
    db_loan = db.query(models.LoanDetails).filter(models.LoanDetails.Id == loan_id).first()
    if db_loan:
        old_amount = db_loan.LoanAmount
        for key, value in loan.model_dump(exclude_unset=True).items():
            setattr(db_loan, key, value)
        diff = Decimal(loan.LoanAmount) - old_amount
        if diff != 0:
            db_party = db.query(models.PartyDetails).filter(models.PartyDetails.Id == db_loan.PartyId).first()
            if db_party:
                if db_party.Balance is None:
                    db_party.Balance = Decimal(0)
                db_party.Balance += diff
        db.commit()
        db.refresh(db_loan)
    return db_loan

def delete_loan(db: Session, loan_id: int):
    db_loan = db.query(models.LoanDetails).filter(models.LoanDetails.Id == loan_id).first()
    if db_loan:
        collection_count = db.query(models.CollectionDetails).filter(models.CollectionDetails.LoanId == loan_id).count()
        if collection_count > 0:
            raise HasDependentRecordsError(
                f"This loan has {collection_count} collection{'s' if collection_count != 1 else ''} recorded against it "
                "and cannot be deleted while it's in progress. Please delete those collection entries first, "
                "or close the loan instead of deleting it."
            )
        db_party = db.query(models.PartyDetails).filter(models.PartyDetails.Id == db_loan.PartyId).first()
        if db_party and db_party.Balance is not None:
            db_party.Balance -= db_loan.LoanAmount
        db.delete(db_loan)
        db.commit()
    return db_loan

# Collection Management
def get_collections(db: Session, party_id: int = None, loan_id: int = None, skip: int = 0, limit: int = 100):
    query = (
        db.query(models.CollectionDetails, models.PartyDetails.PartyName, models.LoanDetails.LoanAmount)
        .join(models.PartyDetails, models.CollectionDetails.PartyId == models.PartyDetails.Id)
        .join(models.LoanDetails, models.CollectionDetails.LoanId == models.LoanDetails.Id)
    )
    if party_id is not None:
        query = query.filter(models.CollectionDetails.PartyId == party_id)
    if loan_id is not None:
        query = query.filter(models.CollectionDetails.LoanId == loan_id)
    collections = (
        query.order_by(models.CollectionDetails.Id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    result = []
    for col, party_name, loan_amount in collections:
        item = {
            "Id": col.Id,
            "LoanId": col.LoanId,
            "PartyId": col.PartyId,
            "PartyName": party_name,
            "LoanAmount": float(loan_amount) if loan_amount else 0.0,
            "CollectionDate": col.CollectionDate,
            "Amount": float(col.Amount),
            "PaymentMode": col.PaymentMode,
            "ReferenceNo": col.ReferenceNo,
            "Status": col.Status,
            "Notes": col.Notes,
        }
        result.append(item)
    return result

def get_collection(db: Session, collection_id: int):
    return db.query(models.CollectionDetails).filter(models.CollectionDetails.Id == collection_id).first()

def create_collection(db: Session, collection: schemas.CollectionCreate):
    db_col = models.CollectionDetails(**collection.model_dump())
    db.add(db_col)
    
    # Adjust Party Balance and update LastPayment
    db_party = db.query(models.PartyDetails).filter(models.PartyDetails.Id == collection.PartyId).first()
    if db_party:
        if db_party.Balance is None:
            db_party.Balance = Decimal(0.0)
        db_party.Balance -= Decimal(collection.Amount)
        db_party.LastPayment = collection.CollectionDate
        
    db.commit()
    db.refresh(db_col)
    return db_col

def update_collection(db: Session, collection_id: int, collection: schemas.CollectionCreate):
    db_col = db.query(models.CollectionDetails).filter(models.CollectionDetails.Id == collection_id).first()
    if db_col:
        # Calculate amount difference to adjust balance
        diff = Decimal(collection.Amount) - db_col.Amount
        
        for key, value in collection.model_dump(exclude_unset=True).items():
            setattr(db_col, key, value)
            
        # Adjust Party Balance
        db_party = db.query(models.PartyDetails).filter(models.PartyDetails.Id == collection.PartyId).first()
        if db_party:
            if db_party.Balance is None:
                db_party.Balance = Decimal(0.0)
            db_party.Balance -= diff
            db_party.LastPayment = collection.CollectionDate
            
        db.commit()
        db.refresh(db_col)
    return db_col

def delete_collection(db: Session, collection_id: int):
    db_col = db.query(models.CollectionDetails).filter(models.CollectionDetails.Id == collection_id).first()
    if db_col:
        # Restore Party Balance
        db_party = db.query(models.PartyDetails).filter(models.PartyDetails.Id == db_col.PartyId).first()
        if db_party and db_party.Balance is not None:
            db_party.Balance += db_col.Amount
            
        db.delete(db_col)
        db.commit()
    return db_col

