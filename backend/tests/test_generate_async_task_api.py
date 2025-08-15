import pytest
from httpx import AsyncClient
from app.main import app
from unittest.mock import MagicMock
import json

@pytest.mark.asyncio
async def test_queue_task(monkeypatch):
    # mock Celery apply_async to return an object with id
    fake_id = "fake-task-123"
    class FakeAsync:
        def __init__(self, id): self.id = id
    fake_apply = MagicMock(return_value=FakeAsync(fake_id))
    monkeypatch.setattr("app.api.v1.routes.generate.generate_image_task.apply_async", fake_apply)
    async with AsyncClient(app=app, base_url="http://test") as ac:
        resp = await ac.post("/v1/generate", json={"prompt": "async test", "async_task": True})
        assert resp.status_code == 200
        data = resp.json()
        assert data["task_id"] == fake_id
