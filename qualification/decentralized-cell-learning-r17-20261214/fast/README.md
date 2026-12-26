# R17 exact Q24 certificate acceleration

This package optimizes the numerical certificate used by R16, while retaining
the same mathematical sufficient condition and all unresolved decisions. It
uses the exposed R13/R15/R16 development panel. It is not a new generalization
test, a foundation-model training result, or a demonstrated advantage over BP.

## Implementations

`fast_guard.py` supplies the measured `IntegerRidgeState` interface. Engine A
(`q24_i64`) uses exact bit-level Q24 transcription, bounded int64 products,
vectorized squared predicates where their bounds fit, and Python integers
otherwise. Engine B (`q24_exact_blas`) additionally uses conditional exact
binary64 matrix products under the backend assumptions stated separately.
Binary64-exact witnesses delegate to the unmodified R16 implementation.

PROOF.md gives the quantization derivation, range bounds and certificate
argument. PROTOCOL.md was frozen before implementation. The separate
BACKEND_CLARIFICATION.md was frozen before implementation and limits Engine B
to ordinary dot/FMA binary64 kernels, excluding reduced precision and
cross-dot algebraic reorganization. Engine A is the primary arithmetic result.

## Reproduce from a repository checkout

Run from this directory with Python 3.10 or later, NumPy and SciPy installed:

```bash
python run.py --mode full --output results
```

The entry point reads the sibling R13 dataset, R15 baseline and R16 numerical
reference/results in `qualification/`. It verifies all pinned input hashes.
An offline cloud bundle instead contains these inputs under `inputs/`,
`inherited/` and `expected/`, and uses exactly the same command. The generator
`make_cloud_bundle.py` prepares that temporary bundle without network access.
The repository deliverable does not require duplicate copies of historical
source or data. `--mode unit` runs only the independent numerical checks.
Running verification under `python -O` is explicitly refused.

The formal execution first checks the independent Fraction oracle and integer
boundaries. Both fast engines then replay widths 1, 8, 64 and 256 against all
three frozen R16 Q24 arrays: predictions, proposals and statuses. Timing
follows at widths 8 and 256, three repeats each, randomized among the original
R16 Q24 state, both new engines, and floating resolve. All online costs use the
original R16 timing boundary. Every refusal, exact output digest, phase cost,
CPU time, wall time, backend branch count and randomized run order is retained
in `results/results.json`; per-run arrays are saved beside it. Any mismatch
is saved and causes failure instead of rewriting the historical expectation.

## R16 source restoration defect

The repository's R15 source is 9,033 bytes, Git blob
`1549e6b2db31fa0f18d9d9dcde4d0543ede4f829`, SHA256
`24dd3989f6f67377e3b040e1ff2ef7e4cd87a13efaa626df4ba8d41d71690d3e`.
R16's loader pins a 9,034-byte local view, SHA256
`2495548fe70a6cc28c7754b9ee94f9d252e18ad247867f861862f636d374d36b`.
Exactly one additional LF at EOF explains the difference. Independent GitHub
base64 retrieval verified the canonical bytes and Git object identifier.

`references.load_references` verifies the canonical byte length, Git blob
SHA1 and SHA256, appends one LF in an isolated temporary directory, verifies
the expected legacy SHA256 and identical Python AST, and passes that file to
the unmodified R16 loader. The original source and R16's old metadata/hash
checks remain unchanged. This repairs access to an explicitly declared local
view; it does not imply that the original R16 fresh-checkout reproduction was
already valid, or authorize any other normalization.

## Native bridge snapshot

`native_handoff.json` contains one full-data, ridge-16 Q24 snapshot produced
with R16's original quantizer: 62 coefficient rows by 27 actions, with the
bias last. It records feature/action order, dataset hash, all 15,607 training
row identifiers by sorted-ID hash, and exact Gram/RHS hashes. There are 254
fixed-seed distinct data queries plus all-zero and all-one binary corners,
their 27 exact integer logits and first argmax. All 256 rows and the exact
per-action extrema over the entire 61-bit input box satisfy the native output
cap. No clipping, coefficient scaling or query deletion was used.

Regenerate that snapshot from a repository checkout with explicit references:

```bash
python native_handoff.py \
  --data ../../decentralized-cell-learning-r13-20261212/wsp/cases.npz \
  --r16 ../../decentralized-cell-learning-r16-20261213/residual \
  --r15 ../../decentralized-cell-learning-r15-20261213/recursive/replay.py \
  --output native_handoff.json
```

