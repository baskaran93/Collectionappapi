-- =============================================================
-- Migration: Customer (party) PIN self-service login
-- Run this once against the existing Supabase database.
-- Safe to re-run: every step is idempotent.
--
-- Supersedes an earlier OTP-based approach (SMS delivery required DLT
-- registration, which wasn't feasible short-term) — drops that unused table.
--
-- Also requires a JWT_SECRET env var (any long random string) for signing
-- customer session tokens.
-- =============================================================

ALTER TABLE "PartyDetails"
    ADD COLUMN IF NOT EXISTS "PinHash" VARCHAR(255),
    ADD COLUMN IF NOT EXISTS "PinFailedAttempts" INTEGER DEFAULT 0,
    ADD COLUMN IF NOT EXISTS "PinLockedUntil" TIMESTAMP;

DROP TABLE IF EXISTS "OtpRequest";
