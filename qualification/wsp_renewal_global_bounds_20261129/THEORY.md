# Global value bounds for the fixed Renewal Q147 family

Status: mathematical design and pinned-source review only.
No new graph, model forward, optimization run, candidate, entropy draw or confirmation-arm change is reported.

## 1. Exact scope and actual decoder

Use one parent's fixed 32 GEN graphs and cached augmented hidden rows \(h_s\in\mathbb R^{49}\).
The last coordinate of every row is one. All graph states, legal masks, transitions,
terminal payoffs, fees, H bytes, parent bytes and numerical-kernel identity belong to the profile seal.
Each parent has its own 147-dimensional Q vector; that same vector serves every state and world of that parent.
Five independent parents do not imply one shared vector across five distinct networks.

The actual six actions are STOP, WAIT, READ, REPAIR, SUBMIT0, SUBMIT1.
This Renewal profile is distinct from the financial Call/Put profile.
The original head produces four logits. With B49 frozen, the scores are

\[
 \sigma_s(w)=(0,\ h_s^\top w_1,\ h_s^\top w_2,\ h_s^\top w_3,\
               1-2\widehat p_s,\ 2\widehat p_s-1).
\]

The source computes \(\widehat p_s=1/(1+\exp(-\operatorname{clip}(h_s^\top b,-700,700)))\).
An algebraic tanh replacement is not asserted to have identical F64 bytes.
The legal lowest-index maximizer is the deployed action.
The graph terminal payoff uses the graph's supplied-own-law posterior \(p_s\), not \(\widehat p_s\).
A wrong predicted belief therefore changes action ranking without changing the evaluation truth.

Write \(w=w_0+\delta\), with the original exact ball
\(4\|\delta\|^2\leq\|w_0\|^2\), and keep all B49/nonhead bytes fixed.
The feasible head family includes these shared coordinates, not independent per-state Q values.
The objective is the equal-world initial task value, optionally with the already declared per-world loss constraints.
It is not automatically an arbitrary NDU objective, market P&L or an out-of-sample objective.

## 2. A useful upper bound that the old Q_ORACLE does not provide

At each state let \(t_B(s)\) be the legal lowest-index maximizer among the three fixed
terminal scores for actions 0, 4 and 5.
Any actual Q-only head can select only a legal continuation or \(t_B(s)\).
No change to Q can make a lower-ranked fixed terminal win.
This statement holds for the actual F64 decoder when the frozen terminal score bits are bound.

Define the relaxed legal set

\[
 {\cal A}_B(s)=\{a\in\{1,2,3\}:a\text{ is legal at }s\}\cup\{t_B(s)\}.
\]

Let the graph's terminal reward be \(g(s,a)\). For continuation edges with stored
nonnegative probabilities \(p_e\), destination \(s_e\), and incremental fee \(c_e\), compute

\[
 U_B(s)=\max_{a\in{\cal A}_B(s)}
 \begin{cases}
 g(s,a), & a\in\{0,4,5\},\\
 \sum_{e\in E(s,a)}p_e[U_B(s_e)-c_e], & a\in\{1,2,3\}.
 \end{cases}
\]

Reverse topological induction proves \(V_w(s)\le U_B(s)\) for every Q-only head.
Moreover, \(U_B\) is attained by an unrestricted table of independent statewise Q scores:
raise the chosen continuation above all other scores, or lower all Q scores below the fixed terminal winner.
It is consequently the exact optimum of that relaxed score-table family and an upper bound for the shared Q147 ball.

The original oracle_diagnostics does something different:
Q_ORACLE copies the all-action true-payoff graph qstar into Q while retaining the old B terminal scores.
It then applies the same mixed-score argmax. This intervention is neither the above Bellman recursion
nor an optimum over shared Q147 weights. Its observed gain must not be relabelled a reachable-family upper bound.
BOTH_ORACLE replaces both Q and terminal scores and is the intervention checked against the full own-law optimum.

A mathematical counterexample makes the distinction explicit.
Let the fixed terminal winner have predicted score 0.2 but true payoff 1.
A legal continuation reaches the same true terminal payoff after a fee of 0.2, so its true qstar is 0.8.
If the parent continuation score is 0.1, the parent takes the terminal and receives 1.
Q_ORACLE raises continuation score to 0.8 and receives only 0.8.
The unchanged parent is inside its own ball and already exceeds the intervention.
This is a logical counterexample, not a new Hepta checkpoint experiment.

Let \(U_{\rm full}\) be the unrestricted all-action graph optimum, \(J^\star_{\rm head}\)
the optimum in the actual declared Q147 family, and \(J(w)\) an admitted candidate value.
For matching real-arithmetic semantics,

