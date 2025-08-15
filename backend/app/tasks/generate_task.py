from .celery_app import celery_app
from ..models.sd_runner import SDRunner
from ..core.config import settings
from ..storage.firebase_client import upload_bytes
import base64
from io import BytesIO
import redis
import json
import time
from ..db.mongo_client import get_mongo_client
import asyncio

r = redis.from_url(settings.REDIS_URL, decode_responses=False)

@celery_app.task(bind=True)
def generate_image_task(self, prompt: str, width: int = 512, height: int = 512, model: str = "fast",
                        guidance_scale: float = 7.5, num_inference_steps: int = 20, streaming: bool = False):
    """
    Celery task that:
    - loads runner
    - optionally emits progressive updates (low-res intermediate images) via Redis pub/sub
    - saves final result in Redis key "task:result:<task_id>" and publishes a final message
    - uploads to firebase (optional) and writes metadata to MongoDB (async)
    """
    task_id = self.request.id
    try:
        runner = SDRunner(default_model=settings.DEFAULT_MODEL,
                          fast_model=settings.FAST_MODEL,
                          hq_model=settings.HQ_MODEL,
                          device="cuda" if settings.USE_CUDA else "cpu",
                          hf_token=settings.HF_TOKEN)
        # load selected model on worker
        runner.load(model_id=(runner.fast_model if model == "fast" else runner.hq_model))

        # For streaming/progressive preview: produce quick low-step denoises first
        # We'll run num_inference_steps progressive steps and push low-res preview on intervals.
        # Note: diffusers doesn't expose an easy public API for partial decoding in all pipeline variants.
        # A pragmatic approach: run a fast, low-step generation for preview first, then full generation.
        if streaming:
            try:
                # Quick preview: lower steps and smaller size
                preview = runner.generate(prompt=prompt, width=max(128, width//4), height=max(128, height//4),
                                          guidance_scale=guidance_scale, num_inference_steps=max(8, num_inference_steps//4))
                buf = BytesIO()
                preview.save(buf, format="PNG")
                buf.seek(0)
                b = buf.read()
                b64 = base64.b64encode(b).decode("utf-8")
                # publish preview to redis pub/sub
                msg = json.dumps({"type": "preview", "image_base64": b64, "progress": 0.1})
                r.publish(f"task:pub:{task_id}", msg)
                # store a progress snapshot key (client polling can use this)
                r.set(f"task:progress:{task_id}", json.dumps({"progress": 0.1}), ex=3600)
            except Exception:
                pass

        # Full generation (blocking)
        img = runner.generate(prompt=prompt, width=width, height=height,
                              guidance_scale=guidance_scale, num_inference_steps=num_inference_steps)
        buf = BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)
        b = buf.read()
        b64 = base64.b64encode(b).decode("utf-8")

        image_url = None
        # Upload to firebase if available
        if settings.FIREBASE_CREDENTIALS and settings.STORAGE_BUCKET:
            try:
                image_url = upload_bytes(b, content_type="image/png")
            except Exception:
                image_url = None

        # Store final result JSON in Redis (for fast retrieval)
        result_obj = {"image_url": image_url, "image_base64": b64, "progress": 1.0}
        r.set(f"task:result:{task_id}", json.dumps(result_obj), ex=settings.TEMP_IMAGE_EXPIRY_SECONDS)
        # publish final to pubsub channel
        r.publish(f"task:pub:{task_id}", json.dumps({"type": "final", **result_obj}))

        # Persist metadata to MongoDB (non-blocking)
        try:
            db = asyncio.get_event_loop().run_until_complete(get_mongo_client())
            # NOTE: this runs inside Celery worker; motor may create new clients per worker process.
            # Use the motor async client for production.
            db["history"].insert_one({"task_id": task_id, "prompt": prompt, "image_url": image_url, "created_at": time.time()})
        except Exception:
            pass

        return {"status": "done", "image_url": image_url, "image_base64": b64}
    except Exception as exc:
        # publish failure
        r.publish(f"task:pub:{task_id}", json.dumps({"type": "error", "error": str(exc)}))
        # store failure state
        r.set(f"task:result:{task_id}", json.dumps({"error": str(exc)}), ex=3600)
        raise self.retry(exc=exc, countdown=10, max_retries=3)