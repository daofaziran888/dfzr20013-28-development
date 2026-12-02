"""人员资质授权领域服务：记录谁有资格确认需要实际能力授权的佩饰步骤。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class QualificationService(BaseModuleService):
    MODULE = "qualification"
    ENTITY = "人员资质授权"
    OPERATION_TERM = "确认授权"
    ACTION_HOLD = None
    LIST_FIELDS = [
        "人员姓名", "资质编号", "授权环节", "授权步骤", "有效期至",
        "登记编号", "负责人", "生效版本", "备注说明",
    ]
    REQUIRED_FIELDS = ["人员姓名", "资质编号", "授权环节", "有效期至"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"确认授权": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
