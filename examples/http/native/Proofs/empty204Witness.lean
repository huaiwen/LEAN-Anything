import Rules

namespace Rulebook

theorem claim_empty204Witness :
  ∃ r : Response, r.status = 204 ∧ Conforms204 r := by
  exact ⟨⟨204, false, false⟩, rfl, fun _ => ⟨rfl, rfl⟩⟩

#print axioms claim_empty204Witness

end Rulebook
