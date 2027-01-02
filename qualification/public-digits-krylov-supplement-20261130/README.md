# Supplemental Digits comparison: native ridge, CG and diagonal PCG

## Results and qualification

The frozen supplemental experiment has now run. All 28 actual children
completed successfully: three qualification fits, one parent evaluation, three
candidate evaluations and 21 measurements in the seven predeclared groups.
All own and pair quality gates passed, with no retry, extra checkpoint,
threshold change or success-only filtering. All seven measured artifacts per
arm exactly reproduced that arm's qualification candidate.

| Method | Development | Heldout | Retention | Complete-child median CPU | Median paired CPU ratio to ridge |
| --- | --- | --- | --- | --- | --- |
| Native ridge | 91/100 | 232/250 | 184/200 | 12.561 ms | 1.000000 |
| Independent CG | 91/100 | 232/250 | 184/200 | 14.567 ms | 1.286978 |
| Diagonal PCG | 91/100 | 232/250 | 184/200 | 13.861 ms | 1.260360 |

Paired ratios are computed within each group and then take the median; they
are not the quotient of the separate arm medians. The corresponding median
paired wall ratios were 1.265928 and 1.243657. CPU ranges were 10.139–19.727 ms
for ridge, 12.785–23.128 ms for CG, and 12.691–21.501 ms for PCG. CG used more
CPU than ridge in six of seven groups; PCG did so in five of seven. These
seven millisecond-scale local groups establish an observed small-problem
comparison, not a population-level speed guarantee.

Both iterative arms first qualified at cumulative checkpoint 65. Their
checkpoint-16 and checkpoint-32 residual failures, including serialization,
cold decode and development evaluation, remain charged. The decoded Q24
residuals were approximately 1.278745e-8 for ridge and CG, and 1.154335e-8 for
PCG. Retention was exactly 5 percentage points below the parent's 194/200;
this meets the inclusive bound but does not establish absence of forgetting.

The stronger baselines therefore narrow the observed ridge advantage to about
1.26–1.29 times complete-child CPU in this experiment. The old approximately
24-fold comparison against 4096-step steepest descent must not be described as
the advantage against standard CG/PCG. Old and new ELF timings are not pooled.
The public heldout was already seen before this supplement.

The original project test command was
`just test --locked --offline -p codex-hepta-neuron --lib --example digits_head_krylov --retries 0`.
It ran **159 tests: 156 original library tests plus three new example tests;
all passed, none were skipped**. This is the exact historical source scope
described below. It does not claim the later integrated 227-test Neuron tree,
current main, or any Agentd production boundary was executed here.

The measured ELF is 4,159,272 bytes with SHA-256
`dd41f7d21f93d389c22074f9254aa9593fccaeb61b1491034a59e887c6797602`.
It was built once with the original release/locked/offline profile, no profile
or rustflags overrides, using rustc 1.96.0. The complete measured first-party
source/config/protocol snapshot contains 107 files and 1,440,477 bytes.
`RESULTS.json` retains the exact result summary; raw child receipts, predictions,
artifacts, build logs and measured source are preserved in the qualification
bundle described by `QUALIFICATION.json`.

The independent worktree is based on
`168f2c9aa87749614cc785654cc31369d0aa02f0`. Its five native numerical source
files, workspace manifest and lockfile exactly match the frozen original
experiment. The original example is read from its archived measured source,
whose SHA-256 is
`8b67fe6d75a8dc9642e70f3794f1167be7b5ea699c7a2ab10af522e284e80789`.
Do not substitute the differently formatted example in the active Agentd tree.
The original experiment directory, ELF, protocol and results are unchanged.

`PROTOCOL.json` was frozen before any supplemental compilation or numerical
execution. Its SHA-256 is
`69e12d8f9024f834512c14fe47110a0e7543364d2141ccb96426f772db97dcb4`.
`SOURCE_PREPARATION.json` is the preserved historical preparation inventory.
It identifies the initial bytes before execution, not the final formatted
source. `QUALIFICATION.json` and the measured/final source maps identify the
actual executed bytes and the later formatting changes.

After all tests and measurements, the original scoped `just fix` ran with the
new example selected, followed by `just fmt` and its check. One automatic
change replaced a remainder divisibility test with `is_multiple_of`; the
existing leftmost width guard still excludes zero. One manual lint correction
uses `rho.iter_mut().enumerate()` for initialization with the same row and
floating-operation order. The five example Rust files were then formatted.
Independent static review checked both equivalences. No tests or benchmark
were rerun after fix/format, and the measured ELF was not rebuilt. Final source
qualification must not be described as exact-byte execution of that final
formatting. The original five numerical kernels, Cargo manifest and lockfile
remain byte-identical throughout.

