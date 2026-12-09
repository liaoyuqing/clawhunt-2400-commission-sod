"""提成规则接口：注册了 rule.read / rule.edit / rule.approve 权限点。

职责分离用例 ①：同一人不能既提交又审批同一规则版本。
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import CommissionRule
from ..security import Principal, get_principal, require_permission

router = APIRouter(prefix="/api/commission/rules", tags=["commission-rule"])


class RuleCreate(BaseModel):
    title: str
    rate_bps: int = 500


class RuleOut(BaseModel):
    id: str
    title: str
    version: int
    status: str
    rate_bps: int

    @classmethod
    def from_model(cls, r: CommissionRule) -> "RuleOut":
        return cls(id=str(r.id), title=r.title, version=r.version, status=r.status, rate_bps=r.rate_bps)


def _get_or_404(db: Session, rule_id: uuid.UUID) -> CommissionRule:
    rule = db.get(CommissionRule, rule_id)
    if rule is None or rule.deleted_at is not None:
        raise HTTPException(status_code=404, detail="规则不存在")
    return rule


@router.get("", response_model=list[RuleOut])
def list_rules(
    principal: Principal = Depends(require_permission("commission.rule.read")),
    db: Session = Depends(get_db),
):
    # 招商顾问仅看生效版本；其他角色可看全部。
    stmt = select(CommissionRule).where(CommissionRule.deleted_at.is_(None))
    if principal.grant("commission.rule.read") == "effective":
        stmt = stmt.where(CommissionRule.status == "effective")
    return [RuleOut.from_model(r) for r in db.scalars(stmt).all()]


@router.post("", response_model=RuleOut, status_code=201)
def create_rule(
    body: RuleCreate,
    principal: Principal = Depends(require_permission("commission.rule.edit")),
    db: Session = Depends(get_db),
):
    rule = CommissionRule(
        title=body.title,
        rate_bps=body.rate_bps,
        status="draft",
        edited_by=principal.user_id,
        created_by=principal.user_id,
    )
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return RuleOut.from_model(rule)


class SubmitOut(BaseModel):
    id: str
    status: str
    submitted_by: str


@router.post("/{rule_id}/submit", response_model=SubmitOut)
def submit_rule(
    rule_id: uuid.UUID,
    principal: Principal = Depends(require_permission("commission.rule.edit")),
    db: Session = Depends(get_db),
):
    rule = _get_or_404(db, rule_id)
    if rule.status not in ("draft",):
        raise HTTPException(status_code=409, detail="只有草稿版本可提交")
    rule.status = "pending"
    rule.submitted_by = principal.user_id
    db.commit()
    return SubmitOut(id=str(rule.id), status=rule.status, submitted_by=str(principal.user_id))


class ApproveOut(BaseModel):
    id: str
    status: str
    approved_by: str
    sod_violation: bool


@router.post("/{rule_id}/approve", response_model=ApproveOut)
def approve_rule(
    rule_id: uuid.UUID,
    principal: Principal = Depends(require_permission("commission.rule.approve")),
    db: Session = Depends(get_db),
):
    rule = _get_or_404(db, rule_id)
    # 职责分离 ①：审批人不能是该版本的提交人（也不能是编辑人）。
    if rule.submitted_by is not None and rule.submitted_by == principal.user_id:
        raise HTTPException(status_code=403, detail="职责分离：提交人不能审批同一规则版本")
    if rule.edited_by is not None and rule.edited_by == principal.user_id:
        raise HTTPException(status_code=403, detail="职责分离：规则编辑人不能审批同一规则版本")
    rule.status = "effective"
    rule.approved_by = principal.user_id
    db.commit()
    return ApproveOut(id=str(rule.id), status=rule.status, approved_by=str(principal.user_id), sod_violation=False)
