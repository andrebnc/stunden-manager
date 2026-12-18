"""Authentication and session logic; dependencies supplied by main."""
import os, hashlib, secrets, time, ipaddress
from argon2.exceptions import VerificationError
from fastapi.responses import PlainTextResponse

def external_https(r, *, TRUSTED_CF_PROXY_IPS):
    if (r.url.scheme or '').lower() == 'https':
        return True
    peer = r.client.host if r.client else ''
    try:
        peer_ip = ipaddress.ip_address(peer)
    except (TypeError, ValueError):
        return False
    return peer_ip in TRUSTED_CF_PROXY_IPS and r.headers.get('x-forwarded-proto','').strip().lower() == 'https'

def secure_session(r, *, external_https, LOCAL_HOSTS):
    # Forwarded headers can only increase security, never enable a local cookie
    # for a public hostname. They are not used as proof of identity.
    return external_https(r) or (r.url.hostname or '').lower() not in LOCAL_HOSTS or os.environ.get('SM_SECURE_COOKIE','0')=='1'

def cookie_name(r, *, secure_session): return '__Host-sm_session' if secure_session(r) else 'sm_session'

def token_prefix(r, *, secure_session): return 's.' if secure_session(r) else 'l.'

def digest(s): return hashlib.sha256(s.encode()).hexdigest()

def session(r, *, cookie_name, token_prefix, db, digest):
    token=r.cookies.get(cookie_name(r),'')
    if not token.startswith(token_prefix(r)) or len(token)>100: return None
    with db() as c: return c.execute('SELECT sessions.*,users.username FROM sessions JOIN users ON users.id=sessions.user_id WHERE token_hash=? AND expires>?',(digest(token),int(time.time()))).fetchone()

def request_client_ip(r, *, TRUSTED_CF_PROXY_IPS):
    peer = r.client.host if r.client else 'unknown'
    try:
        peer_ip = ipaddress.ip_address(peer)
    except (TypeError, ValueError):
        return 'unknown'

    if peer_ip in TRUSTED_CF_PROXY_IPS:
        forwarded = (r.headers.get('cf-connecting-ip') or '').strip()
        try:
            return str(ipaddress.ip_address(forwarded))
        except ValueError:
            pass

    return str(peer_ip)

def authenticate(r, username, password, *, login_page, request_client_ip, db, PH, LOGIN_LIMIT, LOGIN_DUMMY_HASH, LOGIN_WINDOW, token_prefix, digest, redirect, cookie_name, secure_session):
    if len(username)>80 or len(password)>256:
        return login_page('Anmeldung fehlgeschlagen.',400)
    ip=request_client_ip(r)
    with db() as c:
        # Atomic check, verification and update; concurrent attempts cannot bypass the cap.
        c.execute('BEGIN IMMEDIATE')
        now=int(time.time())
        c.execute('DELETE FROM login_attempts WHERE until<=?',(now,))
        c.execute('DELETE FROM sessions WHERE expires<=?',(now,))
        attempt=c.execute('SELECT count,until FROM login_attempts WHERE ip=?',(ip,)).fetchone()
        if attempt and attempt['count']>=LOGIN_LIMIT:
            return login_page('Zu viele Versuche. Bitte später erneut versuchen (maximal 15 Minuten).',429)
        u=c.execute('SELECT * FROM users WHERE username=?',(username,)).fetchone()
        try:
            verified=PH.verify(u['password_hash'] if u is not None else LOGIN_DUMMY_HASH,password)
        except (VerificationError,ValueError):
            verified=False
        if u is None or not verified:
            c.execute('INSERT INTO login_attempts VALUES (?,1,?) ON CONFLICT(ip) DO UPDATE SET count=count+1',(ip,now+LOGIN_WINDOW))
            return login_page('Benutzername oder Passwort falsch.',401)
        token=token_prefix(r)+secrets.token_urlsafe(32)
        c.execute('DELETE FROM login_attempts WHERE ip=?',(ip,))
        c.execute('INSERT INTO sessions VALUES (?,?,?,?)',(digest(token),u['id'],now+30*86400,secrets.token_urlsafe(32)))
    resp=redirect(); resp.set_cookie(cookie_name(r),token,max_age=30*86400,httponly=True,secure=secure_session(r),samesite='strict',path='/'); return resp

def logout(r, csrf, *, session, db, redirect, cookie_name, secure_session):
    s=session(r)
    if not s or not secrets.compare_digest(csrf,s['csrf']): return PlainTextResponse('Ungültige Anfrage',403)
    with db() as c: c.execute('DELETE FROM sessions WHERE token_hash=?',(s['token_hash'],))
    resp=redirect('/login'); resp.delete_cookie(cookie_name(r),secure=secure_session(r),httponly=True,samesite='strict',path='/'); return resp

