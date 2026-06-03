"""Configuration and authentication management for Self Code."""

import os
import json
import hashlib
import base64
import secrets
from pathlib import Path

CONFIG_DIR = Path.home() / ".selfcode"
CONFIG_FILE = CONFIG_DIR / "config.json"


def _derive_key(password: str, salt: bytes) -> bytes:
    """Derive a Fernet-compatible key from password using PBKDF2."""
    key = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 100000)
    return base64.urlsafe_b64encode(key)


def _hash_password(password: str, salt: bytes = None) -> tuple:
    """Hash password with PBKDF2. Returns (hash_hex, salt_hex)."""
    if salt is None:
        salt = secrets.token_bytes(32)
    pw_hash = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 200000)
    return pw_hash.hex(), salt.hex()


class Config:
    """Manages user configuration and credentials."""

    def __init__(self):
        self.email = ""
        self.password_hash = ""
        self.password_salt = ""
        self.api_key_encrypted = ""
        self.encryption_salt = ""
        self.model = "auto"
        self._api_key = None

    @property
    def is_configured(self) -> bool:
        return CONFIG_FILE.exists()

    def get_api_key(self) -> str:
        return self._api_key

    def save(self):
        """Save config to disk."""
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        data = {
            "email": self.email,
            "password_hash": self.password_hash,
            "password_salt": self.password_salt,
            "api_key_encrypted": self.api_key_encrypted,
            "encryption_salt": self.encryption_salt,
            "model": self.model,
        }
        with open(CONFIG_FILE, "w") as f:
            json.dump(data, f, indent=2)

    def load(self):
        """Load config from disk."""
        if not CONFIG_FILE.exists():
            return False
        with open(CONFIG_FILE, "r") as f:
            data = json.load(f)
        self.email = data.get("email", "")
        self.password_hash = data.get("password_hash", "")
        self.password_salt = data.get("password_salt", "")
        self.api_key_encrypted = data.get("api_key_encrypted", "")
        self.encryption_salt = data.get("encryption_salt", "")
        self.model = data.get("model", "auto")
        return True

    def setup(self, ui):
        """First-time setup flow."""
        from cryptography.fernet import Fernet

        ui.show_setup_header()

        # Get email
        email = ui.prompt_input("📧 Enter your email")
        while not email or "@" not in email:
            ui.show_error("Please enter a valid email address.")
            email = ui.prompt_input("📧 Enter your email")

        # Get password
        password = ui.prompt_password("🔑 Create a password")
        while not password or len(password) < 4:
            ui.show_error("Password must be at least 4 characters.")
            password = ui.prompt_password("🔑 Create a password")

        confirm = ui.prompt_password("🔑 Confirm password")
        while confirm != password:
            ui.show_error("Passwords don't match. Try again.")
            confirm = ui.prompt_password("🔑 Confirm password")

        # Get API key
        api_key = ui.prompt_password("🤖 Enter your Gemini API Key")
        while not api_key or len(api_key) < 10:
            ui.show_error("Please enter a valid Gemini API key.")
            api_key = ui.prompt_password("🤖 Enter your Gemini API Key")

        # Hash password
        pw_hash, pw_salt = _hash_password(password)

        # Encrypt API key
        enc_salt = secrets.token_bytes(32)
        fernet_key = _derive_key(password, enc_salt)
        fernet = Fernet(fernet_key)
        encrypted_key = fernet.encrypt(api_key.encode()).decode()

        # Save
        self.email = email
        self.password_hash = pw_hash
        self.password_salt = pw_salt
        self.api_key_encrypted = encrypted_key
        self.encryption_salt = enc_salt.hex()
        self._api_key = api_key
        self.save()

        ui.show_success("Setup complete! You're ready to code! 🚀")

    def login(self, ui):
        """Login flow - verify password and decrypt API key."""
        from cryptography.fernet import Fernet, InvalidToken

        self.load()
        ui.show_login_header(self.email)

        max_attempts = 3
        for attempt in range(max_attempts):
            password = ui.prompt_password("🔑 Enter your password")

            # Verify password
            salt = bytes.fromhex(self.password_salt)
            pw_hash, _ = _hash_password(password, salt)

            if pw_hash != self.password_hash:
                remaining = max_attempts - attempt - 1
                if remaining > 0:
                    ui.show_error(f"Wrong password. {remaining} attempts remaining.")
                else:
                    ui.show_error("Too many failed attempts. Exiting.")
                    raise SystemExit(1)
                continue

            # Decrypt API key
            try:
                enc_salt = bytes.fromhex(self.encryption_salt)
                fernet_key = _derive_key(password, enc_salt)
                fernet = Fernet(fernet_key)
                self._api_key = fernet.decrypt(self.api_key_encrypted.encode()).decode()
                ui.show_success("Login successful! ✅")
                return
            except InvalidToken:
                ui.show_error("Failed to decrypt API key. Config may be corrupted.")
                raise SystemExit(1)

    def reset(self):
        """Reset all configuration."""
        if CONFIG_FILE.exists():
            CONFIG_FILE.unlink()
        self.__init__()

    def update_model(self, model: str):
        """Update the preferred model."""
        self.load()
        self.model = model
        self.save()
