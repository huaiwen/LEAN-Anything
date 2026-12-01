import Rules

namespace Rulebook

theorem claim_boundaryConflict :
  ∀ p : Policy, ¬ (standardA p ∧ standardB p) := by
  intro p h
  have ha := h.1 80 (by show 80 ≤ 80; decide)
  have hb := h.2 80 (by show 70 ≤ 80 ∧ 80 ≤ 80; decide)
  rw [ha] at hb
  cases hb

#print axioms claim_boundaryConflict

end Rulebook
