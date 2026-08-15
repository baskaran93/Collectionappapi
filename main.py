from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException, status, UploadFile, File, Form, Header
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from typing import List, Optional
from decimal import Decimal
import os
import uuid

import models
import schemas
import crud
import security
import sms
import storage as storage_service
from database import engine, get_db, SessionLocal

ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
ALLOWED_DOCUMENT_TYPES = ALLOWED_IMAGE_TYPES | {"application/pdf"}
MAX_UPLOAD_SIZE = 10 * 1024 * 1024  # 10MB


def _normalize_phone(phone: str) -> str:
    digits = "".join(ch for ch in phone if ch.isdigit())
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    return digits


def get_current_party_id(authorization: Optional[str] = Header(None)) -> int:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated.")
    token = authorization.split(" ", 1)[1].strip()
    try:
        return security.decode_customer_token(token)
    except security.AuthError as e:
        raise HTTPException(status_code=401, detail=str(e))


def _init_db():
    models.Base.metadata.create_all(bind=engine)


def _seed_admin():
    db = SessionLocal()
    try:
        exists = db.query(models.Login).filter(models.Login.Username == "admin").first()
        if not exists:
            db.add(models.Login(Username="admin", PasswordHash="admin123", Role="Admin"))
            db.commit()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        _init_db()
        _seed_admin()
    except Exception as e:
        print(f"[startup] DB init failed: {e}")
    yield


app = FastAPI(title="Collection ERP API", lifespan=lifespan)

_raw_origins = os.getenv("ALLOWED_ORIGINS", "*")
_allow_all = _raw_origins.strip() == "*"
allowed_origins = ["*"] if _allow_all else [o.strip() for o in _raw_origins.split(",")]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=not _allow_all,  # credentials cannot be used with wildcard origin
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def read_root():
    return {"message": "Welcome to Collection ERP API"}


# --- Auth Routes ---
@app.post("/api/auth/login", response_model=schemas.LoginResponse)
def login(user: schemas.LoginCreate, db: Session = Depends(get_db)):
    db_user = crud.authenticate_user(db, username=user.Username, password=user.Password)
    if not db_user:
        raise HTTPException(status_code=400, detail="Invalid username or password")
    return db_user

@app.post("/api/auth/change-password", response_model=schemas.LoginResponse)
def change_password(payload: schemas.ChangePasswordRequest, db: Session = Depends(get_db)):
    if len(payload.NewPassword) < 6:
        raise HTTPException(status_code=400, detail="New password must be at least 6 characters.")
    db_user = crud.change_password(db, username=payload.Username, old_password=payload.OldPassword, new_password=payload.NewPassword)
    if not db_user:
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    return db_user

# --- User Management Routes ---
@app.get("/api/users", response_model=List[schemas.UserResponse])
def read_users(db: Session = Depends(get_db)):
    return crud.get_users(db)

@app.post("/api/users", response_model=schemas.UserResponse)
def create_user(user: schemas.UserCreate, db: Session = Depends(get_db)):
    if len(user.Password) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters.")
    if crud.get_user_by_username(db, username=user.Username):
        raise HTTPException(status_code=400, detail="Username already exists.")
    try:
        return crud.create_user(db, user=user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="Username already exists.")

@app.get("/api/users/{user_id}", response_model=schemas.UserResponse)
def read_user(user_id: int, db: Session = Depends(get_db)):
    db_user = crud.get_user(db, user_id=user_id)
    if not db_user:
        raise HTTPException(status_code=404, detail="User not found.")
    return db_user

@app.put("/api/users/{user_id}", response_model=schemas.UserResponse)
def update_user(user_id: int, user: schemas.UserUpdate, db: Session = Depends(get_db)):
    if user.Password and len(user.Password) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters.")
    existing = crud.get_user_by_username(db, username=user.Username)
    if existing and existing.Id != user_id:
        raise HTTPException(status_code=400, detail="Username already exists.")
    try:
        db_user = crud.update_user(db, user_id=user_id, user=user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="Username already exists.")
    if not db_user:
        raise HTTPException(status_code=404, detail="User not found.")
    return db_user

