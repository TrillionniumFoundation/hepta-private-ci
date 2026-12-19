# Independent review: fixed-gap derivatives and the optional random STOP kernel

This review uses the fixed-support instantaneous-reset law in
[reset_gap_law.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/08daaebdab960fba807e12c682fa2494bae788ce/experiments/multimodal_output_portfolio/control/renewal/reset_gap_law.py),
Git blob 1025ab7e0a86d3debfec16744fbcaca5a9070d0f.
The regular score envelopes are compared with
[COMPACT_FISHER_ENVELOPE_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/08daaebdab960fba807e12c682fa2494bae788ce/experiments/multimodal_output_portfolio/control/neural/gap_law_fisher/COMPACT_FISHER_ENVELOPE_ZH.md),
blob 80374c311746618651f51b800f58ff17ec0b8046, and the separately derived
negative-state moment extension. No quadrature, random sample, model execution,
training update, or cloud task was used for this review.

The shared-barrier pullback argument is the primary route: it can remove the
singular direction without introducing a new STOP policy. Random STOP is a
separate, optional policy change.

## 1. Coordinates are part of the theorem

Write \(\eta=(v,\mu,\sigma,b,t)\), \(g=b-v>0\), \(q=\sigma^2t>0\),
\(m=\mu t\), and \(U=b-V>0\). Every derivative below fixes count \(N\),
gap \(U\), and the preceding count/gap history. This is the common dominating
measure used by the source law.

This Fisher matrix belongs to that reference-coordinate law. A
parameter-dependent change from U to the physical endpoint V is not a
parameter-independent statistical transformation. It must not be used to claim
the same Fisher or a TV bound for physical output distributions.

For a physical payoff \(\widetilde R_\theta(N,V)\), use
\(R_\theta(N,U)=\widetilde R_\theta(N,b_\theta-U)\), including

\[
 \nabla_\theta R_\theta
 =(\nabla_\theta\widetilde R_\theta)_{N,V}
  +\partial_V\widetilde R_\theta\,\nabla_\theta b_\theta.
\]

Further decoder/state paths contribute their own derivatives. Discontinuous
semantic indicators do not automatically satisfy a uniform Lipschitz payoff
contract.

## 2. The zero-count score and its sharp singular order

For \(N=0\), \(z=g-u-m\), \(k=2gu/q\), and
\(f(k)=k/(e^k-1)\in(0,1]\). The source gives

\[
 p_0(u)=\phi_q(z)(1-e^{-k}),\qquad
 S_v=z/q-f(k)/g,\qquad S_b=-S_v.
\]

These derivatives are correct at fixed u. At fixed physical V, instead,

\[
 S_b^{\,\mathrm{fixed}\ V}
 =S_b^{\,\mathrm{fixed}\ U}+\partial_u\log p_0
 =f(k)(1/g+1/u).
\]

The latter has an infinite second moment from u approaching zero. It is
explicitly a diagnostic in the frozen source, not the score used by this proof.

Let \(\phi,\Phi\) be the standard normal density and CDF. Define

\[
 C_0=\frac2q\int_0^\infty u\phi_q(-u-m)\,du
 =\frac2q\{\sqrt q\,\phi(m/\sqrt q)-m\Phi(-m/\sqrt q)\}>0.
\]

At fixed b, mu, sigma and t, \(p_0(u)/g\) tends to
\((2u/q)\phi_q(-u-m)\). Also \(gS_v\to-1\) and \(gS_b\to1\).
Gaussian domination by polynomial envelopes justifies integration. The remaining
score coordinates have no g-inverse term. Consequently, with
\(h=(-1,0,0,1,0)^\top\),

\[
 g I_{\rm reset}(\eta)\longrightarrow C_0hh^\top,\qquad
 g\,\mathrm{tr}\,I_{\rm reset}(\eta)\longrightarrow2C_0.
\]

Thus the 1/g order is real and rank one. It is not a 1/g-squared integrated
Fisher divergence: the zero-count event itself has probability of order g.

For a global upper bound, assume the previously declared bounds on
b, sigma, t and drift, put \(q_{\min}>0\),
\(A\ge\sigma_{\max}\sqrt{t_{\max}}\), and
\(K=\mu_{\max}t_{\max}+4A/5\). Since \(1-e^{-k}\le k\),

\[
 P(N=0)\le\frac{2g}{q_{\min}}(g+K).
\]