## Scientific comparison

The original comparison used native dense ridge and exact-line-search steepest
descent with a maximum of 4096 steps. This supplement adds standard conjugate
gradient and diagonal preconditioned conjugate gradient as stronger iterative
baselines. It will not replace, silently rerun or reinterpret the old evidence.
The public heldout data and its old results have already been examined; this is
an explicitly supplemental comparison, not a new blind or independent study.

All three arms use the same 125-row parent, 250 adaptation rows, 100 development
rows, 250 heldout rows and 200 retention rows. They cold-load the same native
Q24 parent and train the same 65-coordinate affine head for ten action outputs
and one value output. The uncertainty output stays zero. The objective remains
the sum of squared errors plus a unit-strength squared distance from the parent;
the bias is regularized too. The matrix is `H = sum(z z^T) + I`, and each right
hand side includes the corresponding parent coefficients.

CG and PCG independently solve the eleven right hand sides, starting at the
parent. These are not global shared-step or block CG methods. PCG uses the
fixed diagonal of that same H. Neither arm receives the ridge answer. The
standard recurrence keeps one state across the fixed cumulative checkpoints
16, 32, 65 and 130. There are no restarts, residual replacements, adaptive
preconditioners, warm starts from a solved candidate or fallback solvers.
An exactly zero residual is inactive; nonzero residual underflow, nonpositive
curvature and other numerical failures are retained as failures.

Selection recomputes the true residual from H and the candidate coefficients.
The common scaled backward-residual diagnostic is:

`max_abs(H theta - b) / max(1, norm_inf(H)*max_abs(theta) + max_abs(b))`.

The maxima span all eleven outputs; the matrix infinity norm is its maximum
absolute row sum. This is not a forward-error guarantee or an L2 relative
gradient. CG/PCG need pre-freeze residual at most `1e-7`, decoded native Q24
residual at most `1e-7`, and development accuracy at least 90 percent. Native
ridge retains its original, stricter per-output solver diagnostics. All arms
must pass the same decoded-Q24, development, parameter-bound and generation
checks. Native artifact serialization, file sync, fresh read, decode and native
feature generation/evaluation are retained.

The new fixed 90 percent development gate replaces the old dependence on the
observed ridge development score. The new decoded-Q24 residual gate was only
a diagnostic in the original study. Both changes are explicitly fixed in the
supplemental protocol, not claimed to be unchanged original criteria.

Every arm additionally needs heldout accuracy at least 80 percent and retention
loss at most 5 percentage points relative to the parent. Each iterative/ridge
pair must differ by at most 1 percentage point of accuracy and 1 percent of
ridge MSE on **heldout and retention** separately. These pair criteria do not
assert a 1-point bound for train or development scores. Reporting compares
classification counts and integer Q48 squared errors with exact fractions,
including the inclusive 1-point and 5-point boundaries.

## What each file does

| File | Role |
| --- | --- |
| `digits_head_krylov.rs` | One native executable for ridge, CG, PCG and evaluation; exact input identities, common diagnostics and actual native Q24 evaluation. |
| `digits_krylov/fixture.rs` | Ten mechanically extracted original helper bodies, with example-local visibility changes. |
| `digits_krylov/solver.rs` | Bounded independent CG/PCG recurrence and explicit breakdown handling. |
| `digits_krylov/search.rs` | Cumulative checkpoint selection, cold native candidate evaluation and retained unsuccessful attempts. |
| `digits_krylov/solver_tests.rs` | Executed known-solution, zero-RHS, diagonal-PCG and breakdown tests; final formatting is mapped separately. |
| `HELPER_ORIGIN.json` | Exact original fragments and extracted-file identity at preparation; later formatting is preserved in the source map. |
| `build_supplement.py` | One explicit original release/locked/offline build with actual logs, compiler versions, source-before/after and ELF receipt. |
| `run_supplement.py` | One qualification phase and one fixed measurement phase; never builds or schedules work. |
| `report_supplement.py` | Exact quality gates, raw-byte/ledger consistency checks, every retained cost and conditional pair comparisons. |

The Python tools use only the standard library. No Cargo dependency or
production source is changed. The original native ridge keeps its condition
estimate and inverse-residual diagnostics; the iterative examples do not claim
to reproduce its entire admission contract.

