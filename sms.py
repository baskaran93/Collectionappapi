"""Thin client for Fast2SMS's OTP route, used for customer (party) self-service login.

Requires FAST2SMS_API_KEY env var. Uses route=otp, which sends through Fast2SMS's own
pre-approved "Your OTP is {#var#}" DLT template, so no separate template registration
is needed on our side. Free-tier wallet balance is limited; recharge for real volume.
"""
import os
import httpx

FAST2SMS_API_KEY = os.getenv("FAST2SMS_API_KEY", "")
FAST2SMS_URL = "https://www.fast2sms.com/dev/bulkV2"


class SmsError(Exception):
    pass


def is_configured() -> bool:
    return bool(FAST2SMS_API_KEY)


def send_otp_sms(phone: str, otp: str) -> None:
    if not FAST2SMS_API_KEY:
        raise SmsError("SMS sending is not configured on the server (missing FAST2SMS_API_KEY).")
    params = {
        "authorization": FAST2SMS_API_KEY,
        "route": "otp",
        "variables_values": otp,
        "numbers": phone,
    }
    try:
        resp = httpx.get(FAST2SMS_URL, params=params, timeout=15)
    except httpx.HTTPError as e:
        raise SmsError(f"Failed to send OTP SMS: {e}") from e
    try:
        data = resp.json()
    except ValueError:
        data = {}
    if resp.status_code != 200 or not data.get("return", False):
        raise SmsError(f"OTP SMS provider rejected the request: {data.get('message') or resp.text}")
