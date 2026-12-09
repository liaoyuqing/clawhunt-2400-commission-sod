"""FastAPI 应用入口。

提供提成权限点注册、默认角色映射与职责分离校验的 REST 接口。
启动后访问 /docs 查看 OpenAPI。
"""
from __future__ import annotations

import os

from fastapi import FastAPI

from .routers import adjustments, admin, records, rules, statements

# 生产硬约束：dev 请求头身份允许客户端自报 X-Roles（可用于提权），
# 因此 APP_ENV=production 与 AUTH_DEV_HEADERS=1 同时出现时，进程启动即失败（非 0 退出），
# 不允许「带着提权开关上线」。测试见 tests/test_dev_headers_gate.py::test_production_with_dev_headers_refuses_startup。
if os.environ.get("APP_ENV") == "production" and os.environ.get("AUTH_DEV_HEADERS") == "1":
    raise RuntimeError(
        "生产环境禁止 AUTH_DEV_HEADERS=1：身份必须由 S2-IAM 中间件注入 Principal，"
        "dev 请求头身份仅允许在本地/测试环境使用"
    )

app = FastAPI(
    title="会员空间平台 · 提成权限点与职责分离",
    version="1.0.0",
    description="S6-COMM-022 提成权限点注册与职责分离演示服务",
)

app.include_router(rules.router)
app.include_router(records.router)
app.include_router(adjustments.router)
app.include_router(statements.router)
app.include_router(admin.router)


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}
