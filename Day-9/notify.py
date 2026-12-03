"""
notify.py - Gmail (owner emails) and Groq Whisper (voice notes -> text).

Gmail uses an "App Password" (free): Google Account -> Security -> 2-Step Verification ON
-> App passwords -> create one -> put it in .env as GMAIL_APP_PASSWORD.
"""

import logging
import os
import smtplib
from email.message import EmailMessage

log = logging.getLogger("kirana")


def email_configured() -> bool:
    return bool(os.getenv("GMAIL_ADDRESS") and os.getenv("GMAIL_APP_PASSWORD"))


def send_email(subject: str, body: str, to: str | None = None) -> bool:
    """Send a plain-text email from the shop's Gmail. Returns True if sent."""
    sender, password = os.getenv("GMAIL_ADDRESS"), os.getenv("GMAIL_APP_PASSWORD")
    to = to or os.getenv("OWNER_EMAIL") or sender
    if not (sender and password):
        log.info("Email not configured; skipped: %s", subject)
        return False
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, sender, to
    msg.set_content(body)
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20) as smtp:
            smtp.login(sender, password.replace(" ", ""))
            smtp.send_message(msg)
        log.info("Email sent to %s: %s", to, subject)
        return True
    except Exception as e:                      # never crash the bot because of email
        log.warning("Email failed: %s", e)
        return False


def transcribe_voice(audio: bytes, filename: str = "voice.ogg") -> str:
    """Speech-to-text with Groq's free Whisper model. Understands Telugu, Hindi and English."""
    from groq import Groq

    client = Groq()   # reads GROQ_API_KEY
    result = client.audio.transcriptions.create(
        file=(filename, audio),
        model=os.getenv("WHISPER_MODEL", "whisper-large-v3-turbo"),
    )
    return result.text.strip()
