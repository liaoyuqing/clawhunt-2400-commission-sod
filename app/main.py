"""FastAPI 应用入口。

提供提成权限点注册、默认角色映射与职责分离校验的 REST 接口。
启动后访问 /docs 查看 OpenAPI。
"""
from __future__ import annotations

from fastapi import FastAPI

from .routers import adjustments, admin, records, rules, statements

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
