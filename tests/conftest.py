import os
import sys
import tempfile


# The app initializes its database on import, before per-test fixtures run.
_test_database_dir = tempfile.TemporaryDirectory(prefix='outlook-tests-')
os.environ['DATABASE_PATH'] = os.path.join(_test_database_dir.name, 'test.db')
os.environ.pop('OUTLOOKEMAIL_DATABASE_URL', None)
os.environ.setdefault('SECRET_KEY', 'outlook-tests-secret-key-at-least-32-characters')
os.environ.setdefault('OAUTH_CLIENT_ID', 'test-oauth-client-id')
os.environ.setdefault('OAUTH_REDIRECT_URI', 'http://localhost:8080')
os.environ.setdefault('DISABLE_SCHEDULER', '1')


ROOT_DIR = os.path.dirname(os.path.dirname(__file__))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)
