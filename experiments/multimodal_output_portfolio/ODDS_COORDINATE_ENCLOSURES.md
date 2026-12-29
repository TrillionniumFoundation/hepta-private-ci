# Nonexpansive odds coordinates for the finite Riccati operator

This analysis applies to the fixed finite public-information model used in
[FRESH_CRITIC_CALIBRATION.md](FRESH_CRITIC_CALIBRATION.md). It preserves its
objective, complete legal action menus, transition rows and disclosure order.
It changes coordinates for value estimation; it does not change the utility,
grant an action, or establish an empirical learning benefit.

## 1. Exact conjugacy

For an interior value \(u\in(-4,0)\), define
\[
 r(u)=\frac{-u}{4+u}>0,\qquad \psi(u)=\log r(u).
 \tag{1}
\]
Both maps are decreasing. The exact flow satisfies
\[
 \Phi_E(u)=\frac{4Eu}{4+(1-E)u},\qquad
 r(\Phi_E(u))=E\,r(u),\qquad
 \psi(\Phi_E(u))=\psi(u)+\log E.
 \tag{2}
\]
These identities hold mathematically for every \(E>0\).
Physical flow factors in the declared model still satisfy \(E\ge1\).
An inverse factor used to express an error bound is not an admissible
negative-time physical action.

For two interior state functions define
\[
 d(f,g)=\|\psi(f)-\psi(g)\|_\infty,\qquad
 D(f,g)=e^{d(f,g)}
 =\max_s\left\{\frac{r(f(s))}{r(g(s))},
                   \frac{r(g(s))}{r(f(s))}\right\}.
 \tag{3}
\]
The additive distance \(d\) is a metric; \(D\ge1\) is its multiplicative form.

## 2. Probability mixtures do not expand this distance

**Lemma.** For a probability row \(P\) and interior functions \(f,g\),
\[
 d(Pf,Pg)\le d(f,g).
 \tag{4}
\]
Here each scalar conditional mean is transformed *after* averaging.

**Proof.** Put \(x_s=-f(s)/4\), \(y_s=-g(s)/4\) and \(R=D(f,g)\).
All \(x_s,y_s\) lie in \((0,1)\). The componentwise odds-ratio bounds are
equivalent to
\[
 h_{1/R}(y_s)\le x_s\le h_R(y_s),\qquad
 h_R(y)=\frac{Ry}{1+(R-1)y}.
 \tag{5}
\]
For \(R\ge1\), \(h_R\) is increasing and concave, while \(h_{1/R}\)
is increasing and convex. Positivity and unit mass of \(P\), followed by
Jensen's inequality, give
\[
 h_{1/R}(Py)\le P h_{1/R}(y)
       \le Px\le P h_R(y)\le h_R(Py).
\]
These are exactly the scalar odds-ratio bounds in (4). \(\square\)

There is also a useful differential form. With
\(\sigma(z)=1/(1+e^{-z})\), write
\[
 M_P(z)=\operatorname{logit}\!\left(\sum_s P_s\sigma(z_s)\right),
 \qquad \mu=\sum_sP_s\sigma(z_s).
\]
Then
\[
 \frac{\partial M_P}{\partial z_s}
 =\frac{P_s\sigma(z_s)(1-\sigma(z_s))}{\mu(1-\mu)}\ge0,
 \qquad
 \sum_s\frac{\partial M_P}{\partial z_s}
 =1-\frac{\operatorname{Var}_P(\sigma(z_s))}{\mu(1-\mu)}
 \le1.
 \tag{6}
\]
Consequently the conditional-mean map has sup-norm derivative at most one
in these coordinates. Equation (6) concerns a finite known probability row;
it does not replace a conditional expectation by a mean of log odds.

## 3. Bellman nonexpansiveness

For a fixed stage define the optimal and feasible deterministic-policy maps
\[
 H_t^* f(s)=\max_{a\in A_t(s)}
   \Phi_{E_t(s,a)}(P_t(\cdot\mid s,a)f),\qquad
 H_t^\pi f(s)=\Phi_{E_t(s,\pi_t(s))}
                   (P_t(\cdot\mid s,\pi_t(s))f).
 \tag{7}
\]
Use the same complete legal menu, row and clock in each comparison.
Each nonterminal menu is nonempty and every row is a probability measure.
Then
\[
 d(H_t^K f,H_t^K g)\le d(f,g),\qquad K\in\{*,\pi\}.
 \tag{8}
\]

