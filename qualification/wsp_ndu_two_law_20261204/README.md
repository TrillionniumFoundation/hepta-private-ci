# Q147 retention repair across two exposed environment laws

This research package preserves the complete sequence: the original clipped-cost
failure, a real v1 weight repair, an independent-environment failure of v1, a
common WAIT policy proof, and a real v2 checkpoint whose retained native actions
pass full-domain evaluation under both exposed laws. It also preserves the fixed
gradient comparator and a separately measured paired timing replay.

**Qualified result:** on the same two public worlds, each law has 792 native
states and 5,219 augmented cost contexts. Actual v2 actions are noninferior to
original, belief-only, joint, and v1 everywhere; all four law/world root
differences from joint are exactly zero. This is finite-domain qualification,
not a hidden-world generalization result or production adoption.

## Evidence sequence

| Stage | Result | Entry |
|---|---|---|
| Original cost-only failure | Joint loses to belief-only at OOD 46/67 | `00_parent/COUNTEREXAMPLES.json` |
| v1 policy proof | REPAIR at 46/67 removes that stored-law failure | `01_v1_policy_proof/PROOF.md` |
| v1 actual weights/native | 11 Q147 words change; two actions change | `02_v1_weight_edit/output/RESULT.json`, `native/response.json.gz` |
| Independent environment | v1 still loses at OOD 89/136/167, 24 cost contexts | `03_independent_environment/REPORT.zh.md`, `COUNTEREXAMPLES_EXPANDED.json` |
| Common action proof | WAIT at those three points improves both exposed laws | `03_independent_environment/ROBUST_POLICY_ANALYSIS.json` |
| v2 actual weights/native | 39 Q147 words change; exactly five joint actions change | `04_v2_weight_edit/PLAN.json`, `output/RESULT.json`, `native/response.json.gz` |
| Independent v2 utility audit | All states/costs pass both laws | `03_independent_environment/V2_ACTUAL_NATIVE.zh.md`, `V2_NATIVE_TWO_LAW_AUDIT.json` |
| Fixed gradient and timing reviews | Same v1 actions, different optimization objectives | `06_independent_reviews/hepta-ndu-direct-gradient-review.md`, `05_paired_timing/PAIRED_RESULT.json` |

v1 candidate: `78de5a8e2d3ff38a5e75b53039804c54deeb788c3a095824061dae317d867695`.
v2 candidate: `ea8b040ff293ed1894f569ceb7f272c3771c2506782d19ece91e35f7027516fd`.
The v2 plan's witness is the earlier `DISCOVERY_ROBUST_POLICY_ANALYSIS.json`
(`2baa71fb…`): local WAIT feasibility plus complete CALL/fallback evidence.
The complete WAIT-policy DP and continuous posterior-box certificate came later
(`e1ebea7d…`). The later validation is not backdated into the frozen plan.

## What the public replay checks

Run `python verify.py --report /a/new/temporary/directory/result.json`.
See [REPLAY.md](REPLAY.md) for exact commands and the owner-input mode.
Only the Python standard library is required for the default replay on Linux.
Both entries reject optimized Python before imports or input reads. Report paths
must be new and outside the package; writes use exclusive creation.
The verifier hashes the package, losslessly reconstructs archived raw details in
a fresh temporary directory, recomputes all 5,544 retained native score argmaxes,
checks graph/terminal-score identity, regenerates 792 endpoints and 853 branches
under the normalized CTMC reference, and evaluates both laws with exact Fraction
simplex-vertex DP. It checks all 52,190 values and 52,190 differences against the
retained actual-v2 details, including the original v1 failure as a control.

The native responses are retained evidence of earlier execution. Public replay
does not rerun checkpoint inference and does not authenticate an execution merely
from its digest. Optional owner mode performs exact checkpoint/hidden-feature
readback from owner-supplied files; it still makes no native or training call.

## Environment and objective

The reference contains 12 independent finite CTMC stored-F64 transition matrices
of shape 33×33 and a TRAIN-fitted decoder confusion matrix. The new evaluator
defines exact row normalization of those F64 values. Its 80-digit directed
probability enclosures were separately checked by a 100-digit full-forward
algorithm. This is not market truth, known decoder population truth, or an exact
continuous-process law. Both worlds and both laws are exposed.

Utility clips the terminal reward minus cumulative Q32 costs below −1, with unit
discount. The augmented domain starts at every native state with cost zero and
closes under every legal continuation fee. Root averages cannot replace this
counterfactual retention check. All original negative contexts remain archived.
The local rectangular certificate uses the coordinate-wise posterior hull of the
two exposed laws. It is not a statistical confidence region and supplies no
population coverage probability.

## Timing and gradient comparison

The paired replay concerns the **v1 two-action feasibility task**, not v2. The
same two fixed implementations ran once with one CPU affinity and observed
one-thread BLAS metadata. LP outer wall was 1.834572325 seconds; fixed FISTA outer
wall was 4.049515369 seconds; total child CPU was 5.790033 seconds. Candidate bytes
matched the earlier runs, so no new native call was needed.

LP minimizes L1 delta; FISTA minimizes squared hinge loss under the same final
feasibility gate. Its 50,000 iterations belong to that fixed step/stop configuration.
The outer measurements include startup/imports, each implementation's preparation,
and candidate serialization, but exclude original model training, feature capture,
and native qualification. Preparation workloads still differ. These observations
do not establish a general BP speedup, an optimal gradient lower bound, or equal
objective optimization. The LP is certified feasible, without an exact dual
certificate for global L1 optimality or an L0 sparsity-optimality proof.

## Publication boundary and layout

No full checkpoint, serialized head, raw hidden audit, training NPZ, or affine
constraint matrix is bundled. The matrices expose recoverable hidden features.
Two small gradient results also embedded a complete serialized head; the explicit
`result.PUBLIC.json` views omit that field only, with source identity retained.
The unchanged originals are owner inputs. Other retained files are byte copies,
or lossless raw-JSON xz transforms documented in `ARCHIVE_INDEX.json`.

Large v2 details are naturally split into four law/world files. Joining the
decompressed objects with the recorded canonical array delimiters reproduces the
historical raw JSON exactly. Historical gzip and raw SHA values remain recorded;
the public archive does not claim to reproduce historical gzip container bytes
using a potentially different zlib version. Every blob stays below 500 KiB.

`MANIFEST.json` pins the reviewed payload. Generated validation receipts are
explicitly excluded to avoid a self-reference cycle. `OWNER_INPUTS.json` describes
the omitted inputs. `SOURCE_STATS.json` distinguishes copied frozen source,
machine evidence, frozen reports, and newly handwritten replay/documentation.
`REVIEW_STAGES.md` proposes coherent review/commit boundaries. Original algorithms
and historical plans were not edited for portability.
