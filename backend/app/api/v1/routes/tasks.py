from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
from celery.result import AsyncResult
from ...tasks.celery_app import celery_app
import redis
import json
from ...core.config import settings

router = APIRouter()

r = redis.from_url(settings.REDIS_URL, decode_responses=True)

class TaskStatusResponse(BaseModel):
    task_id: str
    status: str
    progress: Optional[float] = None
    image_url: Optional[str] = None
    image_base64: Optional[str] = None
    result_meta: Optional[dict] = None

@router.get("/tasks/{task_id}", response_model=TaskStatusResponse)
def get_task_status(task_id: str):
    res = AsyncResult(task_id, app=celery_app)
    status = res.status
    progress = None
    image_url = None
    image_base64 = None
    result_meta = None

    # try to read progress from Redis channel (stored as key "task:progress:<task_id>")
    try:
        prog_key = f"task:progress:{task_id}"
        prog_raw = r.get(prog_key)
        if prog_raw:
            try:
                prog = json.loads(prog_raw)
                progress = prog.get("progress")
            except Exception:
                progress = None
        # final result stored at key "task:result:<task_id>"
        result_key = f"task:result:{task_id}"
        result_raw = r.get(result_key)
        if result_raw:
            result_meta = json.loads(result_raw)
            image_url = result_meta.get("image_url")
            image_base64 = result_meta.get("image_base64")
    except Exception:
        pass

    return TaskStatusResponse(task_id=task_id, status=status, progress=progress, image_url=image_url, image_base64=image_base64, result_meta=result_meta)