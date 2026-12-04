# Necessary-action relaxation and exact bounded Farkas proof

## Fixed policy class and objective

Fix the actual trained encoder, its native binary64 hidden vector `h(s)` with 48 coordinates, and append the exact bias feature 1. Fix one B head. Its highest terminal score, with lowest-index tie-breaking, defines `t_B(s)` among STOP, PUT and CALL. These three actions are legal at every nonterminal graph state; at deadline tick 6 they are the entire legal set.

For that B, the restricted action set is `{t_B(s)} union legal_continuations(s)`. The restricted oracle uses this set at every successor as well as at the current state. Its immediate terminal payoff is the declared reference endpoint payoff; its continuation value subtracts the represented immediate branch fee and uses the successor restricted value. Because every continuation increases the tick, backward induction defines this oracle on the finite DAG. Taking `[max lower, max upper]` for each interval maximum encloses its true value without selecting a midpoint policy.

Let `Q*_B(s,a)` be that restricted-oracle action value and `V*_B(s)` its maximum. The target is the local oracle action gap `V*_B(s) - Q*_B(s,pi(s))`, not the root value difference between pi and the oracle.

Only states where a target a has

```text
lower(Q*_B(s,a)) - max_{b != a} upper(Q*_B(s,b)) > epsilon
epsilon = 1 / 1048576
```

are constrained. At such a state, any policy with local gap at most epsilon must choose a. All terminal-only, ambiguous and small-gap states contribute no necessary action inequalities. The terminal winner is fixed by B, so Q-only editing cannot select a different terminal action.

## Native rounding enclosure across the entire edit budget

Write the three continuation rows as `w0_a + delta_a`, where the 49th coefficient is the bias. The actual candidate native binary64 coefficient displacement is interpreted exactly. Require

```text
sum_j abs(delta_j) <= 128
abs(delta_j) <= 16 for all 147 coordinates.
```

Each native hidden word is read once from the actual unchanged encoder. The exact affine reference score is

```text
q_a(delta) = sum_{j=0}^{48} h_j (w0_aj + delta_aj).
```

The native implementation has 48 multiplies, at most 48 accumulation additions, and a bias addition. Under binary64 round-to-nearest and gradual underflow, use 98 rounding steps as a conservative bound, `u=2^-53`, `eta=2^-1074` and `gamma98=98u/(1-98u)`:

```text
S_a = sum_j abs(h_j) * (abs(w0_aj) + 16)
E_a = gamma98 * S_a + 98*eta/(1-98u)
```

The checker verifies `abs(h_j)<=1`, `h_48=1`, all values finite and `S_a<2^100`, far from overflow. The same envelope covers fused evaluation with fewer rounding operations. All terms are exact rationals derived from F64 words; the terminal score is the stored native B score and needs no variable-parameter error term. The envelope is valid over the whole coordinate box, not only at the baseline or a selected proposal.

## Zero-margin necessary inequalities

Let `T` be the native score of the fixed terminal winner. If the target is continuation a, selection implies each native competing score is at most its native score. Therefore the following weaker inequalities are necessary:

```text
q_b(delta) - q_a(delta) <= E_b + E_a    for every legal continuation b != a
T - q_a(delta) <= E_a
```

If the target is terminal, selection implies instead

```text
q_b(delta) - T <= E_b                  for every legal continuation b.
```

The actual argmax's tie convention can require a strict score relation for some choices. Replacing all such relations by non-strict zero-margin inequalities is an outward relaxation. Hence infeasibility remains a valid impossibility proof. Infeasibility of a positive forced score margin would not have the same implication and is not used here.

Move the fixed `w0` contributions to the right-hand side. Introduce auxiliaries `t_j` with `-t_j<=delta_j<=t_j`, `sum(t_j)<=128`, `delta_j in [-16,16]` and `t_j in [0,16]`. This is a rational system `Ax<=b` with 294 variables. The numerical solver receives each RHS rounded upward to F64; exact verification returns to the original rational RHS. Coefficients are native hidden words or small integers and are exactly representable in the solver matrix.

## Farkas contradiction with nonzero numerical residual

Take the retained finite numerical proposal and set each negative multiplier to zero. Interpret the resulting nonnegative binary64 multipliers exactly as rationals. This clipping is allowed: the checker does not assume they remain an optimizer solution.

Let `r=A^T y`. For any feasible x, `r^T x <= y^T b`. On the declared box,

```text
min_box r^T x = -16 sum_j abs(r_delta,j) + 16 sum_j min(0,r_t,j).
```

Thus the exact strict inequality

```text
K = min_box r^T x - y^T b > 0
```

contradicts feasibility. This argument permits arbitrarily nonzero dual stationarity residuals if the exact box correction still leaves K positive. No tolerance is used to decide its sign. The result is conditional on the declared finite input graph, native hidden/score words and valid oracle interval construction. The portable checker rederives row algebra and interval target gaps; the complete probability construction is separately preserved for owner-side review, not claimed independently rewritten again here.

The two stored certificates prove that for each fixed B separately, every Q147 candidate in the declared budget violates at least one selected local epsilon-optimal action condition. They do not prove the claim for every possible B, enlarged encoder, expanded Q basis or unlimited parameter budget. They do not imply that every root has positive regret or that no smaller root improvement exists.

## Separate all-state retention obstruction

By backward induction, `V*_B(s)` upper-bounds every policy allowed by that fixed B, even a non-affine Q policy with arbitrary state-dependent continuation scores. If `upper(V*_B(s)) < lower(V_original(s))`, original-policy retention is impossible at that state with B fixed. The original full report retains 1,006 such compiled-B states; it has none for original B because the original policy is feasible in its own restricted class.

At tick 6, no continuation is legal. If original and compiled B choose actions with signs `z0,z1 in {0,-1,+1}`, and the endpoint-probability interval is `[p_lo,p_hi]`, the exact payoff-change interval is the interval image of `(z1-z0)*(2p-1)`. Strictly negative upper endpoint proves terminal retention failure independent of Q size or representation. The 522 portable witnesses verify this identity from native F64 words, including lowest-index tie-breaking.

## Relation to four-part regret attribution

For any one frozen policy pi and the full oracle, Bellman subtraction and finite-DAG expansion give

```text
V*(root)-V_pi(root) = sum_s rho_pi(s) [V*(s)-Q*(s,pi(s))].
```

At a terminal decision split the bracket into `(V*-T*)+(T*-r_pi)`; at a continuation decision split it into `(V*-C*)+(C*-Q*_pi)`. Here T* and C* are maxima over all legal terminal and continuation actions, respectively; no empty continuation maximum is used. Every true component is nonnegative. These are oracle-relative action losses under pi's occupancy. Full-information oracle performance can be unattainable in the fixed hidden representation, so the decomposition supplies a diagnostic upper bound on recoverable improvement rather than a Q-only recovery guarantee.
