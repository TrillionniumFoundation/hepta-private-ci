# Independent numerical review of the first-passage stabilization

## Outcome and scope

**The final stabilization passes this narrowly scoped independent review.** The
review used 110-decimal-digit `mpmath` evaluation and `mp.diff`, direct numerical
integration of Mills-ratio identities, and fixed deterministic counterexamples.
It did not use Monte Carlo or fit a model. The review did not alter the kernel,
tests, or validation implementation.

The accepted source snapshot is `first_passage.py` SHA-256
`8a4299f462d5b85cc5cd0ce4c04e9d3726428d8b17d598f49a68d1619a6aff91`.
The script checked that this hash stayed unchanged during its run.
`precision_review_evidence_v2.json` records all 18 first-passage cases, 17
discounted cases, and 14 Mills-ratio cases as passing the original tolerances.
Five additional deterministic discount-contact probes are recorded separately
in `precision_review_contact.json`; their maximum absolute probability error
against the high-precision result was `3.110447563289798e-17`.

This is a pointwise binary64 regression review, together with a real-arithmetic
bound on one asymptotic series. It is not a proof of binary64 accuracy on all
finite inputs, a certification of a parameter box, or evidence of training,
architecture, latency, GPU, or energy advantages. Large relative error is
unavoidable at an exact zero of a derivative; the stated mixed derivative
tolerance is the applicable criterion there.

## Independently checked identities

Let

\[
 s=\sigma\sqrt t,\quad
 d_1={-x-\mu t\over s},\quad
 d_2={-x+\mu t\over s},\quad
 C=\phi(d_1),\quad
 R=e^{-2\mu x/\sigma^2}\Phi(d_2).
\]

The first-passage CDF is \(F=\Phi(d_1)+R\). For \(y=-d_2>0\), define
\(M(y)=\Phi(-y)/\phi(y)\), \(H(y)=1-yM(y)\), and \(A=x/s\).
The Gaussian identity gives \(R=C M(y)\). Direct differentiation and algebra
give the formulas used by the repaired tail branch:

\[
 F_x=-{2C\over s}[H+A M],\qquad
 F_\sigma={2xC\over\sigma^2\sqrt t}[H-d_1M],
\]

\[
 F_\mu=-{2xR\over\sigma^2},\qquad
 F_t={xC\over\sigma t^{3/2}}.
\]

Thus the distance derivative stays nonpositive without subtracting large
nearly equal terms. The sigma derivative can change sign; its signed log-sum
is mathematically necessary. For the other branch, \(d_2\geq0\) implies
\(\mu>0\), so the positive sums and `log(mu)` used there are valid. The
review checked both sides of this branch, both sides of the Mills switch, and
the neighborhood of a sigma-derivative zero.

Computing each signed derivative from its own log magnitude, instead of first
forming a rounded probability and multiplying it by a log derivative, also
correctly recovers representable derivatives when the probability underflows.
No probability clipping was introduced.

## Bound for the 21-term Mills remainder

The independent integral representations used in the precision script are

\[
 M(y)={1\over y}\int_0^\infty e^{-u-u^2/(2y^2)}\,du,
 \qquad
 H(y)={1\over y^2}\int_0^\infty u e^{-u-u^2/(2y^2)}\,du.
\]

Taylor's theorem for \(e^{-z}\), integrated against \(u e^{-u}\), gives

\[
 H(y)=\sum_{n=0}^{20}{(-1)^n(2n+1)!!\over y^{2n+2}}+r_{21}(y),
 \qquad -{43!!\over y^{44}}\leq r_{21}(y)\leq0.
\]

This is a remainder inequality, not an assumption that the asymptotic series
converges. At the implemented switch \(y=16\), the absolute truncation bound
is `5.886994274575085e-27`. Since
\(H(y)\geq y^{-2}-3y^{-4}>0\) for \(y\geq16\), the relative bound at the
switch is `1.5249409358836078e-24` and decreases thereafter. These bounds
exclude floating-point rounding, `erfcx` implementation error, and subsequent
arithmetic in the CDF or Jacobian.

Direct 110-digit integration at 14 values, including the switch and its two
adjacent binary64 numbers, gave maximum observed relative errors
`3.8705524233888194e-14` for H and `1.1828413230445027e-14` for M. Values up to
`y=1e150` check the logarithmic representation; this finite list does not prove
a uniform floating-point bound.

## Discounted law and the contact correction

For \(q\geq0\) and \(\nu=\sqrt{\mu^2+2q\sigma^2}\), completing the square
in the first-hit density yields

\[
 G_q(x,\mu,\sigma,t)
 =e^{-x(\mu+\nu)/\sigma^2}F(x,-\nu,\sigma,t).
\]

When \(\mu<0\), the exponent rate is correctly rationalized as
\((\mu+\nu)/\sigma^2=2q/(\nu-\mu)\). This fixes cancellation in the
prefactor. It is not sufficient by itself near deterministic contact:
rounding \(\nu\) to \(|\mu|\) before forming standardized distances can
discard an \(O(\sigma^2)\) drift increment whose CDF effect is
\(O(\sigma)\).

