# Independent preconfirmation review

**PASS for the complete model freeze and the unchanged next confirmation
stage.** This review inspected saved training artifacts only. It generated no
episodes, ran no training or model inference, and read no phase-302 outcome.
The complete freeze still has to be published before the separate confirmation
process starts. This is an inventory and methodology gate, not an accuracy
result.

## Frozen inputs and complete preparation

| Item | Independently checked value |
| --- | --- |
| Original protocol/source commit | `3467bd04764b03b64e6d7519b4f444cd2850c0ce` |
| Protocol SHA-256 | `ded910e0e0a1f0b2aad34cd7a164802754dbc4ac903fd2e6574c5013db1a81d8` |
| Attempt 02 model-freeze SHA-256 | `15f12bd48efe79890f171b992cde92c661ebbd43753b41a74b653672e92bc3fd` |
| Complete ordered conditions | 48: four families by 12 fixed seeds |
| Frozen training files | 673; 9,589,272 bytes |
| Model-freeze manifest itself | 882,682 additional bytes |
| Original protocol/source/evidence files rechecked | 18 |
| Pinned upstream source files rechecked | 51 |
| Confirmation files before and after review | 0 |

The successful attempt-02 controller receipt reports exit 0 and no timeout.
All 48 conditions have the exact declared 14-file inventory. Every file in the
global freeze matches its recorded digest before and after inspection, and
there are no extra training files. The frozen protocol copy is identical to the
source manifest. The separately published `SOURCE_PREFLIGHT.json` binds these
bytes to the remote original commit; this review rechecks the local bytes.

The complete controller receipt, its hash, per-condition data digests, timings,
and detailed checks are retained in `PRECONFIRM_REVIEW.json`.

## Interrupted attempt and repeatability

Attempt 01 remains an incomplete prepare. It has 24 complete conditions and one
unfinished `hidden_goal-37003` directory, with no successful completion receipt,
global model freeze or confirmation files. All 338 retained files and the three
controller files remain present; the controller hashes match `INTERRUPTION_01.json`.

For each of those 24 complete conditions, this review compared every saved NPZ
with the corresponding condition from attempt 02: **264 NPZ files and 8,304
arrays are exactly equal**. The comparison covers training examples, MEM and
PRED parameters, Adam state, scalar step counters, configuration and serialized
Cell state. No model was selected between attempts. The complete second attempt
is the sole proposed confirmation input, including the previously unfinished
and unrun conditions.

The first attempt's 24 completed training records independently sum to
87.160786397 fitting wall seconds and 86.611156361 fitting CPU seconds. These
are lower bounds on that attempt's cost. The unrecorded partial fit and lost
outer-controller total remain unknown; no elapsed time or CPU total is invented.

## Training and control integrity

Every condition uses training phase 301, 256 examples and length eight. The
stored data schema, finite values and raw-array digest agree with its receipt.
Independently reconstructing the raw, masked and event encodings from these
training observations reproduces all recorded encoded-history digests. The
encoding contracts are bound to each parent and candidate's encoder,
normalizer and state-semantics identities.

All three PRED parents in a condition have exactly equal parameter arrays and
fresh optimizer state. Their configurations carry the declared seed, their
parameter count is 410, and every candidate completed the prescribed 256 Adam
updates at learning rate 0.02 and gradient cap 5. Each shared MEM completed
128 updates at learning rate 0.2 on 256 examples.

For both masked and event controls in all 48 conditions, the independently
fitted flat PRED has exactly the same saved parameters, optimizer state and
full training-loss trajectory as its matching Cell PRED. The source checks that
training arrays do not share memory; saved files alone cannot prove that
runtime property. The flat controls reuse the fitted MEM readout, as the
original protocol declares. This is a refactoring control, and its equality
must remain visible in the eventual result.

## Cost accounting

| Nominal work | Complete attempt 02 | Attempt 02 plus 24 complete interrupted conditions |
| --- | ---: | ---: |
| MEM fits | 48 | 72 |
| Cell PRED fits | 144 | 216 |
| Independent flat PRED fits | 96 | 144 |
| MEM batch updates | 6,144 | 9,216 |
| MEM example updates | 1,572,864 | 2,359,296 |
| PRED batch updates | 61,440 | 92,160 |
| PRED recurrent example-steps | 125,829,120 | 188,743,680 |

These counts are not measured FLOPs. The right column excludes the unknown
interrupted tail, so it is a lower bound on actual work across both attempts.
Attempt 02 reports 183.199958 inner wall seconds and 181.536486 process CPU
seconds. Its successful outer controller reports 183.467467 wall seconds.
Inner timers exclude some initial source checks and process startup. Review,
publication, confirmation and all failed-work costs remain separate categories.

## Statistical rules remain unchanged

The 96 confirmation panels have three paired comparisons and two absolute
bounds each, giving 480 one-sided bounds with total alpha 0.05. At 4,096 rows,
the paired Hoeffding radius is 0.066912658707020 and the absolute radius is
0.033456329353510. An empirical paired gain must exceed 0.116912658707020 to
clear the fixed 0.05 practical margin. The absolute lower-bound rule greater
than 0.90 requires at least 3,824 correct rows out of 4,096.

The hidden-mode NLL threshold of at most 0.75 applies empirically to all 24
hidden-mode panels. It is not a confidence bound, and chance-level accuracy
cannot substitute for it. The observable constant/switch panels, hidden-goal
panels, all fixed seeds, flat controls and invariance checks must all be retained.

## What this gate does not establish

The runner checks the protocol commit argument's syntax, leaves the static
`confirmation_generated` flag false, and supports resuming existing confirmation
JSON. The published remote preflight, complete inventory, actual zero-file
check and staged execution enforce the intended order for this run. Any later
confirmation interruption needs explicit prefix accounting and raw-result
validation before a resume can be accepted.

Evaluator truth and model-input selection share a trusted Python process;
there is no independent credential or process boundary around evaluator truth.
Event encoding supplies the simulator's single-visible-flip and no-idle-drift
prior. It also reduces length-16 inference to eight recurrent steps. A later
success cannot establish matched-inference-compute Cell architecture superiority,
learned event gating, autonomous representation discovery, production adoption
or RSI.
