# Relative-transition error for encoder-based NDU control

The finite Riccati model admits a second encoder-transfer criterion:
relative transition error can control value error in odds coordinates without
a maximum-clock amplification factor. This criterion is stronger than small
total variation near rare events. It complements the primal bound in
[ENCODER_CONTROL_ERROR.md](ENCODER_CONTROL_ERROR.md) and uses the coordinate
identities proved in [ODDS_COORDINATE_ENCLOSURES.md](ODDS_COORDINATE_ENCLOSURES.md).

The objective, public disclosure order, legal actions and resource accounting
remain fixed. All statements concern one frozen finite comparison model.
They do not establish empirical bounds for a learned encoder.

## 1. A change-of-row lemma

Let \(P,Q\) be probability vectors on the same finite support, with
\(P_i>0\) exactly where \(Q_i>0\). Define
\[
 \lambda_-=\min_{i:Q_i>0}\frac{P_i}{Q_i}>0,\qquad
 \lambda_+=\max_{i:Q_i>0}\frac{P_i}{Q_i},\qquad
 R(P,Q)=\frac{\lambda_+}{\lambda_-}\ge1.
 \tag{1}
\]
For any continuation vector \(v\in[-4,0]^n\),
\[
 \Phi_{R(P,Q)}(Qv)\le Pv
          \le\Phi_{1/R(P,Q)}(Qv).
 \tag{2}
\]
When the means are interior this is equivalent to
\[
 |\psi(Pv)-\psi(Qv)|\le\log R(P,Q),\qquad
 \psi(u)=\log\frac{-u}{4+u}.
 \tag{3}
\]

**Proof.** Set \(x_i=-v_i/4\in[0,1]\). If \(Qx=0\) or \(Qx=1\),
equivalent support forces the same endpoint for \(Px\); (2) is equality.
Otherwise,
\[
 \lambda_-\le\frac{Px}{Qx}\le\lambda_+,\qquad
 \lambda_-\le\frac{P(1-x)}{Q(1-x)}\le\lambda_+.
\]
The ratio of the odds of \(Px\) and \(Qx\) is the quotient of these
two ratios, so it belongs to
\([1/R(P,Q),R(P,Q)]\). Inverting the decreasing value-odds map gives
(2), and taking logarithms gives (3). \(\square\)

The coefficient one in (3) is sharp. For
\(P=(3/4,1/4)\), \(Q=(1/4,3/4)\) and \(v=(-4,0)\),
the two means are minus three and minus one; their value odds are three
and one third. Both sides of the multiplicative bound equal nine.

A different held clock introduces its exact relative factor
\[
 C(E,\widehat E)=\max\{E/\widehat E,\widehat E/E\}.
\]
The flow conjugacy therefore gives
\[
 \Phi_E(Pv)\ \sim_{\,C(E,\widehat E)R(P,Q)}\
                         \Phi_{\widehat E}(Qv),
 \tag{4}
\]
where \(f\sim_B g\) means
\(\Phi_B(g)\le f\le\Phi_{1/B}(g)\).
This notation also handles equal boundary values without a zero/infinity
odds quotient. Both physical clocks still belong to their declared domains;
the endpoint transforms are separate mathematical error evaluations.

## 2. Full public history and an encoded state

At stage \(t\), let \(S_t\) be the finite full public state space and
\(X_t\) the finite encoded space. A fixed map \(H_t:S_t\to X_t\)
represents the encoder and any retained public state.

