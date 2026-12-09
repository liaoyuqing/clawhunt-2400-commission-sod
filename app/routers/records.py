"""提成记录接口：注册 record.read_own / record.read_all 权限点。

职责分离用例 ④：招商顾问看不到他人金额（列表、详情、试算、月结单 4 类接口）。
职责分离用例 ⑤：系统管理员看不到任何提成金额。
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import CommissionRecord
from ..security import Principal, get_principal

router = APIRouter(prefix="/api/commission/records", tags=["commission-record"])


class RecordOut(BaseModel):
    id: str
    member_label: str
    amount_cents: int
    month: str
    advisor_id: str


def _record_out(r: CommissionRecord) -> RecordOut:
    return RecordOut(
        id=str(r.id),
        member_label=r.member_label,
        amount_cents=r.amount_cents,
        month=r.month,
        advisor_id=str(r.advisor_id),
    )


def _scopes(principal: Principal) -> tuple[str, str]:
    return principal.grant("commission.record.read_own"), principal.grant("commission.record.read_all")


@router.get("")
def list_records(
    principal: Principal = Depends(get_principal),
    db: Session = Depends(get_db),
):
    """列表：无 record 权限返回 403；read_all 返回本会所/全部；read_own 仅本人。"""
    own_scope, all_scope = _scopes(principal)
    if own_scope == "none" and all_scope == "none":
        raise HTTPException(status_code=403, detail="无权访问提成记录")
    stmt = select(CommissionRecord).where(CommissionRecord.deleted_at.is_(None))
    if all_scope == "none":
        stmt = stmt.where(CommissionRecord.advisor_id == principal.user_id)
    elif all_scope == "site" and principal.site_id is not None:
        stmt = stmt.where(CommissionRecord.site_id == principal.site_id)
    rows = db.scalars(stmt).all()
    return {"items": [_record_out(r) for r in rows], "count": len(rows)}


@router.get("/{record_id}")
def get_record(
    record_id: uuid.UUID,
    principal: Principal = Depends(get_principal),
    db: Session = Depends(get_db),
):
    """详情：他人记录对只有 read_own 的角色返回 403。"""
    own_scope, all_scope = _scopes(principal)
    if own_scope == "none" and all_scope == "none":
        raise HTTPException(status_code=403, detail="无权访问提成记录")
    rec = db.get(CommissionRecord, record_id)
    if rec is None or rec.deleted_at is not None:
        raise HTTPException(status_code=404, detail="记录不存在")
    if all_scope == "none" and rec.advisor_id != principal.user_id:
        raise HTTPException(status_code=403, detail="看不到他人金额")
    return _record_out(rec)


class CalcIn(BaseModel):
    member_label: str
    base_amount_cents: int


class CalcOut(BaseModel):
    member_label: str
    commission_cents: int
    rate_bps: int
    target_advisor_id: str


@router.post("/calc")
def calc_commission(
    body: CalcIn,
    advisor_id: uuid.UUID | None = Query(default=None),
    principal: Principal = Depends(get_principal),
):
    """试算：指定他人 advisor_id 时，无 read_all 权限返回 403。"""
    own_scope, all_scope = _scopes(principal)
    if own_scope == "none" and all_scope == "none":
        raise HTTPException(status_code=403, detail="无权试算提成")
    target = advisor_id or principal.user_id
    if target != principal.user_id and all_scope == "none":
        raise HTTPException(status_code=403, detail="看不到他人金额")
    rate_bps = 500
    commission = (body.base_amount_cents * rate_bps) // 10000
    return CalcOut(
        member_label=body.member_label,
        commission_cents=commission,
        rate_bps=rate_bps,
        target_advisor_id=str(target),
    )
