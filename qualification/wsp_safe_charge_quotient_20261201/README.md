# A safe charge quotient exists, but its corrections have zero initial occupancy

The frozen protocol/source commit is `d62930fd8a97008195ef67adb119ca6165257e83`. This is a compiled analytical lookup/control program over the old 128 disclosed full-state graphs, not a checkpoint edit. It retains the original risk-neutral numerical graph, including every charge word, rounded branch weight and rounded incremental fee. It does not substitute an ideal charge-invariant cost law.

For each group of states differing only in already-paid charges, intersect all legal actions with nonnegative exact KEEP advantage at every member. Only groups with disagreeing original KEEP actions are changed. A nonempty intersection selects the action maximizing the minimum exact advantage, ties resolved by the smallest action index. An empty intersection records a negative witness for every action and falls back to KEEP. The program's application checks the complete admitted state identity, not just its reduced key.

For any admitted state s, the exact difference recursion is

`Delta(s) = A_KEEP(s, pi_new(s)) + sum_child p(s,child) Delta(child)`.

Every branch weight is nonnegative and time strictly increases, so nonnegative local advantage proves all-state value noninferiority by backward induction. Exact row normalization is unnecessary for this finite linear recursion. The claim concerns that declared graph; it is not an authenticated market expectation.

## Results

The 59,256 states produce 50,825 distinct future keys and 6,699 groups with different charge words. All 41 groups with different KEEP decisions have a nonempty common-safe-action intersection. The program changes 58 state actions, unifies all 41 groups and never needs ABSTAIN. Independent recursive Fraction readback confirms every local advantage and every state value are nonnegative relative to KEEP.

However, **all 58 changed states have exactly zero probability under both original KEEP and the candidate**. The correction improves values at 127 off-root states, but every one of the 128 initial values is exactly unchanged. Any strictly positive edit/deployment cost would therefore make its net initial gain negative on this cohort. The total compressed program artifacts are 46,622 bytes; compilation/evaluation uses 4.485 CPU seconds on already-built graphs, and independent verification uses 2.589 CPU seconds. The expensive physical graph construction is explicitly excluded from these timings.

| Own-law analytical control | IID mean gain | IID win/tie/loss | OOD mean gain | OOD win/tie/loss |
|---|---:|---:|---:|---:|
| KEEP | 0 | 0/64/0 | 0 | 0/64/0 |
| Safe charge quotient | 0 | 0/64/0 | 0 | 0/64/0 |
| Unrestricted one-step KEEP greedy | +0.0871415259 | 61/3/0 | +0.0886892247 | 29/35/0 |
| Full exact DAG optimum | +0.1186448679 | 62/2/0 | +0.1954760764 | 44/20/0 |

The last two rows are model-based planning controls using complete own-law Q information. They are not neural prediction or weight-edit improvements. They establish that substantial on-policy opportunity exists elsewhere in the graph while the identified charge-conflict groups lie off the baseline's actual path distribution.

The exact optimum contains 243 IID plus 1,362 OOD states whose chosen action has negative one-step KEEP advantage while its fully changed continuation policy remains noninferior. This directly illustrates why an empty one-step intersection, had it occurred, would not establish impossibility of every globally safe joint policy. No empty intersection occurred in this diagnosis.

The program uses only a known public schedule, current causal state and the fixed checkpoint's modeled law when compiling. It does not consume realized future labels. Its table is explicitly closed to the enumerated schedule/state identities; an unseen schedule needs fresh compilation and qualification. No new worlds, training or new cloud-512 results were used.
