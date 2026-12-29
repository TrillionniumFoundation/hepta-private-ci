# Four-cell HCSN circuit: fixed protocol

This experiment extends the real two-state Q24 renewal adapter to a finite circuit
with four heterogeneous prepared HCSN operators. PROTOCOL.json is registered
before qualification. Local drive/time preactivations are frozen; only explicitly
bounded peer weights change. This is a typed circuit demonstration, not a claim
of foundation-model training, autonomous organization or unbounded growth.

## State, units and actual operators

Cell i stores normalized boundary fraction b_i and ready fraction a_i in [0,1],
as integers divided by Q=2^24. The original external boundary is 6(b_i-3/8).
The exact affine contract uses y=(b_0-1/2,a_0-1/2,...,b_3-1/2,a_3-1/2).
Each local matrix and bias come from the existing prepare and floor quantize
functions, with drive values -3/16,-1/16,1/16,3/16 and time_pre=0.
The actual coefficients are checked; the experiment does not substitute arbitrary
contractive matrices for the HCSN operators.

For a nonnegative integer matrix P whose rows sum exactly to Q, let W=P/Q.
A block update first reads the declared historical value of every coordinate,
then rounds each coordinate of sum_j W_ij x_j to nearest Q24 with ties up.
It passes that two-coordinate old state to the unchanged native renewal pair.
Both native outputs use the same mixed old state.

The corresponding unrounded full map has blocks B_ij=W_ij M_i. In centered
coordinates its bias is c_i=bias_i+(M_i*1-1)/2, independent of W because
each row sums to one. This identity is checked against actual physical outputs;
a matrix transpose or feeding peer values into the nonlinear preparation would
not implement this registered map.

## Common gain, physical error and drift

The local common upper matrix is A0=((7/10,1/20),(0,3/4)). Every potential
off-diagonal peer weight is at most 1/20. A common 8-dimensional gain upper
matrix therefore uses A0 on diagonal blocks and A0/20 elsewhere. Its maximum
row sum is alpha=(3/4)(1+3/20)=69/80. This bound covers all registered maps;
it is deliberately more conservative than the individual stochastic map gain.

Mixing incurs at most 1/(2Q) error in each coordinate. The local gain is at
most 3/4 and native rounding incurs at most 1/(2Q), so the combined physical
error is at most 7/(8Q). The contract uses epsilon=1/Q and independently checks
the physical invariant box for every source and candidate. Both rounding rules
are enforced exactly; an error tolerance alone does not specify a tie rule.

The owner updates cell k modulo 4, so H=4. Every coordinate read and executed
map is at most D=2 and P=2 completed global transitions old. With E=1/16,
the exact admissible drift is

nu_max = ((1-alpha)^2 E - (1-alpha) epsilon) /
         (H + alpha D + P(1-alpha))
       = 2643267 / 13421772800.

Transferring delta=1/4096 from a self edge to one peer changes a row's
centered operator by at most delta*3/4=3/16384, below nu_max. Two peer
increments within one transition are not granted two separate budgets.
The registered row-0 example checks the actual prepared coefficients:
each successive small pair passes, while the aggregate endpoint from the last
completed source fails and leaves the first pending endpoint intact.

## Clock, history and publication

At transition k, the active map is the last completed endpoint F_(k-1)
(or the initial anchor at k=0). Staging is checked against that anchor.
The transition executes F_(k-parameter_age) on the eight individually aged
old coordinates, then publishes the logical F_k and the new state together.
Held coordinates are copied from the current state, not from stale reads.
A generation number is provenance; it does not replace this transition clock.

Snapshot comparison and publication are serialized within one Python owner.
A malformed proposal or age is refused before backend work and changes nothing.
A backend exception, domain failure, wrong tie rule or physical-error failure
permanently poisons that owner. The old clock, state, active map and staged map
remain available in the failure snapshot; retry is refused. This in-process
owner does not implement durable distributed ownership or authorize a runtime slot.

## Qualification and counterexamples

The 256-step schedule, initial states, edge increments, stale reads and map ages
are fixed in PROTOCOL.json. All four cells have distinct controls and initial
states. Each cell must show a nonzero peer-influence witness against the
same local operator applied only to its own old state.

The exact 8-dimensional fixed point is solved for every logical map. Error e_k
uses the pre-transition state x_k against F_k. The delayed inequality uses
L=H+D=6; the window excess above E must contract after L transitions.
Initial transient error is retained, not discarded or described as an all-time E
guarantee. Tail error is reported as an observation, not a prerequisite invented
after results. The protocol also registers malformed peers, stale CAS, excessive
ages, exact-half rounding and backend-failure tests.

Native qualification reuses the pinned HIA ELF and the a09 native-return
journal. The peer mixer is host Python in this version. New native compilation,
dense model editing, full event-stem execution, end-to-end speed advantage and
production useful-work rewards are outside the demonstrated scope.
