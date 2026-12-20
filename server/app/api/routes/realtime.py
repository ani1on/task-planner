import asyncio
import json
import time

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from jose import JWTError

from ...core.security import decode_token
from ...database import SessionLocal
from ...realtime import manager, project_room, user_room
from ...repositories.project import accessible_project_ids
from ...repositories.user import UserRepository
from ...services.access import AccessService

router = APIRouter(tags=["Realtime"])


def _authenticate(token: str | None) -> tuple[int, float] | None:
    if not token:
        return None

    try:
        payload = decode_token(token)
    except JWTError:
        return None

    if payload.get("type") != "access":
        return None

    subject = payload.get("sub")

    if subject is None:
        return None

    try:
        return int(subject), float(payload.get("exp", 0))
    except (TypeError, ValueError):
        return None


def _subscriptions(user_id: int) -> list[int] | None:
    db = SessionLocal()

    try:
        if UserRepository(db).get_by_id(user_id) is None:
            return None
        return list(db.scalars(accessible_project_ids(user_id)))
    finally:
        db.close()


def _can_join_project(
    user_id: int,
    project_id: int,
) -> bool:
    db = SessionLocal()

    try:
        return AccessService(db).role(project_id, user_id) is not None
    finally:
        db.close()


@router.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    token: str | None = Query(default=None),
) -> None:
    bearer = websocket.headers.get("authorization", "").removeprefix("Bearer ")
    identity = _authenticate(bearer or token)
    if identity is None:
        await websocket.close(code=1008)
        return
    user_id, expires = identity
    projects = await asyncio.to_thread(_subscriptions, user_id)
    if projects is None:
        await websocket.close(code=1008)
        return

    await manager.connect(websocket, user_room(user_id))

    try:
        for project_id in projects:
            await manager.join(websocket, project_room(project_id))
        while True:
            raw = await asyncio.wait_for(websocket.receive_text(), expires - time.time())

            try:
                message = json.loads(raw)
                if not isinstance(message, dict):
                    message = {}
            except json.JSONDecodeError:
                await websocket.send_json(
                    {
                        "event": "error",
                        "payload": {"detail": "Invalid JSON"},
                    },
                )
                continue

            action = message.get("action")

            if action == "ping":
                await websocket.send_json({"event": "pong", "payload": {}})
                continue

            if action == "join_project":
                project_id = message.get("project_id")

                if isinstance(project_id, int) and await asyncio.to_thread(
                    _can_join_project,
                    user_id,
                    project_id,
                ):
                    await manager.join(
                        websocket,
                        project_room(project_id),
                    )
                    await websocket.send_json(
                        {
                            "event": "joined",
                            "payload": {"project_id": project_id},
                        },
                    )
                else:
                    await websocket.send_json(
                        {
                            "event": "error",
                            "payload": {"detail": "Project access denied"},
                        },
                    )

                continue

            if action == "leave_project":
                project_id = message.get("project_id")

                if isinstance(project_id, int):
                    await manager.leave(
                        websocket,
                        project_room(project_id),
                    )
                    await websocket.send_json(
                        {
                            "event": "left",
                            "payload": {"project_id": project_id},
                        },
                    )

                continue

            await websocket.send_json(
                {
                    "event": "error",
                    "payload": {"detail": "Unknown action"},
                },
            )
    except asyncio.TimeoutError:
        await websocket.close(code=1008)
    except WebSocketDisconnect:
        pass
    finally:
        await manager.disconnect(websocket)
