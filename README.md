# 会员空间平台 · 提成权限点注册与职责分离（S6-COMM-022）

本工单交付三部分：**9 个提成权限点注册迁移**、**默认角色映射配置**、**权限与职责分离自动化测试**，并输出 **权限矩阵** 与 **测试报告**。

技术栈：Python 3.11+ / FastAPI / SQLAlchemy 2.0 / Alembic / Pydantic 2。业务表统一含 `id(UUID)`、`org_id`、`site_id`、`created_at`、`created_by`、`updated_at`、`deleted_at`（软删除）；金额一律以「分」存整数；配置与密钥只从环境变量读取；未引入任何向境外发送数据的第三方 SDK。

## 目录结构

```
app/
  rbac.py        提成权限点/角色/默认映射的单一事实源 + 权限矩阵生成
  models.py      SQLAlchemy 2.0 ORM（业务表统一列）
  security.py    Principal、权限判定、权限依赖（require_permission/require_scope）
  seed.py        幂等注册 9 权限点 / 5 角色 / 默认映射
  routers/
    rules.py         commission.rule.read / edit / approve（SoD①）
    records.py       commission.record.read_own / read_all（SoD④⑤，列表/详情/试算）
    adjustments.py   commission.adjust.request / approve（SoD②）
    statements.py    commission.statement.manage / lock（SoD③④，月结单）
    admin.py         权限矩阵与已注册权限查询
alembic/versions/0001_commission_permissions.py   注册权限点+角色+默认映射+建表
tests/
  test_permissions.py    权限点注册与权限矩阵（AC3）
  test_sod.py            五类职责分离用例 + 反向对照（AC1/AC2）
  test_dev_headers_gate.py  开发请求头默认关闭、伪造 X-Roles 被拒 401、生产禁止开启 dev 头（安全）
scripts/
  gen_matrix.py     生成 docs/PERMISSIONS_MATRIX.md
  evidence.py       生成 docs/checks/ac-states.log（真实请求）
docs/PERMISSIONS_MATRIX.md   9×5 权限矩阵
docs/checks/                  pytest.log / alembic-upgrade.log / ac-states.log
```

## 安装

```bash
python -m venv .venv
. .venv/Scripts/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## 运行测试（逐条与预期输出）

```bash
python -m pytest -v
```

预期：`23 passed`（`test_permissions.py` 6 项 + `test_sod.py` 13 项 + `test_dev_headers_gate.py` 4 项），EXIT=0。真实日志见 `docs/checks/pytest.log`、截图见 `docs/checks/pytest-output.png`。

生成权限矩阵与 AC 证据：

```bash
python scripts/gen_matrix.py     # 预期输出: wrote ...PERMISSIONS_MATRIX.md (9 rows x 5 roles)
python scripts/evidence.py       # 预期输出: AC1/AC2/AC3/SEC 共 11 行逐行 PASS，写入 docs/checks/ac-states.log
```

## 数据库迁移（注册权限点）

配置只从环境变量读取。默认 `DATABASE_URL` 为本地 SQLite（便于离线复现）；生产/联调注入 PostgreSQL 16：

```bash
export DATABASE_URL="postgresql+psycopg://<user>:<pwd>@<host>:<port>/<db>"
python -m alembic upgrade head
```

迁移 `0001_commission_permissions` 会建全部业务表并批量写入：**9 个权限点、5 个角色、11 条默认映射**。验证（SQLite 实测）：

```
perms 9
roles 5
maps 11
```

### 真实 PostgreSQL 16 复跑（专用 schema，不触碰他人数据）

同一套迁移与 23 条用例已在真实 **PostgreSQL 16.16 + pgvector 0.8.7** 上复跑全绿（证据：`docs/checks/alembic-pg16.log`、`docs/checks/pytest-pg16.log`）。做法：设置 `TEST_DATABASE_URL`（或让 `DATABASE_URL` 为 `postgresql+psycopg://...`）时，`tests/conftest.py` 自动改用该库上的**专用 schema**（`APP_SCHEMA`，默认 `pid2400_verify`）建表/清表/seed，`alembic/env.py` 同样把 search_path 与 version_table 指向该 schema；不设置时保持内存 SQLite 行为。

```bash
export TEST_DATABASE_URL="postgresql+psycopg://<user>:<pwd>@<host>:<port>/<db>"
export APP_SCHEMA=pid2400_verify
python -m alembic upgrade head   # -> 9/5/11，见 alembic-pg16.log
python -m pytest -q              # -> 23 passed，见 pytest-pg16.log
```

