import Std

namespace Rulebook

structure Response where
  status : Nat
  hasContent : Bool
  hasTrailers : Bool

def Conforms204 (r : Response) : Prop :=
  r.status = 204 → r.hasContent = false ∧ r.hasTrailers = false

end Rulebook
