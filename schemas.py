from pydantic import BaseModel
from typing import List, Optional
from datetime import date

# Login Schemas
class LoginBase(BaseModel):
    Username: str

class LoginCreate(LoginBase):
    Password: str

class LoginResponse(LoginBase):
    Id: int
    Role: str

    class Config:
        from_attributes = True

class ChangePasswordRequest(BaseModel):
    Username: str
    OldPassword: str
    NewPassword: str

class UserCreate(BaseModel):
    Username: str
    Password: str
    Role: Optional[str] = "User"

class UserUpdate(BaseModel):
    Username: str
    Role: str
    Password: Optional[str] = None

class UserResponse(BaseModel):
    Id: int
    Username: str
    Role: str

    class Config:
        from_attributes = True

# Party Schemas
class PartyBase(BaseModel):
    PartyName: str
    ContactPerson: Optional[str] = None
    Phone: str
    Email: Optional[str] = None
    Address: Optional[str] = None
    GstNumber: Optional[str] = None
    Balance: Optional[float] = 0.0
    LastPayment: Optional[date] = None
    ProfilePhotoUrl: Optional[str] = None

class PartyCreate(PartyBase):
    pass

class PartyDocumentResponse(BaseModel):
    Id: int
    PartyId: int
    DocumentType: Optional[str] = None
    FileName: str
    FileUrl: str
    UploadedAt: Optional[date] = None

    class Config:
        from_attributes = True

class PartyResponse(PartyBase):
    Id: int
    HasPin: bool = False
    Documents: List[PartyDocumentResponse] = []

    class Config:
        from_attributes = True

# Customer (Party) Self-Service Auth Schemas
# Staff sets/resets a party's login PIN from the party screen.
class SetPartyPinPayload(BaseModel):
    Pin: str

class CustomerLoginPayload(BaseModel):
    Phone: str
    Pin: str

class ChangePinPayload(BaseModel):
    OldPin: str
    NewPin: str

class CustomerAuthResponse(BaseModel):
    Token: str
    PartyId: int
    PartyName: str
    Phone: str

# Loan Type Schemas
class LoanTypeBase(BaseModel):
    TypeName: str
    Description: Optional[str] = None

class LoanTypeCreate(LoanTypeBase):
    pass

class LoanTypeResponse(LoanTypeBase):
    Id: int

    class Config:
        from_attributes = True

# Loan Schemas
class LoanBase(BaseModel):
    PartyId: int
    LoanTypeId: Optional[int] = None
    LoanAmount: float
    LoanStartDate: date
    NoOfInstallments: int
    InstallmentAmount: float
    InstallPeriod: str  # "day", "week", "month"
    InstallmentDate: Optional[int] = None   # day-of-month (1-31) or day offset
    LoanCloseDate: Optional[date] = None
    Status: Optional[str] = "Active"
    Notes: Optional[str] = None

class LoanCreate(LoanBase):
    LoanTypeId: int  # required when creating a new loan

class LoanResponse(LoanBase):
    Id: int
    LoanNo: str

    class Config:
        from_attributes = True

class LoanListItem(BaseModel):
    Id: int
    LoanNo: str
    PartyId: int
    PartyName: Optional[str] = None
    LoanTypeId: Optional[int] = None
    LoanTypeName: Optional[str] = None
    LoanAmount: float
    LoanStartDate: date
    NoOfInstallments: int
    InstallmentAmount: float
    InstallPeriod: str
    InstallmentDate: Optional[int] = None
    LoanCloseDate: Optional[date] = None
    Status: Optional[str] = None

    class Config:
        from_attributes = True

# Collection Schemas
class CollectionBase(BaseModel):
    LoanId: int
    PartyId: int
    CollectionDate: date
    Amount: float
    PaymentMode: str
    ReferenceNo: Optional[str] = None
    Status: Optional[str] = "Received"
    Notes: Optional[str] = None

class CollectionCreate(CollectionBase):
    pass

class CollectionResponse(CollectionBase):
    Id: int

    class Config:
        from_attributes = True

class CollectionListItem(BaseModel):
    Id: int
    LoanId: int
    PartyId: int
    PartyName: Optional[str] = None
    LoanAmount: Optional[float] = None
    CollectionDate: date
    Amount: float
    PaymentMode: str
    ReferenceNo: Optional[str] = None
    Status: Optional[str] = None
    Notes: Optional[str] = None

    class Config:
        from_attributes = True

