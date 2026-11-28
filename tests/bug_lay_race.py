"""BUGFIX-11 红测：争用失败测——两路并发抢「布局创建槽位互斥」双成。

失败测（争用）：两路并发 POST /api/layouts（均带至少一槽），
在「布局创建槽位互斥」下应当一胜一败；败方只留争用痕（change_history
action=contend），不得落布局行。当前实现两路双成 → 红。

互斥点：布局创建槽位互斥。acquire/release 走 write_locks。
"""
from __future__ import annotations

import db
from duel_layout_empty_pack import duel_layout_empty_pack


def _layout_codes() -> set[str]:
    with db.connect() as conn:
        return {r["code"] for r in conn.execute("SELECT code FROM layouts")}


def _contend_marks() -> list:
    with db.connect() as conn:
        return conn.execute(
            "SELECT * FROM change_history WHERE entity_kind='layout' AND action='contend'"
        ).fetchall()


def test_争用_两路并发双成即红(bug11_client, bug11_login, monkeypatch):
    headers = bug11_login("admin", "admin123")
    before_codes = _layout_codes()
    before_marks = len(_contend_marks())

    payloads = [
        {"code": "lay_race_a", "title": "并发甲", "slots": [{"name": "main", "x": 0, "y": 0, "w": 100, "h": 100}]},
        {"code": "lay_race_b", "title": "并发乙", "slots": [{"name": "main", "x": 0, "y": 0, "w": 100, "h": 100}]},
    ]
    out = duel_layout_empty_pack(payloads, headers, monkeypatch=monkeypatch)
    statuses = out["statuses"]

    wins = [s for s in statuses if s == 200]
    losses = [s for s in statuses if s == 409]
    assert len(wins) == 1, f"「布局创建槽位互斥」失效：双成 statuses={statuses} bodies={out['bodies']}"
    if out["paused"]:
        # 夹具以 _insert_layout 接缝令胜方持锁停留，确保两路真正重叠争用。
        assert len(losses) == 1, f"必须有且仅有一路败方 statuses={statuses}"

    codes_after = _layout_codes()
    assert codes_after - before_codes == ({"lay_race_a", "lay_race_b"} & codes_after), "胜方落库"
    assert len(codes_after - before_codes) == 1, f"败方不得落布局行: {codes_after - before_codes}"

    marks = _contend_marks()
    assert len(marks) - before_marks == 1, "败方须只留一条争用痕"
    assert marks[-1]["entity_id"] == -1, "争用痕挂在占位实体上，不指向真实布局"


def test_争用痕_历史页单列不混正式变更(bug11_client, bug11_login, monkeypatch):
    headers = bug11_login("admin", "admin123")
    payloads = [
        {"code": "lay_his_a", "title": "历史甲", "slots": [{"name": "main", "x": 0, "y": 0, "w": 100, "h": 100}]},
        {"code": "lay_his_b", "title": "历史乙", "slots": [{"name": "main", "x": 0, "y": 0, "w": 100, "h": 100}]},
    ]
    out = duel_layout_empty_pack(payloads, headers, monkeypatch=monkeypatch)
    assert len([s for s in out["statuses"] if s == 200]) == 1

    hist = bug11_client.get("/api/history", headers=headers).json()
    assert hist["contend_count"] >= 1, "历史页须能数出争用痕"
    assert all(r["is_contend"] and r["action"] == "contend" for r in hist["contend"])
    # 争用痕不得伪装成 create
    assert not any(r["action"] == "create" and r["is_contend"] for r in hist["items"])
