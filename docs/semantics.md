# What the checker establishes

A verified claim is a theorem over the saved Lean definitions and its explicit hypotheses. The report records the exact proposition, source quotation, modeling decisions and each proof attempt's final status. Human review establishes that the formal vocabulary, effective dates, exceptions, hierarchy, jurisdiction and cited edition express the intended source. A legal or engineering decision may require further material.

## Native Lean

The model chooses the vocabulary and proposes candidate theorems. A successful audit can coexist with further undiscovered interactions. Interpret a gap relative to an explicit expected scope and a conflict under a realizable shared context. Coverage records track modeled, partially modeled, unresolved and contextual passages. A passage citation establishes traceability. A reviewer assesses whether all obligations in that passage have been captured.

The checker elaborates the specification first, then checks each theorem independently. It reads Lean's axiom dependency report and accepts the standard foundational axioms `propext`, `Classical.choice` and `Quot.sound`. It retains failed candidates with their diagnostics. Native modules use Lean's bundled Std library. Dependencies beyond Std, external definitions, OCR and large cross-document vocabularies can require project-specific integration.

Native Lean elaboration can execute code. The default native proof checker uses the supplied Docker image with a read-only root, disabled network and a memory and time limit. The input goes through standard input. Use `--checker local` on reviewed code, including the shipped examples. The model provider receives the passages used for translation and the specification used for questions. A local inference endpoint keeps these requests on the selected host.

## Finite analysis

For each in-scope input, the program computes the set of outputs satisfying each applicable rule. A pair conflict requires two individually satisfiable requirements with an empty intersection. Joint inconsistency allows three or more requirements to conflict even when each pair has a common output. If no rule applies, the input witnesses a coverage gap. A gap may reflect intentional discretion.

A refinement from A to B requires a reachable A scope, inclusion in B's scope, at least one A-compliant outcome at every A input, and inclusion of A's allowed outcomes in B's. Query entailment requires a nonempty selected scope, at least one jointly compliant output per selected input, and truth of the claim for all such outputs. The tool distinguishes counterexamples, empty query scopes and inconsistent query scopes.

Generated finite claims use kernel reduction with `decide` or `rfl`. Results marked `generated` await checking. Verification failures retain the source and diagnostic. Domain boundaries, finite samples and unresolved text are recorded alongside the results.
