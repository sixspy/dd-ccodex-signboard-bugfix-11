"""BUGFIX-11 布局槽位 ↔ 发布绑定 跨表账实工具。

所有读侧（布局、发布、屏幕、分区、总览、历史）统一走这里解析槽位，
保证同一条账实口径：槽位数为 0 的布局绑定到正式发布即为「空白画布」，
不得在任一页面显示为可用。禁止各页各自算一套造成假绿。
"""
from __future__ import annotations

import json

from fastapi import HTTPException

CANVAS_OK = "ok"
CANVAS_BLANK = "blank"
CANVAS_UNBOUND = "unbound"


def parse_slots(slots_json) -> list:
    """把 slots_json 解析成槽位列表；任何异常一律视为零槽。"""
    if not slots_json:
        return []
    try:
        data = json.loads(slots_json)
    except (TypeError, ValueError):
        return []
    return data if isinstance(data, list) else []


def slot_count_of(slots_json) -> int:
    return len(parse_slots(slots_json))


def layout_ledger(layout_id, slots_json) -> dict:
    """单个布局的账实视图。

    - 未绑布局：unbound；
    - 已绑零槽布局：blank（画布空白，禁止当成可绑齐套）；
    - 已绑有槽布局：ok。
    """
    if not layout_id:
        return {
            "layout_id": None,
            "layout_slot_count": 0,
            "canvas_state": CANVAS_UNBOUND,
            "usable": False,
        }
    count = slot_count_of(slots_json)
    usable = count > 0
    return {
        "layout_id": layout_id,
        "layout_slot_count": count,
        "canvas_state": CANVAS_OK if usable else CANVAS_BLANK,
        "usable": usable,
    }


def assert_layout_exists(conn, layout_id) -> None:
    """影子草案阶段只校验布局存在，不要求已齐套。"""
    if not layout_id:
        return
    if not conn.execute("SELECT id FROM layouts WHERE id=?", (layout_id,)).fetchone():
        raise HTTPException(404, "布局不存在")


def assert_layout_bindable(conn, layout_id) -> dict:
    """发布绑定时跨表联查布局槽位账实。

    - 未指定布局：允许（沿用无布局发布，历史行为）；
    - 指定布局但不存在：404；
    - 指定布局但零槽：409，禁止当成可绑齐套。
    返回布局行（含槽位数），供调用方同事务写账。
    """
    if not layout_id:
        return {"layout_id": None, "layout_slot_count": 0}
    row = conn.execute("SELECT * FROM layouts WHERE id=?", (layout_id,)).fetchone()
    if not row:
        raise HTTPException(404, "布局不存在")
    count = slot_count_of(row["slots_json"])
    if count < 1:
        raise HTTPException(409, "布局无槽位，不可绑定发布")
    return {"layout_id": row["id"], "layout_slot_count": count}
