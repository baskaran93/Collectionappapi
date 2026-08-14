-- =============================================================
-- Migration: Party profile photo + proof documents
-- Run this once against the existing Supabase database.
-- Safe to re-run: every step is idempotent.
--
-- Also requires a Supabase Storage bucket (public, name matches
-- SUPABASE_STORAGE_BUCKET env var, defaults to "party-files")
-- created separately via the Supabase dashboard/CLI.
-- =============================================================

ALTER TABLE "PartyDetails"
    ADD COLUMN IF NOT EXISTS "ProfilePhotoUrl" VARCHAR(500);

CREATE TABLE IF NOT EXISTS "PartyDocumentDetails" (
    "Id"           SERIAL          PRIMARY KEY,
    "PartyId"      INTEGER         NOT NULL REFERENCES "PartyDetails" ("Id"),
    "DocumentType" VARCHAR(50),
    "FileName"     VARCHAR(255)    NOT NULL,
    "FileUrl"      VARCHAR(500)    NOT NULL,
    "StoragePath"  VARCHAR(500)    NOT NULL,
    "UploadedAt"   DATE
);

CREATE INDEX IF NOT EXISTS idx_party_document_party ON "PartyDocumentDetails" ("PartyId");
