# Terminal-preserving edits and all-cost noninferiority

Fix a finite acyclic decision graph, a baseline policy, a sound probability-law
contract, nonnegative future fees, and terminal rewards in `{-1,0,1}`. Additional
cost `C >= 0` must not change policy features, legal actions, observations, or the
transition law. Path utility is `clip(r-C-F,-1,1)` for future total fee `F`.

For a fixed law and baseline policy, the expected path utility is convex in
`C`: since `C,F >= 0`, the upper clipping branch is inactive, and each realized
value is the maximum of the constant -1 and an affine function. Expectations
preserve convexity.

An immediate binary-label SUBMIT action has no future fee. Its expected utility
is affine on `[0,2]`. Therefore its one-step advantage over following the old
policy is concave on that interval. If a valid zero-cost lower bound is
nonnegative, the advantage at zero is nonnegative for every allowed law. Both
policies equal -1 at cost 2. Concavity gives nonnegative advantage throughout
`[0,2]`; at all larger costs both remain saturated at -1.

At each native state permit only the old action and immediate SUBMIT actions
meeting this condition. Also retain the separate original linear-objective
advantage gate. Its F64 fee words and the clipped objective's individually
rounded Q32 fees can differ, so a zero lower bound for one objective cannot
silently replace the other gate.

Compile sufficient affine score inequalities that place every uncertified
action below the old action, with explicit final margin, parameter budgets,
and native rounding allowance. A selected argmax is then safe. Where the action
is unchanged, induction on the strict graph order propagates successor
improvement. At changed terminal decisions the concavity argument applies.
Together these establish noninferiority for every native state and every
nonnegative extra cost under the stated contract.

A native all-cost verifier may independently enumerate all fixed-policy suffix
fees, comparison knots, and the required query closure. Complete breakpoint
coverage is essential; a sampled cost grid is insufficient. Resource refusal
must remain inconclusive rather than silently truncating that domain.

The result is a sufficient restricted family. A failure does not establish that
every possible all-cost edit is impossible. A passing training-domain policy is
not a new-distribution guarantee, a calibrated net-return claim, or a global
weight optimum. Candidate generation is separate from native transaction
validation and byte-exact inverse restoration.
