-- =============================================================
-- Collection App — PostgreSQL Schema
-- Run this once against a fresh database.
-- Identifiers are quoted to match SQLAlchemy's PascalCase models.
-- =============================================================

-- -------------------------------------------------------------
-- Login
-- Stores app users. Currently only one admin (you).
-- PasswordHash stores plain text for now — add bcrypt later.
-- -------------------------------------------------------------
CREATE TABLE IF NOT EXISTS "Login" (
    "Id"           SERIAL          PRIMARY KEY,
    "Username"     VARCHAR(50)     NOT NULL UNIQUE,
    "PasswordHash" VARCHAR(255)    NOT NULL,
    "Role"         VARCHAR(20)     NOT NULL DEFAULT 'User'
                                   CHECK ("Role" IN ('Admin', 'User'))
);

CREATE INDEX IF NOT EXISTS idx_login_username ON "Login" ("Username");


-- -------------------------------------------------------------
-- PartyDetails
-- Represents a friend you have lent money to.
--
-- Balance    — outstanding amount owed. Maintained automatically:
--              +LoanAmount on loan create/update
--              -Amount     on collection create/update
--              Restored    on loan/collection delete
-- LastPayment — date of the most recent collection recorded.
-- -------------------------------------------------------------
CREATE TABLE IF NOT EXISTS "PartyDetails" (
    "Id"            SERIAL          PRIMARY KEY,
    "PartyName"     VARCHAR(100)    NOT NULL,
    "ContactPerson" VARCHAR(100),
    "Phone"         VARCHAR(20)     NOT NULL,
    "Email"         VARCHAR(100),
    "Address"       VARCHAR(500),
    "GstNumber"     VARCHAR(50),
    "Balance"       NUMERIC(18, 2)  NOT NULL DEFAULT 0.00,
    "LastPayment"   DATE
);

CREATE INDEX IF NOT EXISTS idx_party_name ON "PartyDetails" ("PartyName");


-- -------------------------------------------------------------
-- LoanDetails
-- Represents a single lending event to a friend.
--
-- InstallPeriod  — frequency of repayments: day / week / month
-- InstallmentDate — for monthly loans, the day-of-month (1–31)
--                   the installment is expected.
-- Status         — Active while repayments are ongoing, Closed
--                   once fully repaid.
-- -------------------------------------------------------------
CREATE TABLE IF NOT EXISTS "LoanDetails" (
    "Id"                SERIAL          PRIMARY KEY,
    "PartyId"           INTEGER         NOT NULL
                                        REFERENCES "PartyDetails" ("Id"),
    "LoanAmount"        NUMERIC(18, 2)  NOT NULL CHECK ("LoanAmount" > 0),
    "LoanStartDate"     DATE            NOT NULL,
    "NoOfInstallments"  INTEGER         NOT NULL CHECK ("NoOfInstallments" > 0),
    "InstallmentAmount" NUMERIC(18, 2)  NOT NULL CHECK ("InstallmentAmount" > 0),
    "InstallPeriod"     VARCHAR(10)     NOT NULL DEFAULT 'month'
                                        CHECK ("InstallPeriod" IN ('day', 'week', 'month')),
    "InstallmentDate"   INTEGER         CHECK ("InstallmentDate" BETWEEN 1 AND 31),
    "LoanCloseDate"     DATE,
    "Status"            VARCHAR(20)     NOT NULL DEFAULT 'Active'
                                        CHECK ("Status" IN ('Active', 'Closed')),
    "Notes"             VARCHAR(500)
);

CREATE INDEX IF NOT EXISTS idx_loan_party    ON "LoanDetails" ("PartyId");
CREATE INDEX IF NOT EXISTS idx_loan_status   ON "LoanDetails" ("Status");


-- -------------------------------------------------------------
-- CollectionDetails
-- Represents a single repayment received from a friend.
--
-- PartyId is denormalized from the loan for query convenience.
-- Recording a collection automatically adjusts PartyDetails.Balance
-- and PartyDetails.LastPayment (handled in the API layer).
--
-- PaymentMode examples: Cash, UPI, Cheque, Bank Transfer
-- Status examples:      Received, Pending, Bounced
-- -------------------------------------------------------------
CREATE TABLE IF NOT EXISTS "CollectionDetails" (
    "Id"             SERIAL          PRIMARY KEY,
    "LoanId"         INTEGER         NOT NULL
                                     REFERENCES "LoanDetails" ("Id"),
    "PartyId"        INTEGER         NOT NULL
                                     REFERENCES "PartyDetails" ("Id"),
    "CollectionDate" DATE            NOT NULL,
    "Amount"         NUMERIC(18, 2)  NOT NULL CHECK ("Amount" > 0),
    "PaymentMode"    VARCHAR(20)     NOT NULL,
    "ReferenceNo"    VARCHAR(100),
    "Status"         VARCHAR(20)     NOT NULL DEFAULT 'Received',
    "Notes"          VARCHAR(500)
);

CREATE INDEX IF NOT EXISTS idx_collection_loan   ON "CollectionDetails" ("LoanId");
CREATE INDEX IF NOT EXISTS idx_collection_party  ON "CollectionDetails" ("PartyId");
CREATE INDEX IF NOT EXISTS idx_collection_date   ON "CollectionDetails" ("CollectionDate");
