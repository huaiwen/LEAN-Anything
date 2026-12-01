import Rules

namespace Rulebook

theorem claim_noTrailersOn204 :
  ∀ r : Response, Conforms204 r → r.status = 204 → r.hasTrailers = false := by
  intro r conform status
  exact (conform status).2

#print axioms claim_noTrailersOn204

end Rulebook
