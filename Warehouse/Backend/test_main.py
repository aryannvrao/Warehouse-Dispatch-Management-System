"""Tests for logins, roles and the package rules. Run with: pytest -v"""
import os
import tempfile

# These settings must exist before the app is imported.
os.environ["WAREHOUSE_DB"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["WAREHOUSE_SECRET_KEY"] = "a-test-key-that-is-long-enough-for-hs256"
os.environ["WAREHOUSE_ADMIN_USERNAME"] = "boss"
os.environ["WAREHOUSE_ADMIN_PASSWORD"] = "boss-password"

from fastapi.testclient import TestClient  # noqa: E402

from main import app  # noqa: E402

client = TestClient(app)


def login(username, password):
    return client.post("/login", json={"username": username, "password": password})


def admin():
    return {"token": login("boss", "boss-password").json()["access_token"]}


def staff():
    client.post("/register", json={"username": "ravi", "password": "ravi-password"})
    return {"token": login("ravi", "ravi-password").json()["access_token"]}


def add_package(headers, **changes):
    package = {"name": "Books", "destination": "Mysuru", "weight": 2.5, **changes}
    return client.post("/packages", json=package, headers=headers)


def test_signing_up_never_makes_an_admin():
    client.post("/register", json={"username": "mallory", "password": "mallory-pw", "role": "admin"})
    assert login("mallory", "mallory-pw").json()["role"] == "staff"


def test_wrong_password_is_rejected():
    assert login("boss", "not-the-password").status_code == 401


def test_a_request_without_a_token_is_rejected():
    assert client.get("/packages").status_code == 401


def test_a_refresh_token_does_not_work_as_an_access_token():
    refresh = login("boss", "boss-password").json()["refresh_token"]
    assert client.get("/packages", headers={"token": refresh}).status_code == 401


def test_staff_can_add_find_and_update_a_package():
    headers = staff()
    package_id = add_package(headers, destination="Hubballi").json()["id"]
    assert client.patch(f"/packages/{package_id}", json={"status": "pending"}, headers=headers).status_code == 200
    found = client.get("/packages", params={"destination": "hubballi", "status": "pending"}, headers=headers).json()
    assert [p["id"] for p in found] == [package_id]


def test_only_an_admin_can_delete_a_package():
    package_id = add_package(staff()).json()["id"]
    assert client.delete(f"/packages/{package_id}", headers=staff()).status_code == 403
    assert client.delete(f"/packages/{package_id}", headers=admin()).status_code == 200


def test_a_dispatched_package_cannot_be_deleted():
    package_id = add_package(staff()).json()["id"]
    batch = {"destination": "Mysuru", "vehicle": "Van-7", "status": "dispatched", "package_ids": [package_id]}
    assert client.post("/dispatch-batches", json=batch, headers=admin()).status_code == 200
    assert client.delete(f"/packages/{package_id}", headers=admin()).status_code == 400


def test_a_package_needs_a_positive_weight():
    assert add_package(staff(), weight=0).status_code == 422
