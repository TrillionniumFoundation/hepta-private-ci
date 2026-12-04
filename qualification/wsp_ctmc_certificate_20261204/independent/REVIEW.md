# Independent review and actual arithmetic audit

The finite-matrix uniformization certificate passes independent verification.
All **13,068 entries across twelve 33-by-33 tables** contain a separately
constructed outward interval for the same exact corrected generator. The
independent run took 7.040656 s (7.105071 s including supervision), imported
none of the producer code, and performed no model call or training update.

## Independent construction

The producer uses 512 fractional bits and a long Poisson series at the original
time. This audit uses 384 bits, time divided by 1024, an alternating exponential
series and ten interval matrix squarings. At the reduced argument `z<=1/4`,
the Taylor magnitudes decrease. The even partial sum through power 128 bounds
`exp(-z)` above and the next odd partial sum bounds it below. All sums are exact
Fraction operations before outward quantization. The Poisson sum includes
powers 0 through 128, and the first omitted term divided by
`1-z/130` bounds its nonnegative remaining tail. Exact stochasticity bounds
every entry of every transition power by one. Positive matrix multiplication
with floor/ceiling preserves enclosure; ten squarings restore the original time.

Each resulting 384-bit interval, scaled exactly to the producer's 512-bit
units, is contained in its corresponding producer interval. This is not a
comparison to a rounded point from SciPy or mpmath. The independently decoded
generator and table F64 words also reproduce every reported entry error,
row-L1 error, diagonal perturbation and normalized-kernel error fraction.

## Mathematical points checked

The producer's reciprocal positive-Taylor bound for `exp(-x)` is valid. Its
Poisson remainder begins at `k+1`; the maximum successive tail ratio is
`x/(k+2)`, so the implemented geometric majorant has the correct index and
direction. Sparse multiplication retains every positive generator support
entry and advances `P^k` in the correct row-stochastic orientation.

Correcting the stored diagonal gives an exact conservative generator `G*`.
For diagonal perturbation `D=G-G*`, `||D||_infinity=delta`, stochasticity gives
`||exp(tG*)||_infinity=1`; variation of constants and Gronwall imply
`||exp(tG)-exp(tG*)||_infinity <= exp(t delta)-1`.
For `0<=t delta<1`, the geometric-series bound `t delta/(1-t delta)` is valid.

Every actual stored transition row is strictly positive in total mass. Direct
exact normalization verifies
`sum_j |T_ij/s_i-T_ij| = |1-s_i|` with `s_i=sum_j T_ij>0`.
The normalized-kernel error is relative to `exp(tG*)`, not an assertion that
the represented original diagonal is exactly conservative.

With a fixed policy on a common history domain, identical initial latent and
observation laws, and at most six transition uses, per-step row-L1 error
`epsilon` gives trajectory TV at most `6 epsilon/2`. Multiplication by the
actual path payoff span bounds root-value error; two root values bound policy
gain. It does not bound rare-history posteriors uniformly or transfer a full
counterfactual-state guard without additional work.

## Original fee-cap defect: retained and precisely located

The original transfer calculation uses exact decimal `24/100` as the maximum
per-step represented fee. The complete 853 recorded native branches contain
the strictly larger F64 word

`4323455642275677 / 18014398509481984`.

Its excess over `6/25` is exactly `21 / 450359962737049600`. Thus the original
transfer-bound arithmetic matches its formula, but its exact fee-cap premise
is false. This does not invalidate any exponential/transition interval. The
original source, plan and report were left unchanged.

All 853 fees are nonnegative and no greater than exact `1/4`. With that
conservative cap, the path span is `2+6/4=7/2`, and the corrected gain-transfer
bound is **3.4016305397455153e-12**. Its exact rational value and the tighter
bound using the actual largest fee word are retained in RESULT.json. The
parent is issuing the correction as a separate arithmetic successor, without
recomputing or overwriting the original matrix certificate.

## Source and scientific scope

The audited checkpoint is d64fe724e54a73aed5ae4bb638e8b2f0ffd2168668016b038cfd57d5b72b8f0c,
the frozen derived research baseline. The recovered original training endpoint
608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937 differs in 147 Q words.
Neither this audit nor the original matrix certificate proves agreement with
the separate recovered synthetic truth law, the physical constructor or a
continuous diffusion limit. No market-law or production-admission claim is made.

The sealed independent plan is
`6de566b057f2e4dba30b4b609db113e28de4090d403f3ee2f3c1f3132a6f01d8`.
All seven original inputs are pinned by path, size and SHA-256 in PLAN.json;
they were read in place and verified unchanged. The independent source and
execution receipts are retained alongside the result.
