from app.main import app
from fastapi.testclient import TestClient
from app.core.database import get_db
from sqlalchemy.exc import SQLAlchemyError


client = TestClient(app)

class BrokenDBSession:
    def execute(self, *args, **kwargs):
        raise SQLAlchemyError("Simulated DB failure")

def override_get_db():
    yield BrokenDBSession()

def test_health_db_available():
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "database": "connected"}

def test_health_db_unavailable():
  
    app.dependency_overrides[get_db] = override_get_db

    try:
      
        response = client.get("/health")


        assert response.status_code == 503
        assert "Simulated DB failure" not in response.text
        assert response.json() == {"detail": "Database unavailable"}
    finally:

        app.dependency_overrides.clear()

