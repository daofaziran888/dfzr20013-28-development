"""开场准备凭据领域服务。

妆发临时缺勤且无人补位时，妆发造型与仪式流程通过本凭据交接：
总控凭凭据检查现有准备能否支持安全开场，并把实际开场或改排请求
关联回仪式流程。

关键不变量：
- 需实际能力授权的佩饰步骤必须由合格人员确认，缺补位时保持「不得启动」，
  不能写成原步骤已完成；
- 总控可同时批准不用头饰的简版入场与原版带头饰入场，但同一缺勤只允许
  一条生效中的开场/改排提示，同一入场位只能实际使用一次；
- 换回原造型（改排）只能用于尚未开始的有效环节；
- 佩饰准备无效时原版开场驳回，妆发人员仍可核对可补办步骤。
"""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime
from typing import Any

from app.store import store

SIMPLE_VARIANT = "简版"
FULL_VARIANT = "原版"
VARIANTS = (SIMPLE_VARIANT, FULL_VARIANT)

OPEN_MODE = "实际开场"
RESCHEDULE_MODE = "改排请求"
MODES = (OPEN_MODE, RESCHEDULE_MODE)

STAGE_MAKEUP = "妆发"
STAGE_ACCESSORY = "佩饰"

STEP_TEMPLATE: list[dict[str, Any]] = [
    {"code": "M1", "name": "底妆", "stage": STAGE_MAKEUP, "requires_qualification": False},
    {"code": "M2", "name": "发型", "stage": STAGE_MAKEUP, "requires_qualification": False},
    {"code": "A1", "name": "复杂头饰佩戴", "stage": STAGE_ACCESSORY, "requires_qualification": True},
]

BLOCKED_FULL_SEGMENT = "原版带头饰入场（复杂头饰未由合格人员确认）"


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def build_steps() -> list[dict[str, Any]]:
    steps = deepcopy(STEP_TEMPLATE)
    for step in steps:
        step["state"] = "待启动"
        step["completed_by"] = None
        step["confirmed_by"] = None
        step["qualification_code"] = None
    return steps


