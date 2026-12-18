"""Stunden-Manager: authenticated encryption for Telegram bot credentials."""
from pathlib import Path
import re
from cryptography.fernet import Fernet, InvalidToken

KEY_PATH = Path('/etc/stunden-manager/telegram.key')
PREFIX = 'fernet:v1:'
TOKEN_RE = re.compile(r'[0-9]{5,20}:[A-Za-z0-9_-]{20,100}')

class TokenError(RuntimeError):
    pass

def cipher():
    try:
        return Fernet(KEY_PATH.read_bytes().strip())
    except (OSError, ValueError, TypeError):
        raise TokenError('Telegram-Schlüssel fehlt oder ist ungültig.') from None

def encrypt(token):
    if not token:
        return ''
    if not TOKEN_RE.fullmatch(token):
        raise TokenError('Telegram-Token ungültig.')
    return PREFIX + cipher().encrypt(token.encode('ascii')).decode('ascii')

def decrypt(value):
    if not value:
        return ''
    if not value.startswith(PREFIX):
        raise TokenError('Telegram-Token nicht verschlüsselt.')
    try:
        token = cipher().decrypt(value[len(PREFIX):].encode('ascii')).decode('ascii')
        if not TOKEN_RE.fullmatch(token):
            raise ValueError()
        return token
    except (InvalidToken, ValueError, UnicodeError):
        raise TokenError('Telegram-Token kann nicht entschlüsselt werden.') from None

def validate_legacy(value):
    # Only migration and restore preflight may accept the old format.
    if not value:
        return ''
    if value.startswith(PREFIX):
        return decrypt(value)
    if not TOKEN_RE.fullmatch(value):
        raise TokenError('Alter Telegram-Token ungültig.')
    cipher()  # A usable key must exist before restoring a plaintext credential.
    return value

def migrate(conn):
    """Use a dedicated connection; caller must ensure no other legacy writer."""
    conn.execute('BEGIN IMMEDIATE')
    try:
        row = conn.execute('SELECT token FROM telegram_config WHERE id=1').fetchone()
        value = row[0] if row else ''
        if not value or value.startswith(PREFIX):
            if value:
                decrypt(value)
            conn.commit()
            return False
        encrypted = encrypt(validate_legacy(value))
        conn.execute('PRAGMA secure_delete=ON')
        conn.execute('UPDATE telegram_config SET token=? WHERE id=1', (encrypted,))
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    # Remove old plaintext from free SQLite pages and truncate WAL if used.
    conn.execute('VACUUM')
    result = conn.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone()
    if result and result[0]:
        raise TokenError('SQLite-WAL konnte nicht bereinigt werden.')
    return True
