"""BUGFIX-11 红测甲：空槽位布局仍写入正式布局册。

失败测（甲）：`POST /api/layouts` 传空数组 `slots: []` 仍返回成功并落库，
正式布局册出现"零槽布局"；布局页据此显示为可用，埋下室外绑定后画布空白的雷。

修复边界（甲路径）：
- 空槽位布局整笔拒写；
- 正式布局册零增（连 change_history 的 create 痕也不得落）；
- 至少一个槽位才可建。
"""
from __future__ import annotations

import db


def _layout_count() -> int:
    with db.connect() as conn:
        return conn.execute("SELECT COUNT(*) c FROM layouts").fetchone()["c"]


def _layout_row(code: str):
    with db.connect() as conn:
        return conn.execute("SELECT * FROM layouts WHERE code=?", (code,)).fetchone()


def _history_for(code: str):
    with db.connect() as conn:
        return conn.execute(
            "SELECT * FROM change_history WHERE entity_kind='layout' AND detail LIKE ?",
            (f"%{code}%",),
        ).fetchall()


def test_甲_空槽位整笔拒写_正式布局册零增(bug11_client, bug11_login):
    """空数组 / 缺省 / 非法槽位：都必须 400，且不得留下任何布局行。"""
    headers = bug11_login("writer", "writer123")
    before = _layout_count()

    cases = [
        ("lay_empty_arr", {"code": "lay_empty_arr", "title": "空槽布局", "slots": []}),
        ("lay_no_slots", {"code": "lay_no_slots", "title": "缺省槽布局"}),
        ("lay_null_slots", {"code": "lay_null_slots", "title": "空值槽布局", "slots": None}),
        ("lay_str_slots", {"code": "lay_str_slots", "title": "错型槽布局", "slots": "main"}),
    ]
    for code, payload in cases:
        r = bug11_client.post("/api/layouts", headers=headers, json=payload)
        assert r.status_code == 400, f"{code} 竟写入成功: {r.status_code} {r.text}"
        assert _layout_row(code) is None, f"{code} 不应落正式布局册"
        assert not _history_for(code), f"{code} 不得留下 create 痕"

    assert _layout_count() == before, "空槽位请求不得使正式布局册零增"
    listed = {item["code"] for item in bug11_client.get("/api/layouts", headers=headers).json()["items"]}
    assert not ({"lay_empty_arr", "lay_no_slots", "lay_null_slots", "lay_str_slots"} & listed)


def test_甲_至少一槽才可建(bug11_client, bug11_login):
    """保留正常路径：至少一槽的布局仍可创建并如实标记可用。"""
    headers = bug11_login("admin", "admin123")
    before = _layout_count()
    payload = {
        "code": "lay_one_slot",
        "title": "单槽验证",
        "slots": [{"name": "main", "x": 0, "y": 0, "w": 100, "h": 100}],
    }
    r = bug11_client.post("/api/layouts", headers=headers, json=payload)
    assert r.status_code == 200, r.text
    assert _layout_count() == before + 1

    items = bug11_client.get("/api/layouts", headers=headers).json()["items"]
    made = next(i for i in items if i["code"] == "lay_one_slot")
    assert made["slot_count"] == 1
    assert made["usable"] is True
