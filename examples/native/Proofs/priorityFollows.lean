import Rules

namespace Rulebook

theorem claim_priorityFollows :
  ∀ (p : Policy) (priority : Nat → Prop), standardA p → priorityReview priority p := by
  intro p priority ha s _ hs
  apply ha
  show 80 ≤ s
  omega

#print axioms claim_priorityFollows

end Rulebook