The Bellman profile here is terminal net value in \([-4,0]\), followed
backwards by a conditional mean and then the row's Riccati flow, with a
maximum over the legal menu (or the deployed policy's chosen action).
Fees are already represented once in the resource state and terminal net
value. An additional running-utility translation outside that recursion is
not covered by the odds nonexpansion argument. Uniform bounds and maxima
cover all state-action pairs reachable from the claimed initial states
under any legal policy, and this domain is closed under transition support;
alternatively use the whole finite state spaces.

For each actual state-action pair use the true encoded successor law
\[
 P_{t,s,a}(x')
 =\Pr\{H_{t+1}(S_{t+1})=x'\mid S_t=s,A_t=a\}.
 \tag{5}
\]
Let \(Q_{t,H_t(s),a}\) be the surrogate row. It is not a Head posterior
unless a separate identification argument makes that equality valid.

Require the following comparison conditions.

- Every nonterminal state has a nonempty legal menu, and
  \(A_t(s)=\widehat A_t(H_t(s))\). Constraints and remaining resources are
  part of this equality.
- Rows refer to aligned public information intervals. Each row uses its
  own registered held clock and the same disclosure chronology. Random
  Done, observable survival or a newly disclosed result must be represented
  in the event state; a mean duration cannot replace those events.
- Each true pushforward row and its surrogate have the same support with
  the positive ratios in (1). Bounds are uniform over every relevant
  full public state-action pair, including different states in one encoder
  fibre.
- True and surrogate terminal functions satisfy
  \(g(s)\sim_{B_T}\widehat g(H_T(s))\) for a finite \(B_T\ge1\).
  If finite terminal bounds fail, retain the primal method rather than
  modifying the terminal objective.

For a feasible encoded deterministic policy \(\widehat\pi\), use its
actual lift \(\pi_t(s)=\widehat\pi_t(H_t(s))\).
The true optimum may use the full public state. The encoded optimum uses
the declared encoded menus. This distinction does not require every
statewise optimal table to be realizable by a shared neural parameter.

## 3. Uniform transfer without clock amplification

Define
\[
 K_t=\max_{s,a}
 \left\{C(E_t(s,a),\widehat E_t(H_t(s),a))\,
 R(P_{t,s,a},Q_{t,H_t(s),a})\right\},\qquad
 B_t=K_t B_{t+1}.
 \tag{6}
\]
Then for the two optimal values, and for each feasible encoded policy and
its true lift,
\[
 V_t^K(s)\sim_{B_t}\widehat V_t^K(H_t(s)),
 \qquad K\in\{*,\widehat\pi\}.
 \tag{7}
\]
The superscript for a policy denotes its true lift on the left.

**Proof.** The terminal condition initializes (7). Suppose the child
relation holds for every actual successor state.
The probability-mixture lemma in the odds-coordinate analysis preserves
that relation when the same true transition row is applied to the actual
child value and the lifted surrogate child value. Applying the same true
flow also preserves it.
Equation (5) expresses the latter conditional mean using the true
pushforward row. Equation (4) compares this result with the surrogate row
and surrogate clock at a multiplicative cost at most \(K_t\).
The relations compose by multiplication, hence the actionwise cost is
at most \(B_{t+1}K_t\).
Taking maxima over the same legal action menu preserves the relation
for the optimal values; taking the policy's selected action does so for
its two values. Induction proves (7). \(\square\)

In interior coordinates this is the additive error recursion
\[
 \epsilon_t=\epsilon_{t+1}
   +\max_{s,a}\{|\log E_t(s,a)-\log\widehat E_t(H_t(s),a)|
                 +\log R(P_{t,s,a},Q_{t,H_t(s),a})\},
 \quad \epsilon_T=\log B_T.
 \tag{8}
\]
There is no multiplying factor \(\max E_t\).
The stronger relative-row assumptions are essential; coordinate choice
does not erase encoder or model error.

## 4. Policy regret and a realizable comparator

At an initial state \(s\), write \(x=H_0(s)\). The direct endpoints give
\[
 0\le V_0^*(s)-V_0^\pi(s)
 \le \min\!\left\{4,\,
       \Phi_{1/B_0}(\widehat V_0^*(x))
        -\Phi_{B_0}(\widehat V_0^{\widehat\pi}(x))\right\}.
 \tag{9}
\]
This uses the actually deployed feasible encoded policy.

If its surrogate suboptimality also satisfies
\(\widehat V_0^*(x)\sim_A
  \widehat V_0^{\widehat\pi}(x)\) for \(A\ge1\), symmetry and
composition of the relations imply
\[
 V_0^*(s)\sim_{B_0^2A}V_0^\pi(s),\qquad
 V_0^*(s)-V_0^\pi(s)
 \le4\,\frac{\sqrt{B_0^2A}-1}{\sqrt{B_0^2A}+1}.
 \tag{10}
\]
The primal conversion is the one established in the odds-coordinate note.
For an exactly optimal encoded policy, \(A=1\) and the uniform bound is
\(4(B_0-1)/(B_0+1)\).
A training loss or a stationary optimizer iterate is not an estimate of
\(A\). A finite solved surrogate may compute this comparison directly;
a shared-parameter implementation must separately justify its feasible
policy and approximation gap.

## 5. Why small total variation is not sufficient

Fix \(0<\delta<1/4\), let \(\varepsilon>0\) tend to zero, and take
\[
 P_\varepsilon=(\varepsilon^2,1-\varepsilon^2),\qquad
 Q_\varepsilon=(\delta+\varepsilon^2,1-\delta-\varepsilon^2),
 \qquad v_\varepsilon=(-4+\varepsilon,-\varepsilon).
 \tag{11}
\]
Choose \(\varepsilon\) small enough that all probabilities are positive
and both continuation values are interior. Total variation is exactly
\(\delta\), yet
\[
 P_\varepsilon v_\varepsilon
   =-\varepsilon-4\varepsilon^2+2\varepsilon^3\longrightarrow0,
 \qquad
 Q_\varepsilon v_\varepsilon\longrightarrow-4\delta.
\]
The odds ratio of the latter mean to the former diverges.
Thus no finite odds-error bound depending only on that fixed positive TV
distance holds uniformly over values approaching the endpoints, even when
both rows have full support. The relative-row quantity in (1) appropriately
diverges in this example. The original primal TV theorem remains valid.

## 6. Obtaining a usable relative-row bound

A deterministic simultaneous row enclosure can supply (1).
Suppose a known common support is fixed before evaluation, \(Q_i>0\)
on it, and
\[
 0<\ell_i\le P_i\le u_i
 \quad\text{simultaneously for every supported entry}.
\]
Then a conservative computable bound is
\[
 \overline R=
 \frac{\max_i(u_i/Q_i)}{\min_i(\ell_i/Q_i)}
 \ge R(P,Q).
 \tag{12}
\]
Any failure probability for obtaining these intervals belongs in the
overall error budget. A data-derived \(Q\) must be frozen before any
fresh calibration that assumes a fixed surrogate.

A zero lower endpoint does not establish finite relative error.
Zero observed counts, matching file hashes and a model softmax with positive
entries do not prove the true support or a positive probability floor.
A separately justified structural support/floor or an appropriate
simultaneous inference argument is required. No smoothing or clipping
operation may be relabelled as evidence that the true row changed.

For practical estimation, full transition-law bounds can be much harder
than frozen-critic conditional-mean calibration. Use the signed/odds
critic intervals when their narrower functional requirements are what
the experiment can establish. This theorem supplies an alternative
uniform transfer route, not a claim that it is statistically cheaper.

## 7. Implementation conditions

The encoder's actual online state update must produce the same encoded
public state used in (5). Missing pending work, resource budgets, release
events or authority-relevant constraints invalidate the menu/row comparison.
Changing encoder weights requires a new comparison; an old transition
bound does not follow the new coordinates automatically.

The closed-endpoint relation is evaluated explicitly. If support differs,
a terminal pair has incompatible endpoints, or precision/work limits are
exceeded, report that this relative bound is unavailable and retain
any valid primal enclosure. Do not synthesize positive floors, replace
unknown rows by zeros or alter the utility endpoints.

Factors \(B\), \(1/B\) and \(\overline R\) are mathematical error quantities.
They may exceed a physical fixed-point kernel's registered factor range.
Use a separately bounded exact or outward endpoint calculation; retain
the physical kernel's original domain checks.
This source note contains no encoder training run, population estimate
or production adoption claim.

## 8. Fixed exact reference

The [reference source](relative_encoder_transfer_reference/relative_encoder_transfer_exact.body.js)
and [original result](relative_encoder_transfer_reference/RESULT.json) compare
432 four-public-state processes with two-state encoded models. Each model
includes both the full-state optimum and all 16 lifted encoded policies.
All 1,184,144 exact checks and 176,256 propagated rows completed successfully.

The source also checks 2,475 scalar row/clock comparisons, explicitly rejects
14 support-incompatible probability pairs, and distinguishes 55 valid
positive-floor probability enclosures from 20 unavailable cases.
Its sharp example attains an odds factor of nine from the row change and
36 after the clock change. The fixed-TV sequence preserves its divergence
rather than replacing small probabilities by a positive floor.

The [reference instructions](relative_encoder_transfer_reference/README.md)
specify the entry format, immutable source/result pins and operation limits.
These are exact finite-law comparisons; no encoder is fitted and no
population transition or physical-clock claim follows from the grid.
