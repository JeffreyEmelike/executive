def test_health(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["data"] == {"database": True, "redis": True}
    assert response.headers["X-Request-ID"]


def test_unknown_route_uses_envelope(client):
    response = client.get("/api/v1/nothing")
    assert response.status_code == 404
    assert response.json()["success"] is False
    assert response.json()["error"]["code"] == "NOT_FOUND"