The factor 4/5 is a conservative upper bound for the standard normal absolute
first moment. Using \((a-b)^2\le2a^2+2b^2\) gives a zero-count v/b trace bound

\[
 \frac{12}{q_{\min}}+\frac{8K}{q_{\min}g}.
\]

## 3. Positive counts do not introduce another gap pole

For \(n\ge1,u<b\), the source image argument is
\(k=2(nb+g)u/q\). Hence

\[
 |\partial_v\log k|=\frac1{nb+g}\le\frac1{b_{\min}},\qquad
 \partial_b\log k=\frac{n+1}{nb+g}\le\frac2{b_{\min}}.
\]

For \(n\ge1,u>b\), write \(d=(n-1)b+g\), \(w=u-b\),
\(k=2b(u+d)/q\), and \(c=2dw/q\). Now
\(u+d>nb\), so the same bounds follow from

\[
 \partial_v\log k=-1/(u+d),\qquad
 \partial_b\log k=1/b+n/(u+d).
\]

The derivatives of c are \(-2w/q\) in v and \(2(nw-d)/q\) in b.
They have polynomial Brownian/state envelopes rather than a 1/g denominator.
The sigma/time image terms are -2/sigma and -1/t. The measure-zero interface
u=b remains subject to the source API's derivative rejection.

## 4. Full-Jacobian pullback removes the pole in the shared-barrier model

There is an exact decomposition

\[
 S=R+{\bf1}_{N=0}\frac{f(k)}g h.
\]

In the zero-count branch, \(R_v=z/q\) and \(R_b=-z/q\); in positive-count
branches, R is the original score. Let \(B_R(|v|)\) be the regular second-moment
envelope with v-image bound \(1/b_{\min}\), b-image bound \(2/b_{\min}\),
the unchanged sigma/time envelopes and exact drift second moment. The
conservative extra \(2/q_{\min}\) for the zero-count regular v/b pair is valid.

For the full predictable history Jacobian \(J=\partial\eta/\partial\theta\),
write \(Jg=J^\top h\). Using a Frobenius norm for J gives

\[
 E\|J^\top S\|^2
 \le 2B_R(|v|)\|J\|_F^2+
 \frac4{q_{\min}}\left(1+\frac K g\right)\|Jg\|^2.
\]

If \(Jg=0\), cancel the singular term before applying any norm inequality:

\[
 E\|J^\top S\|^2\le B_R(|v|)\|J\|_F^2.
\]

For a barrier shared as the same parameter/history function across steps and
the exact reset update \(v_{k+1}=b_\theta-U_{k+1}\),

\[
 g_{k+1}=b_\theta-v_{k+1}=U_{k+1},\qquad Jg_{k+1}=0
\]

when the common gap history is held fixed. Equality of two barrier values at a
single parameter point is insufficient; their parameterized identities must
agree in the neighborhood. An intervening voltage/encoder update, a changing
barrier, a different cell, or a different Core reset rule needs a new Jacobian.

For the initial gap, one sufficient condition is
\(E[\|Jg_0\|^2/g_0]<\infty\). A useful parameterization is
\(g_0=s_g\log(1+e^{h_\theta})\), with fixed positive physical scale \(s_g\).
Because \(1-e^{-x}\le\min(x,1)\) for \(x>0\),

\[
 \|Jg_0\|^2/g_0\le s_g\|Jh_\theta\|^2,\qquad
 \|Jg_0\|^2\le s_g^2\|Jh_\theta\|^2.
\]

This does not supply the remaining moment of \(B_R(|v|)\|J\|_F^2\).
The shared-barrier construction is a property of the declared instantaneous
reset model, not an established property of every existing Hepta Core update.

## 5. Optional random STOP: exact information identity and constants

For fixed \(\delta_0>0\) and p, let
\(\pi(g)=g^p/(\delta_0^p+g^p)\) be the probability of CONTINUE. Conditional on
CONTINUE, draw one reset transition. STOP is a single reference-space tag.
Conditional reset scores must have mean zero for the cross term to vanish.

For g>0, the joint pulled-back Fisher trace is exactly

