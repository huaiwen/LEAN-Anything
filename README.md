# LEAN-Anything

**Give it rule documents. Get a Lean 4 project you can inspect, question and prove things about.**

输入法规、技术标准或组织制度。大模型根据原文定义主体、行为、义务、例外和适用条件，生成可编辑的 Lean 4 项目。可以把多份文件放在同一次分析里，追问哪些要求相互蕴含、哪些条件会导致冲突，以及规则在哪些情形下留有空白。

[中文使用指南](docs/guide-zh.md) · [Formalization and proof semantics](docs/semantics.md) · [Example Lean source](examples/native/Rules.lean) · [CI and proof reports](https://github.com/huaiwen/LEAN-Anything/actions)

## A conflict at exactly 80

Two draft standards assign different review modes. Draft A requires two reviewers for a score of at least 80. Draft B requires one reviewer for scores from 70 through 80, inclusive. The model represents a policy as a function from **any natural-number score** to a review mode. At 80 the function would have to return both distinct constructors.

```lean
theorem claim_boundaryConflict :
  ∀ p : Policy, ¬ (standardA p ∧ standardB p) := by
  intro p h
  have ha := h.1 80 (by show 80 ≤ 80; decide)
  have hb := h.2 80 (by show 70 ≤ 80 ∧ 80 ≤ 80; decide)
  rw [ha] at hb
  cases hb
```

The same example proves that the general requirement implies the priority-item requirement for every possible priority predicate. A third theorem identifies every score below 70 as outside the applicable conditions. Read the [source clauses](examples/review), [formal vocabulary](examples/native/Rules.lean) and [proofs](examples/native/Proofs).

## Run the example

Use Python 3.10+ and the Lean toolchain pinned in this repository. [Lean installation](https://lean-lang.org/install/)

```bash
git clone https://github.com/huaiwen/LEAN-Anything.git
cd LEAN-Anything
python -m pip install .
lean-anything replay examples/native --checker local -o out/demo
```

This replays the included specification and three proof scripts without a model account. Each report links a claim to the Lean file and named definitions. The model maps those definitions to exact source quotations.

Two further native projects work directly with published rules. The Civil Code example proves that the two age categories form a disjoint and exhaustive partition for **every** natural-number age. The HTTP example proves the trailer restriction for **every** conforming 204 response and constructs a response satisfying the modeled requirements. [Civil Code, Article 17](examples/civil-code/native) · [RFC 9110, §15.3.5](examples/http/native)

## Analyze your documents

Configure a local or hosted endpoint implementing Chat Completions. For PDF text extraction install the optional dependency with `python -m pip install '.[pdf]'`. Build the verification image once for generated native Lean.

```bash
export LEAN_ANYTHING_BASE_URL=http://localhost:8000/v1
export LEAN_ANYTHING_MODEL=your-model-id
# If your provider requires authentication, set LEAN_ANYTHING_API_KEY.
docker build -f Dockerfile.checker -t lean-anything-checker:4.19.0 .

lean-anything analyze regulation.pdf standard.docx -o out/analysis
lean-anything ask out/analysis --question 'Can both requirements be met at the deadline?' -o out/deadline
```

| Command | Result |
| --- | --- |
| `formalize FILE... -o DIR` | A native Lean project with document-specific types, definitions, source quotations and interpretation notes |
| `analyze FILE... -o DIR` | A new specification, proposed relationships, individual proof scripts and checker results |
| `audit DIR -o NEW` | New conflict, implication and coverage hypotheses over an existing specification |
| `ask DIR --question TEXT -o NEW` | A targeted theorem, counterexample or unresolved question |
| `replay DIR -o NEW` | Repeat a saved native proof attempt without calling an LLM |
| `formalize-finite FILE... -o MODEL.json` | A finite model with explicit domains for exhaustive comparison |

`Rules.lean` contains the specification. `Proofs/` contains theorems. `model.json` records document hashes, source passages, symbols and assumptions. `report.json` records exact propositions, proof outcomes and remaining questions. Run `lake build` inside a generated native project, then `lake env lean Proofs/<name>.lean` to check an individual theorem.

The native route accepts domain-specific Lean definitions, custom types, quantifiers, relations, recursive functions and unbounded numbers. Text, Markdown, HTML, DOCX and text PDFs have built-in readers. Other UTF-8 text formats can be read directly. A Python reader can supply OCR, tables or proprietary formats. For existing vetted models, the [finite-domain examples](docs/guide-zh.md) demonstrate exhaustive audits independent of a model service.

## Python

```python
from lean_anything import formalize, investigate, project

spec = formalize(["policy.md", "standard.docx"])
claims = investigate(spec, "Do any exception clauses defeat the general rule?")
result = project(spec, claims, "out/proofs", checker="docker")
print(result["status"])
```

## Design references

Segment Anything prepares an input once and exposes a promptable predictor. Here a saved specification can answer many questions. RAG-Anything separates document parsing from downstream processing. Here a reader supplies located passages while formalization and proof checking operate on their contents. [SAM predictor](https://github.com/facebookresearch/segment-anything/blob/main/segment_anything/predictor.py) · [RAG-Anything processor](https://github.com/HKUDS/RAG-Anything/blob/main/raganything/processor.py)

MIT license for the software. Source excerpts retain their original attribution. [License](LICENSE)
