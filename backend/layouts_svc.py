"""屏幕布局槽位。"""
from __future__ import annotations

import json
from fastapi import APIRouter, Header, HTTPException

from audit_svc import write_history
from auth import current_user, require_writer
from db import connect, rows_to_list
from layout_ledger import layout_ledger, parse_slots, slot_count_of
from locks import acquire_exclusive, release
from validators import require_code, require_slots, require_title

router = APIRouter(prefix="/api/layouts", tags=["layouts"])

# BUGFIX-11「布局创建槽位互斥」：布局册为全局共享序列，创建须串行化。
LAYOUT_CREATE_LOCK = "layout:create"


def _insert_layout(conn, code: str, title: str, slots: list, note: str) -> int:
    cur = conn.execute(
        "INSERT INTO layouts(code,title,slots_json,note) VALUES(?,?,?,?)",
        (code, title, json.dumps(slots, ensure_ascii=False), note),
    )
    return cur.lastrowid


def _decorate(row: dict) -> dict:
    slots = parse_slots(row.get("slots_json"))
    row["slots"] = slots
    row["slot_count"] = len(slots)
    row["usable"] = len(slots) > 0
    return row


@router.get("")
def list_layouts(authorization: str | None = Header(default=None)):
    current_user(authorization)
    with connect() as conn:
        rows = rows_to_list(conn.execute("SELECT * FROM layouts ORDER BY id").fetchall())
    return {"items": [_decorate(r) for r in rows]}


@router.post("")
def create_layout(body: dict, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    require_writer(user)
    code = require_code(body.get("code"), "布局编码")
    title = require_title(body.get("title"), "布局标题")
    # 空槽位整笔拒写：必须在取锁与落库之前拦截，保证正式布局册零增。
    slots = require_slots(body.get("slots"))

    try:
        acquire_exclusive(LAYOUT_CREATE_LOCK, user["username"])
    except HTTPException as exc:
        if exc.status_code == 409:
            # 败方只留争用痕：不落布局行，不指向任何真实布局实体。
            write_history("layout", -1, "contend", f"争用布局创建锁 {code}", user["username"])
        raise
    try:
        with connect() as conn:
            try:
                lid = _insert_layout(conn, code, title, slots, body.get("note") or "")
                conn.commit()
            except Exception as exc:
                raise HTTPException(409, f"布局编码冲突: {exc}") from exc
        write_history("layout", lid, "create", f"创建布局 {code}", user["username"])
        return {"id": lid, "code": code, "slot_count": slot_count_of(json.dumps(slots))}
    finally:
        release(LAYOUT_CREATE_LOCK, user["username"])
