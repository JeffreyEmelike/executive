import os

os.environ["DATABASE_URL"] = os.getenv(
    "TEST_DATABASE_URL",
    "mysql+pymysql://executive:executive_dev_password@127.0.0.1:3307/executive_test",
)
os.environ["REDIS_URL"] = os.getenv("TEST_REDIS_URL", "redis://127.0.0.1:6379/1")
os.environ["ENVIRONMENT"] = "test"
os.environ["JWT_SECRET"] = "test-secret-that-is-at-least-32-characters"
os.environ["COOKIE_SECURE"] = "false"
os.environ["MODEL_PROVIDER"] = "fake"
os.environ["OPENAI_API_KEY"] = ""

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from app.core.rate_limit import redis_client
from app.database.base import Base
from app.database.connection import engine
from app.main import app
from app.services.email import get_email_sender


@pytest.fixture(scope="session", autouse=True)
def schema():
    assert engine.url.database.endswith("_test")
    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture(autouse=True)
def clean(schema):
    with engine.begin() as connection:
        for table in reversed(Base.metadata.sorted_tables):
            connection.execute(table.delete())
    redis_client.flushdb()


class FakeSender:
    def __init__(self):
        self.sent = []

    def send(self, to, subject, text):
        self.sent.append((to, subject, text))


@pytest.fixture
def outbox():
    sender = FakeSender()
    app.dependency_overrides[get_email_sender] = lambda: sender
    yield sender.sent
    app.dependency_overrides.clear()


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client