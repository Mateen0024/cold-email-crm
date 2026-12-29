"""Settings from environment variables (uvicorn --env-file .env loads the file; never commit it)."""
from __future__ import annotations

import os
from dataclasses import dataclass


def _bool(v: str | None, default: bool = False) -> bool:
    return default if v is None else v.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_security: str = "starttls"          # starttls | ssl
    from_name: str = ""
    from_email: str = ""
    postal_address: str = ""
    send_enabled: bool = False               # safety switch: False = write .eml files to the outbox only
    outbox_dir: str = "outbox"
    daily_send_cap: int = 30
    llm_provider: str = "ollama"
    llm_model: str = "llama3.1"
    database_url: str = "sqlite:///coldcrm.db"

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> Settings:
        e = os.environ if env is None else env
        return cls(
            smtp_host=e.get("SMTP_HOST", ""),
            smtp_port=int(e.get("SMTP_PORT", "587")),
            smtp_user=e.get("SMTP_USER", ""),
            smtp_password=e.get("SMTP_PASSWORD", ""),
            smtp_security=e.get("SMTP_SECURITY", "starttls").split("#")[0].strip(),
            from_name=e.get("FROM_NAME", ""),
            from_email=e.get("FROM_EMAIL", ""),
            postal_address=e.get("POSTAL_ADDRESS", ""),
            send_enabled=_bool(e.get("SEND_ENABLED"), False),
            outbox_dir=e.get("OUTBOX_DIR", "outbox"),
            daily_send_cap=int(e.get("DAILY_SEND_CAP", "30")),
            llm_provider=e.get("LLM_PROVIDER", "ollama"),
            llm_model=e.get("LLM_MODEL", "llama3.1"),
            database_url=e.get("DATABASE_URL", "sqlite:///coldcrm.db"),
        )

    def __repr__(self) -> str:                # never print the password
        return f"Settings(smtp_host={self.smtp_host!r}, from_email={self.from_email!r}, send_enabled={self.send_enabled})"
