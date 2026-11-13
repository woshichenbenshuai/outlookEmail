import importlib
import os
import tempfile
import unittest
from unittest.mock import patch


os.environ.setdefault('SECRET_KEY', '0123456789abcdef0123456789abcdef')
os.environ.setdefault('DISABLE_SCHEDULER', '1')
_temp_dir = tempfile.mkdtemp(prefix='outlookEmail-api-tests-')
os.environ['DATABASE_PATH'] = os.path.join(_temp_dir, 'test.db')

web_outlook_app = importlib.import_module('web_outlook_app')


class ApiSecurityRegressionTests(unittest.TestCase):
    def setUp(self):
        config = web_outlook_app.app.config
        previous_csrf = {key: config.get(key) for key in ('WTF_CSRF_ENABLED', 'WTF_CSRF_CHECK_DEFAULT')}
        self.addCleanup(config.update, previous_csrf)
        self.client = web_outlook_app.app.test_client()
        web_outlook_app.app.config['WTF_CSRF_ENABLED'] = False
        web_outlook_app.app.config['WTF_CSRF_CHECK_DEFAULT'] = False
        with web_outlook_app.app.app_context():
            db = web_outlook_app.get_db()
            db.execute('DELETE FROM accounts')
            db.execute("DELETE FROM settings WHERE key IN ('external_api_key', 'login_password')")
            db.commit()

    def _login(self):
        with self.client.session_transaction() as session:
            session['logged_in'] = True
            session.permanent = True

    def test_internal_emails_requires_login(self):
        response = self.client.get('/api/emails/user@example.com')
        self.assertEqual(response.status_code, 401)
        payload = response.get_json()
        self.assertFalse(payload['success'])
        self.assertTrue(payload.get('need_login'))

    def test_login_requires_username_with_session_duration(self):
        with patch.object(web_outlook_app, 'get_login_username', return_value='private-admin'), \
             patch.object(web_outlook_app, 'verify_login_password', return_value=True), \
             patch.object(web_outlook_app, 'check_rate_limit', return_value=(True, 0)):
            rejected = self.client.post('/login', json={'password': 'valid-password', 'session_duration_days': 7})
            self.assertFalse(rejected.get_json()['success'])
            accepted = self.client.post('/login', json={
                'username': 'private-admin', 'password': 'valid-password', 'session_duration_days': 7,
            })
            self.assertTrue(accepted.get_json()['success'])
            with self.client.session_transaction() as session:
                self.assertTrue(session['logged_in'])
                self.assertIn(web_outlook_app.LOGIN_SESSION_EXPIRATION_KEY, session)
        web_outlook_app.login_attempts.clear()

    def test_oauth_helper_requires_explicit_client_configuration(self):
        self._login()
        with patch.object(web_outlook_app, 'OAUTH_CLIENT_ID', ''):
            result = self.client.get('/api/oauth/auth-url')
        self.assertEqual(result.status_code, 500)
        self.assertFalse(result.get_json()['success'])
        self.assertEqual(result.get_json()['error']['code'], 'OAUTH_CONFIG_MISSING')

    def test_external_emails_requires_api_key(self):
        response = self.client.get('/api/external/emails?email=user@example.com')
        self.assertEqual(response.status_code, 401)
        payload = response.get_json()
        self.assertFalse(payload['success'])
        self.assertIn('API Key', payload.get('error', ''))

    def test_pagination_inputs_are_safely_normalized(self):
        self.assertEqual(web_outlook_app.parse_non_negative_int('abc', 20, 50), 20)
        self.assertEqual(web_outlook_app.parse_non_negative_int('-3', 20, 50), 0)
        self.assertEqual(web_outlook_app.parse_non_negative_int('999', 20, 50), 50)

    def test_settings_hides_login_password_hash(self):
        with web_outlook_app.app.app_context():
            hashed = web_outlook_app.hash_password('super-strong-password')
            saved = web_outlook_app.set_setting('login_password', hashed)
            self.assertTrue(saved)

        self._login()
        response = self.client.get('/api/settings')
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertTrue(payload['success'])
        settings = payload.get('settings', {})
        self.assertNotIn('login_password', settings)
        self.assertEqual(settings.get('login_password_masked'), '******')

    def test_update_account_status_rejects_invalid_value(self):
        with web_outlook_app.app.app_context():
            created = web_outlook_app.add_account(
                'status@example.com', 'password123', 'client-id', 'refresh-token', 1
            )
            self.assertTrue(created)
            account = web_outlook_app.get_account_by_email('status@example.com')
            self.assertIsNotNone(account)
            account_id = account['id']

        self._login()
        response = self.client.put(f'/api/accounts/{account_id}', json={'status': 'paused'})
        self.assertEqual(response.status_code, 400)
        payload = response.get_json()
        self.assertFalse(payload['success'])
        self.assertIn('active / inactive', payload.get('error', ''))


if __name__ == '__main__':
    unittest.main()
