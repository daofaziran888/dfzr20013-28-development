"""开场准备凭据的领域规则测试，用标准库 unittest 运行：

    cd backend && .venv/bin/python -I -m unittest tests.test_opening_readiness -v

每个用例对应一条业务不变量；测试库使用独立临时 sqlite，不影响运行库。
"""
from __future__ import annotations

import os
import tempfile
import unittest

_TMP = tempfile.mkdtemp(prefix="workbench-test-")
os.environ.setdefault("WORKBENCH_DB", os.path.join(_TMP, "opening.sqlite3"))

from app.services import opening_service  # noqa: E402
from app.store import store  # noqa: E402


class OpeningReadinessTests(unittest.TestCase):
    def setUp(self) -> None:
        # 每个用例换一个新库，避免凭据/入场位相互干扰。
        os.environ["WORKBENCH_DB"] = os.path.join(
            tempfile.mkdtemp(prefix="workbench-case-"), "case.sqlite3")
        store.__init__()
        self.cred, _ = opening_service.create_credential({
            "场次名称": "测试场次", "入场位": "T-入场位",
            "关联环节": 3, "关联造型": 3, "总控": "陈总控",
        })
        self.cid = self.cred["id"]
        opening_service.complete_step(self.cid, "M1", "助理")
        opening_service.complete_step(self.cid, "M2", "助理")
        opening_service.report_absence(self.cid, "主造型师", 3, 8)

    def test_absence_blocks_accessory_without_backup(self) -> None:
        """无补位时佩饰步骤不得启动，也不能被写成已完成。"""
        cred = opening_service.get_entry(self.cid)
        step = next(s for s in cred["steps"] if s["code"] == "A1")
        self.assertEqual(step["state"], "不得启动")
        entry, _ = opening_service.complete_step(self.cid, "A1", "助理", "Q-GEN-02")
        self.assertIsNone(entry)
        step = next(s for s in opening_service.get_entry(self.cid)["steps"] if s["code"] == "A1")
        self.assertEqual(step["state"], "不得启动")

    def test_both_variants_approvable_but_full_open_blocked(self) -> None:
        """简版/原版可同时批准；佩饰无效时原版开场被驳回，简版可开场。"""
        entry, _ = opening_service.approve_variant(self.cid, 1, "简版")
        self.assertIsNotNone(entry)
        entry, _ = opening_service.approve_variant(self.cid, 1, "原版")
        self.assertIsNotNone(entry)
        entry, _ = opening_service.request_open(self.cid, 1, "原版", "实际开场")
        self.assertIsNone(entry)
        entry, message = opening_service.request_open(self.cid, 1, "简版", "实际开场")
        self.assertIsNotNone(entry, message)
        self.assertEqual(entry["effective_variant"], "简版")
        self.assertTrue(entry["slot_used"])

    def test_no_competing_requests_for_one_absence(self) -> None:
        """同一次缺勤只允许一条生效中的开场/改排提示。"""
        opening_service.approve_variant(self.cid, 1, "简版")
        entry, _ = opening_service.request_open(self.cid, 1, "简版", "实际开场")
        self.assertIsNotNone(entry)
        entry, _ = opening_service.request_open(self.cid, 1, "简版", "实际开场")
        self.assertIsNone(entry)
        entry, _ = opening_service.request_open(self.cid, 1, "原版", "改排请求")
        self.assertIsNone(entry)

    def test_slot_can_only_be_used_once(self) -> None:
        """同一入场位跨凭据也只能实际开场一次。"""
        opening_service.approve_variant(self.cid, 1, "简版")
        opening_service.request_open(self.cid, 1, "简版", "实际开场")
        other, _ = opening_service.create_credential({
            "场次名称": "另一场", "入场位": "T-入场位",
            "关联环节": 1, "关联造型": 1, "总控": "陈总控",
        })
        opening_service.complete_step(other["id"], "M1", "助理")
        opening_service.complete_step(other["id"], "M2", "助理")
        opening_service.report_absence(other["id"], "主造型师", 3, 8)
        opening_service.approve_variant(other["id"], 1, "简版")
        entry, _ = opening_service.request_open(other["id"], 1, "简版", "实际开场")
        self.assertIsNone(entry)

    def test_reschedule_only_for_not_started_segment(self) -> None:
        """改排/换回原造型只能用于尚未开始的有效环节。"""
        opening_service.approve_variant(self.cid, 1, "简版")
        entry, _ = opening_service.request_open(self.cid, 1, "简版", "改排请求")
        self.assertIsNotNone(entry)
        self.assertFalse(entry["slot_used"])
        opening_service.mark_ceremony_started(self.cid)
        entry, _ = opening_service.request_open(self.cid, 1, "原版", "改排请求")
        self.assertIsNone(entry)

    def test_ceremony_write_back_and_link_query(self) -> None:
        """实际开场/改排请求关联回仪式流程记录。"""
        opening_service.approve_variant(self.cid, 1, "简版")
        opening_service.request_open(self.cid, 1, "简版", "实际开场")
        ceremony = store.find("ceremony_flow", 3)
        self.assertEqual(ceremony["现场状态"], "已开始")
        self.assertTrue(ceremony["开场凭据"])
        self.assertEqual(len(ceremony["开场请求记录"]), 1)
        link = opening_service.ceremony_link_info(3)
        self.assertTrue(any(
            item["凭据编号"] == ceremony["开场凭据"] for item in link["links"]))

    def test_backup_signin_recheck_and_takeover(self) -> None:
        """先开场后补签：核对实际版本；入场位核销后候补不能接手该位。"""
        opening_service.approve_variant(self.cid, 1, "简版")
        opening_service.request_open(self.cid, 1, "简版", "实际开场")
        entry, _ = opening_service.backup_signin(self.cid, "林候补", "Q-HAIR-01")
        self.assertTrue(entry["backup"]["qualified"])
        self.assertEqual(entry["last_recheck"]["本轮实际开场版本"], "简版")
        self.assertFalse(entry["last_recheck"]["候补能否接手入场位"])
        step = next(s for s in entry["steps"] if s["code"] == "A1")
        self.assertEqual(step["state"], "待启动")
        entry, _ = opening_service.complete_step(self.cid, "A1", "林候补", "Q-HAIR-01")
        self.assertIsNotNone(entry)

    def test_unqualified_backup_keeps_accessory_blocked(self) -> None:
        """资质不匹配或已撤回时补签不合格，佩饰仍不得启动。"""
        entry, _ = opening_service.backup_signin(self.cid, "王师傅", "Q-HAIR-03")
        self.assertFalse(entry["backup"]["qualified"])
        step = next(s for s in entry["steps"] if s["code"] == "A1")
        self.assertEqual(step["state"], "不得启动")
        _, _, recoverable, blocked_segments = opening_service.recoverable_steps(self.cid)
        self.assertTrue(blocked_segments)
        self.assertFalse(next(i for i in recoverable if i["code"] == "A1")["可补办"])

    def test_full_open_after_qualified_backup(self) -> None:
        """合格候补补签并确认佩饰后，原版可安全开场。"""
        opening_service.approve_variant(self.cid, 1, "原版")
        entry, _ = opening_service.request_open(self.cid, 1, "原版", "实际开场")
        self.assertIsNone(entry)
        opening_service.backup_signin(self.cid, "林候补", "Q-HAIR-01")
        opening_service.complete_step(self.cid, "A1", "林候补", "Q-HAIR-01")
        entry, _ = opening_service.request_open(self.cid, 1, "原版", "实际开场")
        self.assertIsNotNone(entry)
        self.assertEqual(entry["effective_variant"], "原版")

    def test_recoverable_steps_available_even_when_accessory_invalid(self) -> None:
        """佩饰准备无效时，妆发人员仍可核对还有哪些步骤可以补办。"""
        _, _, recoverable, blocked = opening_service.recoverable_steps(self.cid)
        codes = {item["code"] for item in recoverable}
        self.assertIn("A1", codes)
        self.assertTrue(blocked)


if __name__ == "__main__":
    unittest.main()
