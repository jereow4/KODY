from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
from typing import Optional
import base64
from io import BytesIO
from PIL import Image
from ...utils.safety import is_safe_prompt
from ...main import get_runner
from ...core.config import settings
import asyncio
from ...tasks.generate_task import generate_image_task
from celery.result import AsyncResult

router = APIRouter()

class GenerateRequest(BaseModel):
    prompt: str = Field(..., min_length=1, max_length=1000)
    width: int = Field(512, ge=64, le=2048)
    height: int = Field(512, ge=64, le=2048)
    model: Optional[str] = Field("fast", description="Model variant: 'fast' or 'hq'")
    guidance_scale: Optional[float] = Field(7.5, ge=1.0, le=20.0)
    num_inference_steps: Optional[int] = Field(20, ge=1, le=150)
    async_task: Optional[bool] = Field(False, description="Queue generation to async worker")
    streaming: Optional[bool] = Field(False, description="Enable progressive streaming via websocket")

class GenerateResponse(BaseModel):
    image_base64: Optional[str]
    image_url: Optional[str] = None
    message: str
    task_id: Optional[str] = None

@router.post("/generate", response_model=GenerateResponse)
async def generate(req: GenerateRequest):
    # Simple safety check
    safe, reasons = is_safe_prompt(req.prompt)
    if not safe:
        raise HTTPException(status_code=400, detail={"reason": "prompt_failed_moderation", "details": reasons})

    runner = get_runner()

    # choose model variant
    model_choice = req.model.lower() if req.model else "fast"
    model_id = runner.fast_model if model_choice == "fast" else runner.hq_model

    # optional: async via Celery
    if req.async_task:
        # Enqueue task with parameters, return task_id to client
        celery_result = generate_image_task.apply_async(
            args=[req.prompt],
            kwargs={
                "width": req.width,
                "height": req.height,
                "model": model_choice,
                "guidance_scale": req.guidance_scale,
                "num_inference_steps": req.num_inference_steps,
                "streaming": req.streaming,
            }
        )
        return GenerateResponse(image_base64=None, image_url=None, message="queued", task_id=celery_result.id)

    # synchronous generation
    loop = asyncio.get_running_loop()
    def gen_sync():
        pil_img = runner.generate(
            prompt=req.prompt,
            width=req.width,
            height=req.height,
            model_id=model_id,
            guidance_scale=req.guidance_scale,
            num_inference_steps=req.num_inference_steps
        )
        buffer = BytesIO()
        pil_img.save(buffer, format="PNG")
        buffer.seek(0)
        encoded = base64.b64encode(buffer.read()).decode("utf-8")
        return encoded

    try:
        image_b64 = await loop.run_in_executor(None, gen_sync)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    image_url = None
    if settings.FIREBASE_CREDENTIALS and settings.STORAGE_BUCKET:
        try:
            from ...storage.firebase_client import upload_bytes
            b = base64.b64decode(image_b64)
            image_url = upload_bytes(b, content_type="image/png")
        except Exception:
            image_url = None

    return GenerateResponse(image_base64=image_b64, image_url=image_url, message="ok", task_id=None)