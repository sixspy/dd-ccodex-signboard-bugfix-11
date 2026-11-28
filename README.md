# 楼宇数字标牌编排（signboard）

**所属领域：应用开发 · 子方向：全栈开发**

全栈产品：素材入库 → 屏幕台账 → 播放清单 → 时段窗 → 发布上屏 → 紧急撤屏 → 单屏覆盖 → 变更历史 → 在线求值。

## 骨架一句话

楼宇屏幕按清单与时段窗编排内容，发布须版本落库才能上屏，紧急撤屏与变更历史同源。

## H3 切口候选（写路径互斥 · 须择一）

1. **发布上屏**：同事务写入正式播放配置并升版本锁旧版，或只写影子发布草案、升正时原子落正式区（正式区升正前零改）。
2. **紧急撤屏**：同事务立即写正式空屏并记变更，或影子撤屏草案确认后原子撤屏。
3. **单屏覆盖**：同事务写正式覆盖条目，或影子覆盖草案升正。

正确性口径只能走甲乙中的一种且两边不得混用。

### signboard-bugfix-11 · 空槽布局埋雷案（当班封死）

**缺陷**：布局创建跳过槽位非空校验，空槽位布局落正式布局册；室外屏绑定后画布空白，布局页却显示可用（假绿）。

**正确性口径（两边不得混用）**：

- **甲路径**（正式发布）：空槽位布局**整笔拒写**，正式布局册**零增**、正式发布表**零增**。空槽位请求在取锁与落库前拦截，连 `create` 变更痕也不落。
- **乙路径**（影子草案）：空槽位**只许影子布局草案**（`POST /api/publish/shadow` 可写），**升正必被拦**（`promote` 409），正式区**零改**。

**互斥**：`布局创建槽位互斥`（`layout:create`）。两路并发创建一胜一败，**败方只留争用痕**（`change_history` action=`contend`，`entity_id=-1`），不落布局行、不指向真实布局。

**账实同源**：布局槽位与发布绑定走 `layout_ledger` 同事务跨表联查（读侧 LEFT JOIN `layouts.slots_json`），布局页、发布上屏页、屏幕页、分区页、总览页对零槽绑定一律判 `blank`，不再假绿。

**红测落盘**（分离文件，测试器须先见红）：`tests/bug_lay_empty_red.py`、`tests/bug_lay_bind_mirage.py`、`tests/bug_lay_race.py`，并发走 `tests/duel_layout_empty_pack.py`。

## 一键起环境

```bash
docker compose up -d --build
```

浏览器：http://localhost:11730

- `admin` / `admin123`（管理员）
- `writer` / `writer123`（编排员）
- `viewer` / `viewer123`（只读）

## 本地开发

```powershell
cd projects/18-signboard
$env:PYTHONPATH="backend"
python -m uvicorn app:app --app-dir backend --reload --port 8030
python -m pytest
python scripts/count_loc.py
```

## 空桩

- 远程推屏桥（`remote_push`）
- 媒资中台桥接（`media_bridge`）

接口固定返回 501，题面可点名。