**Proof.** Equation (4) bounds each row. Equation (2) adds the same
\(\log E_t(s,a)\) to both transformed values and therefore preserves their
difference. Because \(\psi\) is decreasing, the value maximum in (7)
becomes a minimum over transformed action values. The absolute difference
of two finite minima is at most the maximum actionwise difference.
Policy selection uses one of these rows. Taking the state maximum proves
(8). \(\square\)

The factor \(\max E_t\) in a primal sup-norm Lipschitz bound is absent
from (8). This is an exact property of this Riccati profile and common
comparison model, not a claim for an arbitrary neural utility aggregator.
It does not imply a strict contraction or an infinite-horizon fixed point.

## 4. Calibrated residuals without clock amplification

Freeze an interior critic \(v_t\), known interior terminal function \(g\),
and the same simultaneous mean-interval event used by the fresh-data theorem.
Intersect each interval with the complete known critic range
\[
 [\min_s v_{t+1}(s),\max_s v_{t+1}(s)].
\]
Reject an empty intersection. This deterministic restriction keeps endpoints
interior without clipping or modifying the objective.

Apply the registered flow to these unshifted endpoints and take the complete
action maximum, or the selected policy action, to obtain
\[
 L_t^K(s)\le H_t^K v_{t+1}(s)\le U_t^K(s).
\]
Define the computable multiplicative residual
\[
 R_t^K=\max_s\left\{1,
       \frac{r(L_t^K(s))}{r(v_t(s))},
       \frac{r(v_t(s))}{r(U_t^K(s))}\right\},
 \qquad
 B_T^K=D(g,v_T),\qquad B_t^K=R_t^K B_{t+1}^K.
 \tag{9}
\]
On the original simultaneous event,
\[
 d(V_t^K,v_t)\le \log B_t^K,\qquad
 \Phi_{B_t^K}(v_t(s))\le V_t^K(s)
                 \le\Phi_{1/B_t^K}(v_t(s)).
 \tag{10}
\]

**Proof.** Monotonicity of \(r\) and the interval endpoints gives
\(d(H_t^K v_{t+1},v_t)\le\log R_t^K\).
Use \(V_t^K=H_t^K V_{t+1}^K\), the triangle inequality and (8):
\[
 d(V_t^K,v_t)\le d(V_{t+1}^K,v_{t+1})+\log R_t^K.
\]
Backward induction gives the first statement. Exponentiate, and invert the
decreasing map \(r\), to obtain the two endpoint formulas. \(\square\)

Equivalently the transformed error bound is the sum of transformed
residuals plus terminal error. It does not multiply those residuals by
future clock factors. The corresponding uniform primal error bound is
\[
 \|V_t^K-v_t\|_\infty
 \le 4\frac{\sqrt{B_t^K}-1}{\sqrt{B_t^K}+1}
 =4\tanh\!\left(\frac{\log B_t^K}{4}\right).
 \tag{11}
\]
To verify (11), maximize
\((B-1)p(1-p)/(1+(B-1)p)\) over \(p\in[0,1]\);
its maximum is \((\sqrt B-1)/(\sqrt B+1)\).
The pointwise rational endpoints in (10) avoid evaluating a logarithm,
square root or hyperbolic tangent when all inputs are rational.

These endpoint formulas are mathematical error transforms, not calls admitted
by the physical-flow kernel. The factors B and 1/B may lie outside that
kernel's registered parameter range. Use a separately bounded exact-rational
or outward endpoint evaluator while preserving the physical kernel's domain
checks.

For a feasible policy, subtract its lower endpoint from the optimal upper
endpoint to bound initial regret, capped by the known range four.
The same-event intersection with the signed enclosures is also valid.
No dominance over the signed construction is assumed.
A policy selected after calibration is covered only under the original
frozen-critic, complete-table event; this adds no samples or alpha budget.
A new critic, changed law or changed clock requires its own valid inputs.

## 5. A chain where the primal symmetric radius saturates

