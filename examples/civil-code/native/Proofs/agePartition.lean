import Rules

namespace Rulebook

theorem claim_agePartition :
  ∀ age : Nat, (Adult age ∨ Minor age) ∧ ¬ (Adult age ∧ Minor age) := by
  intro age
  unfold Adult Minor
  omega

#print axioms claim_agePartition

end Rulebook
