#!/usr/bin/env python3
import argparse, asyncio, importlib.util, ipaddress, os, sys, tempfile, time, unittest, subprocess
from pathlib import Path
from types import SimpleNamespace
from http.cookies import SimpleCookie
from argon2 import PasswordHasher
from unittest.mock import patch


class AuthTests(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory(); self.addCleanup(td.cleanup)
        self.app.DB=Path(td.name)/'test.sqlite3'; self.app.init()
        with self.app.db() as c:
            c.execute('INSERT INTO users VALUES(?,?,?)',(1,'fixture',PasswordHasher(time_cost=1,memory_cost=1024,parallelism=1).hash('Testkonto-000001')))
        env=patch.dict(os.environ,{'SM_SECURE_COOKIE':'0'}); env.start(); self.addCleanup(env.stop)
    def req(self, secure=False, cookies=None):
        return SimpleNamespace(url=SimpleNamespace(scheme='http',hostname='example.invalid' if secure else 'localhost'),client=SimpleNamespace(host='198.51.100.22' if secure else '203.0.113.10'),headers={'x-forwarded-proto':'https','cf-connecting-ip':'203.0.113.5'} if secure else {},cookies=cookies or {})
    def sign_in(self,secure=False):
        r=self.req(secure); response=self.app.authenticate(r,'fixture','Testkonto-000001'); self.assertEqual(response.status_code,303)
        cookie=SimpleCookie(); cookie.load(response.headers['set-cookie']); name=self.app.cookie_name(r); self.assertIn(name,cookie)
        r.cookies={name:cookie[name].value}; return r,cookie[name]
    def test_forwarded_https_is_accepted_only_from_trusted_proxy(self):
        trusted=self.req(secure=True)
        self.assertTrue(self.app.external_https(trusted))

        untrusted=self.req(secure=True)
        untrusted.client=SimpleNamespace(host='203.0.113.10')
        self.assertFalse(self.app.external_https(untrusted))
        # Public hostnames still require a secure session even if a forged
        # forwarding header is ignored.
        self.assertTrue(self.app.secure_session(untrusted))

        direct=self.req(secure=True)
        direct.url.scheme='https'
        direct.client=SimpleNamespace(host='203.0.113.10')
        self.assertTrue(self.app.external_https(direct))

    def test_client_ip_header_is_accepted_only_from_trusted_proxy(self):
        trusted=self.req(secure=True)
        self.assertEqual(self.app.request_client_ip(trusted),'203.0.113.5')

        untrusted=self.req(secure=True)
        untrusted.client=SimpleNamespace(host='203.0.113.10')
        self.assertEqual(self.app.request_client_ip(untrusted),'203.0.113.10')

        invalid=self.req(secure=True)
        invalid.headers['cf-connecting-ip']='not-an-ip'
        self.assertEqual(self.app.request_client_ip(invalid),'198.51.100.22')

    def test_local_hosts_and_proxy_ips_are_configurable(self):
        with patch.dict(os.environ,{'SM_LOCAL_HOSTS':'workstation.lan,192.0.2.24'}):
            hosts=self.app._configured_local_hosts()
        self.assertIn('workstation.lan',hosts)
        self.assertIn('192.0.2.24',hosts)
        self.assertIn('localhost',hosts)
        self.assertNotIn('stunden-manager',hosts)

        with patch.dict(os.environ,{'SM_TRUSTED_CF_PROXY_IPS':'198.51.100.22,2001:db8::22'}):
            proxies=self.app._configured_ip_addresses('SM_TRUSTED_CF_PROXY_IPS')
        self.assertEqual(proxies,{ipaddress.ip_address('198.51.100.22'),ipaddress.ip_address('2001:db8::22')})

        with patch.dict(os.environ,{'SM_TRUSTED_CF_PROXY_IPS':'not-an-ip'}):
            with self.assertRaisesRegex(RuntimeError,'SM_TRUSTED_CF_PROXY_IPS'):
                self.app._configured_ip_addresses('SM_TRUSTED_CF_PROXY_IPS')

    def test_forged_forwarded_https_is_blocked_by_middleware(self):
        untrusted=self.req(secure=True)
        untrusted.client=SimpleNamespace(host='203.0.113.10')

        async def unexpected_next(_request):
            self.fail('Die Middleware darf einen nicht vertrauenswürdigen HTTP-Proxy-Header nicht akzeptieren.')

        response=asyncio.run(self.app.headers(untrusted,unexpected_next))
        self.assertEqual(response.status_code,403)
    def test_standalone_import_does_not_create_database(self):
        db=self.app.DB.parent/'unused.sqlite3'
        env=dict(os.environ,SM_DB=str(db),PYTHONDONTWRITEBYTECODE='1')
        subprocess.run([sys.executable,'-c','import sys; sys.path.insert(0,sys.argv[1]); import sm_auth; assert "main" not in sys.modules',str(self.app_path.parent)],env=env,check=True,cwd=self.app.DB.parent)
        self.assertFalse(db.exists())
    def test_cookie_modes_and_session_lookup(self):
        for secure in (False,True):
            with self.subTest(secure=secure):
                r,c=self.sign_in(secure); self.assertEqual(c.key,'__Host-sm_session' if secure else 'sm_session'); self.assertTrue(c.value.startswith('s.' if secure else 'l.')); self.assertEqual(bool(c['secure']),secure); self.assertTrue(c['httponly']); self.assertEqual(c['samesite'],'strict'); self.assertEqual(c['path'],'/'); self.assertEqual(int(c['max-age']),30*86400)
                self.assertEqual(self.app.session(r)['user_id'],1)
                other=self.req(not secure,{self.app.cookie_name(self.req(not secure)):c.value}); self.assertIsNone(self.app.session(other))
    def test_logout_requires_csrf_and_invalidates_session(self):
        for secure in (False,True):
            r,c=self.sign_in(secure); row=self.app.session(r); self.assertEqual(self.app.logout(r,'bad-csrf').status_code,403); self.assertIsNotNone(self.app.session(r)); response=self.app.logout(r,row['csrf']); self.assertEqual(response.status_code,303); self.assertEqual(response.headers['location'],'/login'); self.assertIsNone(self.app.session(r)); self.assertIn('max-age=0',response.headers['set-cookie'].lower())
    def test_expired_or_invalid_sessions_rejected(self):
        r,c=self.sign_in(); self.assertIsNotNone(self.app.session(r));
        with self.app.db() as db: db.execute('UPDATE sessions SET expires=?',(int(time.time())-1,))
        self.assertIsNone(self.app.session(r)); r.cookies[c.key]='l.'+'a'*120; self.assertIsNone(self.app.session(r)); r.cookies[c.key]=''; self.assertIsNone(self.app.session(r))
    def test_password_change_requires_fifteen_characters_and_preserves_old_login(self):
        a=self.app
        # A legacy password remains valid until a successful change.
        with a.db() as c:
            c.execute('UPDATE users SET password_hash=? WHERE id=1',(a.PH.hash('alt'),))
        current=self.req()
        other=self.req()
        for request in (current,other):
            login=a.authenticate(request,'fixture','alt')
            self.assertEqual(login.status_code,303)
            cookie=SimpleCookie()
            cookie.load(login.headers['set-cookie'])
            name=a.cookie_name(request)
            request.cookies={name:cookie[name].value}
        csrf=a.session(current)['csrf']
        rejected=a.password_change(current,csrf,'alt','x'*14,'x'*14)
        self.assertEqual(rejected.status_code,400)
        self.assertIn(b'mindestens',rejected.body.lower())
        self.assertIsNotNone(a.session(other))
        accepted=a.password_change(current,csrf,'alt','x'*15,'x'*15)
        self.assertEqual(accepted.status_code,200)
        self.assertIsNotNone(a.session(current))
        self.assertIsNone(a.session(other))
        self.assertEqual(a.authenticate(self.req(),'fixture','x'*15).status_code,303)
    def test_password_change_handles_damaged_hash_without_mutation(self):
        a=self.app
        request,_=self.sign_in()
        csrf=a.session(request)['csrf']
        with a.db() as c:
            c.execute("UPDATE users SET password_hash='ungueltiges-format' WHERE id=1")
        denied=a.password_change(request,csrf,'Testkonto-000001','x'*15,'x'*15)
        self.assertEqual(denied.status_code,400)
        self.assertIsNotNone(a.session(request))
        with a.db() as c:
            self.assertEqual(c.execute('SELECT password_hash FROM users WHERE id=1').fetchone()[0],'ungueltiges-format')
    def test_compatibility_wrappers_use_current_dependencies(self):
        with patch.object(self.app,'request_client_ip',return_value='192.0.2.10'),patch.object(self.app,'PH',SimpleNamespace(verify=lambda *args:False)):
            self.assertEqual(self.app.authenticate(self.req(),'fixture','bad').status_code,401)
        with self.app.db() as c: self.assertEqual(c.execute('SELECT ip,count FROM login_attempts').fetchone()[:],('192.0.2.10',1))
        with patch.object(self.app,'session',return_value=None): self.assertEqual(self.app.logout(self.req(),'x').status_code,403)

def main():
    p=argparse.ArgumentParser(); p.add_argument('--app',default='/opt/stunden-manager/app/main.py'); a=p.parse_args(); app=Path(a.app).resolve()
    with tempfile.TemporaryDirectory() as td:
        os.environ['SM_DB']=str(Path(td)/'bootstrap.sqlite3')
        os.environ['SM_LOCAL_HOSTS']=''
        os.environ['SM_TRUSTED_CF_PROXY_IPS']='198.51.100.22'
        spec=importlib.util.spec_from_file_location('sm_auth_test_app',app); m=importlib.util.module_from_spec(spec); sys.modules[spec.name]=m; spec.loader.exec_module(m)
        AuthTests.app=m; AuthTests.app_path=app
        return 0 if unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(AuthTests)).wasSuccessful() else 1
if __name__=='__main__': raise SystemExit(main())
