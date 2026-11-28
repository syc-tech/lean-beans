namespace Beans

structure TaskSpec where
  sprout : String
  eventId : String
  description : String
  required : List String
  reward : Nat

/-- A receipt for one exact submission. Applications supply the signature verification
    predicate for the task, submission ID and member key. -/
structure Fulfilled (spec : TaskSpec) (submission : String) (Goal : Sort u)
    (Verified : TaskSpec → String → Goal → String → Prop) where
  receipt : Unit
  answer : Goal
  signatures : ∀ key ∈ spec.required, Verified spec submission answer key

end Beans
