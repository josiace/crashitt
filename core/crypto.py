"""Chiffrement des clés API IA (Fernet, clé maîtresse dérivée d'une variable d'env)."""
import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings


def _fernet() -> Fernet:
    master = settings.FERNET_MASTER_KEY or settings.SECRET_KEY
    digest = hashlib.sha256(master.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt(value: str) -> str:
    return _fernet().encrypt(value.encode()).decode()


def decrypt(value: str) -> str:
    try:
        return _fernet().decrypt(value.encode()).decode()
    except (InvalidToken, ValueError):
        return ""
