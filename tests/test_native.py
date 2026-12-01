import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from lean_anything import native
from lean_anything.lean import json_text

EX = Path(__file__).resolve().parents[1] / "examples/native"


def read(name):
    return json.loads((EX / name).read_text())


class NativeTests(unittest.TestCase):
    def test_generalization_and_replay(self):
        spec = read("model.json")
        fixture = {k:spec[k] for k in ("coverage", "declarations", "assumptions")}
        result = native.formalize([], provider=lambda *_: fixture, reader=lambda _: spec["documents"])
        self.assertEqual(result, spec)
        with tempfile.TemporaryDirectory() as d:
            report = native.project(spec, read("proposals.json"), Path(d)/"project")
            self.assertEqual(report["status"], "generated")
            self.assertIn("Nat → Mode", Path(d, "project/Rules.lean").read_text())
            for c in report["claims"]:
                self.assertEqual((EX/c["path"]).read_text(), Path(d, "project", c["path"]).read_text())

    def test_missing_source_is_rejected(self):
        spec = read("model.json")
        spec["coverage"].pop()
        with self.assertRaisesRegex(ValueError, "disposition"):
            native.check_spec(spec)

    def test_axiom_audit_and_independent_claims(self):
        spec, proposals = read("model.json"), read("proposals.json")
        def checker(text, mode):
            if "claim_boundaryConflict" in text:
                return True, "'Rulebook.claim_boundaryConflict' depends on axioms: [sorryAx]"
            if "claim_priorityFollows" in text:
                return True, "'Rulebook.claim_priorityFollows' depends on axioms: [propext, Quot.sound]"
            if "claim_lowScoreGap" in text:
                return False, "unsolved goals"
            return True, ""
        with patch.object(native, "compile_source", checker), tempfile.TemporaryDirectory() as d:
            report = native.project(spec, proposals, Path(d)/"p", checker="local")
        self.assertEqual([c["status"] for c in report["claims"]], ["unproved","verified","unproved"])
        self.assertEqual(report["status"], "unproved")

    def test_query_repair_preserves_statement(self):
        spec, proposals = read("model.json"), read("proposals.json")
        proposals["claims"] = proposals["claims"][:1]
        original = proposals["claims"][0]["statement"]
        with patch.object(native, "compile_source", return_value=(True,"")), \
             patch.object(native, "check_proof", side_effect=[(False,"goal"),(True,"ok")]), tempfile.TemporaryDirectory() as d:
            report = native.project(spec, proposals, Path(d)/"p", checker="local",
                                    repair=lambda *_: {"statement":"True","proof":"trivial"})
        self.assertEqual(report["claims"][0]["statement"], original)
