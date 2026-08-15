-- =============================================================
-- Migration: Customer (party) OTP self-service login
-- Run this once against the existing Supabase database.
-- Safe to re-run: every step is idempotent.
--
-- Also requires:
--   - JWT_SECRET env var (any long random string) for signing session tokens.
--   - FAST2SMS_API_KEY env var to actually send OTP SMS messages.
-- =============================================================

CREATE TABLE IF NOT EXISTS "OtpRequest" (
    "Id"         SERIAL       PRIMARY KEY,
    "Phone"      VARCHAR(15)  NOT NULL,
    "OtpHash"    VARCHAR(255) NOT NULL,
    "ExpiresAt"  TIMESTAMP    NOT NULL,
    "Attempts"   INTEGER      DEFAULT 0,
    "Consumed"   BOOLEAN      DEFAULT FALSE,
    "CreatedAt"  TIMESTAMP    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_otp_phone ON "OtpRequest" ("Phone");
