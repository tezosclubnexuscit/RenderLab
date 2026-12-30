"""Authenticated encryption for LLM credentials stored in the database."""
import os

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy.exc import DontWrapMixin
from sqlalchemy.types import Text, TypeDecorator


KEY_ENV = "RENDERLAB_LLM_ENCRYPTION_KEY"
ENCRYPTED_PREFIX = "fernet:v1:"


class CredentialStorageError(RuntimeError, DontWrapMixin):
    """Safe to display without exposing the key or stored value."""


def _cipher() -> Fernet:
    key = os.getenv(KEY_ENV)
    if not key:
        raise CredentialStorageError(f"Set {KEY_ENV} before saving or loading an LLM API key.")
    try:
        return Fernet(key.encode("ascii"))
    except (UnicodeError, ValueError):
        raise CredentialStorageError(f"{KEY_ENV} must be a valid Fernet key.") from None


def encrypt_credential(value: str) -> str:
    token = _cipher().encrypt(value.encode("utf-8")).decode("ascii")
    return ENCRYPTED_PREFIX + token


def decrypt_credential(value: str) -> str:
    if not value.startswith(ENCRYPTED_PREFIX):
        raise CredentialStorageError("Stored LLM credentials must be migrated before use.")
    try:
        token = value.removeprefix(ENCRYPTED_PREFIX).encode("ascii")
        return _cipher().decrypt(token).decode("utf-8")
    except (InvalidToken, UnicodeError):
        raise CredentialStorageError(f"Could not decrypt the stored LLM API key. Check {KEY_ENV}.") from None


class EncryptedCredential(TypeDecorator):
    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return encrypt_credential(value) if value else value

    def process_result_value(self, value, dialect):
        return decrypt_credential(value) if value else value
