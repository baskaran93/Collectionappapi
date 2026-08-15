from sqlalchemy import Column, Integer, String, DECIMAL, Date, DateTime, Boolean, ForeignKey, Enum
from sqlalchemy.orm import relationship
import enum
from database import Base

class Login(Base):
    __tablename__ = "Login"

    Id = Column(Integer, primary_key=True, index=True)
    Username = Column(String(50), unique=True, index=True)
    PasswordHash = Column(String(255))
    Role = Column(String(20), default="User")

class PartyDetails(Base):
    __tablename__ = "PartyDetails"

    Id = Column(Integer, primary_key=True, index=True)
    PartyName = Column(String(100), index=True)
    ContactPerson = Column(String(100))
    Phone = Column(String(20))
    Email = Column(String(100))
    Address = Column(String(500))
    GstNumber = Column(String(50))
    Balance = Column(DECIMAL(18, 2), default=0.0)
    LastPayment = Column(Date, nullable=True)
    ProfilePhotoUrl = Column(String(500), nullable=True)

    Documents = relationship(
        "PartyDocumentDetails",
        backref="Party",
        cascade="all, delete-orphan",
        order_by="PartyDocumentDetails.Id",
    )

class PartyDocumentDetails(Base):
    __tablename__ = "PartyDocumentDetails"

    Id = Column(Integer, primary_key=True, index=True)
    PartyId = Column(Integer, ForeignKey("PartyDetails.Id"), nullable=False)
    DocumentType = Column(String(50), nullable=True)
    FileName = Column(String(255), nullable=False)
    FileUrl = Column(String(500), nullable=False)
    StoragePath = Column(String(500), nullable=False)
    UploadedAt = Column(Date, nullable=True)

class OtpRequest(Base):
    """Ephemeral OTP challenges for customer (party) self-service login."""
    __tablename__ = "OtpRequest"

    Id = Column(Integer, primary_key=True, index=True)
    Phone = Column(String(15), nullable=False, index=True)
    OtpHash = Column(String(255), nullable=False)
    ExpiresAt = Column(DateTime, nullable=False)
    Attempts = Column(Integer, default=0)
    Consumed = Column(Boolean, default=False)
    CreatedAt = Column(DateTime, nullable=False)

class InstallPeriod(str, enum.Enum):
    day = "day"
    week = "week"
    month = "month"

class LoanTypeDetails(Base):
    __tablename__ = "LoanTypeDetails"

    Id = Column(Integer, primary_key=True, index=True)
    TypeName = Column(String(100), unique=True, nullable=False, index=True)
    Description = Column(String(500), nullable=True)

class LoanDetails(Base):
    __tablename__ = "LoanDetails"

    Id = Column(Integer, primary_key=True, index=True)
    LoanNo = Column(String(20), unique=True, nullable=False, index=True)
    PartyId = Column(Integer, ForeignKey("PartyDetails.Id"), nullable=False)
    LoanTypeId = Column(Integer, ForeignKey("LoanTypeDetails.Id"), nullable=True)
    LoanAmount = Column(DECIMAL(18, 2), nullable=False)
    LoanStartDate = Column(Date, nullable=False)
    NoOfInstallments = Column(Integer, nullable=False)
    InstallmentAmount = Column(DECIMAL(18, 2), nullable=False)
    InstallPeriod = Column(String(10), nullable=False, default="month")
    InstallmentDate = Column(Integer, nullable=True)
    LoanCloseDate = Column(Date, nullable=True)
    Status = Column(String(20), default="Active")
    Notes = Column(String(500), nullable=True)

class CollectionDetails(Base):
    __tablename__ = "CollectionDetails"

    Id = Column(Integer, primary_key=True, index=True)
    LoanId = Column(Integer, ForeignKey("LoanDetails.Id"), nullable=False)
    PartyId = Column(Integer, ForeignKey("PartyDetails.Id"), nullable=False)
    CollectionDate = Column(Date, nullable=False)
    Amount = Column(DECIMAL(18, 2), nullable=False)
    PaymentMode = Column(String(20), nullable=False)
    ReferenceNo = Column(String(100), nullable=True)
    Status = Column(String(20), default="Received")
    Notes = Column(String(500), nullable=True)

