# Retained development sequence and the v2 candidate

This record concerns internal-clock/readout repair on frozen eight-cell
networks, not hidden-state learning or RSI. Every new method below used the
same completed seed-860201 train/validation arrays, all nine arms, and the
same 32-head grid per arm. Confirmation populations 880701 and 880703 were
not generated during development. All failed methods, grid choices and
feature arrays are retained under `evidence` with source/stored hashes.

## Task quality and failure attribution

The original norm-cap matrix and arithmetic/mesh audits are in RESULTS.md.
The raw cap of 1000 removed query-dependent signal: HCSN interaction gain
was .0747 versus .8235 for its original ridge head; generic-polynomial gain
was .00762 versus .98236. Mean-signal gains remained near one. This was
task-specific information loss, not an accuracy-preserving repair.

All development fits use the identical head-selection algorithm. HCSN
validation MSEs for two discriminating task views are:

| Numerical profile | ID MSE | Amplitude MSE | Development outcome |
|---|---:|---:|---|
| Original legacy32, refitted | .00090143 | .00303169 | Common reference |
| Uniformization midpoint | .00053418 | .00295239 | Accuracy/clock improved; cost failed |
| Positive Cayley | .00096348 | .00494543 | No grid head retained every view |
| Positive full T4 | .00053381 | .00295059 | Accuracy/clock improved; cost failed |
| Positive full T3 | .00057168 | .00308587 | Every view retained; cost failed |
| T3 with paired rates | .00057168 | .00308587 | Optimized control removed cost advantage |
| Positive full T2 | .00067218 | .00393721 | No grid head retained every view |
| Euler half predictor + full T3 | .00057681 | .00311462 | Eligible for independent v2 |

The final row's six view/reference ratios are .640, 1.027, .916, .640, .470,
.205. Nine of its 32 candidates met the all-view reference retention check;
the selected head still follows the frozen ordinary/stable selection rule.
Its validation adjacent-mesh output MSE is 8.36e-5 versus .001590 for legacy32.
These numbers are single-seed development, not qualification results.

## Actual work and strengthened controls

The old four-profile local replica performed 432 encoders and 1152 head fits
in 131.54 seconds. Its uniformization HCSN encoder cost was 3.32 times the
double-step control. The original Kaggle run independently completed 432/1152
in 295.81 seconds and verified every training artifact and all 36 selected
head records; HCSN cost was 17.179/7.318 = 2.35 times its control. Different
hosts materially affect timings. Neither result met the budget.

T4's original development cost ratio was 1.259. Exact coefficient hoist and
allocation reuse preserved all 108 feature arrays, but paired AB/BA ratios
remained 1.163 and 1.150. Full T3 reduced this to 1.077. Paired Bernoulli rates
gave a marginal .990 ratio to the old implementation (repeats 1.016/.991/.965),
but 1.074 to the ordinary control with the same rate optimization. Its apparent
efficiency advantage therefore failed against the strengthened control.

The paired-rate ordinary control changed all-arm feature scalars by at most
8.88e-16 and HCSN frozen-head outputs by at most 2.56e-12. It is retained as
an attribution control, not silently substituted for the original comparison.

A NumPy einsum fusion was slower in a short stencil microbenchmark and was
discarded. Compiling only the candidate stencil while compiling the full
ordinary Thomas solve also failed: roughly .171-.189 s versus .121-.136 s
on the same ID batch. Complete fixed-rate polynomial fusion retained the
operation sequence and made the T3 ID comparison roughly equal. All these
exploratory costs precede final candidate selection.

The final Euler-half/T3 candidate and ordinary control both use paired rates
and the same compiled C library, flags and compiler. Full cached replay
checked 216 arrays / 995,328 feature scalars bitwise, with zero new fits.
Across three balanced primary AB/BA repetitions over every train/validation
view, cost ratios were .811/.794/.814, aggregate .806. The audit performed
288 actual encoders in 44.23 s; build cost .155 s is separately retained.
This supports about 19% development savings, not an unseen-data or hardware
independent claim.

Internal HCSN feature differences over two diagnostic seeds and three old
episodes were 8.68e-6, 2.38e-6 and 6.36e-7, refinement ratios .274 and .267.
Maximum mass error across all nine arms was 4.00e-15. Smooth feedback and
oldest-bin-mass assumptions are explicit in HALF_EULER_DERIVATION.md;
arbitrary refractory spikes are not covered by a global order theorem.

## Frozen next experiment

Independent v2 source/analysis protocol:
`0eb6bf046f51488da5fc015ddeb598fa080dce391335b178584ad29651e33720`.
It uses five profiles, all nine arms and six original hidden seeds, each with
32 readout candidates. Training/validation exposure is disclosed. All six
full training shards must validate before global selected-head sealing and
fresh-population generation. Original gates remain, with a same-compiler
paired cost gate and six-seed 95% interval upper bound. This record makes no
positive scientific qualification claim.

Exact remote wrappers extract code, compilation work and intermediate arrays
under /tmp; only result.json and evidence.tar.gz remain in the provider
working directory. Original v1 download failures and independently verified
fixed-version subset receipts remain retained. Successful payload recovery
does not imply that an experiment passed its gates.