## Recorded execution sequence

The sparse worktree was hydrated with 1,030 missing original Git blobs for
workspace metadata and target entrypoints, totaling 8,730,925 bytes. No
placeholder package, reduced manifest or lockfile change was used. The three
actual compiled first-party package sources were already fully materialized.
The original library plus new example tests ran first, then the original
release build, then all qualification/measurement/reporting. Only after these
completed did the scoped fix and format sequence run.

The following commands record the experiment interface actually used. Output
directories are retained and the scripts refuse to overwrite or resume them.
They used the coordinated native toolchain and Cargo home with no profile,
rustflags, incremental or cross-target override variables. Build/test artifacts
were in a separate physical-disk target, and artifact cold decode still used
actual files in the experiment's tmpfs result directory.

```sh
python3 qualification/public-digits-krylov-supplement-20261130/build_supplement.py \
  --original /tmp/hepta-digits-benchmark-6b5e \
  --target /workspace/scratch/6b5ea481277a/audit/digits-krylov-native-target-6b5e \
  --out /tmp/hepta-digits-krylov-native-evidence-6b5e/release-build

python3 qualification/public-digits-krylov-supplement-20261130/run_supplement.py qualification \
  --original /tmp/hepta-digits-benchmark-6b5e \
  --binary /workspace/scratch/6b5ea481277a/audit/digits-krylov-native-target-6b5e/release/examples/digits_head_krylov \
  --build-receipt /tmp/hepta-digits-krylov-native-evidence-6b5e/release-build/BUILD_RECEIPT.json \
  --out /tmp/hepta-digits-krylov-results-6b5e

python3 qualification/public-digits-krylov-supplement-20261130/run_supplement.py measurement \
  --original /tmp/hepta-digits-benchmark-6b5e \
  --binary /workspace/scratch/6b5ea481277a/audit/digits-krylov-native-target-6b5e/release/examples/digits_head_krylov \
  --build-receipt /tmp/hepta-digits-krylov-native-evidence-6b5e/release-build/BUILD_RECEIPT.json \
  --out /tmp/hepta-digits-krylov-results-6b5e

python3 qualification/public-digits-krylov-supplement-20261130/report_supplement.py \
  --original /tmp/hepta-digits-benchmark-6b5e \
  --out /tmp/hepta-digits-krylov-results-6b5e
```

Qualification fits each arm once, writes the selection, then evaluates the
existing parent and successful candidates in separate calls to the same ELF.
Measurement runs all 21 fixed children on CPU 0, including failed arms, in the
seven predeclared group orders. The first six groups use all permutations;
the fixed seventh makes position counts 2/2/3. Every measured child repeats
the full fit/search, serialize/cold-decode and native train/dev/heldout/retention
evaluation. No success-only filtering, retry, extra budget or schedule extension
is supported. All seven candidate identities and heldout/retention score sets
must reproduce qualification before a pair permits a quality-matched cost claim.

`ALL_ATTEMPTS.jsonl`, individual child receipts, native logs/results/artifacts,
`QUALIFICATION.json`, `SELECTION.json` and measurement bindings preserve the
execution record. A malformed JSON result or failed launch remains an attempt;
missing CPU evidence is represented as missing, never as zero CPU. A run that
stops early has no completed comparison. The scripts fail on changed frozen
inputs, native kernels, source, compiled ELF or qualification bytes.

## Cost and inference limits

Full-child CPU and wall time include native failed checkpoints, artifact sync,
cold decode, native feature generation and all evaluation work. Python
orchestration, hashing and outer journaling are outside that child scope. All
arms pay for one independent post-fit diagnostic Gram/RHS construction; that
extra construction never initializes or accelerates a solver. Internal stage
times are nested explanations, not additive components of another total.
Per-RHS iteration counts describe completed updates; a partial failed update
is included in elapsed cost but not in that count. An attempt's cumulative
stage snapshot precedes its journal write and is not the final cost receipt.

The old preparation and parent-construction costs are reported separately as
historical accounting, not new quiet-window measurements. The new common
parent-evaluation cost is also retained. CG/PCG need no hidden ridge-reference
run. “Cold” means a fresh native decode from an actual file; OS caches are not
flushed. Same-machine local ratios cannot establish speedups for large-model
backpropagation, decentralized training, owner authorization, adoption, payment
or proof-of-useful-work acceptance.