\[
 U_{\rm full}-J(w)
 =(U_{\rm full}-U_B)+(U_B-J^\star_{\rm head})+(J^\star_{\rm head}-J(w)).
\]

The first term is the obstruction from frozen terminal ranking.
The second includes shared-feature expressivity and the weight ball.
The last is the remaining optimization gap.
No numeric value for these new upper bounds has been computed in this design.

## 3. Why the current protected QP is only sufficient

The implemented sufficient rule keeps the old winner above every action whose old-policy
advantage is negative, and additionally preserves a positive target's old path.
Together with the actual serialized-policy and exact-DAG checks this can certify improvement.

It cannot characterize every improving policy.
A policy may tolerate a negative old advantage at one state and compensate elsewhere.
A deeper example is a first action with negative old advantage because the old downstream
policy is poor; a simultaneous downstream improvement can make that first action profitable.
Requiring nonnegative old advantage at every state excludes such coordinated changes.
The same applies to unnecessarily preserving all old path decisions or enforcing fixed margins.

Thus an optimum of this projection QP is the smallest move for its recorded sufficient constraints.
It is not a global optimum of task utility over the Q147 ball.
An unresolved QP and an infeasible Q147 utility-improvement problem are also different statements.

## 4. Shared-weight action cells and tie semantics

In ideal real arithmetic each score is affine in the same \(\delta\):
\(\sigma_{sa}=c_{sa}+a_{sa}^{\top}\delta\).
For Q actions, \(a_{sa}\) places \(h_s\) in one of the three 49-word blocks.
For terminal actions it is zero.
A chosen action \(a\) requires

\[
 (a_{sa}-a_{sb})^\top\delta+c_{sa}-c_{sb}
 \begin{cases}
 >0,& b<a,\\
 \ge0,& b>a
 \end{cases}
 \qquad\text{for every legal competitor }b.
\]

The strict inequalities encode the actual lowest-index tie rule.
Replacing every strict inequality by a positive fixed epsilon is an inner approximation:
it can exclude valid small-margin heads and cannot justify a global upper bound.
Replacing them by weak inequalities is an outer relaxation:
it is safe for an upper bound but may admit spurious tie patterns.

For a finite chosen pattern, real strict feasibility can be tested by maximizing one
common \(\varepsilon\in[0,1]\) on its strict rows while keeping its weak rows and ball.
A certified feasible \(\varepsilon>0\) witnesses the strict pattern.
A floating-point solver reporting epsilon zero does not prove infeasibility.
If no strict rows exist, the ordinary closed feasibility problem suffices.
There are finitely many action patterns, but their count can be exponential.

Every cell constraint from every selected state and world uses the same 147 coordinates.
Independent per-world vectors or occupancy-only policies omit this central coupling.

## 5. Native branch-and-bound without arbitrary big-M

Maintain a frontier of partially assigned action patterns.
A node carries its exact profile hash, action assignments, shared halfspaces, ball,
admissible action sets and a certified value upper bound.
The parent cell must remain covered by its children; numerical UNKNOWN retains a branch.

For a branch with relaxed halfspaces \(A\delta\ge b\), the minimum-norm problem is

\[
 P=\min_{\delta:A\delta\ge b}\tfrac12\|\delta\|^2,\qquad
 D(\lambda)=\lambda^\top b-\tfrac12\|A^\top\lambda\|^2,\quad\lambda\ge0.
\]

Weak duality gives \(P\ge D(\lambda)\) for every nonnegative multiplier vector.
If an independent exact stored-dyadic computation proves \(D(\lambda)>R^2/2\),
the whole branch is outside the ball and can be pruned.
No exact numerical QP optimum or solver success flag is required for this exclusion.
Failure to obtain that inequality means UNKNOWN, not feasibility or infeasibility.
The existing exact-dual machinery and new bounded numerical solver are useful proposal generators.

For remaining nodes, remove only actions whose cell-plus-action outer feasibility is
certifiably impossible. Run the restricted Bellman recursion on the remaining sets.
Dropping residual cross-state coupling in this recursion enlarges the policy family,
so its value is a valid upper bound.
A node with any required world upper bound below that world's mandatory loss floor can be pruned.

Choose a branch state using a fixed deterministic rule and split over all its still-possible actions.
A dual exclusion involving several chosen actions also supports a conflict clause:
their conjunction is impossible. Nonzero dual support can localize a small conflict.
A full Bellman-optimal action table that passes shared-weight feasibility and the actual
represented-head gate can close that node; otherwise its relaxed value remains only a bound.