Take one state and one action at each stage, deterministic continuation,
\(E=4\), terminal value \(g=-2\), and terminal critic \(v_T=-3\).
Let the earlier critics satisfy their Bellman equations exactly.
All interior residuals in (9) equal one, while \(B_T=3\).
Thus \(B_t=3\) at every stage.

For two flow intervals, \(v_0=-192/49\) and the true value is \(-64/17\).
Equation (10) gives
\[
 -576/145\le V_0\le -64/17,
 \qquad\text{interval width }512/2465.
 \tag{12}
\]
The symmetric primal recurrence starts at radius one and reaches the full
radius four after one interval. The odds bound retains a useful interval.
In this particular constant-terminal example, the signed construction with
exact means recovers the exact true value; (12) is not a claim of superiority
to that construction.

For \(T\) intervals let \(a=4^T\). The two endpoints are
\[
 -\frac{36a}{1+9a},\qquad -\frac{4a}{1+a},
 \qquad\text{width }\frac{32a}{(1+9a)(1+a)}.
 \tag{13}
\]
These identities concern a declared finite model, not measured generation
latency, a neural training run, or population confidence.

## 6. Boundary handling and computation

Log odds are infinite at zero and minus four. An implementation must not
silently clip a terminal objective to create interiority. Use the primal
enclosures when a finite transformed bound is unavailable.

There is an equivalent boundary-aware finite-bound statement. For \(B\ge1\)
define \(f\sim_B g\) by
\[
 \Phi_B(g(s))\le f(s)\le\Phi_{1/B}(g(s))
 \quad\text{for every state}.
 \tag{14}
\]
This relation remains meaningful on the closed interval \([-4,0]\).
It requires exact agreement wherever either argument is an endpoint.
The Jensen proof of Section 2 extends to \(x,y\in[0,1]\), and the flow
and maximum preserve the relation. Its composition rule is
\(f\sim_B g,\ g\sim_C h\Rightarrow f\sim_{BC}h\), by monotonicity
and \(\Phi_B\circ\Phi_C=\Phi_{BC}\).
A residual/terminal enclosure satisfying (14) therefore admits the same
multiplicative induction. If no finite \(B\) exists, the transformed method
reports that fact and retains the original primal interval.

Numerical bounds reaching an endpoint require the explicit closed-endpoint
relation, not a 0/0 or infinity/infinity odds quotient. If a justified finite B
is unavailable or exceeds the declared precision/work budget, retain the primal
enclosure and report the transformed bound as unavailable; do not clip values
into the interior.

All of these bounds require the same true transition rows and registered
clocks in the compared operators. Model and encoder errors do not disappear
under a coordinate change. Outward numerical enclosures are required for
floating implementations; near-boundary odds and products can be large.
The operation count and precision/bit complexity must be reported separately.

For critic training, (6) and (8) motivate fitting correctly formed Bellman
residuals in \(\psi\) coordinates, while preserving the original output
objective and evaluating deployed values in its units. They do not prove
that a parameterized network's optimization is well-conditioned, that
finite-sample gradients are unbiased, or that encoder updates are beneficial.
A sampled mean of \(\psi(v)\) is not \(\psi(Pv)\).

## 7. Fixed exact reference

The [immutable source](odds_calibration_reference/odds_calibration_exact.body.js)
and [original result](odds_calibration_reference/RESULT.json) check 648 finite
models, all 10,368 deterministic policies, 4,860 mixture/flow comparisons and
1,620 optimal-operator comparisons. All 1,577,333 exact checks passed.
The source explicitly rejects 972 vector pairs with incompatible endpoints.

Among 22,032 root-state intervals, the odds interval is strictly narrower
than the signed interval in 8,661 cases; the signed interval is narrower
in 12,147 cases. Intersecting both improves the signed interval in 16,356
cases. Thus this fixed grid also exhibits their complementary information.
All 255 separated candidate-versus-policy-zero comparisons have positive
exact differences. Mean intervals were constructed to contain known model
means. These are algebraic results, not sampled calibration coverage,
model-quality success rates or evidence of an encoder training benefit.

The [reference instructions](odds_calibration_reference/README.md) preserve
the Function-body entry format, operation/precision limits and original
one-run identities. The proof was reviewed independently of that execution.
