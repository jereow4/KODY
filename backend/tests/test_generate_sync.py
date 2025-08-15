import pytest
from httpx import AsyncClient
from app.main import app

@pytest.mark.asyncio
async def test_sync_generate_minimal(monkeypatch):
    # stub the SDRunner.generate to return a small PIL image quickly
    class DummyRunner:
        def generate(self, prompt, width, height, **kwargs):
            from PIL import Image
            im = Image.new("RGB", (width, height), color=(73, 109, 137))
            return im

    monkeypatch.setattr("app.main.sd_runner", DummyRunner())
    async with AsyncClient(app=app, base_url="http://test") as ac:
        resp = await ac.post("/v1/generate", json={"prompt": "a test", "width": 64, "height": 64, "model": "fast", "async_task": False})
        assert resp.status_code == 200
        data = resp.json()
        assert "image_base64" in data and data["image_base64"] is not None