The final implementation retains the scaled increment

\[
 \xi={(\nu-|\mu|)\sqrt t\over\sigma}
 ={2q\sigma\sqrt t\over\nu+|\mu|},
\]

and forms

\[
 z={|\mu|t-x\over\sigma\sqrt t}+\xi,\qquad
 y={|\mu|t+x\over\sigma\sqrt t}+\xi,
\]

so the tilted CDF is \(\Phi(z)+\phi(z)M(y)\), with \(y>0\).
The case \(q=0\) sets the increment to zero without dividing by zero at
\(\mu=0\). These formulas agree algebraically with the original discounted
law, and independently evaluated high-precision values verify the repaired
contact behavior.

## Preserved failures and repaired values

The original kernel SHA-256 was
`a4b70818cb7bbd4a7cbe7997b638d3846311565893acd04644017aa68de5b4dd`.
The snapshot with only complex-input rejection fixed was
`5f56cad88ea10761f97d9690ae8de460f9fa725acb8a9fd514c068cc3920bcc6`.
The broader original review and its snapshots remain under the sibling
`audit_source` directory; the precision evidence also embeds the original
hashes and selected old observations.

| Function and input | Original failure | Repaired binary64 result | 110-digit reference rounded to binary64 |
|---|---:|---:|---:|
| F(1, -1, 1.0423174293933057e-12, 1) | 1.5 | 0.500000000000208 | 0.500000000000208 |
| F_sigma(1, -1, 1e-5, 1) | 2117.241858482361 | 0.19947114018575582 | 0.199471140185756 |
| F_mu(1, -1, 1e-9, 1) | approximately -1.323e-93 | -398942280.4014305 | -398942280.40143263 |
| G(1, -1, 1e-9, 2; q=1) | 1.0 | 0.36787944117144233 | 0.36787944117144233 |

At `(x, mu, sigma, t)=(4e-99, 0, 1e-100, 1)`, the true probability is below
binary64 range, but the first three value derivatives are representable. The
repaired result recovers approximately `[-2.926540501676204e-248,
-2.9247148327320046e-248, 1.1706162006706079e-246]`; the original computation
returned zero for these entries. The review explicitly checks both nonzero
recovery and relative accuracy, so a small absolute tolerance cannot hide
this failure.

The first stabilization, SHA-256
`05394aa920ea268757c25782da2374d420706613997320ae0e0a2a322445bd53`, passed all
first-passage and Mills checks but still failed two discount-contact cases.
Its failed `precision_review_evidence.json` is preserved unchanged. For
`G(1,-1,1e-9,1; q=1)`, it returned `0.1839397206591025`, while the reference
was `0.18393972080586515`, an error of `1.4676265758239992e-10`. At the
additional sigma `1e-8` contact probe, its error reached approximately
`1.4676266071655569e-9`. The final contact correction removes this diagnosed
source of error without widening a tolerance.

## Reproduction and evidence

Run from this directory, choosing a new output filename:

```sh
python precision_review.py --output precision_review_evidence_new.json
```

The script refuses to overwrite an existing file. It computes CDF and log-CDF
derivatives with `mp.diff` on an independent two-Gaussian formula; it does not
differentiate the repaired signed-log implementation. Its tolerances are:

- CDF absolute error: `3e-13`; log-CDF absolute error: `2e-11`.
- Each value or log-CDF derivative: `5e-12 * abs(reference) + 3e-13`.
- The three representable rare-event derivatives must also be nonzero with
  relative error below `5e-12`.
- Discounted value absolute error: `3e-13`; log error: `2e-11`.
- Mills relative error: below `2e-12`.

The final run's maximum CDF absolute error was `1.1102230246251565e-16`, and
maximum log-CDF absolute error was `1.1368683772161603e-13`. Maximum discount
value and log errors were `1.1102230246251565e-16` and
`4.440892098500626e-16`, respectively. Values and errors are recorded for
every case, including large-magnitude derivatives that require a relative
criterion.

| Artifact | SHA-256 |
|---|---|
| `precision_review.py` | `3aa0a44303e4accd0c87d4ad5cd46f7f4323aa1360d8e1d63637bd8a225f8137` |
| `precision_review_evidence.json` (preserved failed run) | `6c825fc18fff7261d6f4647189805d31a1fc77e058c054f37d99dd54ddf72be4` |
| `precision_review_evidence_v2.json` (final passing run) | `9f430de2c93e6523f4ad89bf6729d84867ff162b8469ccc5de9bb07dc9cb5240` |
| `precision_review_contact.json` (five final contact probes) | `831967fe1b5b3630987b0304021c6e2f82ac05c3ce88a16e4333ca9edaab0149` |

These artifacts close the specific deterministic counterexamples described
above. Prior sampling, holdout-isolation, allocation-budget, and exact-ratio
checks were separate work and were not rerun or enlarged for this review.