# --- Party Routes ---
@app.get("/api/parties", response_model=List[schemas.PartyResponse])
def read_parties(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.get_parties(db, skip=skip, limit=limit)

@app.get("/api/parties/{party_id}", response_model=schemas.PartyResponse)
def read_party(party_id: int, db: Session = Depends(get_db)):
    db_party = crud.get_party(db, party_id=party_id)
    if db_party is None:
        raise HTTPException(status_code=404, detail="Party not found")
    return db_party

@app.post("/api/parties", response_model=schemas.PartyResponse)
def create_party(party: schemas.PartyCreate, db: Session = Depends(get_db)):
    return crud.create_party(db=db, party=party)

@app.put("/api/parties/{party_id}", response_model=schemas.PartyResponse)
def update_party(party_id: int, party: schemas.PartyCreate, db: Session = Depends(get_db)):
    db_party = crud.update_party(db, party_id=party_id, party=party)
    if db_party is None:
        raise HTTPException(status_code=404, detail="Party not found")
    return db_party

@app.delete("/api/parties/{party_id}")
def delete_party(party_id: int, db: Session = Depends(get_db)):
    try:
        db_party = crud.delete_party(db, party_id=party_id)
    except crud.HasDependentRecordsError as e:
        raise HTTPException(status_code=400, detail=e.message)
    if db_party is None:
        raise HTTPException(status_code=404, detail="Party not found")
    return {"ok": True}


# --- Party Photo & Documents Routes ---
@app.post("/api/parties/{party_id}/photo", response_model=schemas.PartyResponse)
async def upload_party_photo(party_id: int, file: UploadFile = File(...), db: Session = Depends(get_db)):
    db_party = crud.get_party(db, party_id=party_id)
    if db_party is None:
        raise HTTPException(status_code=404, detail="Party not found")
    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(status_code=400, detail="Only JPEG, PNG, or WEBP images are allowed.")
    content = await file.read()
    if len(content) > MAX_UPLOAD_SIZE:
        raise HTTPException(status_code=400, detail="Image must be smaller than 10MB.")
    ext = os.path.splitext(file.filename or "")[1] or ".jpg"
    storage_path = f"parties/{party_id}/photo{ext}"
    try:
        url = storage_service.upload_file(storage_path, content, file.content_type)
    except storage_service.StorageError as e:
        raise HTTPException(status_code=502, detail=str(e))
    return crud.set_party_photo(db, party_id, url)

@app.delete("/api/parties/{party_id}/photo", response_model=schemas.PartyResponse)
def delete_party_photo(party_id: int, db: Session = Depends(get_db)):
    db_party = crud.get_party(db, party_id=party_id)
    if db_party is None:
        raise HTTPException(status_code=404, detail="Party not found")
    return crud.set_party_photo(db, party_id, None)

@app.get("/api/parties/{party_id}/documents", response_model=List[schemas.PartyDocumentResponse])
def read_party_documents(party_id: int, db: Session = Depends(get_db)):
    return crud.get_party_documents(db, party_id)

@app.post("/api/parties/{party_id}/documents", response_model=schemas.PartyDocumentResponse)
async def upload_party_document(
    party_id: int,
    file: UploadFile = File(...),
    document_type: Optional[str] = Form(None),
    db: Session = Depends(get_db),
):
    db_party = crud.get_party(db, party_id=party_id)
    if db_party is None:
        raise HTTPException(status_code=404, detail="Party not found")
    if file.content_type not in ALLOWED_DOCUMENT_TYPES:
        raise HTTPException(status_code=400, detail="Only JPEG, PNG, WEBP, or PDF files are allowed.")
    content = await file.read()
    if len(content) > MAX_UPLOAD_SIZE:
        raise HTTPException(status_code=400, detail="File must be smaller than 10MB.")
    ext = os.path.splitext(file.filename or "")[1]
    storage_path = f"parties/{party_id}/documents/{uuid.uuid4().hex}{ext}"
    try:
        url = storage_service.upload_file(storage_path, content, file.content_type)
    except storage_service.StorageError as e:
        raise HTTPException(status_code=502, detail=str(e))
    return crud.create_party_document(
        db, party_id, document_type, file.filename or "document", url, storage_path
    )

@app.delete("/api/parties/{party_id}/documents/{document_id}")
def delete_party_document(party_id: int, document_id: int, db: Session = Depends(get_db)):
    db_doc = crud.get_party_document(db, document_id)
    if db_doc is None or db_doc.PartyId != party_id:
        raise HTTPException(status_code=404, detail="Document not found")
    try:
        storage_service.delete_file(db_doc.StoragePath)
    except storage_service.StorageError:
        pass
    crud.delete_party_document(db, document_id)
    return {"ok": True}


# --- Customer (Party) Self-Service Auth Routes ---
# Login for borrowers: mobile number + OTP (sent via SMS), scoped strictly to
# their own PartyId via a signed token (see get_current_party_id above).
@app.post("/api/customer-auth/request-otp")
def request_otp(payload: schemas.RequestOtpPayload, db: Session = Depends(get_db)):
    phone = _normalize_phone(payload.Phone)
    if len(phone) != 10:
        raise HTTPException(status_code=400, detail="Enter a valid 10-digit mobile number.")
    db_party = crud.get_party_by_phone(db, phone)
    if db_party is None:
        raise HTTPException(status_code=404, detail="No account found for this mobile number.")
    if crud.count_recent_otp_requests(db, phone) >= crud.OTP_REQUEST_MAX_PER_WINDOW:
        raise HTTPException(status_code=429, detail="Too many OTP requests. Please try again in a few minutes.")
    otp = crud.create_otp_request(db, phone)
    try:
        sms.send_otp_sms(phone, otp)
    except sms.SmsError as e:
        raise HTTPException(status_code=502, detail=str(e))
    return {"ok": True, "message": "OTP sent."}

@app.post("/api/customer-auth/verify-otp", response_model=schemas.CustomerAuthResponse)
def verify_otp(payload: schemas.VerifyOtpPayload, db: Session = Depends(get_db)):
    phone = _normalize_phone(payload.Phone)
    try:
        crud.verify_otp(db, phone, payload.Otp.strip())
    except crud.OtpError as e:
        raise HTTPException(status_code=400, detail=e.message)
    db_party = crud.get_party_by_phone(db, phone)
    if db_party is None:
        raise HTTPException(status_code=404, detail="No account found for this mobile number.")
    try:
        token = security.create_customer_token(db_party.Id)
    except security.AuthError as e:
        raise HTTPException(status_code=500, detail=str(e))
    return schemas.CustomerAuthResponse(
        Token=token, PartyId=db_party.Id, PartyName=db_party.PartyName, Phone=db_party.Phone
    )


# --- Customer Self-Service Data Routes ---
# All scoped to the calling party via the bearer token; no party_id is ever
# taken from the client for these routes.
@app.get("/api/customer/me", response_model=schemas.PartyResponse)
def customer_me(party_id: int = Depends(get_current_party_id), db: Session = Depends(get_db)):
    db_party = crud.get_party(db, party_id=party_id)
    if db_party is None:
        raise HTTPException(status_code=404, detail="Party not found")
    return db_party

@app.get("/api/customer/loans", response_model=List[schemas.LoanListItem])
def customer_loans(party_id: int = Depends(get_current_party_id), db: Session = Depends(get_db)):
    return crud.get_loans(db, party_id=party_id)

@app.get("/api/customer/loans/{loan_id}/collections", response_model=List[schemas.CollectionListItem])
def customer_loan_collections(
    loan_id: int, party_id: int = Depends(get_current_party_id), db: Session = Depends(get_db)
):
    db_loan = crud.get_loan(db, loan_id=loan_id)
    if db_loan is None or db_loan.PartyId != party_id:
        raise HTTPException(status_code=404, detail="Loan not found")
    return crud.get_collections(db, party_id=party_id, loan_id=loan_id, limit=1000)


# --- Loan Type Routes ---
@app.get("/api/loan-types", response_model=List[schemas.LoanTypeResponse])
def read_loan_types(db: Session = Depends(get_db)):
    return crud.get_loan_types(db)

@app.get("/api/loan-types/{loan_type_id}", response_model=schemas.LoanTypeResponse)
def read_loan_type(loan_type_id: int, db: Session = Depends(get_db)):
    db_loan_type = crud.get_loan_type(db, loan_type_id=loan_type_id)
    if db_loan_type is None:
        raise HTTPException(status_code=404, detail="Loan type not found")
    return db_loan_type

@app.post("/api/loan-types", response_model=schemas.LoanTypeResponse)
def create_loan_type(loan_type: schemas.LoanTypeCreate, db: Session = Depends(get_db)):
    try:
        return crud.create_loan_type(db=db, loan_type=loan_type)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="A loan type with this name already exists.")

