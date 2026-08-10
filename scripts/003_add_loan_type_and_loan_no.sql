-- =============================================================
-- Migration: Loan Types + auto-generated Loan Numbers
-- Run this once against the existing Supabase database.
-- Safe to re-run: every step is idempotent.
-- =============================================================

-- -------------------------------------------------------------
-- LoanTypeDetails
-- Master list of loan categories (e.g. Personal, Business, Gold).
-- -------------------------------------------------------------
CREATE TABLE IF NOT EXISTS "LoanTypeDetails" (
    "Id"          SERIAL          PRIMARY KEY,
    "TypeName"    VARCHAR(100)    NOT NULL UNIQUE,
    "Description" VARCHAR(500)
);

CREATE INDEX IF NOT EXISTS idx_loan_type_name ON "LoanTypeDetails" ("TypeName");


-- -------------------------------------------------------------
-- LoanDetails.LoanTypeId
-- Nullable so existing loans aren't broken; the API requires it
-- for newly created loans going forward.
-- -------------------------------------------------------------
ALTER TABLE "LoanDetails"
    ADD COLUMN IF NOT EXISTS "LoanTypeId" INTEGER REFERENCES "LoanTypeDetails" ("Id");

CREATE INDEX IF NOT EXISTS idx_loan_type ON "LoanDetails" ("LoanTypeId");


-- -------------------------------------------------------------
-- LoanDetails.LoanNo
-- Auto-generated, unique loan number in the format
-- <FinancialYear>/<Month>/<Sequence>, e.g. 2526/08/0001.
-- Financial year runs April-March. Sequence resets every month.
-- -------------------------------------------------------------
ALTER TABLE "LoanDetails"
    ADD COLUMN IF NOT EXISTS "LoanNo" VARCHAR(20);

-- Backfill existing rows in Id order so numbering is deterministic.
WITH computed AS (
    SELECT
        "Id",
        CASE WHEN EXTRACT(MONTH FROM "LoanStartDate") >= 4
             THEN EXTRACT(YEAR FROM "LoanStartDate")::int
             ELSE EXTRACT(YEAR FROM "LoanStartDate")::int - 1
        END AS fy_start,
        TO_CHAR("LoanStartDate", 'MM') AS mm,
        ROW_NUMBER() OVER (
            PARTITION BY
                CASE WHEN EXTRACT(MONTH FROM "LoanStartDate") >= 4
                     THEN EXTRACT(YEAR FROM "LoanStartDate")::int
                     ELSE EXTRACT(YEAR FROM "LoanStartDate")::int - 1
                END,
                TO_CHAR("LoanStartDate", 'MM')
            ORDER BY "Id"
        ) AS seq
    FROM "LoanDetails"
    WHERE "LoanNo" IS NULL
)
UPDATE "LoanDetails" l
SET "LoanNo" = LPAD((c.fy_start % 100)::text, 2, '0')
            || LPAD(((c.fy_start + 1) % 100)::text, 2, '0')
            || '/' || c.mm || '/' || LPAD(c.seq::text, 4, '0')
FROM computed c
WHERE l."Id" = c."Id";

-- Now that every row has a value, enforce NOT NULL + UNIQUE.
ALTER TABLE "LoanDetails" ALTER COLUMN "LoanNo" SET NOT NULL;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'uq_loan_no'
    ) THEN
        ALTER TABLE "LoanDetails" ADD CONSTRAINT uq_loan_no UNIQUE ("LoanNo");
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS idx_loan_no ON "LoanDetails" ("LoanNo");
