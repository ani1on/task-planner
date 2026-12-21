from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from server.main import app


def create_project(client: TestClient, name: str = "Тестовый проект") -> dict:
    response = client.post("/projects", json={"name": name})

    assert response.status_code == 201, response.text

    return response.json()


def create_task(
    client: TestClient,
    project_id: int,
    title: str = "Тестовая задача",
    **extra: object,
) -> dict:
    response = client.post(
        "/tasks",
        json={"project_id": project_id, "title": title, **extra},
    )

    assert response.status_code == 201, response.text

    return response.json()


def parse_utc_datetime(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def auth_token(client: TestClient) -> str:
    header = client.headers["Authorization"]

    return header.split(" ", 1)[1]


# ---------------------------------------------------------------------------
# Участники проекта и роли
# ---------------------------------------------------------------------------


def test_project_members_flow(
    auth_client: TestClient,
    other_client: TestClient,
) -> None:
    project = create_project(auth_client)
    other = other_client.get("/auth/me").json()

    members = auth_client.get(f"/projects/{project['id']}/members")

    assert members.status_code == 200
    assert [member["role"] for member in members.json()] == ["owner"]

    invited = auth_client.post(
        f"/projects/{project['id']}/members",
        json={"email": other["email"], "role": "viewer"},
    )

    assert invited.status_code == 201, invited.text
    assert invited.json()["user_id"] == other["id"]
    assert invited.json()["role"] == "viewer"

    duplicate = auth_client.post(
        f"/projects/{project['id']}/members",
        json={"email": other["email"]},
    )

    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == "member_already_exists"

    # viewer видит проект, но не может создавать задачи.
    assert other_client.get(f"/projects/{project['id']}").status_code == 200

    forbidden = other_client.post(
        "/tasks",
        json={"project_id": project["id"], "title": "Нельзя"},
    )

    assert forbidden.status_code == 403
    assert forbidden.json()["code"] == "permission_denied"

    # Повышаем до member — создание задач разрешено.
    promoted = auth_client.patch(
        f"/projects/{project['id']}/members/{other['id']}",
        json={"role": "member"},
    )

    assert promoted.status_code == 200
    assert promoted.json()["role"] == "member"

    create_task(other_client, project["id"], "Задача участника")

    listed = auth_client.get(f"/projects/{project['id']}/members").json()

    assert len(listed) == 2

    removed = auth_client.delete(
        f"/projects/{project['id']}/members/{other['id']}",
    )

    assert removed.status_code == 200
    assert other_client.get(f"/projects/{project['id']}").status_code == 404


def test_membership_requires_admin(
    auth_client: TestClient,
    other_client: TestClient,
) -> None:
    project = create_project(auth_client)
    other = other_client.get("/auth/me").json()

    auth_client.post(
        f"/projects/{project['id']}/members",
        json={"email": other["email"], "role": "member"},
    )

    response = other_client.post(
        f"/projects/{project['id']}/members",
        json={"user_id": other["id"]},
    )

    assert response.status_code == 403


def test_owner_role_is_immutable(
    auth_client: TestClient,
) -> None:
    project = create_project(auth_client)
    owner_id = auth_client.get("/auth/me").json()["id"]

    response = auth_client.patch(
        f"/projects/{project['id']}/members/{owner_id}",
        json={"role": "member"},
    )

    assert response.status_code == 400
    assert response.json()["code"] == "owner_role_immutable"


# ---------------------------------------------------------------------------
# Подзадачи
# ---------------------------------------------------------------------------


def test_subtasks_flow(auth_client: TestClient) -> None:
    project = create_project(auth_client)
    task = create_task(auth_client, project["id"])

    first = auth_client.post(
        f"/tasks/{task['id']}/subtasks",
        json={"title": "Шаг 1"},
    )

    assert first.status_code == 201, first.text
    assert first.json()["parent_task_id"] == task["id"]

    second = auth_client.post(
        f"/tasks/{task['id']}/subtasks",
        json={"title": "Шаг 2", "status": "done"},
    )

    assert second.status_code == 201

    subtasks = auth_client.get(f"/tasks/{task['id']}/subtasks")

    assert subtasks.status_code == 200
    assert len(subtasks.json()) == 2

    progress = auth_client.get(f"/tasks/{task['id']}/subtasks/progress")

    assert progress.status_code == 200
    assert progress.json() == {"total": 2, "completed": 1}
    parent_url = f"/tasks/{task['id']}"
    child_url = f"/tasks/{first.json()['id']}"
    assert auth_client.patch(parent_url, json={"status": "done"}).status_code == 409
    assert auth_client.patch(child_url, json={"status": "done"}).status_code == 200
    parent = auth_client.get(parent_url).json()
    assert parent["status"] == "done" and parent["completed_at"]
    assert auth_client.patch(child_url, json={"status": "todo"}).status_code == 200
    parent = auth_client.get(parent_url).json()
    assert parent["status"] == "in_progress" and parent["completed_at"] is None


# ---------------------------------------------------------------------------
# Теги задачи
# ---------------------------------------------------------------------------


def test_task_tags_flow(auth_client: TestClient) -> None:
    project = create_project(auth_client)
    task = create_task(auth_client, project["id"])

    tag = auth_client.post(
        "/tags",
        json={"project_id": project["id"], "name": "backend"},
    ).json()

    attached = auth_client.post(f"/tasks/{task['id']}/tags/{tag['id']}")

    assert attached.status_code == 200, attached.text
    assert [item["name"] for item in attached.json()] == ["backend"]

    duplicate = auth_client.post(f"/tasks/{task['id']}/tags/{tag['id']}")

    assert duplicate.status_code == 409

    fetched = auth_client.get(f"/tasks/{task['id']}").json()

    assert [item["id"] for item in fetched["tags"]] == [tag["id"]]

    filtered = auth_client.get(
        "/tasks",
        params={"project_id": project["id"], "tag_id": tag["id"]},
    )

    assert [item["id"] for item in filtered.json()] == [task["id"]]

    removed = auth_client.delete(f"/tasks/{task['id']}/tags/{tag['id']}")

    assert removed.status_code == 200
    assert auth_client.get(f"/tasks/{task['id']}/tags").json() == []


# ---------------------------------------------------------------------------
# Повторяющиеся задачи
# ---------------------------------------------------------------------------


def test_recurrence_flow(auth_client: TestClient) -> None:
    project = create_project(auth_client)
    task = create_task(auth_client, project["id"])

    assert auth_client.get(f"/tasks/{task['id']}/recurrence").status_code == 404

    start_at = datetime.now(timezone.utc)

    created = auth_client.put(
        f"/tasks/{task['id']}/recurrence",
        json={
            "frequency": "daily",
            "interval": 1,
            "start_at": start_at.isoformat(),
        },
    )

    assert created.status_code == 200, created.text
    assert created.json()["frequency"] == "daily"
    assert created.json()["next_run_at"] is not None

    updated = auth_client.patch(
        f"/tasks/{task['id']}/recurrence",
        json={"interval": 2},
    )

    assert updated.status_code == 200
    assert updated.json()["interval"] == 2

    next_task = auth_client.post(f"/tasks/{task['id']}/next-occurrence")

    assert next_task.status_code == 201, next_task.text
    assert next_task.json()["id"] != task["id"]
    assert next_task.json()["status"] == "todo"

    # Новая копия получила собственное правило повторения.
    assert (
        auth_client.get(f"/tasks/{next_task.json()['id']}/recurrence").status_code
        == 200
    )

    assert (
        auth_client.delete(f"/tasks/{next_task.json()['id']}/recurrence").status_code
        == 200
    )


def test_recurrence_requires_rule(auth_client: TestClient) -> None:
    project = create_project(auth_client)
    task = create_task(auth_client, project["id"])

    response = auth_client.post(f"/tasks/{task['id']}/next-occurrence")

    assert response.status_code == 400
    assert response.json()["code"] == "recurrence_not_available"


def test_weekly_recurrence_respects_interval_across_occurrences(
    auth_client: TestClient,
) -> None:
    project = create_project(auth_client)
    task = create_task(auth_client, project["id"])
    start_at = datetime(2026, 1, 5, 9, tzinfo=timezone.utc)

    created = auth_client.put(
        f"/tasks/{task['id']}/recurrence",
        json={
            "frequency": "weekly",
            "interval": 2,
            "days_of_week": [1, 4],
            "start_at": start_at.isoformat(),
        },
    )

    assert created.status_code == 200, created.text
    assert parse_utc_datetime(created.json()["next_run_at"]) == datetime(
        2026, 1, 8, 9, tzinfo=timezone.utc
    )

    next_task = auth_client.post(f"/tasks/{task['id']}/next-occurrence")

    assert next_task.status_code == 201, next_task.text
    next_recurrence = auth_client.get(f"/tasks/{next_task.json()['id']}/recurrence")
    assert next_recurrence.status_code == 200
    assert parse_utc_datetime(next_recurrence.json()["next_run_at"]) == datetime(
        2026, 1, 19, 9, tzinfo=timezone.utc
    )


def test_monthly_recurrence_keeps_day_and_calendar_due_date(
    auth_client: TestClient,
) -> None:
    project = create_project(auth_client)
    due_at = datetime(2026, 1, 31, 9, tzinfo=timezone.utc)
    task = create_task(
        auth_client,
        project["id"],
        due_at=due_at.isoformat(),
    )

    recurrence = auth_client.put(
        f"/tasks/{task['id']}/recurrence",
        json={
            "frequency": "monthly",
            "interval": 1,
            "day_of_month": 31,
            "start_at": due_at.isoformat(),
        },
    )

    assert recurrence.status_code == 200, recurrence.text
    assert parse_utc_datetime(recurrence.json()["next_run_at"]) == datetime(
        2026, 2, 28, 9, tzinfo=timezone.utc
    )

    completed = auth_client.patch(
        f"/tasks/{task['id']}",
        json={"status": "done"},
    )
    assert completed.status_code == 200, completed.text

    tasks = auth_client.get("/tasks").json()
    next_task = next(item for item in tasks if item["id"] != task["id"])
    assert parse_utc_datetime(next_task["due_at"]) == datetime(
        2026, 2, 28, 9, tzinfo=timezone.utc
    )

    next_recurrence = auth_client.get(f"/tasks/{next_task['id']}/recurrence")
    assert next_recurrence.status_code == 200
    assert parse_utc_datetime(next_recurrence.json()["next_run_at"]) == datetime(
        2026, 3, 31, 9, tzinfo=timezone.utc
    )


# ---------------------------------------------------------------------------
# Напоминания
# ---------------------------------------------------------------------------


def test_reminders_flow(auth_client: TestClient) -> None:
    project = create_project(auth_client)
    task = create_task(auth_client, project["id"])

    invalid = auth_client.post(
        "/reminders",
        json={"remind_at": datetime.now(timezone.utc).isoformat()},
    )

    assert invalid.status_code == 400
    assert invalid.json()["code"] == "reminder_target_required"

    future = datetime.now(timezone.utc) + timedelta(days=1)

    created = auth_client.post(
        "/reminders",
        json={
            "task_id": task["id"],
            "remind_at": future.isoformat(),
            "channel": "in_app",
        },
    )

    assert created.status_code == 201, created.text

    reminder = created.json()

    assert reminder["status"] == "pending"
    assert reminder["channel"] == "in_app"

    # Напоминание ещё не наступило.
    assert auth_client.post("/reminders/process-due").json()["processed"] == 0

    past = datetime.now(timezone.utc) - timedelta(minutes=5)

    updated = auth_client.patch(
        f"/reminders/{reminder['id']}",
        json={"remind_at": past.isoformat()},
    )

    assert updated.status_code == 200

    processed = auth_client.post("/reminders/process-due")

    assert processed.status_code == 200
    assert processed.json()["processed"] == 1

    sent = auth_client.get(f"/reminders/{reminder['id']}").json()

    assert sent["status"] == "sent"
    assert sent["sent_at"] is not None

    assert auth_client.get("/notifications/unread-count").json()["count"] == 1

    listed = auth_client.get("/reminders", params={"task_id": task["id"]}).json()

    assert [item["id"] for item in listed] == [reminder["id"]]

    assert auth_client.delete(f"/reminders/{reminder['id']}").status_code == 200
    assert auth_client.get(f"/reminders/{reminder['id']}").status_code == 404


# ---------------------------------------------------------------------------
# Dashboard и поиск
# ---------------------------------------------------------------------------


def test_dashboard(auth_client: TestClient) -> None:
    project = create_project(auth_client, "Dashboard проект")
    task = create_task(auth_client, project["id"], "Задача для dashboard")

    auth_client.patch(f"/tasks/{task['id']}", json={"status": "done"})

    response = auth_client.get("/dashboard")

    assert response.status_code == 200

    data = response.json()

    assert data["total_projects"] == 1
    assert data["stats"]["total"] == 1
    assert data["stats"]["done"] == 1
    assert data["projects"][0]["tasks_total"] == 1
    assert data["projects"][0]["tasks_done"] == 1
    assert data["projects"][0]["progress"] == 100


def test_project_progress(auth_client: TestClient) -> None:
    project = create_project(auth_client)

    first = create_task(auth_client, project["id"], "Первая")
    create_task(auth_client, project["id"], "Вторая")

    auth_client.patch(f"/tasks/{first['id']}", json={"status": "done"})

    response = auth_client.get(f"/projects/{project['id']}/progress")

    assert response.status_code == 200
    assert response.json() == {
        "project_id": project["id"],
        "tasks_total": 2,
        "tasks_done": 1,
        "progress": 50,
    }


def test_global_search(auth_client: TestClient) -> None:
    project = create_project(auth_client, "Космический проект")
    create_task(auth_client, project["id"], "Запустить ракету")

    auth_client.post(
        "/notes",
        json={"title": "Заметка о ракете", "content": "Топливо"},
    )

    response = auth_client.get("/search", params={"q": "ракет"})

    assert response.status_code == 200

    data = response.json()

    assert data["query"] == "ракет"
    assert any(task["title"] == "Запустить ракету" for task in data["tasks"])
    assert any("ракете" in note["title"] for note in data["notes"])
    assert data["projects"] == []

    by_project = auth_client.get("/search", params={"q": "Космический"})

    assert [item["id"] for item in by_project.json()["projects"]] == [project["id"]]


def test_search_requires_query(auth_client: TestClient) -> None:
    assert auth_client.get("/search").status_code == 422


# ---------------------------------------------------------------------------
# История активности и уведомления
# ---------------------------------------------------------------------------


def test_activity_log(auth_client: TestClient) -> None:
    project = create_project(auth_client, "Активный проект")
    task = create_task(auth_client, project["id"], "Задача с историей")

    response = auth_client.get(
        "/activity",
        params={"project_id": project["id"]},
    )

    assert response.status_code == 200

    actions = [entry["action"] for entry in response.json()]

    assert "task_created" in actions
    assert "project_created" in actions

    by_task = auth_client.get("/activity", params={"task_id": task["id"]}).json()

    assert all(entry["task_id"] == task["id"] for entry in by_task)


def test_assignment_notification(
    auth_client: TestClient,
    other_client: TestClient,
) -> None:
    project = create_project(auth_client)
    other = other_client.get("/auth/me").json()

    auth_client.post(
        f"/projects/{project['id']}/members",
        json={"user_id": other["id"], "role": "member"},
    )

    create_task(
        auth_client,
        project["id"],
        "Задача для другого",
        assignee_id=other["id"],
    )

    notifications = other_client.get("/notifications").json()

    assert any(item["type"] == "task_assigned" for item in notifications)


# ---------------------------------------------------------------------------
# Realtime
# ---------------------------------------------------------------------------


def test_websocket_ping(auth_client: TestClient) -> None:
    with auth_client.websocket_connect(
        f"/ws?token={auth_token(auth_client)}",
    ) as websocket:
        websocket.send_json({"action": "ping"})

        assert websocket.receive_json()["event"] == "pong"


def test_websocket_join_project(auth_client: TestClient) -> None:
    project = create_project(auth_client)

    with auth_client.websocket_connect(
        f"/ws?token={auth_token(auth_client)}",
    ) as websocket:
        websocket.send_json(
            {"action": "join_project", "project_id": project["id"]},
        )

        message = websocket.receive_json()

        assert message["event"] == "joined"
        assert message["payload"]["project_id"] == project["id"]

        websocket.send_json(
            {"action": "leave_project", "project_id": project["id"]},
        )

        assert websocket.receive_json()["event"] == "left"


def test_websocket_rejects_foreign_project(
    auth_client: TestClient,
    other_client: TestClient,
) -> None:
    project = create_project(auth_client)

    with other_client.websocket_connect(
        f"/ws?token={auth_token(other_client)}",
    ) as websocket:
        websocket.send_json(
            {"action": "join_project", "project_id": project["id"]},
        )

        message = websocket.receive_json()

        assert message["event"] == "error"
        assert message["payload"]["detail"] == "Project access denied"


def test_websocket_requires_valid_token() -> None:
    client = TestClient(app)

    with (
        pytest.raises(WebSocketDisconnect),
        client.websocket_connect("/ws?token=invalid") as websocket,
    ):
        websocket.receive_json()


def test_repeated_deadlines_do_not_drift(auth_client):
    start = datetime(2026, 1, 1, 9, tzinfo=timezone.utc)
    project = create_project(auth_client)
    task = create_task(
        auth_client,
        project["id"],
        start_at=start.isoformat(),
        due_at=(start + timedelta(hours=1)).isoformat(),
    )
    response = auth_client.put(
        f"/tasks/{task['id']}/recurrence",
        json={"frequency": "daily", "start_at": start.isoformat()},
    )
    assert response.status_code == 200
    for day in range(1, 4):
        task = auth_client.post(f"/tasks/{task['id']}/next-occurrence").json()
        assert parse_utc_datetime(task["start_at"]) == start + timedelta(days=day)
        assert parse_utc_datetime(task["due_at"]) == start + timedelta(
            days=day, hours=1
        )


def test_parent_and_patch_validation(auth_client):
    first = create_project(auth_client)["id"]
    second = create_project(auth_client, "Second")["id"]
    task = create_task(auth_client, first, start_at="2026-01-03T10:00:00Z")
    child = create_task(auth_client, first, parent_task_id=task["id"])
    other = create_task(auth_client, second)
    path = f"/tasks/{task['id']}"
    for data in (
        {"parent_task_id": task["id"]},
        {"parent_task_id": child["id"]},
        {"due_at": "2026-01-01T10:00:00Z"},
        {"title": "   "},
        {"title": None},
        {"position": None},
        {"status": None},
    ):
        assert auth_client.patch(path, json=data).status_code == 422
    assert (
        auth_client.patch(path, json={"parent_task_id": other["id"]}).status_code == 404
    )
    assert (
        auth_client.post(
            "/tasks",
            json={"title": "T", "project_id": first, "parent_task_id": other["id"]},
        ).status_code
        == 404
    )
    assert (
        auth_client.patch(
            path, json={"description": None, "start_at": None}
        ).status_code
        == 200
    )


def test_project_icon_and_viewer_recurrence(auth_client, other_client):
    project = auth_client.post(
        "/projects", json={"name": "Test", "icon": "code"}
    ).json()
    path = f"/projects/{project['id']}"
    assert project["icon"] == "code"
    assert auth_client.patch(path, json={"icon": "unknown"}).status_code == 422
    assert auth_client.patch(path, json={"icon": "star"}).status_code == 200
    viewer = other_client.get("/auth/me").json()
    auth_client.post(
        path + "/members", json={"email": viewer["email"], "role": "viewer"}
    )
    assert other_client.get(path).json()["icon"] == "star"
    task = create_task(auth_client, project["id"])
    assert (
        other_client.put(
            f"/tasks/{task['id']}/recurrence",
            json={"frequency": "daily", "start_at": "2026-01-01T10:00:00Z"},
        ).status_code
        == 403
    )


def test_realtime_commit_and_rollback(monkeypatch):
    from server.app.database import SessionLocal
    from server.app.realtime import bus

    messages = []
    monkeypatch.setattr(bus, "_send", lambda *args: messages.append(args))
    with SessionLocal() as db:
        db.begin()
        bus.publish(db, "user:1", "discard", {})
        db.rollback()
        bus.publish(
            db, "user:1", "saved", {"date": datetime(2026, 1, 1, tzinfo=timezone.utc)}
        )
        assert not messages
        db.commit()
    assert len(messages) == 1
    assert messages[0][1] == "saved"
    assert isinstance(messages[0][2]["date"], str)


def test_reminders_are_scoped_and_locked(auth_client, other_client):
    from server.app.database import SessionLocal, engine
    from server.app.services.reminder import ReminderService

    task = create_task(auth_client, create_project(auth_client)["id"])
    user = auth_client.get("/auth/me").json()["id"]
    reminder = auth_client.post(
        "/reminders", json={"task_id": task["id"], "remind_at": "2026-01-01T10:00:00Z"}
    ).json()
    assert other_client.post("/reminders/process-due").json()["processed"] == 0
    now = datetime(2026, 1, 2, tzinfo=timezone.utc)
    with SessionLocal() as first, SessionLocal() as second:
        assert ReminderService(first).process_due(now, user) == 1
        if engine.dialect.name == "postgresql":
            assert ReminderService(second).process_due(now, user) == 0
        first.commit()
        assert ReminderService(second).process_due(now, user) == 0
    assert auth_client.get(f"/reminders/{reminder['id']}").json()["status"] == "sent"


def test_automatic_room_subscription(auth_client):
    from server.app.realtime import manager, project_room

    project = create_project(auth_client)
    room = project_room(project["id"])
    with auth_client.websocket_connect(
        "/ws", headers={"Authorization": f"Bearer {auth_token(auth_client)}"}
    ) as socket:
        socket.send_json({"action": "ping"})
        assert socket.receive_json()["event"] == "pong"
        assert manager.room_size(room) == 1


def test_refresh_persists_session_and_logout():
    from uuid import uuid4

    client = TestClient(app)
    name = uuid4().hex[:12]
    body = {"email": f"{name}@example.org", "password": "local-test-123"}
    assert (
        client.post("/auth/register", json={**body, "nick_name": name}).status_code
        == 201
    )
    token = client.post("/auth/login", json=body).json()["refresh_token"]
    for _ in range(2):
        data = {"refresh_token": token}
        response = client.post("/auth/refresh", json=data)
        assert response.status_code == 200
        assert client.post("/auth/refresh", json=data).status_code == 401
        token = response.json()["refresh_token"]
    assert client.post("/auth/logout", json={"refresh_token": token}).status_code == 200
    assert (
        client.post("/auth/refresh", json={"refresh_token": token}).status_code == 401
    )


def test_password_reset_flow(auth_client, monkeypatch):
    from server.app.services.email import EmailService

    codes = []
    monkeypatch.setattr(
        EmailService,
        "send_password_reset_email",
        lambda self, email, reset_token: codes.append(reset_token),
    )
    email = auth_client.get("/auth/me").json()["email"]
    assert (
        auth_client.post("/auth/forgot-password", json={"email": email}).status_code
        == 200
    )
    data = {"token": codes[0], "new_password": "planner-new-password"}
    assert auth_client.post("/auth/reset-password", json=data).status_code == 200
    assert auth_client.post("/auth/reset-password", json=data).status_code == 400
    assert (
        auth_client.post(
            "/auth/login", json={"email": email, "password": data["new_password"]}
        ).status_code
        == 200
    )


def test_archive_hides_related_data_and_restores_it(auth_client):
    client = auth_client
    project = create_project(client, "ArchiveDemo")
    pid = project["id"]
    task = create_task(client, pid, "ArchiveDemo task")
    active = create_project(client, "Visible")
    visible = create_task(client, active["id"])
    path = f"/projects/{pid}"

    def create(route, **data):
        response = client.post(route, json=data)
        assert response.status_code == 201, response.text
        return response.json()["id"]

    personal = create("/notes", title="Personal", content="Keep")
    create("/notes", title="ArchiveDemo note", content="Hidden", task_id=task["id"])
    event = create(
        "/events",
        project_id=pid,
        title="Meeting",
        start_at="2030-01-01T10:00:00Z",
        end_at="2030-01-01T11:00:00Z",
    )
    past = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
    create("/reminders", event_id=event, remind_at=past)
    create("/reminders", task_id=task["id"], remind_at=past)
    create(
        "/notifications",
        type="comment",
        title="Hidden",
        message="test",
        task_id=task["id"],
    )
    assert client.post(path + "/archive").status_code == 200
    assert [t["id"] for t in client.get("/tasks").json()] == [visible["id"]]
    assert [n["id"] for n in client.get("/notes").json()] == [personal]
    for route in [
        "/events",
        "/reminders",
        "/notifications",
        f"/activity?project_id={pid}",
    ]:
        assert client.get(route).json() == [], route
    assert client.post("/reminders/process-due").json()["processed"] == 0
    assert client.get("/notifications/unread-count").json()["count"] == 0
    data = client.get("/dashboard").json()
    assert data["stats"]["total"] == data["total_projects"] == 1
    results = client.get("/search?q=ArchiveDemo").json()
    assert not any(results[key] for key in ["notes", "tasks", "projects", "checklists"])
    assert client.get("/projects?status_filter=archived").json()[0]["id"] == pid
    assert client.patch(path, json={"status": "active"}).status_code == 200
    assert len(client.get("/tasks").json()) == 2
    assert len(client.get("/notes").json()) == 2
    assert client.get("/events").json()[0]["id"] == event
    assert client.post("/reminders/process-due").json()["processed"] == 2
    assert client.get("/notifications/unread-count").json()["count"] == 3
    assert client.post(path + "/archive").status_code == 200
    assert client.get("/notifications/unread-count").json()["count"] == 0
