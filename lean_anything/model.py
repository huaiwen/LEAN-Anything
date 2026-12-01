"""A typed finite rule language shared by the explorer and the Lean emitter."""
from dataclasses import dataclass
from itertools import product
from math import prod
import json
import operator
import re

from .documents import source_index

OPS = {"=": operator.eq, "!=": operator.ne, "<": operator.lt, "<=": operator.le,
       ">": operator.gt, ">=": operator.ge}
MAX_ASSIGNMENTS = 50_000


def expect(value, message):
    if not value:
        raise ValueError(message)


def identifier(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", value)


def literal(value):
    if type(value) is bool:
        return str(value).lower()
    if type(value) is int:
        return f"({value} : Int)"
    return json.dumps(value, ensure_ascii=False)


@dataclass(frozen=True)
class Expr:
    op: str
    args: tuple

    @classmethod
    def parse(cls, raw, fields):
        if type(raw) is bool:
            return cls("constant", (raw,))
        expect(isinstance(raw, list) and raw and isinstance(raw[0], str), f"Invalid expression: {raw!r}")
        op, *args = raw
        if op in {"and", "or", "not"}:
            expect(len(args) == 1 if op == "not" else len(args) >= 2, f"Invalid arity: {op}")
            return cls(op, tuple(cls.parse(a, fields) for a in args))
        expect(op in OPS and len(args) == 2, f"Unknown comparison or arity: {op}")
        name, value = args
        expect(isinstance(name, str) and name in fields, f"Unknown or out-of-scope field: {name!r}")
        typ = type(fields[name][0])
        expect(type(value) is typ, f"Type mismatch for {name}: {value!r}")
        expect(typ is int or op in {"=", "!="}, f"Ordering requires integer field: {name}")
        if typ is str:
            expect(value in fields[name], f"Unknown category for {name}: {value!r}")
        return cls(op, (name, value))

    def evaluate(self, assignment):
        if self.op == "constant":
            return self.args[0]
        if self.op == "not":
            return not self.args[0].evaluate(assignment)
        if self.op in {"and", "or"}:
            combine = all if self.op == "and" else any
            return combine(x.evaluate(assignment) for x in self.args)
        name, value = self.args
        return OPS[self.op](assignment[name], value)

    def lean(self, inputs):
        if self.op == "constant":
            return literal(self.args[0])
        if self.op == "not":
            return f"(!{self.args[0].lean(inputs)})"
        if self.op in {"and", "or"}:
            joiner = " && " if self.op == "and" else " || "
            return "(" + joiner.join(x.lean(inputs) for x in self.args) + ")"
        name, value = self.args
        field = ("c" if name in inputs else "o") + ".f_" + name
        sym = {"!=": "≠", "<=": "≤", ">=": "≥"}.get(self.op, self.op)
        return f"(decide ({field} {sym} {literal(value)}))"


def domains(raw):
    expect(isinstance(raw, dict) and raw, "Each model needs nonempty inputs and outputs")
    result = {}
    for key, spec in raw.items():
        expect(identifier(key), f"Invalid field name: {key!r}")
        if isinstance(spec, dict) and set(spec) == {"min", "max"}:
            lo, hi = spec["min"], spec["max"]
            expect(type(lo) is int and type(hi) is int and 0 < hi-lo+1 <= MAX_ASSIGNMENTS,
                   f"Invalid integer bounds for {key}")
            values = range(lo, hi + 1)
        else:
            expect(isinstance(spec, list) and spec, f"Empty domain: {key}")
            typ = type(spec[0])
            expect(typ in {int, str, bool} and all(type(v) is typ for v in spec), f"Mixed types: {key}")
            expect(len(set(spec)) == len(spec), f"Duplicate values: {key}")
            if typ is str:
                expect(all(v and v.isprintable() for v in spec), f"Expected printable enum labels: {key}")
            values = spec
        result[key] = values
    return result


def assignments(fields):
    return [dict(zip(fields, values)) for values in product(*fields.values())]


@dataclass
class Rule:
    id: str
    when: Expr
    must: Expr
    evidence: list


class Model:
    def __init__(self, data):
        expect(isinstance(data, dict) and data.get("version") == 1, "Expected model version 1")
        self.data = data
        index = source_index(data["documents"])
        self.inputs, self.outputs = domains(data["inputs"]), domains(data["outputs"])
        expect(self.inputs.keys().isdisjoint(self.outputs), "Input and output names must be distinct")
        self.fields = {**self.inputs, **self.outputs}
        expect(prod(len(x) for x in self.fields.values()) <= MAX_ASSIGNMENTS,
               f"Domain exceeds {MAX_ASSIGNMENTS} assignments; narrow the declared scope")
        self.scope = Expr.parse(data["scope"], self.inputs)
        expect(isinstance(data["assumptions"], list) and all(isinstance(a, str) for a in data["assumptions"]),
               "Expected a list of modeling assumptions")
        self.rules = []
        covered = set()
        ids = set()
        expect(isinstance(data["rules"], list) and isinstance(data["unresolved"], list), "Invalid rule ledger")
        for r in data["rules"]:
            key = r["id"]
            expect(identifier(key) and key not in ids, f"Invalid or duplicate rule: {key}")
            ids.add(key)
            expect(isinstance(r["evidence"], list) and r["evidence"], f"Missing evidence: {key}")
            evidence = []
            for cite in r["evidence"]:
                sid, quote = cite["passage"], cite["quote"]
                expect(sid in index and isinstance(quote, str) and quote.strip() and quote in index[sid][1]["text"],
                       f"{key}: cited quote must occur verbatim in passage {sid}")
                file, part = index[sid]
                evidence.append(dict(cite, file=file, location=part["location"]))
                covered.add(sid)
            self.rules.append(Rule(key, Expr.parse(r["when"], self.inputs), Expr.parse(r["must"], self.fields), evidence))
        for item in data["unresolved"]:
            expect(item["passage"] in index and isinstance(item["reason"], str) and item["reason"].strip(),
                   "Unresolved text needs a valid passage and reason")
            covered.add(item["passage"])
        expect(covered == set(index), f"Missing passage dispositions: {sorted(set(index)-covered)}")
        self.cases = [c for c in assignments(self.inputs) if self.scope.evaluate(c)]
        expect(self.cases, "Scope contains no input assignments")
        self.outcomes = assignments(self.outputs)
