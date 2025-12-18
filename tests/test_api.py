"""
Test cases for API endpoints.
"""
import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_root():
    """Test root endpoint."""
    response = client.get("/")
    assert response.status_code == 200
    assert "message" in response.json()
    assert "version" in response.json()


def test_health_check():
    """Test health check endpoint."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert "version" in data
    assert "models_loaded" in data


@pytest.mark.asyncio
async def test_process_sync_no_file():
    """Test sync processing without file upload."""
    response = client.post("/api/v1/process-sync")
    assert response.status_code == 422  # Validation error


# Add more tests for actual image processing once models are loaded
