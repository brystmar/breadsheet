"""Config file for extending pytest functionality to packages w/o native support."""
from hashlib import sha256
from os import environ

from flask_migrate import downgrade, upgrade
from pytest import fail, fixture, skip
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError

from backend import create_app
from backend.config import Config
from backend.database import db

# Disposable local Postgres from docker-compose (`docker compose up -d breadsheet-db`); never Neon
TEST_DATABASE_URL = environ.get('TEST_DATABASE_URL',
                                'postgresql+psycopg://breadsheet:breadsheet@localhost:5433/breadsheet_test')
# CI sets this, so an unreachable database fails the run instead of skipping every test
REQUIRE_TEST_DATABASE = environ.get('REQUIRE_TEST_DATABASE') == '1'


class TestConfig(Config):
    __test__ = False  # not a test class, despite the name
    TESTING = True
    SQLALCHEMY_DATABASE_URI = TEST_DATABASE_URL
    MIGRATIONS_DATABASE_URI = TEST_DATABASE_URL
    SECRET_KEY = 'test-only-secret-key'
    ADMIN_KEY_HASH = sha256(b'test-only-admin-key').hexdigest()
    SESSION_COOKIE_SECURE = False  # the test client uses plain http


@fixture(scope='session')
def app():
    """The Flask app, configured for the test database. Creating it doesn't connect to the database."""
    return create_app(TestConfig)


@fixture(scope='session')
def database(app):
    """Rebuilds the test database's schema from the Alembic migrations, so tests also cover them."""
    engine = create_engine(TEST_DATABASE_URL)
    try:
        with engine.connect():
            pass
    except OperationalError as error:
        if REQUIRE_TEST_DATABASE:
            fail(f"REQUIRE_TEST_DATABASE is set, but the test Postgres isn't reachable: {error}")
        skip("Test Postgres isn't running; start it with `docker compose up -d breadsheet-db`.")
    finally:
        engine.dispose()

    with app.app_context():
        downgrade(revision='base')
        upgrade()

    yield db


@fixture(scope='function')
def client(app, database):
    """A test client with empty tables."""
    with app.app_context():
        database.session.execute(text("TRUNCATE recipes, recipe_steps, replacements, users CASCADE"))
        database.session.commit()

    # Rate-limit counters live in the in-process cache locally; start each test from zero
    from backend.cache import cache
    cache.clear()

    with app.test_client() as test_client:
        yield test_client


@fixture
def admin_headers() -> dict:
    """Request headers carrying the test admin key (see TestConfig.ADMIN_KEY_HASH)."""
    return {'Authorization': 'Bearer test-only-admin-key'}