The snapshot proves a bounded readout equivalence target. Its proposed argmax
is not, by itself, an accepted residual certificate or evidence of task utility.

## Local implementation checks before cloud execution

Each engine passed the pinned independent Fraction program with 14,400
decisions across both numerical profiles (7,200 Q24 decisions and 7,200
delegated binary64 decisions), no false accepted certificate, 12,372 accepted
decisions and 2,028 refusals. Additional checks compared 18,534 sampled and
boundary binary64 values with exact Fraction rounding, including 5,982
required rejections. Twenty-two product boundary cases and 704 comparisons
with the original decision procedure exercised both bounded and Python-integer
branches. Separate Q24 equality-boundary checks confirmed strict rejection,
and the optimized-Python verification mode was refused as intended.

## Completed Kaggle result

The frozen protocol completed all 8 full semantic replays and 24 randomized
timing runs on an AMD EPYC 7B12, Python 3.13.18, NumPy 2.1.3 and SciPy 1.16.3.
Runtime introspection reports one thread for both loaded OpenBLAS libraries
(NumPy 0.3.27 and SciPy 0.3.29.dev). Engine B remains conditional on the stated
ordinary-dot/FMA assumption; observing an OpenBLAS version does not prove every
possible backend configuration correct.

CPU medians, each from three runs on that same host:

| Width | Original R16 Q24 | Engine A, integer | Engine B, conditional | Floating resolve |
| --- | ---: | ---: | ---: | ---: |
| 8 | 13.356991 s | 2.924217 s | 2.624797 s | 0.314406 s |
| 256 | 1.846192 s | 0.563072 s | 0.511832 s | 0.030107 s |

Engine A is **4.568x** and **3.279x** faster than the original R16 Q24 program
at widths 8 and 256. It still costs **9.301x** and **18.702x** the floating
resolve control. Engine B's corresponding speedups over R16 are 5.089x and
3.607x; its ratios to floating resolve remain 8.348x and 17.000x. These results
close an implementation gap in the same certificate but do not establish a
training-time advantage over the floating solver, much less over BP.

The three Engine A CPU samples were `[2.927835, 2.897198, 2.924217]` seconds at
width 8 and `[0.560806, 0.567406, 0.563072]` at width 256. The full result keeps
all arms' CPU/wall samples, phase costs and each within-repeat ratio. The old
R16 timings for all widths and both profiles remain historical provenance;
they are not used as controls on this different host. Binary64-exact cost was
not accelerated or silently dropped from the historical record.

Independent artifact verification checked all 32 run identities and their
randomized order, source hashes, 84 saved arrays containing 2,621,976 entries,
and the complete online cost sums. All three Q24 arrays match the frozen R16
outputs exactly. Refusals remain **8 / 15 / 7 / 6** at widths **1 / 8 / 64 /
256** respectively. There are no altered proposals, statuses or accepted
actions in this implementation comparison. The 26 certificate runs each
retain 88 exact state reconstruction checks. Engine A recorded zero
conditional-BLAS product calls. See `analyze_results.py` and
`performance_analysis.json` for the independent verification.

For the Engine A run whose CPU time equals each three-run median, costs split
as follows. Candidate and actual fallback certificate costs are combined:

| Stage | Width 8 | Share | Width 256 | Share |
| --- | ---: | ---: | ---: | ---: |
| Exact state and membership | 0.352379 s | 12.05% | 0.192285 s | 34.15% |
| RLS recurrence | 0.379705 s | 12.98% | 0.152199 s | 27.03% |
| Witness construction | 0.835093 s | 28.56% | 0.038915 s | 6.91% |
| Certificate decisions | 1.210837 s | 41.41% | 0.157262 s | 27.93% |
| Fallback solve | 0.001167 s | 0.04% | 0.000243 s | 0.04% |
| Other measured work | 0.145034 s | 4.96% | 0.022169 s | 3.94% |

The preserved state and recurrence stages alone cost 2.33x and 11.44x the
complete floating-resolve control. A zero-cost certificate could therefore
not remove the whole gap while retaining this measured implementation.
Eliminating recurrence alone, even at zero replacement cost, would cap the
improvement at about 1.15x and 1.37x. The separately frozen direct-candidate
comparison investigates this concrete remaining cost while keeping the exact
integer acceptance authority. It must retain any change in refusal coverage.
