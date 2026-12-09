"""提成调整接口：注册 adjust.request / adjust.approve 权限点。

职责分离用例 ②：同一人不能既申请又审批同一调整。
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import CommissionAdjustment
from ..security import Principal, require_permission

router = APIRouter(prefix="/api/commission/adjustments", tags=["commission-adjust"])


class AdjustIn(BaseModel):
    member_label: str
    amount_cents: int


class AdjustOut(BaseModel):
    id: str
    member_label: str
    amount_cents: int
    status: str
    requested_by: str | None
    approved_by: str | None


def _out(a: CommissionAdjustment) -> AdjustOut:
    return AdjustOut(
        id=str(a.id),
        member_label=a.member_label,
        amount_cents=a.amount_cents,
        status=a.status,
        requested_by=str(a.requested_by) if a.requested_by else None,
        approved_by=str(a.approved_by) if a.approved_by else None,
    )


@router.post("", response_model=AdjustOut, status_code=201)
def request_adjustment(
    body: AdjustIn,
    principal: Principal = Depends(require_permission("commission.adjust.request")),
    db: Session = Depends(get_db),
):
    adj = CommissionAdjustment(
        member_label=body.member_label,
        amount_cents=body.amount_cents,
        status="pending",
        requested_by=principal.user_id,
        created_by=principal.user_id,
    )
    db.add(adj)
    db.commit()
    db.refresh(adj)
    return _out(adj)


@router.post("/{adjust_id}/approve", response_model=AdjustOut)
def approve_adjustment(
    adjust_id: uuid.UUID,
    principal: Principal = Depends(require_permission("commission.adjust.approve")),
    db: Session = Depends(get_db),
):
    adj = db.get(CommissionAdjustment, adjust_id)
    if adj is None or adj.deleted_at is not None:
        raise HTTPException(status_code=404, detail="调整不存在")
    # 职责分离 ②：申请人不能审批同一调整。
    if adj.requested_by is not None and adj.requested_by == principal.user_id:
        raise HTTPException(status_code=403, detail="职责分离：申请人不能审批同一调整")
    adj.status = "approved"
    adj.approved_by = principal.user_id
    db.commit()
    db.refresh(adj)
    return _out(adj)
