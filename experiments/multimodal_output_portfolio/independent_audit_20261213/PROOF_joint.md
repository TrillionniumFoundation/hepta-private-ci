# Fixed-marginal dependence audit for two-request recourse

## Audited assumption and scope

The inspected V10 `joint/dynamic/bellman.py` at source revision `b06697dc` constructs two requests' eight scenario forecasts, takes a maximum over legal terminal routes within each first-action group, and averages the resulting 8 by 8 table uniformly. This is the expectation under the **independent product coupling**. The code alone does not establish conditional independence of the two requests.

A fixed route has additive payoff `a_i + b_j`. Its expectation is determined by the marginals alone, so dependence does not affect the open-loop expected value. The scenario-dependent continuation maximum generally destroys additivity. Dependence can then change the expected continuation value and the preferred first action. This is the specific assumption tested here; the existence of dependence sensitivity is not evidence that a particular empirical coupling is correct.

This module accepts rewards, with larger values preferred. A caller using losses must convert the sign consistently before maximizing. The theorem applies only to the supplied finite payoff table and the stated information and ambiguity assumptions. It does not validate a generator, learned forecast, conditional marginal, or deployed language model.

## Information, feasibility, and ambiguity assumptions

1. A prefix state is fixed. Each request has N future scenario indices, with correct conditional marginals `p_i=q_j=1/N`.
2. First-action group g is chosen before either future index is observed. At continuation time the controller observes the pair `(i,j)`, or sufficient information to implement the maximizing legal continuation. If those indices contain unavailable information, this becomes a perfect-information recourse calculation, not an achievable deployment guarantee.
3. The caller has already enforced the exact legal menu, including hard budgets and any equal-actual-spend restriction. The helper accepts an explicit boolean legal-path mask, omits groups without a legal path, and rejects an entirely infeasible menu. It never raises a cap or restores a forbidden route.
4. For randomized robustness, **one common ex ante joint distribution** governs the scenario pair for every group. The joint law cannot be changed after observing the realized randomized action. The table must represent action effects under that common exogenous scenario space.
5. Only the dependence between these two conditional marginals is uncertain. Reward calibration, marginal uncertainty, measurement error, distribution shift, and computation costs require separate treatment.

For legal terminal paths `L_g`, define

\[
C_g(i,j)=\max_{\ell\in L_g}R_\ell(i,j).
\]

The first action remains nonanticipating; only its legal continuation uses the later scenario. `continuation_tables` implements exactly this finite maximum.

## Sharp bounds for a pure first action

Let the transport set be

\[
\mathcal P=\{\Pi\ge0:\Pi\mathbf1=\mathbf1/N,
\Pi^\top\mathbf1=\mathbf1/N\}.
\]

Independent forecasts use `Pi_ij=1/N^2` and value `mean(C_g)`. The sharp lower and upper values are

\[
L_g=\min_{\Pi\in\mathcal P}\langle C_g,\Pi\rangle,
\qquad
U_g=\max_{\Pi\in\mathcal P}\langle C_g,\Pi\rangle.
\]

Multiplying a feasible Pi by N produces a doubly stochastic matrix. Its extreme points are permutation matrices; a linear functional reaches its extrema at one of them. Thus

\[
L_g=\frac1N\min_{\sigma\in S_N}\sum_iC_g(i,\sigma(i)),
\quad
U_g=\frac1N\max_{\sigma\in S_N}\sum_iC_g(i,\sigma(i)).
\]

`linear_sum_assignment` solves these assignment problems. The pure robust first action is any maximizer of `L_g`. Since independence is feasible, `L_g <= mean(C_g) <= U_g`.

## Randomized robust control and its independent dual check

Choose a distribution w over groups, independently of the future pair. Under the common-law assumption its value is

\[
V_{mix}=\max_{w\in\Delta_G}\min_{\Pi\in\mathcal P}
\sum_gw_g\langle C_g,\Pi\rangle.
\]

For fixed w, finite transport LP duality gives potentials u and v with

\[
\min_{\Pi\in\mathcal P}\langle\sum_gw_gC_g,\Pi\rangle
=\max_{u,v}\frac1N\sum_i u_i+\frac1N\sum_jv_j,
\quad u_i+v_j\le\sum_gw_gC_g(i,j).
\]

Maximizing jointly over w, u, v is a linear program. The gauge `u_0=0` is harmless: adding a constant to all u and subtracting it from all v leaves every constraint and the objective unchanged.

Both strategy sets are nonempty compact convex polytopes and payoff is bilinear. Finite minimax/LP duality therefore also yields

\[
V_{mix}=\min_{\Pi\in\mathcal P}\max_g\langle C_g,\Pi\rangle.
\]

