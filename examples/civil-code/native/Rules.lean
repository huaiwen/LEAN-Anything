import Std

namespace Rulebook

def Adult (age : Nat) : Prop := 18 ≤ age

def Minor (age : Nat) : Prop := age < 18

end Rulebook
