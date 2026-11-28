"""BUGFIX-11 红测乙：发布把空槽布局当成"可绑齐套"假绿。

失败测（乙）：
1. 甲路径 `POST /api/publish/official` 携带空槽 layout_id 仍落正式发布；
2. 乙路径 `POST /api/publish/shadow` 可写草案，但 `promote` 升正时未拦空槽，
   正式区被改写；
3. 屏幕页 / 分区页 / 布局页把这类绑定显示为正常（假灯），画布实则空白。

修复边界（乙路径）：
- 正式发布（甲）绑定空槽布局：整笔拒写，正式发布表零增；
- 影子草案（乙）可引用空槽布局，但升正必须拒绝，正式区零改；
- 布局槽位与发布绑定同事务跨表联查，屏幕/分区/布局页账实一致，不再假绿。
"""
from __future__ import annotations

import json

import db


def _seed_legacy_empty_layout() -> int:
    """模拟修复前已落库的零槽布局（历史脏数据）。"""
    with db.connect() as conn:
        cur = conn.execute(
            "INSERT INTO layouts(code,title,slots_json,note) VALUES(?,?,?,?)",
            ("lay_empty_legacy", "历史空槽布局", json.dumps([], ensure_ascii=False), "BUGFIX-11"),
        )
        conn.commit()
        return cur.lastrowid


def _publication_count() -> int:
    with db.connect() as conn:
        return conn.execute("SELECT COUNT(*) c FROM publications").fetchone()["c"]


def _pubs_with_layout(layout_id: int) -> int:
    with db.connect() as conn:
        return conn.execute(
            "SELECT COUNT(*) c FROM publications WHERE layout_id=?", (layout_id,)
        ).fetchone()["c"]


def _refs(client, headers):
    screens = client.get("/api/screens", headers=headers).json()["items"]
    screen = next(s for s in screens if s["code"] == "scr_lobby_side")
    playlists = client.get("/api/playlists", headers=headers).json()["items"]
    playlist = next(p for p in playlists if p["code"] == "pl_lift_loop")
    windows = client.get("/api/windows", headers=headers).json()["items"]
    window = next(w for w in windows if w["code"] == "win_workday")
    return screen, playlist, window


def test_乙路_正式发布绑空槽整笔拒写(bug11_client, bug11_login):
    headers = bug11_login("writer", "writer123")
    empty_id = _seed_legacy_empty_layout()
    screen, playlist, window = _refs(bug11_client, headers)
    before = _publication_count()

    r = bug11_client.post(
        "/api/publish/official",
        headers=headers,
        json={
            "screen_id": screen["id"],
            "playlist_id": playlist["id"],
            "window_id": window["id"],
            "layout_id": empty_id,
            "summary": "空槽绑定正式发布",
        },
    )
    assert r.status_code in (400, 409), f"空槽布局竟被当成可绑齐套: {r.status_code} {r.text}"
    assert _publication_count() == before, "正式发布表零增"
    assert _pubs_with_layout(empty_id) == 0, "账实不符：正式发布绑到了空槽布局"


def test_乙路_影子允许草案_升正拒写(bug11_client, bug11_login):
    headers = bug11_login("writer", "writer123")
    empty_id = _seed_legacy_empty_layout()
    screen, playlist, window = _refs(bug11_client, headers)
    before = _publication_count()

    # 乙路径第一步：影子布局草案可写（只许影子，正式零改）
    sh = bug11_client.post(
        "/api/publish/shadow",
        headers=headers,
        json={
            "screen_id": screen["id"],
            "playlist_id": playlist["id"],
            "window_id": window["id"],
            "layout_id": empty_id,
            "summary": "空槽影子草案",
        },
    )
    assert sh.status_code == 200, sh.text
    shadow_id = sh.json()["id"]
    assert _publication_count() == before, "影子草案阶段正式区零改"
    assert _pubs_with_layout(empty_id) == 0

    # 乙路径升正：空槽必须拒绝，正式区仍零改
    pr = bug11_client.post(f"/api/publish/shadow/{shadow_id}/promote", headers=headers, json={})
    assert pr.status_code in (400, 409), f"空槽影子竟升正成功: {pr.status_code} {pr.text}"
    assert _publication_count() == before, "升正被拒后正式区零改"
    assert _pubs_with_layout(empty_id) == 0


def test_乙路_屏幕分区布局同账_假灯熄灭(bug11_client, bug11_login):
    """室外屏历史绑定空槽布局：屏幕页/分区页/布局页必须同账，不再假绿。"""
    headers = bug11_login("admin", "admin123")
    empty_id = _seed_legacy_empty_layout()
    with db.connect() as conn:
        yard = conn.execute("SELECT id FROM screens WHERE code='scr_yard_e1'").fetchone()
        pl = conn.execute("SELECT id FROM playlists WHERE code='pl_lift_loop'").fetchone()
        win = conn.execute("SELECT id FROM time_windows WHERE code='win_workday'").fetchone()
        conn.execute(
            "INSERT INTO publications(screen_id,playlist_id,window_id,layout_id,version,summary,status,official,published_at,published_by) "
            "VALUES(?,?,?,?,?,?,?,?,?,?)",
            (yard["id"], pl["id"], win["id"], empty_id, 1, "室外空槽历史发布", "published", 1, 0.0, "legacy"),
        )
        conn.commit()

    screens = bug11_client.get("/api/screens", headers=headers).json()["items"]
    ys = next(s for s in screens if s["code"] == "scr_yard_e1")
    assert ys["canvas_state"] == "blank", f"室外绑定空槽后画布应为空白: {ys}"
    assert ys["blank_canvas"] is True
    assert ys["layout_slot_count"] == 0

    zones = bug11_client.get("/api/zones", headers=headers).json()["items"]
    yard_zone = next(z for z in zones if z["code"] == "yard_east")
    assert yard_zone["blank_canvas_screens"] >= 1, "分区页须反映室外空白画布数"

    layouts = bug11_client.get("/api/layouts", headers=headers).json()["items"]
    legacy = next(i for i in layouts if i["code"] == "lay_empty_legacy")
    assert legacy["usable"] is False, "布局页不得把空槽布局显示为可用"
    assert legacy["slot_count"] == 0

    official = bug11_client.get("/api/publish/official", headers=headers).json()["items"]
    pub = next(p for p in official if p["layout_id"] == empty_id)
    assert pub["canvas_state"] == "blank"
    assert pub["layout_slot_count"] == 0
