from sqlalchemy import func, select

from app.database.connection import SessionLocal
from app.models import Message, User
from app.services.activity import notify
from tests.test_auth import API, USER, sign_in

BOB = {**USER, "email": "bob@example.com"}


def make_task(client, headers, title="Send proposal"):
    response = client.post(f"{API}/tasks", json={"title": title}, headers=headers)
    assert response.status_code == 201
    return response.json()["data"]["id"]


def test_task_lifecycle(client):
    ada = sign_in(client)
    url = f"{API}/tasks/{make_task(client, ada)}"
    done = client.patch(url, json={"status": "completed"}, headers=ada)
    assert done.json()["data"]["completed_at"]
    assert client.delete(url, headers=ada).status_code == 200
    assert client.get(url, headers=ada).status_code == 404
    log = client.get(f"{API}/activity", headers=ada).json()["data"]["items"]
    assert [a["action"] for a in log] == ["task.deleted", "task.updated", "task.created"]


def test_other_user_cannot_touch_task(client):
    ada, bob = sign_in(client), sign_in(client, BOB)
    task_id = make_task(client, ada)
    url = f"{API}/tasks/{task_id}"
    assert client.get(url, headers=bob).status_code == 404
    assert client.patch(url, json={"title": "x"}, headers=bob).status_code == 404
    assert client.delete(url, headers=bob).status_code == 404
    reminder = {"task_id": task_id, "remind_at": "2030-01-01T09:00:00Z"}
    assert client.post(f"{API}/reminders", json=reminder, headers=bob).status_code == 404
    assert client.post(f"{API}/reminders", json=reminder, headers=ada).status_code == 201
    assert client.get(f"{API}/tasks", headers=bob).json()["data"]["items"] == []


def test_pagination(client):
    ada = sign_in(client)
    for title in ("one", "two", "three"):
        make_task(client, ada, title)
    first = client.get(f"{API}/tasks?limit=2", headers=ada).json()["data"]
    assert [t["title"] for t in first["items"]] == ["three", "two"]
    rest = client.get(f"{API}/tasks", headers=ada,
                      params={"limit": 2, "cursor": first["next_cursor"]}).json()["data"]
    assert [t["title"] for t in rest["items"]] == ["one"]
    assert rest["next_cursor"] is None


def test_conversation_delete_removes_messages(client):
    ada, bob = sign_in(client), sign_in(client, BOB)
    created = client.post(f"{API}/conversations", json={"title": "Plan"}, headers=ada)
    url = f"{API}/conversations/{created.json()['data']['id']}"
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == USER["email"]))
        conversation_id = db.scalar(select(func.max(Message.conversation_id)))
        assert conversation_id is None
        from app.models import Conversation
        row = db.scalar(select(Conversation).where(Conversation.user_id == user.id))
        db.add(Message(user_id=user.id, conversation_id=row.id, role="user", content="Hi"))
        db.commit()
    found = client.get(f"{url}/messages", headers=ada).json()["data"]["items"]
    assert found[0]["content"] == "Hi"
    assert client.get(f"{url}/messages", headers=bob).status_code == 404
    assert client.delete(url, headers=ada).status_code == 200
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(Message)) == 0


def test_notifications(client):
    ada, bob = sign_in(client), sign_in(client, BOB)
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == USER["email"]))
        notify(db, user.id, "Hello", "A test notice")
        db.commit()
    items = client.get(f"{API}/notifications", headers=ada).json()["data"]["items"]
    url = f"{API}/notifications/{items[0]['id']}/read"
    assert client.patch(url, headers=bob).status_code == 404
    assert client.patch(url, headers=ada).json()["data"]["is_read"] is True