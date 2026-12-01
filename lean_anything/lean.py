"""Emit closed Lean terms from typed data. Only the local compiler sets proof status."""
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
import json
import os
import subprocess
import tempfile

from .model import literal

TOOLCHAIN = "leanprover/lean4:v4.19.0"


def structure(name, fields, collection):
    typ = {bool: "Bool", int: "Int", str: "String"}
    lines = [f"structure {name} where"]
    for key, domain in fields.items():
        lines.append(f"  f_{key} : {typ[type(domain[0])]}")
    lines += ["  deriving BEq, DecidableEq", "", f"def {collection} : List {name} :="]
    body = "[(⟨" + ", ".join("f_" + k for k in fields) + f"⟩ : {name})]"
    for key, domain in reversed(list(fields.items())):
        if isinstance(domain, range):
            vals = f"(List.range {len(domain)}).map (fun n => Int.ofNat n + {literal(domain.start)})"
        else:
            vals = "[" + ", ".join(literal(x) for x in domain) + "]"
        nested = "\n".join("  " + line for line in body.splitlines())
        body = f"({vals} : List {typ[type(domain[0])]}).flatMap (fun f_{key} =>\n{nested})"
    lines.extend("  " + line for line in body.splitlines())
    return lines


def render(model, findings):
    lines = ["import Std", "", "namespace LeanAnything", "",
             "set_option linter.unusedVariables false", "set_option maxRecDepth 16384", "set_option maxHeartbeats 8000000", ""]
    lines += structure("Context", model.inputs, "inputs") + [""]
    lines += structure("Outcome", model.outputs, "outcomes") + [""]
    lines += [f"def cases : List Context := inputs.filter (fun c => {model.scope.lean(model.inputs)})", ""]
    for r in model.rules:
        lines += [f"def w_{r.id} (c : Context) : Bool := {r.when.lean(model.inputs)}",
                  f"def m_{r.id} (c : Context) (o : Outcome) : Bool := {r.must.lean(model.inputs)}"]
    active = " || ".join(f"w_{r.id} c" for r in model.rules) or "false"
    valid = " && ".join(f"(!(w_{r.id} c) || m_{r.id} c o)" for r in model.rules) or "true"
    lines += [f"def anyActive (c : Context) : Bool := {active}",
              f"def compliant (c : Context) (o : Outcome) : Bool := {valid}", ""]
    for i, f in enumerate(findings, 1):
        tactic = "decide +kernel" if f.tactic == "decide" else f.tactic
        lines += [f"theorem finding_{i}_{f.kind} : {f.statement} := by {tactic}", ""]
    return "\n".join(lines + ["end LeanAnything", ""])


def write_text(path, text):
    path = Path(path)
    with tempfile.NamedTemporaryFile("w", dir=path.parent, encoding="utf-8", delete=False) as tmp:
        tmp.write(text)
    os.replace(tmp.name, path)


def json_text(obj):
    return json.dumps(obj, ensure_ascii=False, indent=2) + "\n"


def export(model, findings, directory, verify=True, query=None):
    directory = Path(directory)
    directory.parent.mkdir(parents=True, exist_ok=True)
    if directory.exists():
        raise ValueError(f"{directory} exists; choose a fresh output directory")
    source = render(model, findings)
    report = {"status": "generated", "domain": {"contexts": len(model.cases), "outcomes": len(model.outcomes)},
              "assumptions": model.data["assumptions"], "unresolved": model.data["unresolved"],
              "query": query, "rule_sources": {r.id: r.evidence for r in model.rules},
              "findings": [dict(asdict(f), theorem=f"finding_{i}_{f.kind}") for i, f in enumerate(findings, 1)],
              "lean_sha256": sha256(source.encode()).hexdigest()}
    with tempfile.TemporaryDirectory(dir=directory.parent) as temp:
        stage = Path(temp) / "result"
        stage.mkdir()
        (stage / "Rules.lean").write_text(source, encoding="utf-8")
        (stage / "lean-toolchain").write_text(TOOLCHAIN + "\n", encoding="utf-8")
        (stage / "model.json").write_text(json_text(model.data), encoding="utf-8")
        if verify:
            try:
                version = subprocess.run(["lean", "--version"], cwd=stage, capture_output=True,
                                         text=True, timeout=120, check=True)
                result = subprocess.run(["lean", "Rules.lean"], cwd=stage, capture_output=True,
                                        text=True, timeout=120)
                report["lean_version"] = version.stdout.strip()
                report["status"] = "verified" if result.returncode == 0 else "verification_failed"
                if result.returncode:
                    report["diagnostic"] = (result.stdout + result.stderr)[:16000]
            except (OSError, subprocess.SubprocessError) as exc:
                report.update(status="verification_failed", diagnostic=str(exc))
        (stage / "report.json").write_text(json_text(report), encoding="utf-8")
        stage.rename(directory)
    return report
