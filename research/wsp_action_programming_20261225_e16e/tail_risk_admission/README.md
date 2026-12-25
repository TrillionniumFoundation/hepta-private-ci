# Population CVaR gate design and exposed-pilot planning — sealed v1

**Completed once, exit0.** This is a mathematical gate design plus resource planning from already exposed fresh2 PMFs. It establishes neither current population qualification nor a probability that a future experiment will pass. No future samples were authorized or launched.

The executable run used **7.183880 CPU seconds** and **7.159140064 wall seconds**, within the unchanged60-CPU/120-wall envelope. `run1/RESULT.public.json` contains the complete aggregate results; `ALLOWLIST.public.json` names the exact two planning candidates. `V1_SEAL.public.json` binds the completed source, documentation and aggregate artifacts. Version1 remains unchanged while any later support-bound refinement is developed separately.

## What the design closes

For a fixed cohort and law, define `F_pi(eta)=eta+20 E[(loss-eta)+]`, where the expectation includes the world distribution and its complete conditional trajectory PMF. Loss lies in[-1,3]. CVaR95 is the minimum of this function.

For every candidate/law/cohort, its eta is selected from the exposed pilot's exact pooled95th percentile and then fixed for future data. The parent uses a complete grid. Rounding a parent minimizer upward raises F by at most h, while the candidate's fixed-eta F upper-bounds candidate CVaR. Therefore

\[
CVaR_p-CVaR_c\ge
\min_{\eta\in G_h}E\!\left[F_p(W,\eta)-F_c(W,\eta_c)\right]-h.
\]

Each saved full PMF supplies one conditional expectation observation per world. PMF atoms do not become independent samples, and average per-world CVaR is not the target mixture CVaR. `DESIGN.md` supplies the full proof, support widths, family accounting and sampling assumptions.

Using one fixed parent eta as a lower risk bound is invalid. The exact synthetic counterexample has parent loss0 and candidate loss1/2: the true improvement is−1/2, while parent eta1 and candidate eta1/2 produce the misleading fixed-threshold difference+1/2. Increasing sample size cannot repair that sign error.

The h correction is valid. The sharp worst-case error for the *minimum over the full grid* is19h/20; this is proved and attained in the tests. The main calculation keeps the predeclared h correction and does not use that refinement to rescue outcomes.

## Balanced pooled data and simultaneous allocation

The existing pilot has256 IID-domain and256 OOD-domain worlds. The prospective design keeps fixed equal allocation and uses the average expectation of independent, potentially nonidentically distributed observations. It does not call the pooled sample iid.

