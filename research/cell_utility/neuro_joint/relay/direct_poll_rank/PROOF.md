# Tight one-step regret for interval certificates

Use lexicographically ordered scores (posterior, minus teacher index).
Each worker's unobserved answer is between its lower endpoint L and
upper endpoint U. A fixed worker has L=U. Polling reveals one score
and the worker may no longer change at this dispatch. The verifier
requires the winner under all independent completions of remaining
positions. A certificate consists of the subset polled and its replies.
The oracle may choose a subset with knowledge of the world but the
verification rule is unchanged. A forced fallback or an initially forced
choice has zero excess by stopping immediately. Costs below concern
one dispatch and do not include eventual drains.

## All peers except possibly the winner are necessary

Poll in decreasing order of U until the result is forced. This can
be implemented without advance knowledge of the answers. For actual
winner w of score x, each rival with U>x is necessary in every
certificate. Otherwise raising that rival to U changes the winner.
Every rival polled by this order has U>x. If a lower one would be
polled, w is already fixed and all possible higher rivals have been
resolved, so the rule must already have stopped.

There are only two minimal certificate candidates. Reveal the necessary
rivals and w if w is unresolved. Alternatively, w can remain unpolled
when every other true score is below L_w. Then every rival with U>L_w
must be polled and this suffices. The second alternative can apply only
to the teacher t with greatest lower endpoint. Hence descending U costs
at most one poll more than the best possible certificate. The bound uses
no assumption that endpoints actually materialize on the tried stream.

The command to contact i costs one byte plus a possible ordinal escape
e_i. A receipt adds a count byte and b_i payload bytes. Write
q_i=2+e_i+b_i. The assignment costs 1+e_w unless w was polled, in
which case it costs one. An unnecessary query to w therefore costs
r_w=q_w−e_w, not q_w. Descending U overpays by at most r_t and can
overpay only when t wins.

## Exact deterministic minimax value when all positions are ready

Assume each pending outcome can independently be zero or one. With all
positions available, both endpoints for every worker are attainable and
the cost q_i is fixed across labels. Verification still allows unknown
availability at unpolled workers. Define

* H = all i with U_i > U_t
* W = all i with L_t < U_i < U_t

Unqueried peers with U below L_t can be ignored. H and W have pending
positions since t has the largest lower endpoint. If W is empty,
descending U is optimal for every outcome. It either stops before t,
or all higher rivals have been resolved and at least one exceeds L_t.
In the latter case t must be queried if it wins. This also covers t
already fixed.

If W is nonempty then t is unresolved. The minimax excess is exactly
one poll and exactly min(r_t, sum over W of q_i) bytes, optimizing the
two objectives separately. For an upper bound, first handle H in
descending U with immediate stop whenever forced. Then either continue
by descending U, or resolve W before asking t. The first option has
the preceding r_t bound. For the second, H queries remain necessary
whenever made. If t is finally asked, it must be necessary. All others
still relevant have been resolved, so t either wins against a rival
above its lower endpoint or could yet defeat a different winner if left
unasked. All excess is thus bounded by the total cost of W.

For the lower bound first put every worker at its lower endpoint.
Every member of H and W must be polled. Those polls alone suffice,
with t winning. Any deterministic strategy asking t incurs at least
r_t extra bytes and one extra poll. Otherwise look at the last W peer
it asks in this world. Change just t and this peer to their upper
endpoints. All replies until that final W query are identical, so
every W peer is again asked. Now t wins but must be polled because
the changed peer exceeds L_t. H remains necessary, and H together with
t suffices. All W polls are excess. This establishes the bound and
constructs two indistinguishable prefixes if a conflict exists.
The query-count result also holds against unrestricted readiness,
because the all-ready case is included and the upper bound is universal.
For arbitrary readiness the same byte proof bounds the value below by
the all-ready optimum and above by replacing each b_i with its largest
permitted payload. Coin-flipping and random adversaries are outside
this deterministic claim.

## Historical readiness is a separate conditional computation

Freeze the mass-priority prefix just before each dispatch. For the first
stress test preserve every pending position's recorded readiness. For
the second, assume every pending position becomes available no later
than this dispatch, leaving all prior observations unchanged. This is a
local availability stress, with no claim to preserve actual service
durations. Neither test exposes new information to the historical route.
A pending label was never seen during that prefix. When a previously
due but unpolled label changes, all earlier actions remain valid since
they were forced without its value. The stresses are restarted at each
prefix and cannot be concatenated into a single trajectory.

For either fixed profile the worker's possible reply values follow from
the count of ready unit and double-weight outcomes. With a>0 ready unit
results and d ready doubles the possible increments are all integers
from 0 to a+2d. With a=0 only even increments occur. Positions with
identical resulting score can be merged since prices and future options
within this dispatch agree, and other workers vary independently.
Enumerate the product of worker values. In each world enumerate all
subsets to compute the minimum polls and bytes separately.
For a history, stop if the full-uncertainty verifier permits it, and
take the largest excess across its compatible worlds. Otherwise try
each remaining peer, partition worlds by its answer and recurse.
Maximize over replies, then minimize over the next peer separately for
each cost. A forced choice cannot benefit from another query since the
maximum assignment discount is one byte and each query costs at least
two. Induction on remaining peers proves exactness. Restricting the
next peer to a given priority order instead computes that order's
worst excess.

The optimal tree for a fixed profile may take advantage of knowing which
profiles are under test. Its conditional minimax value is a lower bound
on the worst-case excess of a controller without that knowledge. Reply
costs, oracle values and upper-first behavior on the actual incident are
computed separately. All totals aggregate local diagnostics on fixed
prefixes, never hypothetical joint savings.
