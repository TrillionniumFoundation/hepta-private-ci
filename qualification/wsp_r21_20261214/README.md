# WSP R21: actual checkpoint repair, native previews and frozen comparisons

This work continues CI commit `400501833932358d7e0cc523370f11fe6945bd86`
and Runtime commit `6fa5bc7f8052848bf4fecc19539f465134bc6811`.
The R20 experiment definitions and results remain unchanged. Current work is
on a separate research branch; it does not activate an edited trading model.

## What is new

1. `october/collect.py` reconstructs each predeclared 8/4/8 historical stage
   with the pinned R20 BI5 decoder. Recovery of the first eight days must match
   every published raw-hour commitment, input/payment commitment and NPZ hash.
   Later stages require previously frozen study artifacts. Missing or changed
   data never authorizes replacement dates. A rate or access refusal stops
   collection without switching origin to evade the refusal.
2. `october/missing_targets.py` measures how unavailable fitting payments could
   affect the fitted direction. This diagnostic does not change zero
   imputation, the fitting objective, thresholds, or final evaluation.
3. The independent tests in `october/test_diagnostics.py` enumerate all eight
   completions of three missing targets and compare the claimed extrema with
   an augmented least-squares solve. They also check exact-data binding,
   freeze invalidation, and stopping after HTTP 429.
4. `checkpoint/` contains this turn's actual pocket4 model, trainer, activation
   and lineage audit. Replaying the source and parent on 32 already-used
   training rows reproduced the old cached probabilities exactly. Those rows
   are a forward-consistency diagnostic, not a new held-out quality test.
5. `october/stage_gate.py` recomputes prior data, ridge decisions and the pinned
   native fit/veto before exposing another stage. Immutable attempts bind the
   fit, code and data at first exposure. Durable source cooldowns, atomic
   publication, failure receipts and one nonblocking process lock protect
   collection across retries. Detailed independent regression evidence is in
   `scan_audit/collector_review.md`.
6. `literature/README.md` reviews the current primary WSP papers and code.
   `scan_audit/` now verifies all eight shards and 64 SCAN checkpoints, preserves
   the original 48 identities, and records the committed complete C selection.
   These are 16 optimization trajectories, not 64 independent random seeds.
   The new final comparison remains pending in this report.
7. `checkpoint/r18_reproduction/` contains a new, faithful execution on the
   actual source checkpoint and previously opened historical B/C/F. All 18
   direct/CE candidate hashes and 36,750 deterministic numerical fields match.
   The large edits improve raw classification but violate the real profile and
   do not beat a fixed prior. They were not adopted.
8. `checkpoint/parent_budget/` contains the completed actual parent-centered
   layer/global-budget experiment: both fixed margins, direct versus APG4096,
   exact class-pair geometry and independent actual Torch verification. Four
   earlier MCP response timeouts remain in the record; the fifth identical
   request recovered one succeeded existing job, with reused=true and no new
   launch. The real results are now available and are separate from unit tests.
9. `checkpoint/budget_native_preview/` records the preselected m=1 candidate's
   single private native byte application/readback/reverse and its SHA binding
   to the separate model experiment. The preview and binding do not recompute
   the model forward or full effective-parent norms.
10. [decoder_diagnostic](checkpoint/decoder_diagnostic/README_ZH.md) fits only on
    the previously published B confusion matrix and evaluates fixed label
    permutations and winner lookups. On the opened C/F, even the retrospective
    best winner-only map cannot beat constant majority-class accuracy. This is
    not a full-probability, hidden-state, NDU or fresh-holdout result.
11. [profile_reachability](checkpoint/profile_reachability/SCOPE_AND_RESULTS_ZH.md)
    records two executed joint-layer analytic diagnostics on four old training
    snapshots without labels. A shared-input perturbation bound has positive
    numerical slack on all four states with ACT fixed or relaxed. The result
    concerns a specified real surrogate: binary64 arithmetic is not outward
    rounded, and unconstrained LoRA factor gauges in the actual unmerged FP32
    graph are not covered.
12. The [independent replication review](literature/INDEPENDENT_REPLICATION_REVIEW.md)
    distinguishes replaying a known edit from a new agent discovering one, with
    an independently recounted public OpenWSP record. The [structured WSP review](literature/STRUCTURED_WSP_REVIEW.md)
    examines explicit semantic parameter construction and interpretable
    features, including supervised fitting, negative results and limitations.

