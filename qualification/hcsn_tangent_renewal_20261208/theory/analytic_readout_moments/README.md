# Analytic dual readouts with exact conditional moments

This construction reduces the work required to evaluate selected analytic observables of a population. It does **not** replace the population's absorption flux by a finite moment closure. The flux still depends on the initial law, refractory history and the memoryful moving-boundary problem.

The bounded zero-drift generator is unchanged: `L f = D f''`, with absorption at `b`, reflection at `L`, reset to `a` after a fixed refractory time `d`. The new running reward is

\[
g(y)=g_0-\gamma\cosh(\kappa(L-y)),\qquad 0<\kappa<\sqrt{r/D}.
\]

For each admitted boundary the value, discounted first-passage risk and repeated-reset count are elementary. Value matching and smooth fit determine the corresponding reset cost `K(b)`, and the same-generator envelope identity remains `dU/dK = -N`. The proof specifies reflection at a fixed lower endpoint for arbitrary policies; the optimal stopping boundary lies above it. Positive reset cost is checked on the declared examples, rather than assumed for every reward parameter.

## What becomes finite, and what remains memoryful

Let `M` be active mass, `F_nu = integral cosh(nu(L-y)) p(t,y) dy`, and `R_r` the exponentially weighted refractory mass. Once the actual boundary `b(t)`, flux `J(t)` and delayed reinjection `J(t-d)` are supplied, four observables obey exact equations:

\[
\begin{aligned}
M'&=-J+J_d,\\
F_\nu'&=D\nu^2 F_\nu-\cosh(\nu(L-b))J+\cosh(\nu(L-a))J_d,\\
R_r'&=rR_r+e^{-rd}J-J_d.
\end{aligned}
\]

The two `F` frequencies are `kappa` and `sqrt(r/D)`. The active Call and first-passage channels, and the full frozen-family repeated-reset count, are algebraic functions of these moments and the current boundary. `cosh` diagonalizes the differential expression and satisfies the upper reflecting condition; it is not an eigenfunction in the full absorbing Markov-generator domain. In particular, the positive coefficient `D nu^2` is not a claim of a positive Markov-semigroup eigenvalue.

These conditional ODEs do not determine `J`. The reference calculation retains a Volterra history with quadratic time-grid work. A changing-boundary frozen-family readout is also not the exact future value under an arbitrary time-varying policy. See [THEORY.md](THEORY.md) for the identities and their scope, and the [finite-closure obstruction](../no_finite_closure/README.md) for the distinction.

## Fixed numerical evidence

[PROTOCOL.json](PROTOCOL.json) was fixed before the first numerical execution. All three static boundaries, four Volterra grids and three independent finite-volume grids are retained. No dataset, classifier or training run was used.

| Check | First recorded result |
|---|---:|
| Declared numerical gates | 13 / 13 passed |
| Independent unknown-boundary BVP, maximum boundary error | `7.519219e-10` |
| Finest finite-volume versus memoryful Volterra/moment active Call, relative trajectory L2 | `8.141092e-5` |
| Same comparison, active first-passage channel | `1.178234e-4` |
| Same comparison, full frozen-family renewal count | `3.383148e-5` |
| Complete validation CPU / wall after imports | `0.462919434 / 0.471356133` seconds |

The moving-boundary experiment ends at `d/2`; it therefore tests known initial-history reinjection, not a newly simulated sequence of multiple reset generations. The later-renewal identities are established analytically. No training speed, memory saving, task accuracy or full-network BP result follows from this receipt.

[RESULTS.json](RESULTS.json) binds all seven complete trajectory records by SHA-256. Each trajectory is a separate semantic experiment record. Its original bytes and producer identities are preserved.

## Arithmetic review and source lineage

Independent review found two implementation-domain defects after the first scientific run: a large finite reward amplitude could overflow a derived coefficient, and an extremely small positive frequency could underflow its square. Current code rejects unrepresentable derived quantities and nonfinite outputs explicitly. It does not claim uniformly accurate arithmetic for every ill-conditioned finite input.

The four original producer files are retained in [initial_source](initial_source/). The original scientific result still identifies those original bytes. Current `verify_moments.py` is unchanged; current `analytic_moments.py` adds arithmetic guards, and current `THEORY.md` clarifies lower reflection, frozen-policy interpretation and the generator domain. The subsequent [DOMAIN_CHECKS.json](DOMAIN_CHECKS.json) contains 14 required rejection cases and 66 ordinary-output comparisons with bitwise equality and maximum difference zero. It contains no repeated BVP, Volterra, density-grid or model-fitting experiment.

[INDEPENDENT_REVIEW.md](INDEPENDENT_REVIEW.md) and its [machine-readable record](INDEPENDENT_REVIEW.json) distinguish mathematical review, inspected evidence and checks that were not independently rerun. [MANIFEST.json](MANIFEST.json) binds the current files, original producer copies and external source dependencies.

## Reproduction

Use a new output path outside the checkout so the retained observations remain unchanged. Inspect each script's command-line interface before running it. The two entry points are `verify_moments.py` for the original fixed scientific protocol and `verify_domain.py` for the later arithmetic-domain correction. Reproducing the original producer exactly requires the four files in `initial_source/` in their original sibling layout, together with the manifest-bound population and reflected-Volterra dependencies. Running the current guarded implementation is a new execution and must receive its own result identity.