\[
 \frac{\pi'(g)^2}{\pi(g)(1-\pi(g))}\|Jg\|^2
 +\pi(g)\operatorname{tr}(J^\top I_{\rm reset}J).
\]

The scalar gate information is

\[
 I_{\rm gate}(g)=\frac{p^2}{\delta_0^2}
 \frac{x^{p-2}}{(1+x^p)^2},\qquad x=g/\delta_0.
\]

For p>1,
\(\sup\pi(g)/g=(p-1)^{(p-1)/p}/(p\delta_0)\).
For p>2,
\[
 \sup I_{\rm gate}
 =\frac{(p+2)^2}{4\delta_0^2}
 \left(\frac{p-2}{p+2}\right)^{(p-2)/p}.
\]

In particular, for p=3 the maxima occur at
\(g=\delta_0 2^{1/3}\) and \(g=\delta_0/5^{1/3}\), respectively:

\[
 \sup\pi/g=\frac{2^{2/3}}{3\delta_0},\qquad
 \sup I_{\rm gate}=\frac{25}{4\,5^{1/3}\delta_0^2}.
\]

For physical (v,b) coordinates, \(\|h\|^2=2\), so the gate trace bound is twice
the scalar one. If \(\operatorname{tr}I_{\rm reset}\le B_{\rm reg}(|v|)+C/g\),
the corresponding physical trace bounds are

\[
 p=2:\quad B_{\rm reg}+C/(2\delta_0)+8/\delta_0^2,
\]
\[
 p=3:\quad B_{\rm reg}
 +C\,2^{2/3}/(3\delta_0)+25/(2\,5^{1/3}\delta_0^2).
\]

These are conditional bounds; negative-state and Jacobian moments remain needed.

## 6. Why p=2 fails score-form DQM at the boundary

Extend the kernel at g=0 by a certain STOP. With a common dominating measure
consisting of the STOP atom plus the tagged reset measure,

\[
 \|\sqrt{q_g}-\sqrt{q_0}\|_2^2
 =2(1-\sqrt{1-\pi(g)})\sim\pi(g).
\]

For p>1, the derivative of the STOP square root forces a zero score on the
support of \(Q_0\). At p=2, the remaining mass divided by g-squared tends to
\(\delta_0^{-2}\), not zero. Therefore the usual score-representable DQM
condition fails with g as a freely varying first-order local parameter, although
interior Fisher stays bounded. A one-sided square-root
derivative outside the support of \(Q_0\) is not a \(Q_0\)-score representation.

For p>2, the displayed distance is o(g-squared), proving zero-score DQM of this
tagged gate/reset kernel directly. No limiting conditional reset distribution
is needed. Pullback to theta needs a locally Lipschitz gap map (or an equivalent
rate condition); an unbounded Jacobian cannot simply be omitted. More generally,
the zero-score boundary criterion is \(\pi(g_\theta)=o(\|\Delta\theta\|^2)\).
Thus p=2 can become DQM after a flatter pullback with
\(g_\theta=o(\|\Delta\theta\|)\); its failure in the direct g parameter is not a
failure for every reparameterization. If negative gaps are admitted in a parameter
neighborhood, declaring certain STOP there is an additional model extension,
not an invocation of the reset source outside its valid domain.

If STOP additionally runs a stochastic decoder, include that decoder's law and
Fisher. Zero-score DQM of the tag/reset component is not zero information for
every final-output mechanism. Any theta-dependent delta0 or other policy
parameters also require their own derivatives.

## 7. Path, payoff and budget conditions

Conditional scores are martingale differences only with predictable parameters,
valid differentiation and finite score moments. In a bounded-horizon path,
count each active joint gate/reset score once. Shared-barrier \(Jg=0\) removes
a conditional gate derivative at later steps, but earlier transition scores
still differentiate the distribution of the gap history and hence the marginal
STOP probability. It does not remove that history dependence.

Fisher control alone is insufficient for a CE-gradient variance statement.
The payoff and critic path derivatives must be controlled, and the exponential
weights and partition denominator need integrability/lower bounds. A bounded
payoff range with bounded risk aversion is one sufficient route. Critic/model/
control approximation errors remain separate.

A hard affordability mask must be the same parameter-independent function of
the common history throughout the differentiation neighborhood, or its boundary
effects need a separate proof. Merely being locally unchanged for almost every
individual sample is insufficient (the threshold indicator \(1_{\{X<\theta\}}\)
is a counterexample). Reserve mandatory emission/decoder work and every charged
query before CONTINUE; expected cost alone is not a pathwise budget guarantee.

Random STOP changes the transition/policy family and can change expected quality,
CE value, optimal policies and work. None of these identities proves preservation
of the original value or a quality improvement. The fixed-barrier pullback route
does not require that policy change, but still needs its model, payoff, Jacobian
and budget contracts to be matched by an implementation.
