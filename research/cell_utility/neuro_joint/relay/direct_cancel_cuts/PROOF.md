# From a failed uplink to an exact robust tree search

Use the protocol and observations of direct_cancel_outside. Let
node zero be the root. A failure begins at the first online sync
and lasts through the evaluation, after the common training totals
are installed. All downlinks work, including to the cut node.

## Why 127 experiments suffice for one order and panel

Removing child j's upward edge defines a set U of vertices in
j's component. At receivers in U, all other parties' increments
are available. At receivers outside U, exactly the increments of
U are missing. This follows from the upward subtree and downward
complement recurrences. The alternative schedule never changes
which requests are observed. Each task uses its own current
increments, the last completed sync of the available peers, its
own local keys and the same training prior. Thus subsequent
forecasts can be evaluated from U alone, even if every other edge
of the tree is changed. If purchases or task arrivals depend on
the prediction then the reduction need not hold.

There are 127 nonempty subsets of the seven non-root vertices.
Each occurs for some tree by joining two spanning trees with one
edge. Include the empty cut as a healthy control. Reconstruct
all 128 forecasts per task and compare the empty cut with the
committed synchronous run. On scoring, check all fourteen binary
and star failures against the independent protocol replay.
An entire subtree going offline would have a different cost and
a different receiver set.

## A tight bound requiring no outcomes

An edge with component sizes d and 8−d loses d(8−d) directed
source-receiver slots. Every tree has a centroid. Starting at
any node with a component larger than 4, move into that component.
The component in the reverse direction then has size below 4 and
any further oversized component is strictly smaller. At the
stopping node every component has size at most 4. At degree bound
D one component has size at least ceil(7/D). Since d(8−d)
increases for d between 1 and 4, the resulting lower bounds on
the maximum lost slots are

| D | 2 | 3 | 4 to 6 | 7 |
|---|---:|---:|---:|---:|
| slots | 16 | 15 | 12 | 7 |

For D at least 3, put the root at the centroid with D branches of
sizes as equal as possible and all grandchildren attached directly
to its child in that branch. The largest branch is at most 3,
its head has degree at most D, and depth at most 2. For D=2 the
only shape is a path with minimum possible depth 4. This proves
tightness at all the feasible budgets in the plan. A stale slot
can contain unchanged counts. Losing an observation can also help
a misspecified model, so this argument does not establish a Brier
bound.

## Enumeration and exact scores

Sequentially remove the smallest leaf and emit its neighbor until
two vertices remain. A vertex occurs in the resulting word exactly
degree minus one times. Decode by taking the smallest vertex of
remaining degree one, adjoining it to the next symbol and removing
it, and finally adjoining the last two. This inverts the deletion
procedure. Rooting and orienting are unique. The 8^6 length-six
words therefore visit every tree exactly once. A separate small
enumerator tests all parent vectors for cycles. The structural
comparison depends only on the public vertex order and budgets.

Let g(U) denote the exact sum of losses saved against local updates.
The robust value of a fixed tree is the minimum g over its seven
edge cuts. Sort distinct rational values once and use their integer
ranks. Taking the minimum rank and maximizing over feasible trees
is exactly the same optimization. For one tree common to four
scenarios first take at each mask the minimum g divided by panel
size over both orders of the full and unseen panels. The order
of the two minima commutes, but maximization over trees must stay
outside. Neither this common bound nor any panel optimum is a
valid online selection rule here. Report sums, minima and means
in trillionths rounded only after aggregation. Equalities in rank
and graph selection are resolved before rounding.

## Service cost

Each healthy epoch uses 644 application bytes, and a persistent
failure uses 602. With a full duplex incident byte cap B, a node
of degree d consumes 92d bytes per healthy sync and 42 fewer if
incident to the failed edge. Cap feasibility uses healthy peak,
including initial training. A depth H requires at most H levels
up and H down, with an assumed simultaneous exchange and bounded
timeout per level. This is a count of phases, not a latency
measurement. A public deterministic choice needs no distribution
once the order, constraints and rule are installed. An arbitrary
tree on this roster needs 18 bits by the same word count. A
prearranged direct setup sending the three padded bytes to each
other party with 4-byte request, echoed stamp and 4-byte receipt
would cost 105 bytes plus the cost of establishing those links.
The experiment assumes the rule is preinstalled. No root election,
connection setup, retry, clock repair or service payment is tested.