The finite-controller Runtime continuation is commit
`1709dee22860b6f79de7fd03931922ccaeab6bca`, under `examples/wsp20/ternary`.
It implements the previously locked finite HIA controller experiment and
private parameter preview/restore. Native arithmetic, ABI and phase-separation
evidence is separate from actual market quality and production adoption.
Commit `640f0daccf81c63fab67f50c76d4afd22a8eac39` adds the actual F32 guarded
copy and recovery module in `examples/wsp21/tensor_preview`, qualified on the
real source and two reproduced candidates. Its 13 categories include 240 byte
oracle cases and cancellation after an actual native write.
Runtime commit 14058d6576df5813d504d92233dab473f72903e9 adds the host
agent_preview trust/plan/validator interface and 17 boundary fixtures. Its
synthetic one-ULP objective is not model quality. A separate one-shot R18 demo
runs the actual private candidate's final head on four already-used training
states, rejects its necessary output-layer budget and restores the source;
global norm and quality remain unmeasured. This is Python orchestration with
an HIA parameter kernel, not a general autonomous circuit-discovery system.
The [published Agent interface](https://github.com/TrillionniumFoundation/hepta-runtime/tree/14058d6576df5813d504d92233dab473f72903e9/examples/wsp21/agent_preview)
and [actual R18 refusal](https://github.com/TrillionniumFoundation/hepta-runtime/tree/14058d6576df5813d504d92233dab473f72903e9/examples/wsp21/agent_preview/r18_rejection)
record their separate scopes. The comprehensive Chinese discussion is in
[REPORT_ZH.md](REPORT_ZH.md).

## Actual parent-budget result

The 20 budget artifacts and nine native-preview artifacts were published in CI
commit e90539ac25501a2bceda8b2d5a508ed9d6e03991. The model experiment reused 935
already-open R18 hidden-state rows; only the original 200 labeled B rows were
fit, and m=1 and m=4 were fixed before execution. C/F remain old diagnostics,
not a new independent test. No October inputs were used.

All four serialized candidates passed both the additional exact integer
layer/global budget and the pinned trainer's actual norm_report. At each margin,
the direct solution and 4,096-step projected-gradient solution produced
byte-identical parameter files. Only 768 A3 F32 words changed; all other bytes
and the source header were retained. Every one of the 935 raw PRICE argmax
predictions stayed unchanged.

| Model | C per-row NLL | F per-row NLL | C hits / 208 | F hits / 426 |
| --- | ---: | ---: | ---: | ---: |
| Source | 2.3044372068 | 2.2894400072 | 5 | 17 |
| Direct / APG, m=1 | 2.2944329946 | 2.2797912051 | 5 | 17 |
| Direct / APG, m=4 | 2.2944316645 | 2.2797903737 | 5 | 17 |

The exact real-affine geometry excludes repair of all 804 currently wrong labels
in this fixed slice family, giving at most 30 correct out of 834 valid labels.
The conditional FP32 envelope excludes 802 errors, giving at most 32 correct.
The latter assumes fixed source H, fixed B3 and all other parameters, RN-even,
gradual underflow, finite/no-overflow and the locked CPU eight-lane PRICE formula.
Unexcluded cases are not evidence that a repairing candidate exists.

These bounds cover only the additional **exact rational WSP admission family**
already required by LOCK.serialization: layer limits 1/200 and global 1/400.
The trainer's F64 sum/division/sqrt and Python floating thresholds can have a
slightly different acceptance boundary; no outward-coverage proof for its
floating-only acceptance set was made. The four observed candidates passed both
checks. See [results](checkpoint/parent_budget/RESULTS_ZH.md),
[mathematics](checkpoint/parent_budget/MATHEMATICS.md) and
[boundary scope](checkpoint/parent_budget/BUDGET_BOUNDARY_SCOPE.md).

The preselected m=1 native preview made one byte application and one reverse,
preserving the 1,611 protected words and restoring the original source SHA.
Its model-forward and full-norm evidence comes from the separate original budget
pipeline. The later binding checks identities and reported integers; it is not
a full model validator rerun inside Preview. None of these results demonstrates
ACT/ESCALATE, NDU or trading improvement, or authorizes production adoption.

## Published WeightCode replay and complete SCAN C selection

The official fixed program was replayed from source commit
297c24db4b63c09a78d3552ac5f90865eaf95c9a. It changed 257 of 803,975 scalars and
exactly reproduced child 6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0.
The 81.717785-second measurement includes cached input verification. There was
no new LLM discovery or optimizer run. Its unlabeled grammar forwards include
public old-F command inputs in the bias-floor construction and may include
new-F inputs in printed diagnostics. This public benchmark was already exposed
to its authors and the earlier R18 study. See
[replay receipt](scan_audit/public_program_replay.json) and
[exposure review](scan_audit/PUBLIC_REPLAY_REVIEW.md).

All 64 gradient checkpoints are now represented in the frozen C comparison,
published in CI commit 8bc33a37. The selection SHA is
0428edde92b08778a655dc505c83fea8c1e412ec6a8235af779f84c5aa2997b5.
The fixed direct program scores 2,565/2,569 new C commands versus 2,482/2,569
for the best protected gradient choice; both retain 997/1,000 old commands.
This is a finite-grid C result, not a universal optimizer or total-compute claim.
The official new F comparison remains pending here. Its unchanged final reader
must verify all eight archives and the selected/direct/original identities at
use time; the C freeze does not substitute for that verification.
See [C freeze](scan_audit/C_FREEZE.md).

## Why missing targets matter

The published October fit contains **297 valid input histories, 247 known
nominal payments and 50 missing payments**. The frozen protocol assigns zero
to the missing fitting targets. Thus 297 is not the number of observed labels.
The counts follow directly from R20 `october/data/stage0.json`: Y has 320
planned slots and 50 missing payments at the nominal 250 ms delay. No new
market data were needed to verify this distinction.

Let `X` contain the fixed fitting features, `y0` the frozen zero-imputed
targets, and `M` select the missing targets. With the locked ridge penalty,

\[
H=X^\top X+16I,\qquad w_0=H^{-1}X^\top y_0.
\]

The target is half the difference between the two individually clipped
directional utilities, so every unknown target lies in `[-4,4]`. For any
completion `u` of the missing targets,

\[
w(u)=w_0+H^{-1}X_M^\top u.
\]

For one query feature vector `phi`, the sharp extrema over that independent
box are

\[
\phi^\top w_0\;\pm\;4\sum_{j\in M}
   \left|\phi^\top H^{-1}x_j\right|.
\]

The proof is linearity: each independent missing target is set to the
endpoint having the sign of its coefficient for the upper extremum, and
the opposite endpoint for the lower extremum. Strong positive definiteness
of `H` gives a unique solution. Different query states can require different
extremizing completions; the formula does not assert one completion attains
all displayed endpoints at once. Real market paths can constrain which box
completions are attainable, so this is a conservative market sensitivity
analysis. The code evaluates the formula in binary64 and reports residuals;
it does not implement outward-rounded interval arithmetic. Near-zero
endpoints must not be interpreted as a numerical proof of a strict sign.

This provides a direct way to distinguish a cheap, identifiable head repair
from uncertainty in its target. It does not establish that missing payments
caused the prior model's observed weakness.

## Verification and current access boundary

The five new diagnostic tests passed. R20 `october/test_match.py` also passed
its split-isolation, seven independent ridge solves, strict threshold,
two-right limit, deletion sensitivity, altered-outcome and lock-rejection
checks. These are generated-data tests, not October performance measurements.

The initial transport failures remain in `ACCESS.json`. Access subsequently
recovered: actual source/parent bytes, the complete base digest, trainer source,
114 candidate manifests and authenticated activations were inspected on pocket4.
The observed training source remains blocked by freshness and coverage.
See [checkpoint/README.md](checkpoint/README.md) and `ACCESS_FOLLOWUP.json`.

Public-history availability is intermittent. The first recovered hour matches
the old digest. Subsequent local requests received HTTP 503 and collection
stopped with an immutable failure record. A single request for the same next
hour on pocket4 returned HTTP 200 and matched the published digest. This is
input recovery, not a new fitting or profitability result; the full phase
receipts govern whether later dates may be used.

The latest fixed-collector observation verifies 21 of 88 raw fitting hours
locally, leaving 67 missing. The fourth continuation added the two committed
hours for October 6 at 13 and 14 UTC and then stopped on the next failure.
The full v5 transfer was eventually SHA-verified and only complete whitelisted
members were imported. The first full fitting day reproduces all five clock
commitments and its exact NPZ digest. Stage0 remains unpublished; selection and
final stages remain unread, and no full real-market fit, veto, final or NDU
result has been generated. The freeze and thresholds did not change. See
[latest observation](october/recovery_evidence/post_resume_4_observation.json)
and [recovery evidence](october/recovery_evidence/README.md).

The original SCAN request identities, original collector exports and all eight
archive identities have been recovered. Shard 6 reused collected artifacts;
one new normal Colab request completed shard 7. All 64 checkpoints are now
C-frozen as described above. The earlier 48/64 and control-outage records remain
historical evidence, not the current state. No final-comparison result is claimed
by this README while the formal F report is pending.

The exact final reader request is prepared but has not been submitted. Its
preflight identity remains unknown after control-channel timeouts. October v6
has not started: the create-only 06/13 backfill and its file-info reconciliation
also timed out, so the write's outcome remains unknown. Later MCP internal errors
do not establish remote-host, SSH or workload failure. Resume by reconciling
these original identities after the control channel returns, as recorded in
[CONTROL_CHANNEL_FOLLOWUP.json](CONTROL_CHANNEL_FOLLOWUP.json) and
[CONTINUATION_STATE.json](CONTINUATION_STATE.json).

## Run

From `qualification/wsp_r21_20261214/october`:

```sh
python -B -m unittest -v test_diagnostics
python -B collect.py /absolute/private/october 0
python -B missing_targets.py /absolute/private/october
```

The recovery command is appropriate only when the provider is available and
its retry conditions allow a request. Raw quotes, checkpoint weights and
derived private NPZ files belong outside the source repository. Publish
aggregate receipts, pinned executable identities and the complete comparison,
including failed methods. The source of an unsuccessful edit remains retained.
