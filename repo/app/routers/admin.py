"""管理接口：权限矩阵、种子数据、自检。"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Permission, Role, RolePermission
from ..rbac import DEFAULT_ROLE_PERMISSIONS, PERMISSIONS, ROLES, permission_matrix

router = APIRouter(prefix="/api/commission", tags=["commission-admin"])


@router.get("/permissions/matrix")
def matrix():
    """返回 9 权限点 × 5 角色的默认映射矩阵。"""
    return {"permissions": [p for p, _ in PERMISSIONS], "roles": [r for r, _ in ROLES], "rows": permission_matrix()}


@router.get("/permissions/registered")
def registered(db: Session = Depends(get_db)):
    """返回数据库中已注册的权限点与默认映射（迁移后可见）。"""
    perms = db.scalars(select(Permission).where(Permission.deleted_at.is_(None))).all()
    rps = db.scalars(select(RolePermission).where(RolePermission.deleted_at.is_(None))).all()
    return {
        "permission_count": len(perms),
        "permissions": [p.code for p in perms],
        "mappings": {f"{rp.role_code}:{rp.permission_code}": rp.scope for rp in rps},
    }
