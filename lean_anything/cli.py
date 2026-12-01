import argparse
import json
import sys
from pathlib import Path
from importlib import import_module
from zipfile import BadZipFile
from xml.etree.ElementTree import ParseError

from .lean import export, json_text, write_text
from .llm import ask, chat, formalize_finite
from . import native
from .model import Model
from .reason import answer, audit


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_reader(name):
    from .documents import read_documents
    if not name:
        return read_documents
    module, sep, func = name.partition(":")
    if not module or not sep or not func:
        raise ValueError("A reader entry point uses module:function")
    try:
        return getattr(import_module(module), func)
    except (ImportError, AttributeError) as exc:
        raise ValueError(f"Unable to import reader {name}") from exc


def show_native(report, output):
    print(f"{report['status']} | {Path(output) / 'Rules.lean'}")
    for claim in report["claims"]:
        print(f"  {claim['status']:12} {claim['kind']:16} {claim['summary']}")
        if claim["status"] == "unproved" and claim.get("diagnostic"):
            print(claim["diagnostic"], file=sys.stderr)
    if report["status"] in {"verification_failed", "unproved"}:
        print(report.get("diagnostic") or f"See {Path(output) / 'report.json'}", file=sys.stderr)
        return 2
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="lean-anything", description="Formalize and compare rule documents in Lean 4")
    commands = parser.add_subparsers(dest="cmd", required=True)
    for name, desc in [("formalize", "write an open-domain Lean 4 project"),
                       ("analyze", "formalize documents, propose relations and check proofs"),
                       ("formalize-finite", "extract a bounded model for exhaustive auditing")]:
        cmd = commands.add_parser(name, help=desc)
        cmd.add_argument("documents", nargs="+")
        cmd.add_argument("-o", "--output", required=True, type=Path)
        if name != "formalize-finite":
            cmd.add_argument("--reader", metavar="MODULE:FUNCTION", help="custom document reader, e.g. for OCR or tables")
            cmd.add_argument("--checker", choices=("docker","local","none"),
                             default="docker" if name == "analyze" else "none")
        if name == "analyze":
            cmd.add_argument("--question", help="direct the model to a specific claim")
    replay = commands.add_parser("replay", help="rebuild and check a saved native specification and proofs offline")
    replay.add_argument("model", help="native model.json or generated project")
    replay.add_argument("--proposals", help="saved proof proposals JSON (default: model's sibling proposals.json)")
    replay.add_argument("-o", "--output", required=True)
    replay.add_argument("--checker", choices=("docker","local","none"), default="docker")
    for name, help_text in [("audit", "find conflicts, refinements, overlaps and gaps"),
                            ("ask", "check a natural-language or JSON claim")]:
        cmd = commands.add_parser(name, help=help_text)
        cmd.add_argument("model", help="a reviewed model.json")
        cmd.add_argument("-o", "--output", required=True, help="a new result directory")
        cmd.add_argument("--emit-only", action="store_true", help="emit Lean without running the checker")
        cmd.add_argument("--checker", choices=("docker","local","none"), default="docker", help="native project checker")
        if name == "ask":
            choice = cmd.add_mutually_exclusive_group(required=True)
            choice.add_argument("--question")
            choice.add_argument("--query", help="JSON query for offline replay")
    args = parser.parse_args(argv)
    try:
        if args.cmd in {"formalize", "analyze"}:
            if args.output.exists():
                raise ValueError(f"{args.output} exists; choose a fresh directory")
            spec = native.formalize(args.documents, reader=load_reader(args.reader))
            question = getattr(args, "question", None)
            proposal = native.investigate(spec, question) if args.cmd == "analyze" else {"claims":[], "notes":[]}
            report = native.project(spec, proposal, args.output, checker=args.checker, repair=chat, question=question)
            return show_native(report, args.output)
        if args.cmd == "formalize-finite":
            if args.output.exists():
                raise ValueError(f"{args.output} exists; choose a new model path")
            model = formalize_finite(args.documents)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            write_text(args.output, json_text(model.data))
            print(f"{args.output}: {len(model.rules)} rules, {len(model.data['unresolved'])} unresolved passages")
            return 0
        model_path = Path(args.model)
        if model_path.is_dir():
            model_path = model_path / "model.json"
        data = load(model_path)
        if data.get("format") == native.FORMAT:
            native.check_spec(data)
            question = getattr(args, "question", None)
            replay = args.cmd == "replay"
            if replay:
                proposal = load(args.proposals or model_path.with_name("proposals.json"))
            elif args.cmd == "ask" and args.query:
                raise ValueError("For an offline native claim, use replay --proposals")
            else:
                proposal = native.investigate(data, question)
            checker = "none" if getattr(args, "emit_only", False) else args.checker
            report = native.project(data, proposal, args.output, checker=checker,
                                    repair=None if replay else chat, question=question)
            return show_native(report, args.output)
        if args.cmd == "replay":
            raise ValueError("replay expects a native model. Use audit or ask for a finite model.")
        model = Model(data)
        query = None
        if args.cmd == "audit":
            findings = audit(model)
        elif args.query:
            query = load(args.query)
            findings = [answer(model, query)]
        else:
            query, finding = ask(model, args.question)
            query = dict(query, question=args.question)
            findings = [finding]
        report = export(model, findings, args.output, verify=not args.emit_only, query=query)
        print(f"{report['status']} | {len(findings)} findings | {Path(args.output) / 'report.json'}")
        for f in findings:
            witness = "" if f.case is None else " " + json.dumps(f.case, ensure_ascii=False)
            print(f"  {f.kind:24} {', '.join(f.rules)}{witness}")
        if report["status"] == "verification_failed":
            print(report["diagnostic"], file=sys.stderr)
            return 2
        return 0
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError, BadZipFile, ParseError) as exc:
        print(f"lean-anything: {exc}", file=sys.stderr)
        return 1
