"""Test set-up: point the app at a throw-away data directory before anything imports it."""
import os
import tempfile

os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="quotesnap_test_")
os.environ["GROQ_API_KEY"] = ""
os.environ["GEMINI_API_KEY"] = ""

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


@pytest.fixture(scope="session")
def client():
    from app.main import app

    with TestClient(app) as c:  # runs the lifespan -> seeds the database
        yield c
