# Fixed-representation alias bounds

This is a source-frozen, zero-neural-forward audit on already disclosed worlds. It makes no new training candidate and never accesses fresh512 or final1024.

## Exact law and optimum

The archived finite acyclic graph supplies finite binary64 terminal rewards, nonnegative branch masses, and fees. Interpret each word as an exact dyadic rational. For legal continuation a,
Q*(s,a)=sum_t P(s,a,t)[V*(t)-fee(s,a,t)].
For terminal a, Q* is its stored terminal reward; V*(s)=max_legal_a Q*(s,a).

Reverse topological induction and independent memoized recursion compute every legal Q* and V*. Agreement is exact. Nonnegative branch masses suffice for comparison; the proof does not require their raw sums to equal one. This does not silently replace the raw law with the independently studied normalized law.

For every legal policy pi, Vpi(s)<=V*(s). Moreover,
Vpi(s)<=Q*(s,pi(s)),
because replacing its future values by optimal future values cannot decrease a nonnegative weighted sum.

## Alias regret bound

Group states by identical49 F64 hidden words and identical legal mask. Retain signed-zero distinctions; splitting functionally equivalent groups can only weaken the bound. The family under study consists of fixed deterministic stateless decoders a=f(H,mask), without additional state, world, batch-position or history inputs.

Every such decoder selects one common action a in each group g. Define
R_g=min_{a legal in g} max_{s in g}[V*(s)-Q*(s,a)].
All bracketed quantities are nonnegative exact rationals. For the action actually selected,
max_{s in g}[V*(s)-Vpi(s)] >= R_g.
Thus max_g R_g is a lower bound on the worst-state full-policy optimality gap for this entire decoder family, including nonlinear heads.

Let O_s={a:Q*(s,a)=V*(s)}. Because the finite legal action set is shared, R_g=0 iff intersection_{s in g} O_s is nonempty. Empty optimal-action intersections can therefore establish a representation obstruction even when the previously computed nonnegative-A_KEEP safe sets have a nonempty intersection.

Conversely, if every group has a nonempty intersection, choose its least-index common optimal action. This defines an unrestricted finite lookup decoder that is greedy for Q* at every stored state, hence Vpi=V* by reverse induction. The witness is a cohort-specific certificate, not an edited neural checkpoint or a generalization result.

This statement does not bound expected regret at a world root. States supporting the bound may be unreachable under the policy. It also does not show that any fixed-width linear head can attain the best group-wise choices, or that all-state noninferiority relative to KEEP is impossible.

## Prediction lower bounds

A scalar predictor depending only on the same representation must be constant on a group. For target values y_s, every prediction c obeys
max_{s in g}|c-y_s| >= (max y-min y)/2.
The unrestricted real midpoint attains this group minimax bound; a rounded or restricted network predictor cannot do better.

The minimum unweighted squared error in group g is
sum_s y_s^2 - (sum_s y_s)^2/|g|,
attained at the exact mean. Sum these nonnegative quantities and divide by the total eligible-state count to obtain a uniform full-state MSE lower bound.

Apply the formula separately to the archived posterior words and each legal continuation Q*. Do not confuse these targets: an optimal continuation value is not a posterior probability. Do not use this uniform MSE bound as an occupancy-weighted, future-data or trading-risk bound.

Singleton groups contribute zero to every bound. The implementation still counts all states and computes every exact optimal value; only duplicate groups need detailed alias records.

## Numerical profile boundary

The groups use the authenticated archived H words. Current native forward parity is a separate experiment. An empty intersection here does not automatically prove a conflict for a native execution profile whose actual hidden words differ. If all group bounds vanish, exact aliasing alone does not prevent an unrestricted lookup decoder from being optimal on this finite cohort. The finite-width/readout optimization, robustness to near-aliasing, future-state coverage and task-law gaps remain open.

The input capsules are extracted byte-for-byte from the already authenticated original archive, before any new value calculation. Every selected member and the whole capsule are hashed. No approximate clustering, tolerance-based group merge, desired-action anchor, optimization, or new world is introduced.
