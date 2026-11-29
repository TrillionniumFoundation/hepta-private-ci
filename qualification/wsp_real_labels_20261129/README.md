# Original-label shared-head editing: first sealed experiment

The direct forward-response compiler did not meet its predeclared quality gate on any of three real HCSN parents. The mean held new-task NLL changed from 2.832096 to 2.828265, far short of the required 0.10 improvement. These are exploratory results on a historical cohort, not a new blind confirmation.

## Follow-up evidence

- [Round 2: function protection and fairer BP selection](ROUND2_REPORT.md): direct edit 0/3, BP128 2/3; explicit F32 boundary rejection.
- [Preserved numerical rejection](ROUND3_FAILURE.md): high-sensitivity secants fail before held evaluation.
- [Exact-JVP and shared-LDA methods](ROUND3B_REPORT.md): numerical and final-byte checks pass, quality remains 0/3.
- [Objective-matched local compiler](ROUND4_REPORT.md): 2/3 internal gates, with different failing parents and worse retained NLL than BP128.

All follow-ups preserve known historical-cohort reuse and distinguish task-derivative-free fitting from analytic-gradient/JVP compilation. The raw `new`/`old` keys retain their original names for audit continuity.

## What is actually edited

The existing shared 96 by 256 head is used in both modalities:

`scores(X,T,W) = 12 * normalize(XW) @ normalize(TW).T`.

The three authenticated `parent.pt` checkpoints are the existing 731,168-trainable-parameter HCSN parents. Their full state includes fixed law buffers. The experiments use their pinned encoder feature caches; they do not rerun the full encoder, modify a live trainer, or measure trading returns.

The unchanged 72 recognition labels are split into new labels 0–35 and retained labels 36–71. There is no synthetic label permutation. Each parent has 4,984 training, 1,147 development, and 1,311 historical held examples, with 61, 14, and 16 actors respectively.

Here and in raw keys, `new` denotes target classes 0–35, not previously unseen classes: the parent already trained on all 72 classes. `old` denotes retained classes 36–71. These are internal historical-cohort checks, not fresh production acceptance.

## Method and controls

The first method imposes `T delta_W = 0`. An SVD of the actual text features gives rank 72 and a 24-dimensional nullspace at relative tolerance 1e-10. A supervised ridge fit in that nullspace proposes 16 orthonormal rank-one weight directions. Each direction receives two complete shared-head forward probes, including changes to both branches.

One ridge solve matches the new score residual `2 * (one_hot(y) - parent_probability)`, with zero desired old score response. The coefficient penalty is .001. The weight delta is capped at .20 times the parent Frobenius norm. KEEP, .25, .5, and 1 times the delta are evaluated on development data. Among retention-feasible candidates, minimum new NLL wins.

Controls remove the old-response penalty, corrupt only the residual labels within six-class blocks, use the embedding-target solution without probes, or use a random direction of matched norm. The wrong-target arm still uses the correct-label-designed basis; it is an ablation of the residual only, not a fully label-free negative control.

BP comparators use explicit analytic two-sided gradients with Adam for 128 updates, either in the same 16 directions or over the full head. The objective is new CE plus old KL and a weight penalty. Their measured optimization-only prefixes are reported separately. This first round used BP step snapshots rather than the same scaled endpoint candidates; the follow-up corrects that comparator asymmetry.

## Fixed gate and result

Both development and held must show new NLL reduction at least .10, old NLL increase at most .10, and old top-1 loss at most .02. A numerical pass, smaller surrogate loss, or faster fit is insufficient.

| Selected method | Held new NLL | Held old NLL | Joint passes |
|---|---:|---:|---:|
| Parent | 2.832096 | 3.247440 | — |
| Forward secant | 2.828265 | 3.248799 | 0/3 |
| Without old penalty | 2.826628 | 3.249547 | 0/3 |
| Wrong residual target | 2.827425 | 3.248721 | 0/3 |
| Frozen embedding target | 2.796734 | 3.269286 | 0/3 |
| BP, same 16 directions, 128 updates | 2.807703 | 3.265424 | 0/3 |
| BP, full head, selected step snapshot | 2.832096 | 3.247440 | 0/3 |

The wrong residual target slightly outperforms the correct residual on new NLL. This prevents a target-specific repair claim. The full-head BP snapshots were rejected for old-task damage, so KEEP was selected; this does not establish that the head cannot learn.

Fitting all arms and all parents took 30.908 seconds; independent held replay took 1.172 seconds. There were 96 direct full-training probes and 768 actual BP updates. Direct primary-arm windows were .774, .750, and .509 seconds; these exclude full encoder execution and are not matched end-to-end speedups. Actor bootstrap intervals are exploratory and uncorrected for multiple comparisons.

## Reproduction and artifact identities

`PROTOCOL.json`, `core.py`, and `run_study.py` are byte-identical to their pre-fit source pins. `run_portable.py` only supplies alternate archive locations. Save each existing public parent archive as `basis-parent-SEED.tar` in one input directory. `INPUT_SOURCES.json` binds the public URLs and archive hashes; the protocol additionally pins the exact basis, held, and checkpoint members.

Use a fresh output directory and separate processes:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 python run_portable.py 1 fit --inputs /path/to/parents --output /tmp/round1
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 python run_portable.py 1 confirm --inputs /path/to/parents --output /tmp/round1
```

All parents, candidates, F32 weights, and development choices are sealed before the confirmation process decodes this round's held arrays. Historical outcomes were already known; this sequencing does not create a new blind dataset. Prefix selections depend on measured wall time and may vary by host. The fixed-step baselines and direct rules are deterministic apart from numerical library differences.

`RESULTS_V1.json` preserves the result object with compact JSON formatting. `RAW_MANIFEST_V1.json` records the original byte identities, including local candidate heads, per-example scores, development seal, and BP traces. Large raw arrays remain separate evidence, not newly published input data. Only public Hepta parent archives and aggregate results are referenced here; no private Laya quotes are included.

The analytic gradient was checked against four independent centered finite differences (maximum absolute error 1.45e-10). The source parses as Python 3 and the complete study executed with NumPy 2.3.5 and single-threaded BLAS. No Rust source or dependency was changed. The full `codex-rs` formatter is unavailable in this isolated API-based research checkout and is not claimed as passed.

Integration baseline: main commit `732e934ba496d90fbe042b8d41d479ef901643e5`, tree `75dc1c1f65375c97da259d947c465a04f030461d`. Prior transport study: [PR 7326](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7326), pinned at `ce1e327e74d148d876d3ad6d2276eac7cfed2e7e`.
