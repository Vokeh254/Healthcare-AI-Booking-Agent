"""AES-256 field-level encryption for PII fields."""
from __future__ import annotations
import base64
import os
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from backend.config import settings


def _get_key() -> bytes:
    """
    Derive a 32-byte AES key from the ENCRYPTION_KEY env var.
    ENCRYPTION_KEY must be a base64-encoded 32-byte string.
    """
    raw = settings.encryption_key
    if not raw:
        raise RuntimeError("ENCRYPTION_KEY environment variable is not set")
    key_bytes = base64.b64decode(raw)
    if len(key_bytes) != 32:
        raise ValueError(f"ENCRYPTION_KEY must decode to exactly 32 bytes, got {len(key_bytes)}")
    return key_bytes


def encrypt_field(plaintext: str) -> str:
    """
    Encrypt a string field using AES-256-GCM.
    Returns a base64-encoded string: nonce(12 bytes) + ciphertext + tag.
    """
    key = _get_key()
    aesgcm = AESGCM(key)
    nonce = os.urandom(12)
    ciphertext = aesgcm.encrypt(nonce, plaintext.encode("utf-8"), None)
    return base64.b64encode(nonce + ciphertext).decode("ascii")


def decrypt_field(encrypted: str) -> str:
    """
    Decrypt a field encrypted by encrypt_field.
    """
    key = _get_key()
    aesgcm = AESGCM(key)
    data = base64.b64decode(encrypted)
    nonce = data[:12]
    ciphertext = data[12:]
    plaintext = aesgcm.decrypt(nonce, ciphertext, None)
    return plaintext.decode("utf-8")


def mask_phone(phone: str) -> str:
    """
    Mask a phone number for safe logging.
    e.g. 0712345678 → 07XX XXX 678
    """
    if len(phone) < 4:
        return "[REDACTED]"
    return f"{phone[:2]}XX XXX {phone[-3:]}"
