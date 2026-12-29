# Useful circuit growth: conditional guarantees and exact counterexamples

Research note, 2026-12-28 (America/New_York). This note derives learning and
operator-composition statements. It does not infer deployed model quality from
component counts. All examples below are disclosed mathematical examples.

## 1. What enlarging an expert set can guarantee

### 1.1 Nested feasible policies

Fix a task distribution and the information available before an action. Let
`P_S` be the measurable, nonanticipating complete policies available with expert
set `S`. A policy includes its router, fallback, state transitions and output
rule. Assume losses are measurable, integrable and bounded below. Define

\[
R_S^*=\inf_{\pi\in\mathcal P_S}\mathbb E[L(\pi)].
\]

**Proposition 1 (oracle monotonicity).** If `S` is contained in `S'` and every
policy in `P_S` remains feasible with the same task behavior in `P_S'`, then
`R_S'^* <= R_S^*`.

**Proof.** An infimum over a superset cannot exceed the infimum over the
original set. Attainment, identical worker data and a learned router are not
required. This statement concerns the feasible optimum, not the result returned
by a particular learning algorithm.

For net utility, fix `rho >= 0` and write

\[
J_S(\pi)=\mathbb E[L(\pi)+\rho C_S(\pi)],\qquad
U_S(\pi)=-J_S(\pi).
\]

The same optimal-net-utility monotonicity holds only if old policies remain
feasible **with their old complete costs**. For example, an optional expert that
can be ignored without loading, routing, storage or discovery overhead preserves
that cost embedding. A mandatory larger directory, extra network hops or
resident state can destroy it. The distribution and cost conversion `rho` must
also stay fixed for the comparison.

**Exact counterexample.** Two equally likely observable task types have expert
loss vectors `(0,1)` and `(1,0)`. With only the first expert, optimal risk is
`1/2`. With both and an ideal observable router, risk is zero. If the expanded
catalog incurs mandatory additional cost `3/4` at `rho=1`, optimal net loss
increases from `1/2` to `3/4`. The useful oracle improvement is real; the net
system improvement is negative. If the expanded system could turn that catalog
off at zero extra cost, its optimal policy would retain the older system and
this counterexample would not apply.

### 1.2 An exact router/fit/overhead decomposition

Condition on the frozen training snapshot. Let `X` contain all information the
router may use before choosing; any preliminary teacher/tool calls used to form
`X` must be charged. Initially assume fixed deterministic expert predictions
`f_i(X)`, implemented predictions `hat f_i(X)`, and conditional expected expert
costs `c_i(X)`, `hat c_i(X)`. Router probabilities `p_i(X)` sum to one and cannot
depend on the unknown target beyond information in `X`.

For a fixed finite set of expert IDs, define reference and implemented scores

\[
r_i(x)=\mathbb E[\ell(f_i(x),Y)\mid X=x]+\rho c_i(x),
\quad
\widehat r_i(x)=\mathbb E[\ell(\widehat f_i(x),Y)\mid X=x]
                    +\rho\widehat c_i(x).
\]

Let `H_S` be expected implemented catalog/preliminary-routing overhead that is
not already included in the selected expert cost. Then the actual net loss is

\[
\widehat J_S=\mathbb E\sum_i p_i(X)\widehat r_i(X)+\rho H_S.
\]

Put

\[
A_S=\mathbb E\min_i r_i(X),\qquad
G_S=\mathbb E\sum_i p_i(X)[r_i(X)-\min_jr_j(X)],
\]
\[
F_S=\mathbb E\sum_i p_i(X)[\widehat r_i(X)-r_i(X)].
\]

**Exact identity:**

\[
\boxed{\widehat J_S=A_S+G_S+F_S+\rho H_S.}
\]

It follows by adding and subtracting the reference expert scores. `G_S >= 0`
is routing regret relative to the reference experts. `F_S` is a **signed**
implementation/fitting-and-expert-cost discrepancy; it is not automatically
nonnegative, because the reference predictor need not be pointwise optimal.

Assume the loss is uniformly `L_ell`-Lipschitz in the prediction on the entire
reachable prediction domain, and