The module solves this second problem **independently** as nature's LP: minimize t, subject to every group expectation being at most t and the required marginal equalities. For the returned controller weights it additionally solves the assignment best response. Hence

\[
\min_{\Pi}\langle C_w,\Pi\rangle
\le V_{mix}\le\max_g\langle C_g,\Pi_{nature}\rangle.
\]

Their gap, both LP objective values, primal/dual feasibility, and complementarity are reported. A common positive affine payoff normalization improves conditioning without changing either strategy; feasibility residuals are reported in normalized payoff/probability units, while value gaps are restored to original payoff units. These are floating-point numerical certificates, not interval-arithmetic proofs.

Pure strategies are included in the simplex, so `V_mix >= max_g L_g`. If nature can instead use a different joint law after observing the realized group, the value is `max_w sum_g w_g L_g = max_g L_g`: there is no mixed-strategy premium. A caller must not transfer the stronger certificate to this different game.

## Explicit counterexamples and independent tests

- **Action flip, unchanged marginals:** with N=3, use `C_0=3I`, `C_1=3 flip(I)`, and constant `C_2=1.2`. Independence yields `(1,1,1.2)` and selects group 2. The diagonal coupling yields `(3,1,1.2)` and selects group 0. The reverse-diagonal coupling yields `(1,3,1.2)` and selects group 1. All three joint laws have identical uniform marginals.
- **Mixed versus pure:** with N=2, `C_0=[[2,0],[0,2]]` and `C_1=[[0,2],[2,0]]` each have worst-case value 0. Equal randomization makes the entire blended matrix equal to 1, guaranteeing value 1 for every common coupling. An action-reactive adversary reduces the guarantee to 0 again.
- Tests enumerate all six 3 by 3 permutations for five random payoff tables. An independent finite matrix-game LP, with those six permutations as nature's actions, verifies the transport-potential formulation.
- Additional tests verify pointwise two-action dominance, invariance of additive fixed routes to dependence, negative payoffs and common affine transforms, legal-menu filtering, and rejection of invalid inputs.

Run:

```bash
python -m unittest test_joint_dependence.py -v
python joint_dependence.py --output results/joint_dependence.json
```

## Limits on integration claims

These bounds may be conservative because they admit all couplings with the given marginals. They do not estimate the actual conditional joint law. A narrower ambiguity set needs justified dependence evidence; an independence point estimate needs its own calibration. A common actor, shared environment, shared model error, or shared budget is a reason to investigate dependence, not a numerical estimate of it.

The result is a two-stage calculation at one fixed prefix. Repeated dynamic replanning requires coherent conditional updating of ambiguity sets or an appropriate rectangular/time-consistent robust model. Neither generic continuous-time FBSDE convergence nor global NDU optimization follows from this finite transport certificate. Actual equal-spend performance and model efficacy remain empirical questions.

## Extension: certified marginal and payoff error

The following is a conditional theorem, not a certificate that the V10 forecasts satisfy its premises. Use `TV(P,Q)=0.5*sum(abs(P-Q))`: the expectation bound for a function of range width R is `R*TV`, with no extra factor of two.

Let P be the true conditional joint law on a **common product scenario space**, with marginals p and q. Let registered marginals be a and b, not necessarily uniform. Assume certified bounds

\[
\operatorname{TV}(p,a)\le\epsilon_1,\qquad
\operatorname{TV}(q,b)\le\epsilon_2.
\]

### Gluing construction

Take a maximal coupling of p with a and disintegrate it into a transition kernel K from the original first coordinate to a replacement coordinate. Do the same for q and b, obtaining H. Draw `(X,Y)` from P, then apply K and H conditionally to their respective coordinates. The new pair has a joint law Q with exactly the registered marginals. A union bound on the mismatch events gives

\[
\operatorname{TV}(P,Q)
\le\Pr[(X,Y)\ne(\bar X,\bar Y)]
\le\min\{1,\epsilon_1+\epsilon_2\}.
\]

On a finite space the construction is `Q=K.T @ P @ H`. A maximal single-coordinate coupling is its diagonal overlap `min(p,a)`, plus the normalized outer product of the surplus and deficit masses. The same Q works for every first-action group; it does not depend on a chosen group or random action draw.

### Transfer of the nominal lower bound

Let all registered payoff tables `C_g` lie in one common interval of width R. Let `r_g` denote the payoff of the **actually implementable** group-and-continuation policy. Assume the full-domain simultaneous bound

\[
\sup_{g,i,j}|r_g(i,j)-C_g(i,j)|\le\delta.
\]

