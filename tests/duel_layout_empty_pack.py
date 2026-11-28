"""BUGFIX-11 并发双请求夹具：duel_layout_empty_pack。

两路并发创建布局，抢同一把「布局创建槽位互斥」。
- 胜方：正常落布局；
- 败方：只留争用痕（change_history action=contend），不落布局行。

该夹具通过 ASGITransport 真正并发进入后端（同步端点由线程池执行）；
若被测代码暴露 _insert_layout 接缝，则让胜方在持锁期间停留 hold_sec，
保证败方必然在锁未释放时发起争用，使红/绿判定确定。
"""
from __future__ import annotations

import asyncio
import time

import httpx

from app import app


def duel_layout_empty_pack(
    payloads,
    headers,
    *,
    monkeypatch=None,
    hold_sec: float = 0.8,
):
    """并发双请求走「布局创建槽位互斥」。

    返回 {"statuses": [...], "bodies": [...], "responses": [...], "paused": bool}。
    """
    paused = False
    if monkeypatch is not None:
        import layouts_svc

        seam = getattr(layouts_svc, "_insert_layout", None)
        if callable(seam):
            first = {"hit": False}

            def _slow_insert(*args, **kwargs):
                if not first["hit"]:
                    first["hit"] = True
                    time.sleep(hold_sec)
                return seam(*args, **kwargs)

            monkeypatch.setattr(layouts_svc, "_insert_layout", _slow_insert)
            paused = True

    async def _gather():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://bugfix11") as ac:
            async def _one(payload):
                resp = await ac.post("/api/layouts", headers=headers, json=payload)
                return {"status": resp.status_code, "body": resp.json()}

            return await asyncio.gather(*(_one(p) for p in payloads))

    responses = asyncio.run(_gather())
    return {
        "responses": responses,
        "statuses": [r["status"] for r in responses],
        "bodies": [r["body"] for r in responses],
        "paused": paused,
    }