The primary source is [Maurer–Pontil2009, Theorem11](https://arxiv.org/html/0907.3740v1), statement at lines222–224 and proof at226–235. The theorem permits independent variables without an identical-distribution requirement. Reflected and rescaled to width B, the lower bound is

\[
L=\bar X-\sqrt{2s^2\ell/n}-7B\ell/[3(n-1)].
\]

Both grids were declared before this numerical run: h=1/256 and h=1/1024. They are nested, giving4,097 distinct risk coordinates per group. With3 cohorts,2 candidates,2 laws,2 parents and two mean/calls coordinates, the joint family has **98,376 coordinates**. Alpha is1/20, per-coordinate failure is1/1,967,520, and the exact positive exponential-series check validates the logarithm upper bound76/5.

For the risk pair, the width used is `20*(6-parent_eta-candidate_eta)`, derived from the declared global support rather than observed pilot extrema. Mean and calls widths are8 and12. Domain comparisons use N/2 observations; pooled comparisons use N. Overlap between cohorts and policies needs no additional independence assumption for the union bound.

The risk lower bound is the minimum of the coordinate lower bounds minus h. Both grids share the simultaneous event, so taking the larger of their resulting risk lower bounds is allowed. The derived J lower bound is `Lmean+Lrisk/4+Lcalls/100`; it consumes no additional error budget.

## Pilot-only numerical planning

The table asks what fixed even total N would satisfy the bounds **if the assumed pilot effects and sample variances persisted**. Mean/calls effects are reduced directly in the sensitivity rows. Risk effects are reduced by a common shift of the coordinate means while retaining candidate-threshold slack and grid correction. Future effects and variances can differ; these are numerical planning counts, not achieved confidence or guaranteed power.

| Assumed effect | N with h=1/256 | N with h=1/1024 | Old15-label CPU extrapolation, coarse / fine |
| --- | ---: | ---: | ---: |
| Pilot effect | 375,110 | **312,230** | 70.83 / **58.96 hours** |
| Half pilot effect | 1,061,558 | 679,212 | 200.44 /128.25 hours |
| Quarter pilot effect | 8,851,894 | 1,607,316 | 1,671.43 /303.50 hours |

Both grids are already included in the common98,376-coordinate allocation. Allowing either of those two predeclared grids gives the fine-grid count in these data. No other grid was tried. All24 candidate/law/parent/cohort groups have positive asymptotic pilot margins at both grids in these three scenarios; a separate exact synthetic case verifies the required “coarse grid cannot qualify” branch without adaptive refinement.

The binding group throughout is **IID / independent law / teacher_occupancy_direct__budget_bias / zero159 parent**. Its pilot CVaR difference is approximately0.01856650753. The full-effect minimum coordinate margin after the h correction is0.01469734477 on the coarse grid and0.01759542383 on the fine grid. The respective binding parent etas are1.1796875 and1.1767578125.

The earlier14,758-world mean/calls-only plan had16 comparisons and only the pooled target. In the present larger simultaneous family, mean/calls alone require79,078 total worlds under the full pilot-effect assumption; tail risk raises the joint planning count to312,230 with the fine grid. The original96-comparison primary output is unchanged and is not relabeled.

## Cost scope and verification

The CPU-hour projections multiply the completed old15-label pipeline's348.035247325 CPU seconds per512 worlds by prospective N. They are not measurements of a future four-policy implementation, a cloud price, or a wall-time guarantee. They also do not measure future large-N confidence postprocessing. A large future implementation must stream batches or sufficient statistics rather than scale this small pilot's dense arrays to N.

The measured planning work was:

| Phase | CPU seconds |
| --- | ---: |
| Finite synthetic tests | 0.039919758 |
| Input hash checks and parsing saved PMFs | 0.319025593 |
| Pilot thresholds and vectorized moments | 0.425428613 |
| Prospective numerical integer search | 0.159485485 |
| Selected complete-cohort Fraction checks | 5.993607016 |
| Full process, including import/output overhead | **7.183880** |

The reader verified512 pinned record members and parsed4,096 existing conditional PMFs containing12,294 atoms for the four relevant policies and two laws. It generated no PMFs. All12 candidate eta choices were exactly certified; none needed the exact-CDF fallback.

Ten selected complete-cohort mean/variance pairs, including both grids' bottleneck risk coordinates, were checked against exact Fraction arithmetic. The maximum absolute differences were **7.105427357601002e-15 for means** and **1.7763568394002505e-15 for variances**. This checks the numerical planner; it does not turn all floating-point pilot moments into formal current confidence bounds. A future implementation must retain exact or outward-rounded arithmetic at the actual admission boundary.

The finite tests cover CVaR/variational identity, sign, the fixed-parent counterexample, mixture-versus-average-world risk, attained coordinate widths, sharp grid error, 2-grid infeasibility handling, and49 compressed configurations of a genuinely nonidentical Bernoulli experiment. These are deterministic checks, with no random draws.

## Public files and exact identities

- `PROTOCOL.json`, `DESIGN.md`, `reference.py`, `plan.py`: frozen design and source.
- `run1/SOURCE_FREEZE.json`: source captured before this run's PMF reads; it does not claim the pilot had never previously been exposed.
- `ALLOWLIST.public.json`: two exact planning parameter hashes, parents and source hashes; no runtime admission is implied.
- `run1/PILOT_FIXED_ETAS.public.json`:12 aggregate pilot thresholds.
- `run1/PILOT_MOMENTS.public.npz`: aggregate coordinate means/variances and support widths only, with group order in the result; no per-world arrays or PMFs.
- `run1/RESULT.public.json`: all144 group/grid/sensitivity planning rows, nine overall scenarios, finite tests and exact checks.
- `ATTEMPTS.public.jsonl`: the single successful attempt and its cost.

Result SHA-256: `5e0f63b2b8652afd7102bedc2dfde83b63b10c951628611987026109d1f48087`.

Source-freeze SHA-256: `ebd1e13e953667b154ecc66d7bb50dd7d07ecb4605716ff5c718cac30ac7bba7`.

## Reproduction

Run with the already authorized saved inputs and a new output directory inside this addon:

```bash
python -B plan.py \
  --saved-evaluation "$SAVED_FRESH2" \
  --review "$FRESH2_REVIEW_JSON" \
  --output "$TAIL_RISK_OUTPUT"
```

The actual run exited0. Source snapshots and public artifacts contain source, hashes and aggregates only, without local input paths or raw PMFs. New worlds, Actor calls, PMF regeneration, scientific entropy, training, Git operations and runtime deployment are all0. Nativev3 and all prior scientific sources/results were left unchanged.