For a pure group, or weights w randomized independently of the common future law, let L be its lower value over all registered-marginal couplings. The weighted registered payoff has range width at most R, so

\[
\begin{aligned}
\mathbb E_P\!\left[\sum_gw_gr_g\right]
&\ge \mathbb E_P\!\left[\sum_gw_gC_g\right]-\delta\\
&\ge \mathbb E_Q\!\left[\sum_gw_gC_g\right]
       -\delta-R\min(1,\epsilon_1+\epsilon_2)\\
&\ge L-\delta-R\min(1,\epsilon_1+\epsilon_2).
\end{aligned}
\]

Thus the proposed correction is valid under these premises. If nature reacts to the realized action, replace the mixed common-law L with the corresponding weighted pure lower values. A numerical solver needs a justified numerical allowance as well; residual checks do not constitute an interval-arithmetic certificate. This is an absolute payoff floor, not a guarantee of improvement over the existing V10 policy or optimality under the true law.

All quantities must use the same joint-payoff units. If each request has its own uniform error, their summed payoff has an error bounded by the sum. Prediction MSE or error on an untransformed loss is not automatically an error bound on an exponential-utility payoff.

### Simultaneously tight example

Write `u=1/3`, `e=0.1` and set

\[
P=\begin{pmatrix}0&u-e&2e\\u-e&0&0\\2e&0&u-2e\end{pmatrix},
\qquad
C=\begin{pmatrix}0&0&0\\0&1&1\\0&1&1\end{pmatrix}.
\]

Both registered marginals are uniform; each true marginal differs by TV=e. The registered robust lower value is u: the union of row 0 and column 0 has probability at most `2/3`, and a permutation with zero `(0,0)` mass attains equality. Under P, `E[C]=u-2e`. Thus the coefficient of `epsilon_1+epsilon_2` is sharp even with uniform registered marginals.

There is no true mass at `(0,0)`, so removing the surplus of row 0 and the surplus of column 0 requires disjoint removals. Every registered-marginal Q is at TV distance at least `2e`; gluing attains it. An independent minimum-L1 transport LP checks this equality. Taking true reward `C-0.07` makes the delta term tight simultaneously: the floor and true payoff are both `1/3-0.2-0.07`.

### Observability and deployable value

A scenario-wise maximum is achievable only if a maximizing legal action can be selected measurably from the actual late observation. A sufficient condition is that all required relative continuation scores are functions of that observation. Full scenario labels need not be revealed, but indistinguishable states with incompatible maximizing actions cannot both receive their pointwise maximum.

For a counterexample, a hidden fair bit determines which of two terminal actions receives reward 1; the other receives 0. The late observation is constant. Marginals and individual path reward tables can be exact, yet the scenario-wise maximum is always 1, while every admissible observed-information policy has value at most 1/2. This is a perfect-information upper value. Its robust lower bound is **not** a lower bound on an implementable policy. The failure is missing achievability: the actual policy payoff is not uniformly equal to the clairvoyant maximum.

If individual path predictions have uniform error delta and the actual observable policy has a separately certified pointwise loss of at most eta relative to the registered maximum, the transferable floor becomes `L-delta-eta-R*min(1,epsilon_1+epsilon_2)`.

In the inspected V10 code, `deliver/choose` use late prefix states and model conditional readouts, not evaluation targets; `recourse.py` computes `g.errors` afterward. This supports separation from test-label scoring. It does not establish the observability/realizability of every forecast-table maximum or certify uniform error. A counterfactual route must never be selected using a future true loss available only to the evaluator.

### Why unverified errors do not certify V10 performance

Eight equally weighted nearest-neighbor forecasts do not by themselves prove uniform real conditional scenario marginals. Applying the theorem to a continuous real future needs a common scenario space or binning map, calibrated conditional masses, and a reward approximation bound over all relevant outcomes, including those outside the prototypes. The observed table's range does not bound an unspecified extension outside its domain.

Average prediction error cannot replace delta. On an N by N table, let registered rewards all equal 1 and true rewards equal `1-I`. Their independent-product average error is only `1/N`. Under the diagonal true coupling, both marginals remain uniform but true payoff is zero. Subtracting the average error would falsely claim a floor `1-1/N`; the valid uniform error is 1.

Without separately certified epsilon and delta (and eta when needed), these are sensitivity analyses and conditional mathematical guarantees, not certified real-model gains. High-probability empirical certificates also need simultaneous coverage, an explicit failure probability, and appropriate conditional-data assumptions; none is supplied by the finite examples.

Checks: `python -m unittest test_marginal_error.py -v`. The gluing construction is checked against an independent L1 projection LP, including the tight example; hidden-information and average-error counterexamples are retained.