Let \(L\) be the best independently verified feasible candidate value.
Let \(U\) be the maximum upper bound over all unclosed frontier nodes, together with \(L\).
The certified residual gap is \(U-L\).
A resource cap returns this interval and the retained frontier, not GLOBAL_OPTIMAL.
Theoretical termination by exhaustive cell enumeration is not a practical efficiency claim.

## 6. Occupancy/indicator formulation and tight bounds

A second implementation option uses one binary \(y_{sa}\) per legal action and nonnegative
occupancy \(x_{sa}\), with one chosen action per state and fixed-graph flow conservation:

\[
 \sum_a x_{sa}=\mu_s+\sum_{u,a}K_{ua,s}x_{ua},\qquad
 y_{sa}=0\Rightarrow x_{sa}=0,\qquad
 \sum_a y_{sa}=1.
\]

The score-cell inequalities, activated by the same \(y_{sa}\), share the single vector \(\delta\).
The SOC ball constrains that vector.
The objective is \(\sum_{s,a}r_{sa}x_{sa}\), including the original incremental fees.
Per-world retention constraints can be added to the corresponding linear utility expression.
Dropping shared-score constraints gives a relaxation, not an achievable neural policy.

An explicit policy-cell search needs no big-M.
A solver with indicator constraints may still use reformulations internally, and floating
feasibility tolerances do not constitute exact certificates.
If a big-M form is used, derive it from the actual ball instead of choosing a large constant.
For \(g(\delta)=d+p^\top\delta\) and a requirement \(g\ge m\),

\[
 \min_{\|\delta\|\le R}g=d-R\|p\|,\qquad
 M=\max(0,m-d+R\|p\|).
\]

Outward-rounded certified bounds are required.
Here \(\|p\|\) is \(\|h_s\|\) for Q-versus-fixed and \(\sqrt2\|h_s\|\) for different Q rows.
Extra branch halfspaces can only tighten this bound.

For a normalized finite DAG, state occupancy is at most one, so the on/off occupancy
bound need not be huge. The actual stored binary64 edge sums are only approximately one.
Do not assert an exact cap of one for their exact-dyadic interpretation.
Derive an outward bound from the maximum layer mass amplification, or use a certified
reachability DP. For example, if each outgoing row sums to at most \(1+\eta\) and
every edge increases the tick by one, mass at depth \(t\) is at most \((1+\eta)^t\)
from a unit initial mass. A tighter graph-specific bound is preferable.

## 7. Actual F64 semantics are an additional proof obligation

The fixed-terminal Bellman envelope in section 2 covers the actual decoder without
approximating Q arithmetic: every possible Q decision is already allowed.
The finer affine-cell exclusions require more care.
An ordered F64 dot product can select a different action from the exact real dot product.
Pruning a real-arithmetic cell cannot by itself exclude that action in the executed program.

A sound implementation binds the numerical kernel and proves uniform score enclosures
\(|\widehat\sigma_{sa}-\sigma_{sa}^{\rm real}|\le E_{sa}\) throughout the ball.
Then any actually selected action necessarily satisfies the relaxed comparisons

\[
 \sigma_{sa}^{\rm real}-\sigma_{sb}^{\rm real}\ge -(E_{sa}+E_{sb}).
\]

Use these outer halfspaces for pruning and upper bounds.
A fixed positive margin can be used for constructing robust candidates, but not to shrink
the family over which a claimed global upper bound applies.
Pointwise float tests or a small observed maximum error are not uniform interval proofs.
Rounding mode, reduction order, overflow, underflow/FTZ and fixed terminal-score bits must be covered.
The ball itself uses the represented serialized F64 coordinates, as in the current exact-radius check.

For value certificates, treat stored graph binary64 numbers as exact dyadics and perform
the finite-DAG DP with rational arithmetic. Nonnegative edges suffice for the algebraic bound;
exact probability normalization is not needed for the finite positive-operator proof.
Calling those values literal probabilities or expectations requires normalization assumptions.
If the target is the executed F64 value rather than the exact stored-DAG value, enclose
its arithmetic as well. Keep original F64 measurements alongside the exact certificate.


### Conditional uniform dot-product enclosure

Let \(u=2^{-53}\), \(\eta=2^{-1074}\), and \(N=98\).
Assume a verified 49-term product/reduction graph has at most \(N\) rounded operations,
round-to-nearest and gradual underflow, with no overflow.
Each operation admits \(\operatorname{fl}(z)=z(1+\epsilon)+e\),
\(|\epsilon|\le u\), \(|e|\le\eta\).
Expansion of the computation graph bounds a coefficient product by
\((1+u)^N\le(1-Nu)^{-1}\), and there are at most \(N\) propagated absolute errors.
With \(\gamma_N=Nu/(1-Nu)\), a deliberately conservative uniform enclosure is

