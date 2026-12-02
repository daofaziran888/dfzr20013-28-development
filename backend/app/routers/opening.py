"""开场准备凭据路由：无接替人员开场办理的专用入口。

通用资源路由只管列表/登记/动作；缺勤、批准、安全开场、候补补签等
有业务前置条件的办理走本路由，业务判断全部落在 OpeningReadinessService。
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.schemas import (
    AbsenceIdPayload,
    AbsencePayload,
    ApprovalPayload,
    BackupSigninPayload,
    CredentialPayload,
    OpenRequestPayload,
    StepPayload,
)
from app.services import opening_service, service_for

router = APIRouter(prefix="/api/opening-readiness", tags=["开场准备凭据"])


def _reply(entry: dict[str, Any] | None, message: str) -> JSONResponse:
    status_code = 200 if entry is not None else 422
    return JSONResponse(
        status_code=status_code,
        content={"ok": entry is not None, "message": message, "entry": entry},
    )


@router.get("/credentials")
def list_credentials(status: str | None = None, page: int = 1, size: int = 20) -> dict[str, Any]:
    items, total = opening_service.list_entries(status=status, page=page, size=size)
    return {"items": items, "total": total, "page": page, "size": size}


@router.get("/credentials/{cred_id}")
def get_credential(cred_id: int) -> JSONResponse:
    cred = opening_service.get_entry(cred_id)
    if cred is None:
        return _reply(None, f"开场准备凭据 {cred_id} 不存在或已归档")
    return JSONResponse(
        content={
            "ok": True,
            "message": "凭据读取成功",
            "entry": opening_service.credential_view(cred),
        }
    )


@router.post("/credentials")
def create_credential(payload: CredentialPayload) -> JSONResponse:
    entry, message = opening_service.create_credential(payload.values)
    return _reply(entry, message)


@router.post("/credentials/{cred_id}/absence")
def report_absence(cred_id: int, payload: AbsencePayload) -> JSONResponse:
    entry, message = opening_service.report_absence(
        cred_id, payload.staff,
        payload.backup_eta_minutes, payload.original_wait_minutes,
    )
    return _reply(entry, message)


@router.post("/credentials/{cred_id}/absence/close")
def close_absence(cred_id: int, payload: AbsenceIdPayload) -> JSONResponse:
    entry, message = opening_service.close_absence(cred_id, payload.absence_id)
    return _reply(entry, message)


@router.post("/credentials/{cred_id}/approvals")
def approve_variant(cred_id: int, payload: ApprovalPayload) -> JSONResponse:
    entry, message = opening_service.approve_variant(
        cred_id, payload.absence_id, payload.variant, payload.controller)
    return _reply(entry, message)


@router.post("/credentials/{cred_id}/steps")
def complete_step(cred_id: int, payload: StepPayload) -> JSONResponse:
    entry, message = opening_service.complete_step(
        cred_id, payload.step_code, payload.staff, payload.qualification_code)
    return _reply(entry, message)


@router.post("/credentials/{cred_id}/open-requests")
def request_open(cred_id: int, payload: OpenRequestPayload) -> JSONResponse:
    entry, message = opening_service.request_open(
        cred_id, payload.absence_id, payload.variant, payload.mode, payload.controller)
    return _reply(entry, message)


@router.post("/credentials/{cred_id}/ceremony-started")
def mark_ceremony_started(cred_id: int) -> JSONResponse:
    entry, message = opening_service.mark_ceremony_started(cred_id)
    return _reply(entry, message)


@router.post("/credentials/{cred_id}/backup-signin")
def backup_signin(cred_id: int, payload: BackupSigninPayload) -> JSONResponse:
    entry, message = opening_service.backup_signin(
        cred_id, payload.staff, payload.qualification_code)
    return _reply(entry, message)


@router.get("/credentials/{cred_id}/recoverable")
def recoverable_steps(cred_id: int) -> JSONResponse:
    cred, message, recoverable, blocked = opening_service.recoverable_steps(cred_id)
    if cred is None:
        return _reply(None, message)
    return JSONResponse(
        content={
            "ok": True,
            "message": message,
            "entry": opening_service.credential_view(cred),
            "recoverable_steps": recoverable,
            "blocked_segments": blocked,
        }
    )


@router.get("/ceremony-links/{ceremony_id}")
def ceremony_link(ceremony_id: int) -> dict[str, Any]:
    return opening_service.ceremony_link_info(ceremony_id)


# 人员资质授权走通用资源接口，这里暴露模块存在性便于前端核对字段。
@router.get("/qualification-fields")
def qualification_fields() -> dict[str, Any]:
    service = service_for("qualification")
    return {
        "module": service.MODULE,
        "fields": service.LIST_FIELDS,
        "statuses": service.STATUS_ORDER,
        "actions": list(service.ACTION_RULES),
    }
