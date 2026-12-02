"""通用接口契约；模块字段由领域服务持有，不再为每个模块复制一份模型类。"""
from __future__ import annotations

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class PageResult(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int = 1
    size: int = 20


class ActionResult(BaseModel):
    ok: bool
    message: str
    entry: dict[str, Any] | None = None


class EntryPayload(BaseModel):
    values: dict[str, Any] = Field(default_factory=dict)
    remark: str | None = None


class ActionPayload(BaseModel):
    action: str
    remark: str | None = None


class CredentialPayload(BaseModel):
    values: dict[str, Any] = Field(default_factory=dict)


class AbsencePayload(BaseModel):
    staff: str
    backup_eta_minutes: int = 0
    original_wait_minutes: int = 0


class AbsenceIdPayload(BaseModel):
    absence_id: int


class ApprovalPayload(BaseModel):
    absence_id: int
    variant: str
    controller: str | None = None


class StepPayload(BaseModel):
    step_code: str
    staff: str
    qualification_code: str | None = None


class OpenRequestPayload(BaseModel):
    absence_id: int
    variant: str
    mode: str
    controller: str | None = None


class BackupSigninPayload(BaseModel):
    staff: str
    qualification_code: str | None = None
