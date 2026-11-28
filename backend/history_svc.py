"""变更历史。"""
from __future__ import annotations

from fastapi import APIRouter, Header

from auth import current_user
from db import connect, rows_to_list

router = APIRouter(prefix="/api/history", tags=["history"])

CONTEND_ACTION = "contend"


@router.get("")
def list_history(limit: int = 100, authorization: str | None = Header(default=None)):
    current_user(authorization)
    with connect() as conn:
        rows = rows_to_list(
            conn.execute(
                "SELECT * FROM change_history ORDER BY id DESC LIMIT ?",
                (max(1, min(limit, 300)),),
            ).fetchall()
        )
    # BUGFIX-11：败方只留争用痕。此处把 contend 单列标记，
    # 既可在历史页区分「真实变更」与「互斥争用」，也不影响正式变更计数。
    for r in rows:
        r["is_contend"] = r["action"] == CONTEND_ACTION
    contend = [r for r in rows if r["is_contend"]]
    return {"items": rows, "contend_count": len(contend), "contend": contend}
