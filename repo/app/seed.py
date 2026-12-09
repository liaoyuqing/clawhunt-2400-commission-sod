"""种子数据：注册 9 权限点、5 角色、默认映射（幂等）。"""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Permission, Role, RolePermission
from .rbac import DEFAULT_ROLE_PERMISSIONS, PERMISSIONS, ROLES


def seed(db: Session, org_id: uuid.UUID | None = None) -> dict[str, int]:
    org_id = org_id or uuid.uuid4()
    added_perm = 0
    for code, name in PERMISSIONS:
        exists = db.scalar(select(Permission).where(Permission.code == code))
        if exists is None:
            db.add(Permission(code=code, name=name, org_id=org_id))
            added_perm += 1
    added_role = 0
    for code, name in ROLES:
        exists = db.scalar(select(Role).where(Role.code == code))
        if exists is None:
            db.add(Role(code=code, name=name, org_id=org_id))
            added_role += 1
    db.flush()
    added_map = 0
    for role_code, perms in DEFAULT_ROLE_PERMISSIONS.items():
        for perm_code, scope in perms.items():
            exists = db.scalar(
                select(RolePermission).where(
                    RolePermission.role_code == role_code,
                    RolePermission.permission_code == perm_code,
                )
            )
            if exists is None:
                db.add(
                    RolePermission(
                        role_code=role_code,
                        permission_code=perm_code,
                        scope=scope,
                        org_id=org_id,
                    )
                )
                added_map += 1
    db.commit()
    return {"permissions_added": added_perm, "roles_added": added_role, "mappings_added": added_map}
