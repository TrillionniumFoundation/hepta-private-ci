# Exact action sequences and whole-record disclosure

On date d, let X be the true availability vector and S the unique
opening table certified by [the interval test](../direct_flight_bound/PROOF.md).
All responses are consistent with X on their coverage. Only the slot
addressed by a request can affect its action. All slots are requested
once. Just before a round the state E consists of the remaining slots
where X differs from S and at least one previously produced record
covers the slot. If the slot is in E, a reader can recover X by reading
one such record, or use S by reading none. Otherwise its action is
forced by S. The first class permits each reader to ignore earlier
records separately for each query. Every joint choice within the round
is consequently feasible. No decision in a round can use its sibling's
response until the next round.

Union the chosen coverages into E, then intersect with the remaining
slots of X XOR S. Two prefixes with the same E admit exactly the same
action suffixes and rewards. Discard smaller prefix reward at each
state, sum counts at equal reward and keep the lexicographically first
path among those with fewest available changes withheld. A withholding
means an available changed slot is deliberately read as S. The
secondary count is also additive. A terminal state has no outstanding
slots. Verify that every day has an independently certified unique end
table before summing day optima and multiplying action-path counts.
A separate witness evaluator reconstructs individual observations
from the timeline, checks every selected action and the final merge.
The maximum describes a finite post-hoc schedule. It is not a feedback
policy learned without paired labels.

## When is a chosen sequence also persistent?

Fix a candidate action sequence. After it is fixed, all response
coverages and production times are known. Call a slot forbidden for
a recipient at time t if its request at or after t must read S even
though X differs. For a global broadcast use the union over recipients.
With persistent retention a whole record delivered at t cannot cover
any forbidden slot. A mandatory local record enters its producer's
state immediately after generation and is checked against later
forbidden slots. For a request that needs X instead of S, some earlier
record covering that slot must be safe at its decision time. This is
necessary because once delivered, a conflicting record cannot be
undone. It is sufficient because delaying all optional deliveries until
they are needed preserves their eligibility. A safe record remains safe
later, since forbidden sets only shrink. Union never creates a new
covered slot beyond those already present in at least one record.

Select the earliest eligible record whenever required and re-execute
that retention policy. At a simultaneous global decision include all
same-round forbidden slots when checking safety. Count optional whole
record deliveries separately from free local arrival and the mandatory
end-of-day merge. The counts are a concrete construction, with no
minimal communication claim. Failure rules out this particular
canonical path under that retention model. A different maximizing
sequence may still work. Tests on small one-recipient schedules also
enumerate every delivery subset independently of this criterion.
