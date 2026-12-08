# New-event learning: 24 real learner candidates, no accepted utility candidate

**All 24 candidates failed the prefrozen practical joint gate.** The actual
online weights changed, were saved completely, and were used by a different OS
process for the subsequent unlabelled interval. Neither an execution failure
nor a failure to apply new weights explains the negative result. The experiment
does not close HCSN utility, native adoption, system-level benefit or RSI.

This result uses source `4fdc863bd9ef63d8465b192a076702043c223d3b`, after
feature preparation source `15e9afc43ad302e02a926b993f8bc18fd58dfa40`.
The source was sealed before learning. No threshold or hyperparameter was
changed after outcomes. The arithmetic diagnosis at `d36c760` uses original
saved arrays and proposals; it creates no new candidate or future prediction.

## Exact task and exposure

Two new event continuations, seeds 920811 and 920813, share the original four
member histories and full eight-context state at 1 s. Each has 64 newly labelled
25 ms frames followed by 64 future frames with no learning. The target remains
the original independent linear-filter/coupled-flow world, not a new target
family. The two streams are conditional continuations of four old histories,
not two independent population experiments. RK4-10 versus RK4-20 maximum label
differences were 9.047e-14 and 7.905e-14, below the frozen 1e-9 gate.

Each stream has 256 unique newly labelled member/frame points. Every point is
exposed once at each dt, coarse first then fine, with equal weight. Each model
shares one decoder across both dt views; the fine mesh gets no extra labels.
The TRAIN NPZ physically excludes future and original-validation arrays. The
same old TRAIN matrix supplies a fixed rank-six initial subspace and the
retention guard. Validation and future values select no step, rate or rank.

There are four model definitions (two original seeds × HCSN/ordinary linear),
three learned rules and two continuations. Every corresponding rule starts from
the same saved W, normalization, recurrent states and initial U. The frozen
decoder remains the reference for each candidate.

## Where each gate failed

| Criterion | HCSN, 12 candidates | Ordinary linear, 12 candidates |
|---|---:|---:|
| Original TRAIN retention within 5% | 12 pass | 12 pass |
| Original validation retention within 5% | 4 pass, 8 fail | 6 pass, 6 fail |
| Future and original-validation mesh <=1e-4 | 12 pass | 12 pass |
| At least 10% future gain in both families and both views | 0 pass | 0 pass |
| Both future families improve, by any amount, in both views | 3 | 6 |
| One future family improves and the other worsens | 6 | 6 |
| Both future families worsen in both views | 3 | 0 |
| Accepted labelled proposals / attempted | 637 / 6,144 | 817 / 6,144 |

No single family/view reached 10% improvement either. Across HCSN the future MSE
ratios span 0.965410 to 1.038629; ordinary spans 0.941352 to 1.008410. Thus the
best isolated reductions are 3.459% and 5.865%, below the preregistered threshold.
All 24 complete rows appear in `evidence_learning_v1/ALL_CANDIDATES.md`; original
per-output, per-view values remain in the complete JSON and archive.

Every candidate accepted between 30 and 87 of its 512 proposals. All 10,834
rejections violated the old TRAIN MSE constraint; zero were rejected for mesh
error. The first rejection occurs between label indices 2 and 14, within the
first two physical frames. Final worst TRAIN MSE ratios lie near the 1.05 limit.
The method therefore spends substantial effort proposing updates that its
specified retention geometry does not allow. This is an observed restriction,
not proof that removing that restriction would produce acceptable future gains.

The accepted updates are nonzero: decoder changes have Frobenius norm about
0.0151–0.0232, and all 2,048 future scalar predictions differ from the original
decoder for every candidate. The current-sample descent identity was checked
for every proposal with maximum error 4.855e-14. The old-input interference
identity had maximum error 9.710e-14. Basis-only updates left ambient W and its
current prediction unchanged. These checks establish the implemented mechanism,
not generalization or retained validation ability.

The prequential training errors improve in some coordinates while others
regress. In the second continuation all candidate prequential output ratios are
below one, yet validation retention fails for every candidate and future gain
remains insufficient. The old TRAIN guard therefore does not guarantee either
validation retention or future transfer. Exact stored-prediction decomposition
of future error into the residual cross term and squared prediction change is
retained in `diagnostics/results/DIAGNOSTICS.json`.