注意：口令只在运行时环境变量中使用，绝不写入仓库、正文或日志；正文与代码中不出现任何真实地址与凭据（日志只保留 schema 名与变量名）。

## 权限矩阵（9 权限点 × 5 角色）

| 权限点 | 招商顾问 | 招商主管 | 运营主管/会所负责人 | 财务(只读) | 系统管理员 |
| --- | --- | --- | --- | --- | --- |
| commission.rule.read | effective | all | - | - | - |
| commission.rule.edit | - | all | - | - | - |
| commission.rule.approve | - | - | all | - | - |
| commission.record.read_own | own | - | - | - | - |
| commission.record.read_all | - | site | - | all | - |
| commission.adjust.request | - | site | - | - | - |
| commission.adjust.approve | - | - | all | - | - |
| commission.statement.manage | - | site | - | - | - |
| commission.statement.lock | - | - | - | all | - |

取值：all=全部、site=本会所、own=仅本人、effective=仅生效版本、-=无。完整 Markdown 见 `docs/PERMISSIONS_MATRIX.md`（由 `scripts/gen_matrix.py` 从 `app/rbac.py` 生成）。

## 职责分离（SoD）实现要点

- **① 同一人不能既提交又审批同一规则版本**：`POST /api/commission/rules/{id}/approve` 校验 `submitted_by == 当前用户`（或 `edited_by == 当前用户`）即返回 403。
- **② 同一人不能既申请又审批同一调整**：`POST /api/commission/adjustments/{id}/approve` 校验 `requested_by == 当前用户` 即 403。
- **③ 规则编辑人不能锁定月结单**：`POST /api/commission/statements/{id}/lock` 校验 `rule_editor_id == 当前用户` 即 403。
- **④ 招商顾问看不到他人金额**：列表仅返回 `advisor_id==本人`；详情对他人记录 403；试算指定他人 `advisor_id` 返回 403；月结单只返回本人月度合计、不返回他人明细。
- **⑤ 系统管理员看不到任何提成金额**：`sys_admin` 无任何权限映射，记录/试算/月结单/规则均 403。

每条用例在 `tests/test_sod.py` 中都配有**正向对照**（不同人分权可成功）与**反向对照**（主管能看到他人数据），证明拦截源于权限而非接口失效。

## 对接点（S2-IAM）

本单依赖 `S2-IAM`（身份、角色与数据范围），尚未落地，按约定用接口桩先行：

- 身份注入点：`app/security.py: get_principal()`。**开发请求头身份默认关闭**：只有显式设置环境变量 `AUTH_DEV_HEADERS=1` 或 `APP_ENV=test` 时才接受 `X-User-Id` / `X-Roles` / `X-Site-Id`；生产环境必须由 S2-IAM 中间件注入 `Principal`（`user_id`、`roles`、`site_id`），未开启开关时任何携带这些请求头的请求一律返回 401，**无法通过伪造 `X-Roles` 提权**。测试在 `tests/conftest.py` 顶部显式开启该开关，`tests/test_dev_headers_gate.py` 做反向对照（关闭时伪造头 401）。
- **生产硬约束**：`app/main.py` 在导入即校验，若 `APP_ENV=production` 与 `AUTH_DEV_HEADERS=1` 同时出现则 `raise RuntimeError`，进程以非 0 退出（本地实测 EXIT=1），不允许带着「客户端自报角色」的提权开关上线；用例 `test_production_with_dev_headers_refuses_startup` 用子进程验证（生产+开关 → 非 0 退出；仅生产 → 正常加载）。**已知边界**：dev 头桩仅为本地/测试便利，生产部署必须不设置 `AUTH_DEV_HEADERS`，并由 S2-IAM 中间件注入 `Principal`。
- 角色数据：`app/rbac.py: DEFAULT_ROLE_PERMISSIONS` 与 `app/models.py` 的 `roles/role_permissions` 表；接入后将由 IAM 的角色/权限中心读取，`scope` 语义保持不变。
- 数据范围：`site`（本会所）由 `Principal.site_id` 体现；IAM 提供的数据范围映射直接映射到 `scope`。

## 配置与保密

- 仅使用虚构测试数据（会员甲/会员乙、advisor1 等），不含任何真实个人信息或企业信息；交付物不出现客户名称。
- 数据库连接串、口令只从环境变量读取，不落仓库、正文、日志。