\[
 E_{sj}=\gamma_N\left(\sum_i|w_{0,ji}h_{s,i}|+R\|h_s\|_2\right)
             +\frac{N\eta}{1-Nu}.
\]

The bound on the absolute product sum follows from the triangle inequality and
\(\sum_i|\delta_{ji}h_{s,i}|\le\|\delta_j\|_2\|h_s\|_2\le R\|h_s\|_2\).
Its constants, square roots and overflow precondition require outward certification.
A sharper verified reduction can use a smaller operation-depth bound.
Frozen actual terminal score bits can be literal constants with zero additional error
relative to that literal-score definition; they cannot silently be replaced by an ideal sigmoid.
If reduction arithmetic, FTZ or rounding mode is unknown, this certificate is unavailable.
This derivation has not yet certified the live numerical capsule or generated a numeric upper bound.

## 8. Discount, reset and cost timing

The present pinned graph is acyclic: every continuation edge advances tick by exactly one.
Its evaluation has no explicit gamma and subtracts each stored incremental fee inside the edge sum.
Past charges are common state history; adding them again would double-charge the candidate.

For a discounted extension, use \(K_{sa,s'}=P(s'|s,a)e^{-\rho\Delta t}\).
Put each reward or fee into \(r_{sa}\) at its actual payment time.
A fee paid now and one paid after the delay have different discount factors.
A reset is a transition to its correctly specified reset state, including any reset fee,
not a manual overwrite of value or occupancy.

If resets create cycles, the finite-DAG proof no longer applies.
Require a substochastic contraction or a uniformly proper terminating model before
using \((I-K_\pi)^{-1}\), occupancy flow or infinite-horizon Bellman bounds.
Undiscounted positive-reward reset cycles may make the optimum unbounded.
An average-reward regenerative objective is a reward/time ratio and needs its own
renewal or fractional-optimization certificate; it is not this sum-of-rewards problem.

The actual Renewal fees are read/repair/latency task charges.
Broker commissions, spread, slippage or inventory-dependent market impact are not
silently added to this profile. A financial adapter must bind them and their units.
Weight-dependent position sizing or reward laws invalidate the fixed-reward linear objective
unless they are explicitly modeled or conservatively relaxed.

## 9. Concrete implementation boundary

A native subsystem can separate six components:

1. ProfileSnapshot: source, checkpoint, H, graph, decoder, tie rule and exact ball identity.
2. FixedTerminalEnvelope: exact-DAG full and fixed-B Bellman upper bounds.
3. DecisionCellCompiler: shared affine constraints plus certified numerical outer enclosures.
4. CellFeasibility: bounded numerical projection and independent exact-dual exclusion.
5. GlobalFrontier: complete branch coverage, node bounds, conflict clauses and retained UNKNOWNs.
6. CandidateGate: serialize, reload, actual decode, radius, exact policy value and transaction rollback.

The current local Q147 solver and exact DAG checker supply parts of items 4 and 6.
They do not yet implement the full global frontier, F64 interval contract or certified global gap.
No change to the frozen five-arm confirmation study is implied by this design.

## Primary sources and pinned implementation

The optimization ingredients are established methods, adapted here to the actual shared-head profile.
This is not a claim to have invented mixed-integer policy optimization or branch-and-bound.

- [Dolgov and Durfee, IJCAI 2005](https://ai.stanford.edu/~ddolgov/dolgov05stationary.html):
  deterministic constrained-MDP policy optimization through mixed-integer programming.
- [Cohen and Parmentier, arXiv 2205.02580](https://arxiv.org/pdf/2205.02580):
  a finite-horizon memoryless-policy MILP and relaxation bounds for POMDP planning.
  Its policy class is different from the shared neural Q147 class here.
- [Gurobi constraints documentation](https://docs.gurobi.com/projects/optimizer/en/current/concepts/modeling/constraints.html):
  indicator semantics, supported comparisons and numerical feasibility scope.
- [Gurobi numerical guide](https://docs.gurobi.com/projects/optimizer/en/current/concepts/numericguide/tolerances_scaling.html):
  big-M instability and the role of tight variable bounds.
- [Pinned original graph source](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/def96748960a30eaf917bd43a368cfddddfd547f/tools/hcsn/wsp_20261122_next/vendor/value_graph.py)
  defines strict_scores, build and evaluate.
- [Pinned original oracle interventions](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/def96748960a30eaf917bd43a368cfddddfd547f/tools/hcsn/wsp_20261122_next/run_value_study.py)
  defines oracle_diagnostics.
