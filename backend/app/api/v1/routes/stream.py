from fastapi import APIRouter, WebSocket, WebSocketDisconnect
import redis
from typing import Dict
from ...core.config import settings
import json
import asyncio

router = APIRouter()
r = redis.from_url(settings.REDIS_URL)

# WebSocket path: /v1/stream/{task_id}
@router.websocket("/stream/{task_id}")
async def stream_task_updates(websocket: WebSocket, task_id: str):
    await websocket.accept()
    pubsub = r.pubsub(ignore_subscribe_messages=True)
    channel = f"task:pub:{task_id}"
    pubsub.subscribe(channel)
    try:
        # non-blocking read loop
        while True:
            message = pubsub.get_message(timeout=1.0)
            if message and message.get("data"):
                try:
                    data = json.loads(message["data"])
                except Exception:
                    data = {"raw": str(message["data"])}
                await websocket.send_json(data)
            else:
                # send ping to keep connection alive
                await asyncio.sleep(0.1)
    except WebSocketDisconnect:
        pubsub.close()
    except Exception:
        try:
            pubsub.close()
        except Exception:
            pass
        await websocket.close()