Oja and fixed projection are almost identical for most cases. Their actual
projector changes are small but nonzero, around 0.00106–0.01278 in Frobenius norm.
One HCSN case changes which proposals pass and improves validation retention,
but still fails the future criterion. There is no broad Oja advantage here.
Compared with the same rule and same continuation on ordinary linear, HCSN final
NMSE is 40.25–76.57 times larger for the linear target and 3.44–5.92 times larger
for the nonlinear target. These ranges describe this small development sample;
they are not a population confidence interval.

## Compute and actual cold consumption

Feature job `1a254ccf5d6-e37d-1b4e0` executed 3,072 steps and 9,216 kernels once
across both streams. The actual counter is aggregate. From the executed roster
and fixed track counts, 6,144 calls belong to HCSN and 3,072 to ordinary linear;
per-backend wall times were not separately instrumented. Four target-free TRAIN
SVDs initialize U. They are charged as new decompositions. No new population
parameters were generated. Teacher, state, normalizer and protected Memory
parameter bytes are retained in the full feature/capsule artifacts.

Learning job `1a254cfd66b-e37d-1b505` attempted 12,288 proposals and performed
12,288 QR factorizations, with 1,454 accepted updates. Each candidate has the same
512 labels, 512 QR calls and 512 guard evaluations. Fixed/Oja also perform 1,024
projection matvecs each; full NLMS does not. Therefore identical label/QR counts
do **not** mean identical total FLOPs. Fixed versus Oja has matched projection
work; all three methods preserve actual measured wall times.

All learned arms computed the Oja sidecar for attribution, but full and fixed
rules ignore its adaptive basis. The avoidable sidecar is experimental control
overhead, not a deployment cost charged to a natural ordinary baseline. The
record counts 36,888 old-TRAIN prediction batched matmuls, 384 rows each, in
addition to direction products and current/frame predictions. Failed proposals
and their guards are included. Summed inner learner times were 0.832944 s,
including 0.283406 s in QR, 0.247746 s in update/interference calculations and
0.197996 s in guards. These are parts of the enclosing training time.

| Phase | Measured outer wall seconds | Notes |
|---|---:|---|
| New events, independent labels, shared features and complete state saves | 3.294703 | Inner preparation 3.139312 s overlaps |
| Physical TRAIN payload partition | 0.094302 | Inner 0.034089 s overlaps; zero model steps |
| 24 online learner runs and complete artifacts | 0.979721 | Inner 0.911445 s overlaps |
| Fresh-process future evaluation | 0.119172 | Inner 0.056315 s overlaps |
| Original-array arithmetic diagnosis | 0.151068 | No new learner, encoder or future forecast |
| Lossless complete archive | 0.187083 | No model work |

Training PID 2376032 differs from evaluation PID 2376036. The evaluator checks
the complete training manifest and each full W/U payload before use. It reads
cached recurrent features, so this closes research cold consumption of learned
readout bytes, not a product agent's live Dataset/ModelUpdate/operation path.
The learning launcher reports a cumulative child high-water RSS of 40,820 KiB;
this is not the simultaneous memory sum of its separate processes.

The small CPU study retained the original ROG Python 3.14.4 / NumPy 2.3.5
environment. The HeptaRuntime compute CLI was inspected. Existing Colab
allocation UNKNOWN and Kaggle reconciliation failures were not resubmitted or
worked around by account changes. This is an explicit small-study resource
fallback, not a claim that cloud execution succeeded.

## Complete evidence and next scientific boundary

`evidence_learning_v1/FULL_ARTIFACT.tar.gz` contains all 109 original members:
full inputs and teacher arrays, complete feature and end-state capsules, source,
partitioned TRAIN bytes, all 24 W/U artifacts, all 12,288 proposals, original
future predictions, receipts and arithmetic diagnostics. Size 6,121,948 bytes,
SHA-256 `29da81d9b7dc1753ed1d7f6732d71cb12b714546034ece75bc72ab9e2acb8652`.
Every member size and SHA was checked after recovery. No original numerical job
was repeated for that recovery.

The failure localizes a useful next question: whether the retained feature and
prior geometry allow directions that improve the new task with less interference.
It does not justify more cells or another unqualified structural expansion.
The accompanying TRAIN-only metric audit rules out a simplistic claim that the
implemented HCSN head is merely a badly conditioned isotropic-ridge solve.
Any changed prior or representation needs its own frozen protocol and fresh
future stream; the now-exposed 920811/920813 outcomes cannot select it.

All new research artifacts remain **UNANCHORED**, and HCSN utility remains
**HOLD**. The original six-seed clock result is still five observed plus one
UNKNOWN. No native TRAIN provenance, adoption permission, or recursive
improvement is inferred from this learning experiment.
