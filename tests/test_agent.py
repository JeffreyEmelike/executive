from uuid import uuid4

import pytest

from app.agent.providers import FakeProvider, ProviderError
from app.agent.runner import execute
from app.api.routes.agent import get_enqueue
from app.main import app
from tests.test_auth import API, USER, sign_in

URL = f"{API}/agent/executions"


@pytest.fixture
def queue():
    jobs = []
    app.dependency_overrides[get_enqueue] = lambda: jobs.append
    yield jobs
    app.dependency_overrides.clear()


def send(client, headers, text="Hello", key=None):
    return client.post(URL, json={"instruction": text},
                       headers={**headers, "Idempotency-Key": key or str(uuid4())})


def test_reply_is_saved(client, queue):
    ada = sign_in(client)
    created = send(client, ada)
    assert created.status_code == 202
    execute(queue[0], FakeProvider())
    done = client.get(f"{URL}/{queue[0]}", headers=ada).json()["data"]
    assert (done["status"], done["result"]) == ("completed", "You said: Hello")
    assert done["usage"]["output_tokens"] == 7


def test_repeat_key(client, queue):
    ada, key = sign_in(client), str(uuid4())
    first = send(client, ada, key=key).json()["data"]["id"]
    assert send(client, ada, key=key).json()["data"]["id"] == first
    assert len(queue) == 1
    assert send(client, ada, "Different", key).status_code == 409


def test_other_user_cannot_see_execution(client, queue):
    ada = sign_in(client)
    bob = sign_in(client, {**USER, "email": "bob@example.com"})
    send(client, ada)
    assert client.get(f"{URL}/{queue[0]}", headers=bob).status_code == 404
    assert client.post(f"{URL}/{queue[0]}/stream-ticket", headers=bob).status_code == 404


def test_provider_failure(client, queue):
    class Broken:
        def generate(self, messages, on_delta):
            raise ProviderError("MODEL_BUDGET_EXCEEDED", "Limit reached")

    ada = sign_in(client)
    send(client, ada)
    execute(queue[0], Broken())
    done = client.get(f"{URL}/{queue[0]}", headers=ada).json()["data"]
    assert done["status"] == "failed"
    assert done["error"]["code"] == "MODEL_BUDGET_EXCEEDED"


def test_stream_after_completion(client, queue):
    ada = sign_in(client)
    send(client, ada)
    execute(queue[0], FakeProvider())
    ticket = client.post(f"{URL}/{queue[0]}/stream-ticket",
                         headers=ada).json()["data"]["ticket"]
    with client.websocket_connect(f"{URL}/{queue[0]}/stream?ticket={ticket}") as ws:
        assert ws.receive_json()["data"]["status"] == "completed"