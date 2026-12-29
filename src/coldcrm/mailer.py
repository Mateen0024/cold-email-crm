"""Sending email through the owner's own SMTP account, safely.

* SEND_ENABLED false (default): the message is written to the outbox folder as an .eml file. Nothing leaves the PC.
* Every message gets an unsubscribe line and the sender's postal address (CAN-SPAM / GDPR).
* Suppressed (unsubscribed / bounced) addresses are never sent to, and the daily cap is enforced.
"""
from __future__ import annotations

import re
import smtplib
import ssl
from dataclasses import dataclass, field
from datetime import UTC, datetime
from email.message import EmailMessage
from email.utils import formataddr, make_msgid
from pathlib import Path

from .config import Settings


class SendBlocked(Exception):
    """The message was not sent (suppressed address, daily cap reached, or missing settings)."""


@dataclass
class Mailer:
    settings: Settings
    suppressed: set[str] = field(default_factory=set)
    sent_today: int = 0

    def build(self, to: str, subject: str, body: str, unsubscribe_url: str | None = None) -> EmailMessage:
        s = self.settings
        msg = EmailMessage()
        msg["From"] = formataddr((s.from_name, s.from_email))
        msg["To"] = to
        msg["Subject"] = subject
        msg["Message-ID"] = make_msgid(domain=(s.from_email.split("@")[-1] or "localhost"))
        unsub = unsubscribe_url or f"mailto:{s.from_email}?subject=unsubscribe"
        msg["List-Unsubscribe"] = f"<{unsub}>"
        footer = f"\n\n--\n{s.postal_address}\nNot interested? Reply \"unsubscribe\" and you won't hear from me again."
        msg.set_content(body.rstrip() + footer)
        return msg

    def send(self, to: str, subject: str, body: str, unsubscribe_url: str | None = None) -> str:
        """Returns where the message went: the outbox file path, or 'smtp'."""
        addr = to.strip().lower()
        if addr in self.suppressed:
            raise SendBlocked(f"{addr} is on the suppression list")
        if self.sent_today >= self.settings.daily_send_cap:
            raise SendBlocked(f"daily cap of {self.settings.daily_send_cap} reached")
        msg = self.build(to, subject, body, unsubscribe_url)
        if not self.settings.send_enabled:
            out = Path(self.settings.outbox_dir)
            out.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")
            p = out / f"{stamp}_{re.sub(r'[^a-z0-9.+-]+', '_', addr)}.eml"
            p.write_bytes(bytes(msg))
            self.sent_today += 1
            return str(p)
        self._smtp_send(msg)
        self.sent_today += 1
        return "smtp"

    def _smtp_send(self, msg: EmailMessage) -> None:
        s = self.settings
        if not (s.smtp_host and s.smtp_user and s.smtp_password):
            raise SendBlocked("SMTP settings are missing")
        if not (s.from_email and s.postal_address):
            raise SendBlocked("FROM_EMAIL and POSTAL_ADDRESS are required before sending for real")
        ctx = ssl.create_default_context()
        if s.smtp_security == "ssl":
            with smtplib.SMTP_SSL(s.smtp_host, s.smtp_port, context=ctx, timeout=30) as c:
                c.login(s.smtp_user, s.smtp_password)
                c.send_message(msg)
        else:
            with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=30) as c:
                c.starttls(context=ctx)
                c.login(s.smtp_user, s.smtp_password)
                c.send_message(msg)
