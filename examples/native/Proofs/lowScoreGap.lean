import Rules

namespace Rulebook

theorem claim_lowScoreGap :
  ∀ (s : Nat) (priority : Nat → Prop), s < 70 → ¬ aApplies s ∧ ¬ bApplies s ∧ ¬ (priority s ∧ 90 ≤ s) := by
  intro s priority hs
  unfold aApplies bApplies
  omega

#print axioms claim_lowScoreGap

end Rulebook
