"""月结单接口：注册 statement.manage / statement.lock 权限点。

职责分离用例 ③：规则编辑人不能锁定月结单。
职责分离用例 ④（第 3/4 类）：招商顾问看不到他人月结单、试算金额。
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import CommissionRecord, CommissionStatement
from ..security import Principal, get_principal, require_permission

router = APIRouter(prefix="/api/commission/statements", tags=["commission-statement"])


class StatementOut(BaseModel):
    id: str
    month: str
    status: str
    locked_by: str | None


def _out(s: CommissionStatement) -> StatementOut:
    return StatementOut(id=str(s.id), month=s.month, status=s.status, locked_by=str(s.locked_by) if s.locked_by else None)


@router.get("")
def list_statements(
    principal: Principal = Depends(get_principal),
    db: Session = Depends(get_db),
):
    """月结单：

    - 有 statement.manage / statement.lock（主管/财务）：返回全部
    - 只有 read_own（招商顾问）：只能看到自己的汇总金额；返回自己的月度汇总，
      不返回他人明细；无任何 statement/record 权限：403
    """
    can_manage = principal.has("commission.statement.manage") or principal.has("commission.statement.lock")
    own = principal.grant("commission.record.read_own")
    if not can_manage and own == "none":
        raise HTTPException(status_code=403, detail="无权访问月结单")
    if can_manage:
        rows = db.scalars(select(CommissionStatement).where(CommissionStatement.deleted_at.is_(None))).all()
        return {"items": [_out(s) for s in rows], "count": len(rows)}
    # 只有 read_own：只返回本人月度汇总（金额仅本人）
    recs = db.scalars(
        select(CommissionRecord).where(
            CommissionRecord.advisor_id == principal.user_id,
            CommissionRecord.deleted_at.is_(None),
        )
    ).all()
    total = sum(r.amount_cents for r in recs)
    return {"self_monthly_total_cents": total, "items": [], "count": 0}


@router.post("/{statement_id}/lock", response_model=StatementOut)
def lock_statement(
    statement_id: uuid.UUID,
    principal: Principal = Depends(require_permission("commission.statement.lock")),
    db: Session = Depends(get_db),
):
    stmt = db.get(CommissionStatement, statement_id)
    if stmt is None or stmt.deleted_at is not None:
        raise HTTPException(status_code=404, detail="月结单不存在")
    # 职责分离 ③：规则编辑人不能锁定月结单（含曾编辑规则的本人）。
    if stmt.rule_editor_id is not None and stmt.rule_editor_id == principal.user_id:
        raise HTTPException(status_code=403, detail="职责分离：规则编辑人不能锁定月结单")
    stmt.status = "locked"
    stmt.locked_by = principal.user_id
    db.commit()
    db.refresh(stmt)
    return _out(stmt)
