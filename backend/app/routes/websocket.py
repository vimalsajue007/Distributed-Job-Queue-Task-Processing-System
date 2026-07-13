import asyncio
import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
import redis.asyncio as aioredis

from app.config import settings
from app.logging_config import setup_logging

router = APIRouter()
logger = setup_logging("websocket")


class ConnectionManager:
    def __init__(self):
        self.active: set[WebSocket] = set()

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.active.add(ws)

    def disconnect(self, ws: WebSocket):
        self.active.discard(ws)

    async def broadcast(self, message: dict):
        dead = []
        for ws in self.active:
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)


manager = ConnectionManager()
_listener_task: asyncio.Task | None = None


async def _redis_listener():
    """Subscribes to the queue's pub/sub channel and forwards events to all
    connected websocket clients. Started once at app startup."""
    client = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
    pubsub = client.pubsub()
    await pubsub.subscribe(settings.PUBSUB_CHANNEL)
    logger.info(f"Subscribed to Redis channel '{settings.PUBSUB_CHANNEL}' for live updates")
    async for message in pubsub.listen():
        if message["type"] != "message":
            continue
        try:
            data = json.loads(message["data"])
        except (TypeError, ValueError):
            continue
        await manager.broadcast(data)


def start_listener():
    global _listener_task
    if _listener_task is None:
        _listener_task = asyncio.create_task(_redis_listener())


def stop_listener():
    global _listener_task
    if _listener_task:
        _listener_task.cancel()
        _listener_task = None


@router.websocket("/ws/jobs")
async def jobs_ws(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            # We don't expect client -> server messages, but keep the
            # connection alive and detect disconnects.
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)