class OpeningReadinessService:
    """开场准备凭据的登记、核验与交接逻辑，状态流转只在本服务内修改。"""

    MODULE = "opening_readiness"
    ENTITY = "开场准备凭据"
    LIST_FIELDS = [
        "登记编号", "场次名称", "入场位", "关联环节", "关联造型", "总控",
        "状态版本", "备注说明",
    ]
    REQUIRED_FIELDS = ["场次名称", "入场位", "关联环节", "关联造型", "总控"]

    # ------------------------------------------------------------------ 查询
    def list_entries(
        self,
        *,
        status: str | None = None,
        page: int = 1,
        size: int = 20,
    ) -> tuple[list[dict[str, Any]], int]:
        rows = list(store.rows(self.MODULE))
        if status:
            rows = [row for row in rows if row.get("status") == status]
        total = len(rows)
        start = (page - 1) * size
        return rows[start:start + size], total

    def get_entry(self, entry_id: int) -> dict[str, Any] | None:
        return store.find(self.MODULE, entry_id)

    def credential_view(self, cred: dict[str, Any]) -> dict[str, Any]:
        """凭据详情附开场准备快照：已完成妆发、批准版本、不得启动环节。"""
        view = dict(cred)
        view["readiness"] = self._readiness(cred)
        return view

    # ------------------------------------------------------------------ 登记
    def create_credential(
        self, values: dict[str, Any]
    ) -> tuple[dict[str, Any] | None, str]:
        missing = [
            field for field in self.REQUIRED_FIELDS
            if not str(values.get(field) or "").strip()
        ]
        if missing:
            return None, f"缺少必填字段：{'、'.join(missing)}"
        try:
            ceremony_id = int(values["关联环节"])
            makeup_id = int(values["关联造型"])
        except (TypeError, ValueError):
            return None, "关联环节与关联造型必须填写对应记录编号"

        with store.edit(self.MODULE):
            if store.find("ceremony_flow", ceremony_id) is None:
                return None, f"关联的仪式流程环节 {ceremony_id} 不存在，无法建立交接"
            if store.find("makeup", makeup_id) is None:
                return None, f"关联的妆发造型方案 {makeup_id} 不存在，无法建立交接"
            rows = store.rows(self.MODULE)
            entry_id = max((int(row.get("id", 0)) for row in rows), default=0) + 1
            cred = {
                "id": entry_id,
                "status": "草稿",
                "pending": True,
                "abnormal": False,
                "登记编号": f"OPEN-{entry_id:04d}",
                "场次名称": values["场次名称"],
                "入场位": str(values["入场位"]).strip(),
                "关联环节": ceremony_id,
                "关联造型": makeup_id,
                "总控": str(values["总控"]).strip(),
                "状态版本": None,
                "备注说明": values.get("备注说明") or "",
                "steps": build_steps(),
                "absences": [],
                "approvals": [],
                "openings": [],
                "reschedules": [],
                "slot_used": False,
                "slot_used_by": None,
                "effective_variant": None,
                "backup": None,
                "ceremony_link": {
                    "ceremony_id": ceremony_id,
                    "state": "未开始",
                    "refs": [],
                },
            }
            rows.append(cred)
        return cred, "开场准备凭据已登记"

    # ------------------------------------------------------------ 缺勤与批准
    def report_absence(
        self, cred_id: int, staff: str,
        backup_eta_minutes: int, original_wait_minutes: int,
    ) -> tuple[dict[str, Any] | None, str]:
        with store.edit(self.MODULE):
            cred = self._require_cred(cred_id)
            if cred is None:
                return None, f"{self.ENTITY} {cred_id} 不存在或已归档"
            if any(item["active"] for item in cred["absences"]):
                return None, "已有进行中的缺勤报告，同一凭据不能重复报缺勤"
            absence_id = self._next_id(cred["absences"])
            cred["absences"].append({
                "id": absence_id,
                "staff": staff.strip(),
                "reported_at": _now(),
                "backup_eta_minutes": int(backup_eta_minutes or 0),
                "original_wait_minutes": int(original_wait_minutes or 0),
                "active": True,
            })
            # 无人补位时，需资质的佩饰步骤保持不得启动，不能写成已完成。
            for step in cred["steps"]:
                if step["requires_qualification"] and step["state"] != "已完成":
                    step["state"] = "不得启动"
            cred["abnormal"] = True
            cred["status"] = "待确认"
            cred["pending"] = True
            view = self.credential_view(cred)
        return view, f"缺勤已登记（报告人：{staff}），佩饰步骤转为不得启动，等待总控批准"

    def approve_variant(
        self, cred_id: int, absence_id: int, variant: str,
        controller: str | None = None,
    ) -> tuple[dict[str, Any] | None, str]:
        if variant not in VARIANTS:
            return None, "批准版本只能是「简版」或「原版」"
        with store.edit(self.MODULE):
            cred = self._require_cred(cred_id)
            if cred is None:
                return None, f"{self.ENTITY} {cred_id} 不存在或已归档"
            absence = self._find_absence(cred, absence_id)
            if absence is None or not absence["active"]:
                return None, "缺勤记录不存在或已结束，无法批准"
            if any(
                item["absence_id"] == absence_id
                and item["variant"] == variant
                and item["active"]
                for item in cred["approvals"]
            ):
                return None, f"该缺勤的{variant}入场已批准，不能重复批准"
            approval = {
                "id": self._next_id(cred["approvals"]),
                "absence_id": absence_id,
                "variant": variant,
                "controller": (controller or cred["总控"]).strip(),
                "approved_at": _now(),
                "active": True,
            }
            cred["approvals"].append(approval)
            view = self.credential_view(cred)
        return view, f"总控已批准{variant}入场（缺勤 #{absence_id}）"

    # ------------------------------------------------------------------ 步骤
    def complete_step(
        self, cred_id: int, step_code: str,
        staff: str, qualification_code: str | None = None,
    ) -> tuple[dict[str, Any] | None, str]:
        if not staff.strip():
            return None, "请填写实际办理人员"
        with store.edit(self.MODULE):
            cred = self._require_cred(cred_id)
            if cred is None:
                return None, f"{self.ENTITY} {cred_id} 不存在或已归档"
            step = self._find_step(cred, step_code)
            if step is None:
                return None, f"步骤「{step_code}」不在凭据范围内"
            if step["state"] == "已完成":
                return None, "步骤已完成，不能重复确认"
            if step["requires_qualification"]:
                if step["state"] == "不得启动":
                    return None, (
                        "佩饰步骤处于不得启动状态：需合格候补到场补签后才能办理，"
                        "不能在无补位时写成原步骤已完成"
                    )
                if not qualification_code:
                    return None, "需持有实际能力授权的佩饰步骤必须由合格人员确认，请填写资质编号"
                authorization = self._find_authorization(
                    staff, qualification_code, step["stage"])
                if authorization is None:
                    return None, (
                        f"未查到 {staff} 资质编号 {qualification_code} 对「{step['stage']}」"
                        "的有效授权，佩饰步骤不能确认"
                    )
                step["state"] = "已完成"
                step["confirmed_by"] = staff.strip()
                step["qualification_code"] = qualification_code.strip()
            else:
                step["state"] = "已完成"
                step["completed_by"] = staff.strip()
            view = self.credential_view(cred)
        return view, f"步骤「{step['name']}」已由{staff}确认完成"

    # ------------------------------------------------------------ 开场/改排
    def request_open(
        self, cred_id: int, absence_id: int, variant: str,
        mode: str, controller: str | None = None,
    ) -> tuple[dict[str, Any] | None, str]:
        if variant not in VARIANTS:
            return None, "入场版本只能是「简版」或「原版」"
        if mode not in MODES:
            return None, "办理方式只能是「实际开场」或「改排请求」"
        ceremony_update: dict[str, Any] | None = None
        with store.edit(self.MODULE):
            cred = self._require_cred(cred_id)
            if cred is None:
                return None, f"{self.ENTITY} {cred_id} 不存在或已归档"
            absence = self._find_absence(cred, absence_id)
            if absence is None or not absence["active"]:
                return None, "没有进行中的缺勤，无需走无接替人员开场办理"
            if not any(
                item["absence_id"] == absence_id and item["variant"] == variant
                and item["active"]
                for item in cred["approvals"]
            ):
                return None, f"{variant}入场尚未获得总控批准，不能凭此办理开场"
            if self._effective_request_exists(cred, absence_id):
                return None, (
                    "同一次缺勤延期重投只能有一条生效中的开场/改排提示，"
                    "不能再发互相竞争的开场提示"
                )
            if mode == RESCHEDULE_MODE and cred["ceremony_link"]["state"] != "未开始":
                return None, "对应环节已经开始，换回原造型/改排只能用于尚未开始的有效环节"
            reason = self._safety_blocker(cred, variant)
            if reason is not None:
                return None, reason
            if self._slot_in_use(cred["入场位"], exclude_id=cred["id"]):
                return None, f"入场位「{cred['入场位']}」已被其他场次实际开场占用，同一入场位只能用一次"

            actor = (controller or cred["总控"]).strip()
            ref = f"{mode}：{variant}（缺勤 #{absence_id}）"
            if mode == OPEN_MODE:
                opening = {
                    "id": self._next_id(cred["openings"]),
                    "absence_id": absence_id,
                    "variant": variant,
                    "mode": mode,
                    "controller": actor,
                    "requested_at": _now(),
                    "outcome": "已开场",
                    "ceremony_id": cred["关联环节"],
                }
                cred["openings"].append(opening)
                cred["slot_used"] = True
                cred["slot_used_by"] = opening["id"]
                cred["effective_variant"] = variant
                cred["status"] = "已确认"
                cred["pending"] = False
                cred["状态版本"] = variant
                absence["active"] = False
                cred["ceremony_link"]["state"] = "已开始"
                cred["ceremony_link"]["refs"].append(ref)
                ceremony_update = {
                    "ceremony_id": cred["关联环节"],
                    "现场状态": "已开始",
                    "开场凭据": cred["登记编号"],
                    "ref": ref,
                }
                message = f"安全核验通过，已按{variant}入场实际开场，入场位「{cred['入场位']}」已核销"
            else:
                reschedule = {
                    "id": self._next_id(cred["reschedules"]),
                    "absence_id": absence_id,
                    "variant": variant,
                    "mode": mode,
                    "controller": actor,
                    "requested_at": _now(),
                    "outcome": "已改排",
                    "ceremony_id": cred["关联环节"],
                }
                cred["reschedules"].append(reschedule)
                cred["effective_variant"] = variant
                cred["状态版本"] = f"待执行-{variant}"
                cred["ceremony_link"]["refs"].append(ref)
                ceremony_update = {
                    "ceremony_id": cred["关联环节"],
                    "现场状态": "未开始",
                    "开场凭据": cred["登记编号"],
                    "ref": ref,
                }
                message = f"安全核验通过，已登记改排请求（{variant}），环节尚未开始，待到场后按此版本执行"
            view = self.credential_view(cred)
        if ceremony_update is not None:
            self._write_back_ceremony(ceremony_update)
        return view, message

    def mark_ceremony_started(self, cred_id: int) -> tuple[dict[str, Any] | None, str]:
        ceremony_update: dict[str, Any] | None = None
        with store.edit(self.MODULE):
            cred = self._require_cred(cred_id)
            if cred is None:
                return None, f"{self.ENTITY} {cred_id} 不存在或已归档"
            if cred["ceremony_link"]["state"] == "已开始":
                return None, "对应环节已标记为开始"
            cred["ceremony_link"]["state"] = "已开始"
            ceremony_update = {
                "ceremony_id": cred["关联环节"],
                "现场状态": "已开始",
                "开场凭据": cred["登记编号"],
                "ref": "现场反馈：环节实际开始",
            }
            view = self.credential_view(cred)
        self._write_back_ceremony(ceremony_update)
        return view, "对应仪式环节已标记实际开始，此后不可再改排换回原造型"

    # ------------------------------------------------------------------ 候补
    def close_absence(self, cred_id: int, absence_id: int) -> tuple[dict[str, Any] | None, str]:
        """缺勤人员归位且不再需要开场办理时，由总控手工结束缺勤事件。"""
        with store.edit(self.MODULE):
            cred = self._require_cred(cred_id)
            if cred is None:
                return None, f"{self.ENTITY} {cred_id} 不存在或已归档"
            absence = self._find_absence(cred, absence_id)
            if absence is None:
                return None, "缺勤记录不存在"
            if not absence["active"]:
                return None, "该缺勤事件已结束"
            absence["active"] = False
            absence["closed_at"] = _now()
            for step in cred["steps"]:
                if step["requires_qualification"] and step["state"] == "不得启动":
                    step["state"] = "待启动"
            view = self.credential_view(cred)
        return view, f"缺勤事件 #{absence_id} 已结束，佩饰步骤恢复为待启动"

    def backup_signin(
        self, cred_id: int, staff: str, qualification_code: str | None = None,
    ) -> tuple[dict[str, Any] | None, str]:
        with store.edit(self.MODULE):
            cred = self._require_cred(cred_id)
            if cred is None:
                return None, f"{self.ENTITY} {cred_id} 不存在或已归档"
            authorization = None
            if qualification_code:
                authorization = self._find_authorization(
                    staff, qualification_code, STAGE_ACCESSORY)
            qualified = authorization is not None
            cred["backup"] = {
                "staff": staff.strip(),
                "qualification_code": (qualification_code or "").strip() or None,
                "qualified": qualified,
                "signed_at": _now(),
            }
            # 补签只记录候补到场与资质，不结束缺勤事件：
            # 候补到场后仍可能需要凭同一缺勤办理原版开场。
            if qualified:
                for step in cred["steps"]:
                    if step["requires_qualification"] and step["state"] == "不得启动":
                        step["state"] = "待启动"
            recoverable, blocked = self._recoverable(cred)
            take_over = not cred["slot_used"]
            actual = cred["effective_variant"] or "尚未实际开场"
            if take_over:
                takeover_text = "入场位未核销，候补可接手此入场位"
            else:
                takeover_text = (
                    f"本轮已按{cred['effective_variant']}入场且入场位已核销，"
                    "候补不能重复使用该入场位，仅可接手后续尚未开始环节的佩饰步骤"
                )
            recheck = {
                "本轮实际开场版本": cred["effective_variant"],
                "入场位已占用": cred["slot_used"],
                "候补能否接手入场位": take_over,
                "候补资质有效": qualified,
                "可补办步骤": recoverable,
                "仍不得启动环节": blocked,
            }
            cred["last_recheck"] = recheck
            view = self.credential_view(cred)
            if not qualified:
                prefix = f"候补 {staff} 无有效佩饰资质，佩饰步骤仍不得启动；"
            else:
                prefix = f"合格候补 {staff} 已补签，佩饰步骤解除不得启动；"
        return view, prefix + f"核对本轮实际发的是{actual}，{takeover_text}"

    def recoverable_steps(
        self, cred_id: int,
    ) -> tuple[dict[str, Any] | None, str, list[dict[str, Any]], list[str]]:
        with store.edit(self.MODULE):
            cred = self._require_cred(cred_id)
            if cred is None:
                return None, f"{self.ENTITY} {cred_id} 不存在或已归档", [], []
            recoverable, blocked = self._recoverable(cred)
        return cred, "可补办步骤核对完成", recoverable, blocked

    def ceremony_link_info(self, ceremony_id: int) -> dict[str, Any]:
        links: list[dict[str, Any]] = []
        for cred in store.rows(self.MODULE):
            if cred.get("关联环节") != ceremony_id:
                continue
            links.append({
                "凭据编号": cred["登记编号"],
                "场次名称": cred["场次名称"],
                "入场位": cred["入场位"],
                "环节状态": cred["ceremony_link"]["state"],
                "当前生效版本": cred["effective_variant"],
                "入场位已占用": cred["slot_used"],
                "开场记录": list(cred["openings"]),
                "改排记录": list(cred["reschedules"]),
            })
        ceremony = store.find("ceremony_flow", ceremony_id)
        return {
            "ceremony_id": ceremony_id,
            "ceremony": ceremony,
            "links": links,
        }

    # ------------------------------------------------------------------ 内部
    def _require_cred(self, cred_id: int) -> dict[str, Any] | None:
        return store.find(self.MODULE, cred_id)

    @staticmethod
    def _next_id(items: list[dict[str, Any]]) -> int:
        return max((int(item.get("id", 0)) for item in items), default=0) + 1

    @staticmethod
    def _find_absence(cred: dict[str, Any], absence_id: int) -> dict[str, Any] | None:
        return next(
            (item for item in cred["absences"] if item["id"] == absence_id), None)

    @staticmethod
    def _find_step(cred: dict[str, Any], step_code: str) -> dict[str, Any] | None:
        return next(
            (step for step in cred["steps"] if step["code"] == step_code), None)

    @staticmethod
    def _find_authorization(
        staff: str, qualification_code: str, stage: str,
    ) -> dict[str, Any] | None:
        for row in store.rows("qualification"):
            if row.get("status") != "已确认":
                continue
            if row.get("人员姓名") != staff.strip():
                continue
            if row.get("资质编号") != qualification_code.strip():
                continue
            authorized_stage = str(row.get("授权环节") or "")
            if stage == authorized_stage or stage in authorized_stage.split("/"):
                return row
        return None

    def _slot_in_use(self, slot: str, exclude_id: int | None = None) -> bool:
        return any(
            row.get("入场位") == slot and row.get("slot_used")
            and row.get("id") != exclude_id
            for row in store.rows(self.MODULE)
        )

    @staticmethod
    def _effective_request_exists(cred: dict[str, Any], absence_id: int) -> bool:
        if any(
            item["absence_id"] == absence_id and item["outcome"] == "已开场"
            for item in cred["openings"]
        ):
            return True
        return any(
            item["absence_id"] == absence_id and item["outcome"] == "已改排"
            for item in cred["reschedules"]
        )

    def _safety_blocker(
        self, cred: dict[str, Any], variant: str,
    ) -> str | None:
        """返回阻止安全开场的原因；None 表示现有准备支持该版本安全开场。"""
        accessory = next(
            (step for step in cred["steps"] if step["requires_qualification"]), None)
        if variant == FULL_VARIANT:
            if accessory is None or accessory["state"] != "已完成":
                return (
                    "佩饰准备无效：复杂头饰未经合格人员确认，"
                    "不能按原版带头饰入场，请改用已批准的简版或等待合格候补"
                )
            return None
        makeup_steps = [
            step for step in cred["steps"]
            if not step["requires_qualification"]
        ]
        unfinished = [step["name"] for step in makeup_steps if step["state"] != "已完成"]
        if unfinished:
            return f"简版入场要求妆发步骤全部完成，尚未完成：{'、'.join(unfinished)}"
        return None

    @staticmethod
    def _recoverable(
        cred: dict[str, Any],
    ) -> tuple[list[dict[str, Any]], list[str]]:
        backup_qualified = bool(cred.get("backup") and cred["backup"].get("qualified"))
        items: list[dict[str, Any]] = []
        for step in cred["steps"]:
            if step["state"] == "已完成":
                continue
            if step["requires_qualification"]:
                actionable = backup_qualified
                reason = "" if actionable else "缺勤且无合格补位，佩饰步骤暂不得启动"
            else:
                actionable = True
                reason = ""
            items.append({
                "code": step["code"],
                "name": step["name"],
                "stage": step["stage"],
                "state": step["state"],
                "可补办": actionable,
                "阻塞原因": reason,
            })
        blocked: list[str] = []
        accessory = next(
            (step for step in cred["steps"] if step["requires_qualification"]), None)
        if accessory is not None and accessory["state"] != "已完成":
            blocked.append(BLOCKED_FULL_SEGMENT)
        return items, blocked

    def _readiness(self, cred: dict[str, Any]) -> dict[str, Any]:
        recoverable, blocked = self._recoverable(cred)
        makeup_done = [
            step["name"] for step in cred["steps"]
            if not step["requires_qualification"] and step["state"] == "已完成"
        ]
        accessory = next(
            (step for step in cred["steps"] if step["requires_qualification"]), {})
        approved_variants = sorted({
            item["variant"] for item in cred["approvals"] if item["active"]
        })
        active_absence = next(
            (item for item in cred["absences"] if item["active"]), None)
        return {
            "已完成妆发": makeup_done,
            "佩饰状态": {
                "state": accessory.get("state"),
                "confirmed_by": accessory.get("confirmed_by"),
                "qualification_code": accessory.get("qualification_code"),
            },
            "已批准版本": approved_variants,
            "简版可开场": (
                SIMPLE_VARIANT in approved_variants
                and self._safety_blocker(cred, SIMPLE_VARIANT) is None
                and not cred["slot_used"]
                and active_absence is not None
            ),
            "原版可开场": (
                FULL_VARIANT in approved_variants
                and self._safety_blocker(cred, FULL_VARIANT) is None
                and not cred["slot_used"]
                and active_absence is not None
            ),
            "仍不得启动环节": blocked,
            "可补办步骤": recoverable,
            "入场位已占用": cred["slot_used"],
            "当前生效版本": cred["effective_variant"],
            "候补": cred["backup"],
        }

    def _write_back_ceremony(self, update: dict[str, Any]) -> None:
        """仪式流程关联开场准备凭据：实际开场/改排请求回写到环节记录。"""
        with store.edit("ceremony_flow"):
            ceremony = store.find("ceremony_flow", update["ceremony_id"])
            if ceremony is None:
                return
            ceremony["开场凭据"] = update["开场凭据"]
            ceremony["现场状态"] = update["现场状态"]
            ceremony.setdefault("开场请求记录", [])
            ceremony["开场请求记录"].append({
                "ref": update["ref"],
                "at": _now(),
            })
