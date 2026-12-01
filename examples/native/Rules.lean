import Std

namespace Rulebook

inductive Mode where
  | single
  | dual
  deriving DecidableEq

abbrev Policy := Nat → Mode

def aApplies (score : Nat) : Prop := 80 ≤ score

def bApplies (score : Nat) : Prop := 70 ≤ score ∧ score ≤ 80

def standardA (p : Policy) : Prop := ∀ s, aApplies s → p s = Mode.dual

def priorityReview (priority : Nat → Prop) (p : Policy) : Prop :=
  ∀ s, priority s → 90 ≤ s → p s = Mode.dual

def standardB (p : Policy) : Prop := ∀ s, bApplies s → p s = Mode.single

end Rulebook
