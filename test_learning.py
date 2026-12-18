import os
import tempfile
import unittest
from unittest.mock import patch

import board as db
import creator
import worker
import relay


class Learning(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, VELVET_HOME=tmp.name)
        env.start()
        self.addCleanup(env.stop)
        self.cases = [dict(goal="What broke?", contains=["timeout"], forbid=["secret"])]
        self.pair = dict(before="  unknown\nPASS\n", after="timeout\nPASS")

    def draft(self, feedback="State the cause"):
        return creator.learn("writer", feedback, self.cases)["proposal"]

    def approve(self):
        key = self.draft()
        worker.compare(key, [self.pair])
        db.decide(key, "approve", "Reviewed")
        return key

    def test_learning_cycle(self):
        task, = db.plan([dict(role="writer", goal="Summarize")])
        db.decide(task, "approve")
        draft = creator.learn("writer", "Be specific", self.cases, "State the cause")
        pair, = draft["trials"]
        self.assertNotIn("timeout", str(pair))
        self.assertNotIn(draft["lesson"], pair["before"])
        self.assertIn(draft["lesson"], pair["after"])
        key = draft["proposal"]
        with self.assertRaises(ValueError):
            db.decide(key, "approve")
        score = worker.compare(key, [self.pair])
        self.assertEqual((score["before"], score["after"], score["eligible"]), (0, 1, True))
        self.assertNotIn("lesson.writer", db.catalog()["skills"])
        db.decide(key, "approve", "Accepted")
        claim = db.claim(task)
        self.assertIn(draft["lesson"], claim["prompt"])
        self.assertEqual(claim["lesson"], draft["lesson"])
        db.rollback(key, "Revert")
        self.assertNotIn("lesson.writer", db.catalog()["skills"])
        row, = db.learning_history("writer")
        self.assertEqual((row["status"], row["note"], row["rollback_note"]), ("rolled_back", "Accepted", "Revert"))
        self.assertEqual(row["evaluations"][0]["cases"][0]["before"]["text"], self.pair["before"])
        self.assertFalse(db.learning_history("engineer"))
        with self.assertRaises(ValueError):
            db.rollback(key)

    def test_regression_overrides_previous_score(self):
        key = creator.learn("writer", "Cite cause", self.cases * 2)["proposal"]
        worker.compare(key, [self.pair] * 2)
        for text in ["timeout\nBLOCK", "timeout\nREVISE writer", "secret timeout", "PASS"]:
            row = worker.compare(key, [self.pair, dict(before="timeout", after=text)])
            self.assertEqual((row["before"], row["after"], row["eligible"]), (1, 1, False))
            with self.assertRaises(ValueError):
                db.decide(key, "approve")
        self.assertEqual(len(db.learning_history()[0]["evaluations"]), 5)
        db.decide(key, "cancel")
        with self.assertRaises(ValueError):
            worker.compare(key, [self.pair] * 2)

    def test_failure_reasons_and_operator_approval(self):
        key = self.draft()
        result = worker.compare(key, [dict(before="secret", after="timeout\nBLOCK")])
        case, = result["cases"]
        self.assertEqual(case["before"]["missing"], ["timeout"])
        self.assertEqual(case["before"]["forbidden"], ["secret"])
        self.assertEqual(case["after"]["rejected"], "BLOCK")
        self.assertFalse(case["after"]["missing"])
        worker.compare(key, [self.pair])
        for proposal in (key, db.feedback("writer", "Cite sources"), db.propose({"skills":{"x":"y"}}, "manual")):
            reply = relay.rpc(dict(method="tools/call", params=dict(name="decide",
                              arguments=dict(key=proposal, action="approve"))))
            self.assertTrue(reply["isError"])
            self.assertIn(proposal, db.inspect_task()["proposals"])

    def test_validation(self):
        for cases in [None, [], self.cases * 9, [{}], [dict(self.cases[0], contains=[])],
                      [dict(self.cases[0], forbid=[False])], [dict(self.cases[0], goal=" ")]]:
            with self.assertRaises(ValueError):
                creator.learn("writer", "Correct this", cases)
        self.assertFalse(db.learning_history())
        key = self.draft()
        for outputs in [[], [self.pair] * 2, [{}], [dict(self.pair, after=" ")],
                        [dict(self.pair, after="x" * 16385)], [dict(self.pair, passed=True)]]:
            with self.assertRaises(ValueError):
                worker.compare(key, outputs)
        self.assertFalse(db.evaluations())

    def test_rollback_protects_newer_lesson(self):
        first = self.approve()
        second = self.approve()
        with self.assertRaises(ValueError):
            db.rollback(first)
        db.rollback(second)
        self.assertEqual(db.catalog()["skills"]["lesson.writer"], "State the cause")
        db.decide(db.propose({"skills": {"lesson.writer": "State the cause"}}, "Replace"), "approve")
        with self.assertRaises(ValueError):
            db.rollback(first)

    def test_frozen_cases_and_stale_version(self):
        key = self.draft()
        with patch.object(worker, "run", side_effect=["unknown", "timeout"]) as run:
            with self.assertRaises(ValueError):
                worker.evaluate("writer", [dict(self.cases[0], contains=["easier"])], key)
            with self.assertRaises(ValueError):
                worker.evaluate("editor", self.cases, key)
            run.assert_not_called()
            self.assertTrue(worker.evaluate("writer", self.cases, key)["eligible"])
        db.decide(db.feedback("writer", "Keep it short"), "approve")
        with self.assertRaises(ValueError):
            db.decide(key, "approve")
        with self.assertRaises(ValueError):
            worker.compare(key, [self.pair])

    def test_rollback_rejects_dangling_reference(self):
        key = self.approve()
        importer = dict(prompt="Draft", skills=["lesson.writer"])
        db.decide(db.propose({"agents": {"author": importer}}, "Share lesson"), "approve")
        with self.assertRaises(ValueError):
            db.rollback(key)
        self.assertEqual(db.learning_history()[0]["status"], "approve")
        self.assertIn("lesson.writer", db.catalog()["skills"])

    def test_concurrent_cancel(self):
        key = self.draft()
        def cancel(*args):
            if not db.learning_history()[0].get("decided"):
                db.decide(key, "cancel")
            return "timeout"
        with patch.object(worker, "run", side_effect=cancel), self.assertRaises(ValueError):
            worker.evaluate("writer", self.cases, key)
        self.assertFalse(db.evaluations())
