import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import patch
from zipfile import ZipFile

from lean_anything import Model, answer, audit, export
from lean_anything.cli import main
from lean_anything.documents import read_documents

ROOT = Path(__file__).resolve().parents[1]


def sample(name="review", file="model"):
    return json.loads((ROOT / "examples" / name / (file + ".json")).read_text())


class RuleTests(unittest.TestCase):
    def test_boundary_and_refinement(self):
        found = {(f.kind, *f.rules): f for f in audit(Model(sample()))}
        self.assertEqual(found["conflict", "A80", "B70"].case["score"], 80)
        self.assertIn(("refines", "A90", "A80"), found)
        self.assertNotIn(("refines", "A80", "A90"), found)
        self.assertIn(("disjoint_scopes", "A90", "B70"), found)
        self.assertEqual(found["gap",].case["score"], 0)

    def test_complete_and_consistent_coverage(self):
        self.assertEqual({f.kind for f in audit(Model(sample("civil-code")))},
                         {"disjoint_scopes", "complete_coverage", "jointly_feasible"})

    def test_all_query_outcomes(self):
        m = Model(sample())
        for score, reviewers, expected in [(85, 2, "entailed"), (69, 2, "counterexample"),
                                          (80, 2, "inconsistent_query_scope"), (105, 2, "empty_query_scope")]:
            q = dict(given=["=", "score", score], claim=["=", "reviewers", reviewers])
            self.assertEqual(answer(m, q).kind, expected)
        self.assertEqual(answer(Model(sample("http")), sample("http", "query")).outcome["content"], False)

    def test_joint_conflict_without_pair_conflict(self):
        d = sample()
        d["outputs"]["reviewers"] = [1, 2, 3]
        for i, r in enumerate(d["rules"], 1):
            r.update(when=True, must=["!=", "reviewers", i])
        kinds = {f.kind for f in audit(Model(d))}
        self.assertIn("inconsistent", kinds)
        self.assertNotIn("conflict", kinds)

    def test_unsatisfiable_and_unreachable(self):
        d = sample()
        d["rules"][0]["must"] = False
        d["rules"][1]["when"] = False
        found = {(f.kind, *f.rules) for f in audit(Model(d))}
        self.assertIn(("impossible", "A80"), found)
        self.assertIn(("unreachable", "A90"), found)

    def test_schema_and_source_guards(self):
        for fn in [lambda d: d["rules"][0].update(when=["=", "reviewers", 1]),
                   lambda d: d["rules"][0]["evidence"][0].update(quote="absent"),
                   lambda d: d["rules"].pop(),
                   lambda d: d["inputs"].update(score={"min":0, "max":10**6}),
                   lambda d: d["rules"][0].update(when=["=", "score", True])]:
            d = sample()
            fn(d)
            with self.assertRaises(ValueError):
                Model(d)
        with self.assertRaises(ValueError):
            answer(Model(sample()), dict(given=True, claim=True, tactic="sorry"))

    def test_documents_match_snapshot(self):
        for name in ("review", "civil-code", "http"):
            for doc in sample(name)["documents"]:
                f = ROOT / "examples" / name / doc["file"]
                self.assertEqual(doc["sha256"], hashlib.sha256(f.read_bytes()).hexdigest())
                self.assertEqual(read_documents([f])[0]["passages"][0]["text"], doc["passages"][0]["text"])

    def test_readers(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            html = root / "rules.html"
            html.write_text("<head><title>hidden</title></head><p>A &amp; B</p>")
            docx = root / "rules.docx"
            with ZipFile(docx, "w") as out:
                out.writestr("word/document.xml", '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>测试</w:t></w:r></w:p></w:body></w:document>')
            self.assertEqual([d["passages"][0]["text"] for d in read_documents([html, docx])], ["A & B", "测试"])

    def test_no_lean_fails_closed(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, PATH=""):
            m = Model(sample())
            self.assertEqual(export(m, audit(m), Path(d) / "a")["status"], "verification_failed")
            self.assertEqual(export(m, [], Path(d) / "b", verify=False)["status"], "generated")

    def test_http_provider_and_cli(self):
        source = sample("civil-code")
        response_model = copy.deepcopy(source)
        response_model.pop("documents")
        replies = [response_model, sample("civil-code", "query")]
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if self.path != "/v1/chat/completions" or payload["model"] != "fixture":
                    self.send_error(400)
                    return
                content = json.dumps(replies.pop(0))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps({"choices":[{"message":{"content":content}}]}).encode())
            def log_message(self, *args):
                pass
        try:
            srv = HTTPServer(("127.0.0.1", 0), Handler)
        except PermissionError:
            self.skipTest("local socket unavailable")
        with srv, tempfile.TemporaryDirectory() as d:
            worker = threading.Thread(target=srv.serve_forever, daemon=True)
            worker.start()
            try:
                with patch.dict(os.environ, LEAN_ANYTHING_BASE_URL=f"http://127.0.0.1:{srv.server_port}/v1",
                                LEAN_ANYTHING_MODEL="fixture", LEAN_ANYTHING_API_KEY="fixture"):
                    model_file = str(Path(d) / "model.json")
                    self.assertEqual(main(["formalize-finite", str(ROOT / "examples/civil-code/article-17.txt"), "-o", model_file]), 0)
                    self.assertEqual(main(["ask", model_file, "--question", "18岁如何分类？", "--emit-only", "-o", d+"/proof"]), 0)
                    self.assertEqual(json.loads(Path(d, "proof/report.json").read_text())["findings"][0]["kind"], "entailed")
            finally:
                srv.shutdown()
                worker.join()

    @unittest.skipUnless(shutil.which("lean"), "requires the Lean toolchain")
    def test_lean_rejects_a_false_claim(self):
        m = Model(sample("http"))
        f = answer(m, sample("http", "query"))
        with tempfile.TemporaryDirectory() as d:
            valid = export(m, [f], Path(d) / "valid")
            self.assertEqual(valid["status"], "verified", valid.get("diagnostic"))
            f.statement = "false = true"
            report = export(m, [f], Path(d) / "false")
            self.assertEqual(report["status"], "verification_failed")
            self.assertIn("error", report["diagnostic"])


if __name__ == "__main__":
    unittest.main()