@app.put("/api/loan-types/{loan_type_id}", response_model=schemas.LoanTypeResponse)
def update_loan_type(loan_type_id: int, loan_type: schemas.LoanTypeCreate, db: Session = Depends(get_db)):
    try:
        db_loan_type = crud.update_loan_type(db, loan_type_id=loan_type_id, loan_type=loan_type)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="A loan type with this name already exists.")
    if db_loan_type is None:
        raise HTTPException(status_code=404, detail="Loan type not found")
    return db_loan_type

@app.delete("/api/loan-types/{loan_type_id}")
def delete_loan_type(loan_type_id: int, db: Session = Depends(get_db)):
    try:
        db_loan_type = crud.delete_loan_type(db, loan_type_id=loan_type_id)
    except crud.HasDependentRecordsError as e:
        raise HTTPException(status_code=400, detail=e.message)
    if db_loan_type is None:
        raise HTTPException(status_code=404, detail="Loan type not found")
    return {"ok": True}


# --- Loan Routes ---
@app.get("/api/parties/{party_id}/loans", response_model=List[schemas.LoanListItem])
def read_party_loans(party_id: int, db: Session = Depends(get_db)):
    return crud.get_loans(db, party_id=party_id)

@app.get("/api/loans", response_model=List[schemas.LoanListItem])
def read_loans(party_id: Optional[int] = None, skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.get_loans(db, party_id=party_id, skip=skip, limit=limit)

@app.get("/api/loans/{loan_id}", response_model=schemas.LoanResponse)
def read_loan(loan_id: int, db: Session = Depends(get_db)):
    db_loan = crud.get_loan(db, loan_id=loan_id)
    if db_loan is None:
        raise HTTPException(status_code=404, detail="Loan not found")
    return db_loan

@app.post("/api/loans", response_model=schemas.LoanResponse)
def create_loan(loan: schemas.LoanCreate, db: Session = Depends(get_db)):
    return crud.create_loan(db=db, loan=loan)

@app.put("/api/loans/{loan_id}", response_model=schemas.LoanResponse)
def update_loan(loan_id: int, loan: schemas.LoanCreate, db: Session = Depends(get_db)):
    db_loan = crud.update_loan(db, loan_id=loan_id, loan=loan)
    if db_loan is None:
        raise HTTPException(status_code=404, detail="Loan not found")
    return db_loan

@app.delete("/api/loans/{loan_id}")
def delete_loan(loan_id: int, db: Session = Depends(get_db)):
    try:
        db_loan = crud.delete_loan(db, loan_id=loan_id)
    except crud.HasDependentRecordsError as e:
        raise HTTPException(status_code=400, detail=e.message)
    if db_loan is None:
        raise HTTPException(status_code=404, detail="Loan not found")
    return {"ok": True}


# --- Collection Routes ---
@app.get("/api/collections", response_model=List[schemas.CollectionListItem])
def read_collections(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.get_collections(db, skip=skip, limit=limit)

@app.get("/api/collections/{collection_id}", response_model=schemas.CollectionResponse)
def read_collection(collection_id: int, db: Session = Depends(get_db)):
    db_col = crud.get_collection(db, collection_id=collection_id)
    if db_col is None:
        raise HTTPException(status_code=404, detail="Collection record not found")
    return db_col

@app.post("/api/collections", response_model=schemas.CollectionResponse)
def create_collection(collection: schemas.CollectionCreate, db: Session = Depends(get_db)):
    return crud.create_collection(db=db, collection=collection)

@app.put("/api/collections/{collection_id}", response_model=schemas.CollectionResponse)
def update_collection(collection_id: int, collection: schemas.CollectionCreate, db: Session = Depends(get_db)):
    db_col = crud.update_collection(db, collection_id=collection_id, collection=collection)
    if db_col is None:
        raise HTTPException(status_code=404, detail="Collection record not found")
    return db_col

@app.delete("/api/collections/{collection_id}")
def delete_collection(collection_id: int, db: Session = Depends(get_db)):
    db_col = crud.delete_collection(db, collection_id=collection_id)
    if db_col is None:
        raise HTTPException(status_code=404, detail="Collection record not found")
    return {"ok": True}
