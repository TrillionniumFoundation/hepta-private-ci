# Native class-contrast materialization: full F64 preservation, qualified F32 failures

This qualification applies a known affine-softmax gauge transformation to
all **108 already-sealed native heads** from the frozen readout comparison
and CE continuation in [PR #8002](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8002).
It fits no new head and reads no label array.

**Result:** both the actual F64 11-coordinate implementation and its
32-coordinate zero-padded implementation preserve every observed argmax,
with all 288,360 head/sample rows passing an exact observed-trace margin
certificate for each path. The fixed overall F32 qualification fails:
7 LDA heads account for all 112 failing comparison endpoints. All ridge
and CE heads pass every fixed path and baseline comparison.

This distinguishes the previous fixed random32 projection's loss from a
need for more than 32 coordinates at the final classification interface.
It does not compress the recurrent encoder state, remove native-feature
computation, improve predictive accuracy, or preserve absolute Q/NDU values.

## What was fixed before materialization

- All 12 encoders and seeds 65003/65017/65029: 36 native representations.
- v1 validation-selected ridge and LDA; v2 **primary** continued CE using
  the original v1-selected lambda, not the secondary selection.
- Cached features: 1,845 fit, 275 validation, 550 previously inspected test
  rows per head; zero label-array reads, encoder calls, backward passes,
  optimizer calls, new selection calls, or GPU allocations.
- Reference class 11, contrast widths 11 and 32, eight arithmetic paths,
  and eleven comparisons per head/split: 324 endpoints, 3,564 comparisons.
- F64 tolerance 1e-10, any-F32 tolerance 1e-4, both coupled with zero
  observed class disagreement. Thresholds were not changed after failure.

See `PLAN.md`, `PLAN.json`, and `PRIOR_WORK.md`. The plan SHA256 is
`a21499d6892c1beb4d1f535ac0c7efd70120fc132a56b8e20d0fc4a5c7274c47`.

## Compiler and exact observed-trace check

For a 12-class affine head with row-oriented features,

```text
logits = X W + b
C      = W[:, :11] - W[:, 11:12]
beta   = b[:11] - b[11]
Z      = X C
output = Z [I11, 0] + [beta, 0]
```

In real arithmetic, the output equals the source logits minus the shared
class-11 affine value. Probabilities and argmax are unchanged. This is
known linear algebra, not a new learning algorithm. The dense projection
is task-dependent and still uses all native input features.

Actual compiled arrays were serialized and reloaded. Both 11 and 32 paths
execute two dense products; the experiment does not silently replace the
32 path with a fused 11 path. F32 has two predetermined construction
orders: subtract in F64 then cast, or cast W/b then subtract in F32.

Every actual finite score is converted to an integer in units of 2^-1074.
For one comparison row let E be the exact largest centered-logit error and
m the exact baseline top1 minus top2 margin. If m>2E, the baseline winner
remains strictly above every other class. Integer subtraction and exact
cross products evaluate this sufficient condition and the row-normalized
error threshold. The denominator is max(1, max absolute baseline contrast)
on that same row. No empirical padding constant stands in for a rounding
proof. This is a certificate for the observed, cache-bound score traces;
it does not bound arbitrary future inputs or alternate BLAS implementations.

Materialized softmax-array discrepancies are reported separately as
observations. They are not interval proofs of exp or normalization.

## Results against the original F64 source

Each row below contains 108 heads x 2,670 cached rows = 288,360 head/sample
observations. The 11 and 32 implementations give the same reported results
in their respective families; both were actually executed and hashed.

| Implementation | Maximum row-normalized contrast error | Maximum probability error | Class changes | Inconclusive margin rows | Gate |
|---|---:|---:|---:|---:|---|
| F64 contrast11 | 1.53148e-12 | 7.68507e-12 | 0 | 0 | pass |
| F64 contrast32 | 1.53148e-12 | 7.68507e-12 | 0 | 0 | pass |
| Original full head, cast to F32 | 9.44208e-4 | 4.63059e-3 | 4 | 46 | fail |
| Contrast11, subtract F64 then cast | 1.95474e-5 | 3.79442e-5 | 2 | 2 | fail |
| Contrast32, subtract F64 then cast | 1.95474e-5 | 3.79442e-5 | 2 | 2 | fail |
| Contrast11, cast then subtract F32 | 3.91638e-5 | 2.29454e-4 | 0 | 4 | fail |
| Contrast32, cast then subtract F32 | 3.91638e-5 | 2.29454e-4 | 0 | 4 | fail |

The four class changes of the original full32 path are in test traces.
The two cast-after contrast changes occur in one fit row and one test row
of `65017/price_fixed_resting/native/lda`. No labels were opened to score
these changed predictions as correct or incorrect.

The cast-after contrast path passes the error thresholds against full64
but fails the zero-class-change condition. The subtract-after path retains
all observed classes against full64 but fails the probability threshold
on 218 rows per width. Neither is declared the successful universal F32
implementation after seeing outcomes.

Comparisons with full32 were also fixed in advance and are included in
`comparisons.csv`. They expose that a source model cast to F32 is itself an
imperfect reference to its F64 source. All 112 failing endpoints belong to
7 of the 36 LDA heads: all six price-adaptive heads and seed 65017's
price-fixed-resting head. All 72 ridge/CE heads and 29 LDA heads pass every
declared comparison. The full parameterization and construction order
therefore materially affect F32 fidelity even where the real-valued
classification functions are equivalent.

Across the eleven correlated comparisons, the exact predicate certifies
3,171,718 of 3,171,960 comparison-row occurrences; 242 are inconclusive.
There are 28 class-change occurrences across repeated path/baseline
comparisons. These counts are not independent examples or significance
tests. The first 128 affected rows per failed comparison were retained by
the producer; this truncation means the published 23 preserved class-change
records do not enumerate every class-change occurrence. Full counts and
all trace hashes were independently replayed.

## Independent replay and real cost

The producer's `as_integer_ratio` conversion was independently checked by
an audit that decodes IEEE754 sign/exponent/mantissa bits. The audit imports
neither the producer nor its helper. It independently recompiled all 108
tensor archives, reconstructed all paths, matched **5,184 score/probability
tensor byte hashes**, and reproduced every exact statistic and retained
counterexample for all 3,564 comparisons. It also checked 370 source/input/
artifact files and exact-byte full64 test-score parity with the previous
sealed experiment. The audit passes while the experiment's overall
qualification remains false; these are separate assertions.

| Work | Actual wall time | Actual CPU time |
|---|---:|---:|
| Compile, serialize/reload, apply, certify, and serialize result | 23.512650 s | 23.103411 s |
| Independent replay through its result write | 23.244742 s | 22.882082 s before result serialization |

Producer subcategories are 0.317904 s for compile/serialize/reload,
0.284627 s for all affine/softmax applications, and 22.052207 s for exact
trace comparisons. Remaining time includes reading, validation and report
construction. These measurements use one ROG CPU thread with Python
3.14.4/NumPy 2.3.5, 100% CPU quota, nice19, 2GiB memory. Both jobs finished
below their 180s internal/210s supervisor caps. No claim is made that
planning, source-head training, network transfer or publication costs are
included in a total learning-speedup comparison.

## Evidence layout and reproduction

- `executed_sources/`: byte-identical producer/helper/audit and report
  projection scripts. Do not modify them and retain the old plan SHA.
- `results/SUMMARY.json`: all 108 head identities and all eleven grouped
  comparison outcomes, including failures.
- `results/comparisons.csv`: all 3,564 endpoint comparisons and exact
  rational maximum normalized errors.
- `results/tensor_manifest.csv`: all 5,184 actual score/probability
  tensor manifests, including dtype, shape, bytes and SHA256.
- `results/compiled_model_manifest.json`: all 108 retained compiled-model
  archives and their source archive bindings.
- `results/INDEPENDENT_REPLAY.json`: independent arithmetic/replay receipt.
- `results/original_file_manifest.json`: exact original result identities.
- `verify_evidence.py`: offline integrity/coverage/count/group checks.
  It does not pretend to regenerate remote arrays without those arrays.

The full 14,922,885-byte original result is retained on ROG under
`/home/qian-qi/wsp-public-20261204/native_contrast_projection_v1/RESULT.json`,
SHA256 `d82d7f3f45765a4eab323fedc0a24a58041c93a8ae863b395f99c887df0ee513`.
Compiled NPZ archives and all source caches remain in their pinned remote
locations; no feature/model arrays are included in this repository deposit.
The independent audit result SHA256 is
`237f0082a6bc95ec008cdd239ef5c6ada2d7d109c2706e12504ef441847d90e4`.

For reproduction on an environment containing the exact pinned artifacts,
deploy the prospective files to a **new owned empty directory**, preserve
their bytes, and invoke `qualify_contrast.py NEW_ROOT PLAN_SHA`. Its
read-only source/input paths are pinned; generated archives are written
only to NEW_ROOT. The original execution directories use exclusive creation
and must not be reused for a rerun. Then invoke the independent audit with
the newly generated result's exact SHA. Historical test exposure persists.

## Scope for Hepta weight-space work

This closes a final-interface dimensionality question in F64 and exposes
an explicit F32 qualification boundary. It does not demonstrate that 11
coordinates carry the belief, continuation, stopping-time or reset state
needed by a recurrent model. Different new tasks or edited upstream
representations may require rederiving the projection. A shared logit gauge
is irrelevant for classification probabilities and can be essential to
absolute utility/Q semantics, so this transformation cannot be copied into
NDU control without an independent semantic argument.

The transformation uses knowledge already encoded in the fitted source
head. It does not add new learned abilities or repair accuracy errors. A
native compiler can nevertheless use this kind of exact algebraic relation
to avoid unnecessary retraining, provided serialization, dtype, numerical
margins, source bindings and task semantics are qualified explicitly.

This is a mechanical research/evidence archive. It changes no production
code, model pointer, profile, CI policy, or deployment authorization. Full
repository CI is not claimed by the offline evidence check.
