# Independent rollover-boundary qualification

This adds an independent integral reference for the original He--Xiong
endogenous boundary. It tests the existing R11 implementation, including its
internal zero-liquidity limit. It does not change any frozen financial kernel
or expand its public input contract.

For very small positive discount rates, use the separate
[`cashflow_oracle.py`](cashflow_oracle.py) v2 reference. It removes the `c/q`
cancellation, declares a finite numerical profile and rejects unresolved
error budgets. [RESULTS.cashflow_v2.local.json](RESULTS.cashflow_v2.local.json)
records 413 profiles checked against independent 120/180-digit evaluation,
including four rates down to `1e-16` and eight low-rate edge cases. The largest
scaled error was `6.4701e-16`; two locally inadmissible profiles were rejected
by both implementations. Exact zero rate and zero payout remain outside the
API. The frozen v1 code and its Colab reproduction remain unchanged; their
standard-profile results below do not qualify v1 at arbitrary small rates.
See [the derivation and limits](../../../research/hcsn_rollover_review_20261228/MATHEMATICS_ZH.md).

```sh
python3 tools/hcsn/rollover_oracle_20261228/qualify_cashflow.py --samples 400
```

## Result

`RESULTS.local.json` records the actual run, source digests, environment, all
limiting cases and the two jointly rejected parameter profiles. The seed is
28122026. The 400 generated profiles plus the baseline give 401 cases: 399
locally admissible candidates and two rejected by both implementations. The
largest scaled boundary discrepancy is 4.261e-13. Six liquidity values
`0, 1e-16, 1e-12, 1e-8, 1e-4, 0.01` each receive all nine parameter derivative
checks. The largest scaled derivative discrepancy is 4.906e-10; halving the
finite-difference step changes a derivative by at most 6.006e-10 in the same
scaling. These results support the existing divided-difference implementation;
they do not reveal an existing boundary defect in the tested cases.

The baseline zero-liquidity boundary is 65.04840293603542. This is an internal
numerical qualification: R11's public `evaluate` still rejects liquidity below
1e-4. R20/R22 use their own narrower profiles. The distinction is recorded in
each limiting-case result, rather than implying zero liquidity is production
supported. No neural task, GPU speedup or foundation-model comparison is
measured here.

## Derivation of the independent reference

The source is He and Xiong, *Rollover Risk and Credit Risk*, Journal of Finance
67(2), 391--430 (2012), DOI
[10.1111/j.1540-6261.2012.01721.x](https://doi.org/10.1111/j.1540-6261.2012.01721.x).
The [author-hosted final article](https://www.princeton.edu/~wxiong/papers/rollover.pdf)
contains debt in Eq. (8), the boundary in Eq. (12), and equity in Eq. (A7).
The following is an independent Green-function rederivation of its boundary,
not a claim of a new financial solution.

Let x=log(V/b), D=sigma²/2, mu=r-delta-D, q=r+liquidity,
c=C/m, p=P/m and K=(1-tax)C. The positive roots are

\[
\eta=\frac{\sqrt{\mu^2+4Dr}-\mu}{2D}>1,\qquad
\gamma=\frac{\sqrt{\mu^2+4Dr}+\mu}{2D}>0.
\]

For the first hit of zero by x+mu t+sigma W_t, write
F_m(x)=Pr(tau<=m) and G_q,m(x)=E[exp(-q tau);tau<=m]. The debt formula is

\[
d(be^x,m;b)=\frac cq+e^{-qm}\left(p-\frac cq\right)(1-F_m(x))
 +\left(\frac{\alpha b}{m}-\frac cq\right)G_{q,m}(x).
\]

For any candidate b, the killed equity resolvent has source
g_b(x)=delta b exp(x)-K+d(be^x,m;b)-p. Its equation is
D E''+mu E'-rE=-g_b, with E(0)=0 and the linearly growing asset-value
condition at infinity. The half-line Green function gives

\[
E_x(0;b)=\frac1D\int_0^\infty e^{-\eta x}g_b(x)\,dx.
\]

Thus smooth pasting reduces to a single affine equation in b. Define

\[
I_F=\int_0^\infty e^{-\eta x}F_m(x)\,dx,\qquad
I_G=\int_0^\infty e^{-\eta x}G_{q,m}(x)\,dx.
\]

Then the unique candidate of this equation is

\[
b=\frac{[K+(p-c/q)(1-e^{-qm})]/\eta
 +(p-c/q)e^{-qm}I_F+(c/q)I_G}
 {\delta/(\eta-1)+(\alpha/m)I_G}.
\]

The denominator is positive on the stated positive-rate domain. To avoid
cancellation when eta is close to one, evaluation uses the exact identity
delta/(eta-1)=D(gamma+1). Quadrature uses y=eta x and splits near the
first-passage transition so that short maturities are resolved. First-passage
tails use `log_ndtr`; the implementation never divides by z-zq.

This representation independently evaluates the same candidate as Eq. (12).
Local admissibility also requires b>0 and g_b(0)<0. Those tests are included.
They are not a proof of the global obstacle inequality or global optimal
stopping over arbitrary parameter choices. QUADPACK's estimated errors are
propagated through the rational expression, but are not interval enclosures.

## What was already handled

R11 `FullHX.B` already integrates the numerator derivative near the removable
divided-difference singularity. R20/R22 use that integral representation
throughout their profiles. Replacing them by a literal denominator or a
constant limiting branch would discard stability or parameter sensitivities.
The new oracle does neither. It verifies the existing implementation through a
different integral identity and retains the original sources unchanged.

At zero liquidity, the original B(-zq) expression has a removable 0/0. For
s=sigma sqrt(m), its value is s phi(zs)-z s² Phi(-zs). Returning this constant
through a nonzero liquidity interval would lose derivatives. The qualification
checks the actual executed R11 dual derivative, with one-sided fourth-order
finite differences for liquidity at zero and two independent step sizes.

The repository's `boundary_channels_20261221/DERIVATION.md` already correctly
distinguishes smooth-pasted equity from first-passage risk. Equity satisfies
E(b)=E_V(b)=0. Risk generally has a nonzero right derivative at x=0; extending
it as the absorbing value one below zero is not C1. A static b by itself also
does not encode time-varying inputs. Neural dynamics must use the state margin,
context-dependent parameters, boundary motion, or an added renewal mechanism.
This qualification does not convert the financial liquidation model into a
regenerative neuron.

## Reproduce

From the repository root, with Python, NumPy and SciPy installed:

```bash
python tools/hcsn/rollover_oracle_20261228/qualify.py --samples 400 --output /tmp/hcsn_rollover_result.json
```

The script exits nonzero if any numerical qualification fails, an admissibility
decision differs, or integration is unresolved. JSON rejects NaN rather than
serializing it as a successful result. Rejections remain in the report.
`--kernel` accepts the exact frozen reference file for isolated execution.
Every result identifies the digests of the oracle, qualification script and
reference kernel. The default run uses CPU numerical work; a Colab host does
not turn it into a GPU benchmark.

The original task's wider architecture questions still need separate evidence:
event/reset derivatives, stable coupled-neuron dynamics, useful multimodal
representations, localized-edit generalization, and native HIA execution.
This module closes an independent boundary-reference gap only.
