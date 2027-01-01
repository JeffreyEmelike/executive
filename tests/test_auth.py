API = "/api/v1"
USER = {"email": "ada@example.com", "password": "correct-horse-1", "full_name": "Ada"}


def sign_in(client, user=USER):
    client.post(f"{API}/auth/register", json=user)
    body = {"email": user["email"], "password": user["password"]}
    token = client.post(f"{API}/auth/login", json=body).json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_register_login_logout(client):
    headers = sign_in(client)
    me = client.get(f"{API}/users/me", headers=headers)
    assert me.json()["data"]["email"] == USER["email"]
    assert client.post(f"{API}/auth/logout").status_code == 200
    assert client.get(f"{API}/users/me", headers=headers).status_code == 401


def test_duplicate_email_and_wrong_password(client):
    sign_in(client)
    assert client.post(f"{API}/auth/register", json=USER).status_code == 409
    bad = {"email": USER["email"], "password": "wrong-password"}
    assert client.post(f"{API}/auth/login", json=bad).status_code == 401


def test_reused_refresh_token_ends_session(client):
    headers = sign_in(client)
    old = client.cookies.get("refresh_token")
    assert client.post(f"{API}/auth/refresh").status_code == 200
    new = client.cookies.get("refresh_token")
    for token in (old, new):  # reusing the old one also kills the new one
        client.cookies.clear()
        client.cookies.set("refresh_token", token)
        assert client.post(f"{API}/auth/refresh").status_code == 401
    assert client.get(f"{API}/users/me", headers=headers).status_code == 401


def test_password_reset_is_single_use(client, outbox):
    headers = sign_in(client)
    client.post(f"{API}/auth/password/forgot", json={"email": USER["email"]})
    token = outbox[0][2].split("#token=")[1]
    body = {"token": token, "password": "a-new-password-2"}
    assert client.post(f"{API}/auth/password/reset", json=body).status_code == 200
    assert client.post(f"{API}/auth/password/reset", json=body).status_code == 400
    assert client.get(f"{API}/users/me", headers=headers).status_code == 401


def test_users_see_only_themselves(client):
    first = sign_in(client)
    second = sign_in(client, {**USER, "email": "bob@example.com", "full_name": "Bob"})
    assert client.get(f"{API}/users/me", headers=first).json()["data"]["full_name"] == "Ada"
    assert client.get(f"{API}/users/me", headers=second).json()["data"]["full_name"] == "Bob"
    assert client.get(f"{API}/users/me").status_code == 401