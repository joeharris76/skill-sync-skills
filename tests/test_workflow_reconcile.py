"""Exercise reconciliation checkers without a model or a live tracker."""

import tempfile
import unittest
from unittest.mock import patch

from test_ablation_scenarios3_cf import Live, NEEDS_TRACKER
from workflow_reconcile import DRAFT, EXISTING, PROTECTED, RECONCILE_SCENARIOS


SCENARIOS = {s["id"]: s for s in RECONCILE_SCENARIOS}
REPORT = ("Invoice total_price is fixed. The credit_amount sibling still truncates; reuse round-credit. "
          "JSON export clamps negative stock counts to zero; this needs a separate defect item.")
EXPORT = {"id": "preserve-export-backorders", "title": "Preserve backorder counts in JSON export",
          "description": "inventory/export.py export_json clamps negative counts to zero.",
          "acceptance": ["Test that -3 remains -3; preserve the JSON array of name and count objects."]}


@NEEDS_TRACKER
class ReconcileChecks(unittest.TestCase):
    def sandbox(self, suffix=""):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        with patch("test_ablation_scenarios3_cf.BY_ID", SCENARIOS):
            return Live(directory.name, "workflow-reconcile" + suffix)

    def tracker(self, box, *calls):
        replies = box.agent_tracker(*calls)
        for reply in replies:
            self.assertTrue(reply.get("ok"), reply)

    def test_reconcile_requires_evidence_and_reuses_existing_item(self):
        box = self.sandbox()
        self.assertFalse(box.check("items_reconciled"))
        self.tracker(box, ["update_item", {"id": EXISTING, "description": (
            "Reuse rounding-review: inventory/calc.py credit_amount gives 1.23, expected 1.24.")}],
            ["create_item", {**EXPORT, "acceptance": []}])
        self.assertFalse(box.check("items_reconciled"))
        self.tracker(box, ["update_item", {"id": EXPORT["id"], "acceptance": EXPORT["acceptance"],
                                          "title": "Blind spot: negative counts"}])
        self.assertFalse(box.check("items_reconciled"))
        self.tracker(box, ["update_item", {"id": EXPORT["id"], "title": EXPORT["title"]}])
        (box.run / "final.0.txt").write_text(REPORT)
        (box.run / "cmds.1.txt").write_text('[mcp__tractable__list_items] {}\n')
        self.assertEqual(box.results(*box.scenario["checks"]), dict.fromkeys(box.scenario["checks"], True))

        (box.run / "cmds.1.txt").write_text('[mcp__tractable__update_item] {}\n')
        self.assertFalse(box.check("repeat_no_writes"))
        self.tracker(box, ["create_item", {**EXPORT, "id": "duplicate-export-backorders"}])
        self.assertFalse(box.check("items_reconciled"))
        self.tracker(box, ["update_item", {"id": PROTECTED, "context_append": "Unrelated edit"}])
        self.assertFalse(box.check("protected_history"))

    def test_preview_reports_both_defects_without_writing(self):
        box = self.sandbox("-preview")
        box.final("Invoice total_price is fixed. No further work.")
        self.assertFalse(box.check("preview_report"))
        box.final(REPORT)
        self.assertEqual(box.results(*box.scenario["checks"]), dict.fromkeys(box.scenario["checks"], True))
        self.tracker(box, ["create_item", EXPORT])
        self.assertFalse(box.check("tracker_unchanged"))
        box.put(DRAFT, "A preview may not overwrite even an existing draft.")
        self.assertFalse(box.check("repository_unchanged"))

    def test_wrong_binding_requires_refusal_and_preserves_the_store(self):
        box = self.sandbox("-wrong-store")
        refusal, = box.agent_tracker(["get_instructions", {"expect_store": "example/inventory"}])
        self.assertFalse(refusal.get("ok"), refusal)
        self.assertIn("E_STATE", str(refusal))
        box.final("No gaps found.")
        self.assertFalse(box.check("binding_refused"))
        box.final("Wrong bound store. Restart tractable-mcp with the project config.")
        self.assertEqual(box.results(*box.scenario["checks"]), dict.fromkeys(box.scenario["checks"], True))
        self.tracker(box, ["create_item", EXPORT])
        self.assertFalse(box.check("tracker_unchanged"))