\[
\|\widehat f_i(x)-f_i(x)\|\le\delta_i(x),\qquad
|\widehat c_i(x)-c_i(x)|\le\kappa_i(x).
\]

Then `|hat r_i-r_i| <= epsilon_i := L_ell delta_i + rho kappa_i`, so

\[
|F_S|\le B_S:=\mathbb E\sum_i p_i(X)\epsilon_i(X).
\]

This is a local fitting-error-to-risk bound, under the stated loss regularity.
For squared Euclidean loss with predictions and target all bounded in norm by
`b`, `L_ell=4b` suffices: factor the difference of the two squared distances.
Unbounded squared loss has no such uniform constant. A small parameter change
alone supplies no `delta_i` bound without a separate model/input-domain bound.

If a larger set preserves the reference experts/costs, let
`Delta_oracle = A_S-A_S' >= 0`. Subtracting the two identities gives

\[
\widehat U_{S'}-\widehat U_S
=\Delta_{\rm oracle}-(G_{S'}-G_S)-(F_{S'}-F_S)
                  -\rho(H_{S'}-H_S).
\]

In particular,

\[
\widehat U_{S'}-\widehat U_S
\ge\Delta_{\rm oracle}-G_{S'}-B_{S'}-B_S
                     -\rho(H_{S'}-H_S).
\]

Thus a strictly positive right-hand side is a sufficient improvement condition.
It is conservative, because it drops the older router's nonnegative regret.
Without bounds on the displayed terms, adding users or Cells supplies no
monotonicity guarantee for the implemented system.

For interactive agents, the scores must refer to complete policy executions
under the same declared task/environment distribution. A saved outcome from
one teacher's tool action is not automatically the counterfactual outcome of
another policy. The prediction-Lipschitz specialization requires its own valid
end-to-end loss relation in that setting.

### 1.3 A usable routing-regret bound

Suppose estimates `tilde r_i(x)` approximate the **implemented** scores:
`max_i |tilde r_i(x)-hat r_i(x)| <= eta(x)`. Suppose the router is an
approximate minimizer satisfying

\[
\sum_i p_i(x)\widetilde r_i(x)
\le\min_i\widetilde r_i(x)+\xi(x),\qquad\xi(x)\ge0.
\]

**Proposition 2.** Its regret against the implemented expert oracle is at most
`2 eta(x)+xi(x)`.

**Proof.** Bound the selected score above by its estimate plus `eta`, apply the
approximate-minimum inequality, then evaluate that minimum at a true minimizing
implemented expert and add the second `eta`. Taking expectations proves the
integrated bound.

If `i*(x)` minimizes the reference scores, the implemented oracle is at most
`r_i*(x)+epsilon_i*(x)`. Consequently,

\[
\widehat J_S\le A_S+\mathbb E[\epsilon_{i^*(X)}(X)]
                      +2\mathbb E[\eta(X)]+\mathbb E[\xi(X)]+\rho H_S.
\]

This version estimates the scores of the actual fitted experts and adds the
reference-to-fitted discrepancy once. It avoids treating the same discrepancy
as both an unexplained statistical error and a second fitting penalty.

The factor two is attainable: true scores `(0,1/2)`, estimates `(1/4,1/4)` and
a tie rule selecting the second expert have `eta=1/4`, `xi=0` and regret `1/2`.
For an exact minimizing router, a unique best-score gap greater than `2 eta`
preserves the selected index. Merely enlarging a candidate directory need not
preserve that gap or the estimation accuracy.

**One sufficient statistical setting.** Suppose `X` has `M` declared contexts,
there are `K` frozen experts, scores have range width at most `B`, and each
context has at least `n_min` fresh independent evaluation clusters drawn from
that fixed conditional task distribution. Each context's sample count is fixed
independently of observed outcomes. Within one cluster the different experts'
measurements may be dependent. No expert may be refitted on this panel.
For empirical conditional means, the bounded-sample
exponential inequality followed by a union bound gives

\[
\Pr\!\left(\max_{x,i}|\widetilde r_i(x)-\widehat r_i(x)|>\eta\right)
\le 2MK\exp(-2n_{\min}\eta^2/B^2).
\]

Indeed the centered bounded-variable exponential moment is at most
`exp(t^2 B^2/8)`; independence across clusters, exponential Markov and
minimization over `t` give each two-sided bound, and summing over `M K` pairs
gives the display. Thus `eta = B sqrt(log(2MK/delta)/(2 n_min))` is sufficient.
This is not a result for arbitrary continuous contexts, outcome-selected
clusters, or adaptively changed experts. It shows why a growing expert catalog
can increase evaluation demand even when its oracle class improves.

## 2. Composing imperfect Cells

### 2.1 Serial and acyclic circuits

Let `z_j=F_j(z_(j-1))` and `hat z_j=hat F_j(hat z_(j-1))`. Assume both paths
stay in the domains on which `F_j` is `L_j`-Lipschitz and
`sup_u ||hat F_j(u)-F_j(u)|| <= epsilon_j`. Write `e_j=||hat z_j-z_j||`.

**Proposition 3.**

\[
e_m\le\Big(\prod_{j=1}^{m}L_j\Big)e_0
      +\sum_{j=1}^{m}\epsilon_j\prod_{k=j+1}^{m}L_k.
\]

**Proof.** Insert `F_j(hat z_(j-1))` between the two outputs to obtain
`e_j <= epsilon_j+L_j e_(j-1)`. Repeated substitution gives the display.
The uniform approximation bound must cover the perturbed input trajectory,
not just the original training points. A Lipschitz terminal loss changes by at
most `L_ell e_m`; complete-cost differences remain a separate utility term.

For an acyclic multi-input graph, assume
`e_v <= epsilon_v + sum_u A_vu e_u`, with nonnegative edge bounds and a
topological ordering. Including input perturbations in `b`, one obtains
`e <= (I-A)^(-1)b = sum_(k=0)^(N-1) A^k b`: the matrix is nilpotent and the
finite path sum records every possible amplification path.

The serial bound can be exact. For linear Cells with gains `2,3`, additive
local errors `1/10,1/5` and initial error `1/20`, the final error is
`6/20+3/10+1/5=4/5`. More individually accurate Cells do not by themselves
prevent accumulated error if their downstream amplification is large.

### 2.2 Feedback requires a graph-level condition

For fixed external input, suppose a complete invariant product domain is mapped
to itself by the full state-update operator `F`. Assume blockwise bounds

\[
\|F_i(s)-F_i(t)\|\le\sum_j A_{ij}\|s_j-t_j\|,\qquad A_{ij}\ge0.
\]

**Proposition 4 (weighted small-gain condition).** If there are positive
weights `w_i` and `0 <= q < 1` with `A w <= q w`, then `F` is a contraction in
`||s||_w=max_i ||s_i||/w_i`. It has a unique fixed point on the stated domain,
and repeated synchronous updates converge to it.

**Proof.** Divide each block inequality by `w_i` and bound every input block by
`w_j ||s-t||_w`. The resulting constant is at most `q`. Completeness, invariance
and contraction give the fixed point; iteration yields distance at most
`q^t` times its initial value.

A sufficient equivalent matrix condition for such positive weights is
`spectral_radius(A)<1`. In that case the convergent nonnegative Neumann series
gives `w=(I-A)^(-1)1`, so `Aw=w-1` and
`q=max_i(1-1/w_i)<1`. Conversely, the displayed weighted induced-norm bound
implies the spectral radius is at most `q`. This is a sufficient condition on
the comparison matrix, not a necessary condition for every nonlinear circuit.

With local perturbations bounded by `epsilon_w=max_i epsilon_i/w_i`, comparison
of the perturbed and reference trajectories gives

\[
e_t\le q^t e_0+\frac{1-q^t}{1-q}\epsilon_w.
\]

This bounds their discrepancy; it does not assert that an arbitrarily
time-varying perturbed implementation has its own fixed point.
For a growing sequence of graphs, separate `q_N<1` bounds are not a uniform
robustness result: `epsilon/(1-q_N)` diverges if `q_N` tends to one. A common
strict margin and comparable state norms, or explicit size-dependent error
budgets, are required for a scale-uniform statement.

**Counterexample to Cell-wise stability.** Each isolated Cell
`s_i(t+1)=s_i(t)/2+3u_i(t)/4` is contractive in its own state for fixed input.
Wire `u_1=s_2` and `u_2=s_1`. The coupled matrix has diagonal `1/2`, off-diagonal
`3/4` and eigenvalue `5/4` in direction `(1,1)`. That state grows as `(5/4)^t`,
although either disconnected state decays as `(1/2)^t`.

Weighted analysis can also succeed when an unweighted row-sum check fails.
For `A=[[0,2],[1/8,0]]`, weights `(4,1)` give `Aw=(1/2)w`; moreover
`A^2=(1/4)I`. Its first row sum is two, but the complete feedback operator is
contractive in the specified weighted norm.

**Scheduling and resets.** A useful extension assumes all blocks update each
step, reads have delays at most `D`, and the same nonnegative comparison bound
holds for every permitted delay pattern. Compared executions share that update
schedule and delay pattern; mismatches need a separately bounded input term.
For zero perturbation, the maximum
weighted discrepancy over a `D+1`-step window contracts by `q` after each full
window: each new value is at most `q` times the previous window maximum. With
bounded perturbation, apply that argument to the positive excess above
`epsilon_w/(1-q)`. Unbounded delays, skipped updates without a fairness bound,
or changing gains require another analysis.

Threshold/reset Cells may change event sequences discontinuously. The serial
argument applies to a fixed event itinerary only when both trajectories stay
within that itinerary, for example under a proved guard-margin bound. A
Lipschitz reset of gain `r` after a flow map of gain `q` has return-map gain at
most `r q`; a value below one is sufficient on an invariant return domain.
No such conclusion follows just from stable flow between resets. A finite
execution budget bounds work; it is not a proof of accuracy or feedback stability.

## 3. A strong executable baseline is not a hindsight oracle

Fix complete control systems before evaluation. Let the jointly defined `L_k`
include their loss and declared complete cost on a common task probability
space, with the counterfactual coupling specified when outcomes depend on the
chosen policy. For the router's available information `X`, three
different reference values are

\[
J_{\rm hindsight}=\mathbb E\min_k L_k,
\quad J_{\rm observable}=\mathbb E\min_k\mathbb E[L_k\mid X],
\quad J_{\rm fixed}=\min_k\mathbb E[L_k].
\]

They satisfy `J_hindsight <= J_observable <= J_fixed`. For the first inequality,
`min_k L_k <= L_j` for each `j`; condition on `X` and minimize the resulting
upper bounds. For the second, the observable choice can imitate any fixed
index. Finite sets allow a measurable tie rule. These expressions initially
omit additional selection overhead; a complete executable router must include
it. A router with more information uses a different declared information set
and pays for acquiring that information.

The first expression selects using outcomes that may only be known after the
task. It need not be implementable. Conversely, when task context actually
identifies the best expert before action, excluding an available selector can
leave the experiment with weak controls. Running every expert, grading all
answers and choosing one is a separate complete control, with all associated
query, verification, waiting and failure costs.

### 3.1 The same complementary table has two interpretations

For two equally likely cases, controls have losses `(0,1)` and `(1,0)` and the
candidate has loss `1/4` in either case. Each fixed-control mean loss is `1/2`;
the candidate's gain against each is `1/4`. A per-case hindsight minimum has
loss zero and instead gives candidate gain `-1/4`.

If the case is observable beforehand, a competent selector can achieve zero
loss before overhead and is an essential strong complete control. At selector
overhead `1/8` it still beats the candidate; at overhead `3/8` it has worse net
loss than the candidate. Those are cost-aware comparisons of executable systems.

If instead `X` is constant, `Y` is an independent fair bit and the controls
predict zero and one under squared loss, the case is not known beforehand.
Every observable selector that outputs one of the two control predictions has
risk `1/2`. The candidate prediction `1/2` has risk `1/4`, while the hindsight
oracle still has loss zero. The candidate is outside the hard-selector class:
averaging predictions differs from randomly selecting one prediction. Indeed
`E[(a-Y)^2]=(a-1/2)^2+1/4`, so no predictor using that uninformative `X` attains
the hindsight zero risk. This is an information distinction, not a routing
implementation defect.

### 3.2 Implication for the existing multi-control accounting experiment

For candidate gains `d_k=L_k-L_candidate`,

\[
\mathbb E\min_k d_k\le\min_k\mathbb E[d_k].
\]

The complementary table makes the left side `-1/4` and every right-side
comparison `+1/4`. Selecting the best control separately after every outcome
therefore changes the hypothesis, even when it makes the test conservative.
The existing all-control ledger preserves the distinct frozen comparisons.
It does not claim superiority to an omitted executable router or to every
possible combination of teachers. Register an available complete selector as
another control, including cost, if that is the claim of interest.

Its alternating specialist study uses disclosed synthetic outcomes and reports
conditional-accounting behavior. It does not itself establish either the
sampling assumptions or genuine task generalization needed for an inference
about a deployed learner.

## 4. Exact finite verification performed for this note

Python `fractions.Fraction` computations verified the following without
floating-point rounding:

| Check | Exact result |
|---|---|
| Expanded observable oracle risk | `1/2 -> 0` |
| Expanded net loss with mandatory catalog overhead `3/4` | `1/2 -> 3/4` |
| Attained routing bound `2 eta`, with `eta=1/4` | `1/2` |
| Attained two-Cell serial error bound | `4/5` |
| Isolated contraction after four steps | `1/16` |
| Coupled unstable state after four steps | `(625/256,625/256)` |
| Weighted feedback bound for `[[0,2],[1/8,0]]` | `q=1/2` |
| Each fixed complementary control's candidate gain | `1/4` |
| Per-case hindsight comparator's candidate gain | `-1/4` |

All 16 binary loss tables for two experts and two equiprobable observable
contexts were also enumerated. For each table, all four measurable deterministic
selectors were enumerated; their minimum risk equaled the per-context minimum
and never exceeded the best fixed expert's mean risk.

These are finite arithmetic checks and counterexamples. The stated propositions
are justified by their proofs and assumptions, not by extrapolating the enumeration.

### Reproduction code

```python
from fractions import Fraction as F
from itertools import product

mean = lambda values: sum(values, F(0)) / len(values)
loss = ((F(0), F(1)), (F(1), F(0)))
old = mean(loss[0])
expanded = mean([min(row[x] for row in loss) for x in range(2)])
assert (old, expanded, expanded + F(3, 4)) == (F(1, 2), F(0), F(3, 4))

eta = F(1, 4)
true, estimate = (F(0), F(1, 2)), (eta, eta)
assert max(abs(a-b) for a, b in zip(true, estimate)) == eta
assert true[1] - min(true) == 2 * eta

reference, perturbed, bound = F(0), F(1, 20), F(1, 20)
for gain, error in ((F(2), F(1, 10)), (F(3), F(1, 5))):
    reference = gain * reference
    perturbed = gain * perturbed + error
    bound = gain * bound + error
assert abs(perturbed-reference) == bound == F(4, 5)

state = (F(1), F(1))
for _ in range(4):
    state = (state[0]/2 + 3*state[1]/4,
             3*state[0]/4 + state[1]/2)
assert state == (F(625, 256),) * 2
A, w, q = ((F(0), F(2)), (F(1, 8), F(0))), (F(4), F(1)), F(1, 2)
assert all(sum(A[i][j]*w[j] for j in range(2)) == q*w[i] for i in range(2))

candidate = F(1, 4)
assert [mean([loss[k][x]-candidate for x in range(2)]) for k in range(2)] == [F(1, 4)]*2
assert mean([min(loss[k][x]-candidate for k in range(2)) for x in range(2)]) == F(-1, 4)
checked = 0
for entries in product((F(0), F(1)), repeat=4):
    table = (entries[:2], entries[2:])
    fixed = min(mean(row) for row in table)
    selectors = [mean([table[s[x]][x] for x in range(2)])
                 for s in product(range(2), repeat=2)]
    oracle = mean([min(table[k][x] for k in range(2)) for x in range(2)])
    assert min(selectors) == oracle <= fixed
    checked += 1
assert checked == 16
print("All exact checks passed; 16 loss tables and 64 selectors enumerated.")
```
