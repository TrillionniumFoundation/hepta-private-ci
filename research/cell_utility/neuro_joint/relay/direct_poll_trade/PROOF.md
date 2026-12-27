# An observation-constrained payoff bound

Under a fixed receiving delay index there are at most two possible
incoming bytes. Exactly one agrees with the fully shared reference.
A different class with a matching byte has the very same receiver
trace as the shared reference at that index. Thus there are five
kinds of candidate mismatches, identified by the receiver index.
Only the offline evaluator uses these identities. The online policy
sees the sequence of consumed replies, including the one scheduled
message if still active.

A terminal observation consists of the history of replies, decisions
and operations, optionally extended by the final bill. A mismatch is
detectable if this observation is impossible for any shared state.
At a common decision node, the action will be the same for every
reaching world. All alternative terminal actions have the same bill
in a given world. Group reaching worlds by the information revealed
by termination, a single group for log-only, or byte and poll charges
for bill visibility. Mark every mismatch sharing a group with any
shared world. A terminal is permitted exactly when none of these marks
has been required. In particular there is no missing negative label
being read before the stop.

For a fixed required subset, take the lexicographic maximum of
shared-class payoff and negative gross cost among legal terminals.
If continuing has a feasible plan in every reply child, add their
two coordinates and include this candidate. An impossible child may
have zero weight in the objective but must still discharge its
observation obligations. Continuation comes after terminal actions in
a tie. Induction over the tree proves the resulting pair is optimal.
No paid unit is omitted on retirement. Every root-to-leaf trace pays
the one preannounced byte, including when it is ignored. The extra
unit is included inside the terminal comparison, once per world.

Every deterministic rule detects one exact subset of the five kinds
of mismatch. For that subset the optimizing rule is at least as good
and can only detect more mismatches. Demanding a superset cannot
worsen power in any effective class. Evaluating the 32 constrained
optima thus suffices to compute the exact best shared payoff subject
to detecting at least zero, one or two of the five equiprobable worlds
in each nonshared class. For one deployed rule, the iid sample count
follows from the worst false approval calculation in direct_poll_probe.
This does not optimize mixtures or swaps between successive campaigns.

Check the optimized scores with separate compact table execution on
every world, including off-reference paths. The table contains only
chosen actions and response transitions. It can never branch on the
hidden world or the final bill. Any later decision to approve based
on the bill is a separate operator. The study presumes this operator
knows the reference support in advance and charges no extra bytes for
that locally derived knowledge. Deploying the matched tables, clocks
and support elsewhere is an additional obligation.
