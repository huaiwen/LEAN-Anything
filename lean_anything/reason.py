"""Find witnesses in finite domains and construct independently checkable claims."""
from dataclasses import dataclass
from itertools import combinations, permutations

from .model import Expr, expect, literal


@dataclass
class Finding:
    kind: str
    rules: list
    statement: str
    case: dict | None = None
    outcome: dict | None = None
    tactic: str = "decide"


def record(assignment, typename):
    fields = ", ".join(f"f_{name} := {literal(value)}" for name, value in assignment.items())
    return "({ " + fields + " } : " + typename + ")"


def at_case(case, body):
    return f"(let c := {record(case, 'Context')}; cases.contains c && ({body})) = true"


def every_case(body):
    return f"(cases.all fun c => {body})"


def some_case(body):
    return f"(cases.any fun c => {body})"


def all_outcomes(body):
    return f"(outcomes.all fun o => {body})"


def some_outcome(body):
    return f"(outcomes.any fun o => {body})"


def joint(conditions):
    return "(" + " && ".join(conditions or ["true"]) + ")"


def audit(model):
    found = {}
    active_cases = {r.id: set() for r in model.rules}
    # Each bit identifies one outcome. Intersection gives joint satisfiability.
    allowed = {}
    for i, case in enumerate(model.cases):
        active = [r for r in model.rules if r.when.evaluate(case)]
        for r in active:
            active_cases[r.id].add(i)
            mask = sum(1 << j for j, o in enumerate(model.outcomes) if r.must.evaluate(case | o))
            allowed[i, r.id] = mask
            if not mask:
                found.setdefault(("impossible", r.id), Finding("impossible", [r.id], at_case(case,
                    f"w_{r.id} c && !{some_outcome(f'm_{r.id} c o')}"), case))
        if not active:
            found.setdefault(("gap",), Finding("gap", [], at_case(case, "!anyActive c"), case))
            continue
        intersection = (1 << len(model.outcomes)) - 1
        for r in active:
            intersection &= allowed[i, r.id]
        if not intersection:
            ids = [r.id for r in active]
            body = joint([f"w_{key} c" for key in ids] + ["!" + some_outcome("compliant c o")])
            found.setdefault(("inconsistent", *ids), Finding("inconsistent", ids, at_case(case, body), case))
        for a, b in combinations(active, 2):
            ids = [a.id, b.id]
            overlap = joint([f"w_{key} c" for key in ids])
            found.setdefault(("overlap", *ids), Finding("overlap", ids, at_case(case, overlap), case))
            x, y = allowed[i, a.id], allowed[i, b.id]
            if x and y and not x & y:
                left, right = [f"m_{key} c o" for key in ids]
                body = joint([overlap, some_outcome(left), some_outcome(right),
                              "!" + some_outcome(joint([left, right]))])
                found.setdefault(("conflict", *ids), Finding("conflict", ids, at_case(case, body), case))
    all_ids = [r.id for r in model.rules]
    if ("gap",) not in found:
        found["coverage",] = Finding("complete_coverage", all_ids, every_case("anyActive c") + " = true")
    if not any(kind[0] == "inconsistent" for kind in found):
        feasible = some_outcome("compliant c o")
        found["feasible",] = Finding("jointly_feasible", all_ids, every_case(feasible) + " = true")
    for a, b in combinations(model.rules, 2):
        if active_cases[a.id] and active_cases[b.id] and active_cases[a.id].isdisjoint(active_cases[b.id]):
            shared = some_case(f"w_{a.id} c && w_{b.id} c")
            statement = joint([some_case(f"w_{a.id} c"), some_case(f"w_{b.id} c"), "!" + shared]) + " = true"
            found["disjoint", a.id, b.id] = Finding("disjoint_scopes", [a.id, b.id], statement)
    for r in model.rules:
        if not active_cases[r.id]:
            found["unreachable", r.id] = Finding("unreachable", [r.id],
                                                  f"{some_case(f'w_{r.id} c')} = false")
    for a, b in permutations(model.rules, 2):
        subset = active_cases[a.id]
        if not subset or not subset <= active_cases[b.id]:
            continue
        if all(allowed[i, a.id] and not (allowed[i, a.id] & ~allowed[i, b.id]) for i in subset):
            left, right = f"m_{a.id} c o", f"m_{b.id} c o"
            consequent = joint([f"w_{b.id} c", some_outcome(left), all_outcomes(f"!({left}) || {right}")])
            body = every_case(f"!(w_{a.id} c) || {consequent}")
            stmt = joint([some_case(f"w_{a.id} c"), body]) + " = true"
            found["refines", a.id, b.id] = Finding("refines", [a.id, b.id], stmt)
    return list(found.values())


def answer(model, query):
    """Check a proposed conditional claim against all jointly compliant outcomes."""
    given = Expr.parse(query["given"], model.inputs)
    claim = Expr.parse(query["claim"], model.fields)
    tactic = query.get("tactic", "decide")
    expect(tactic in ("decide", "rfl"), "Proof tactic must be decide or rfl")
    g, prop = given.lean(model.inputs), claim.lean(model.inputs)
    selected = [c for c in model.cases if given.evaluate(c)]
    if not selected:
        return Finding("empty_query_scope", [], some_case(g) + " = false", tactic=tactic)
    impossible = None
    for case in selected:
        active = [r for r in model.rules if r.when.evaluate(case)]
        feasible = False
        for out in model.outcomes:
            state = case | out
            if all(r.must.evaluate(state) for r in active):
                feasible = True
                if not claim.evaluate(state):
                    body = f"let o := {record(out, 'Outcome')}; outcomes.contains o && {g} && compliant c o && !({prop})"
                    return Finding("counterexample", [r.id for r in active], at_case(case, body), case, out, tactic)
        if not feasible and impossible is None:
            body = f"{g} && !{some_outcome('compliant c o')}"
            impossible = Finding("inconsistent_query_scope", [r.id for r in active], at_case(case, body),
                                 case, tactic=tactic)
    if impossible:
        return impossible
    body = joint([some_outcome("compliant c o"), all_outcomes(f"!(compliant c o) || {prop}")])
    statement = joint([some_case(g), every_case(f"!({g}) || {body}")]) + " = true"
    return Finding("entailed", [r.id for r in model.rules], statement, tactic=tactic)
