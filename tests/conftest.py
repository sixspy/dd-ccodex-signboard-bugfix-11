"""BUGFIX-11 共享夹具：独立临时库 + 登录态。

只提供 bug11_* 命名的夹具，不覆盖既有 test_smoke 的同名夹具。
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("PYTHONPATH", str(ROOT / "backend"))

from app import app  # noqa: E402
from db import init_db  # noqa: E402


@pytest.fixture()
def bug11_db(tmp_path, monkeypatch):
    db_path = tmp_path / "app.db"
    monkeypatch.setattr("db.DB_PATH", db_path)
    monkeypatch.setattr("db.DATA", tmp_path)
    init_db()
    return db_path


@pytest.fixture()
def bug11_client(bug11_db):
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def bug11_login(bug11_client):
    def _login(username: str = "admin", password: str = "admin123") -> dict:
        r = bug11_client.post(
            "/api/auth/login",
            json={"username": username, "password": password},
        )
        assert r.status_code == 200, r.text
        return {"Authorization": f"Bearer {r.json()['token']}"}

    return _login
