# Matched reflected-profile direction comparison

This source defines a fixed follow-up experiment. It uses the same reflected
network, numeric warm start, fixed physical constants, upper32 effective
coordinates, frozen134 parameters, and 24 batches of32 examples for three arms.
The scientific settings are in [EXECUTION_PROTOCOL.json](EXECUTION_PROTOCOL.json).
The source and protocol were frozen before the first scientific execution. Earlier
negative editing results and a positive full166 BP pilot motivated this
comparison; it is not an independent architecture benchmark.

## Completed Colab result

The original three-arm run completed once on a Colab CPU through hepta-runtime.
The complete [raw archive manifest](../../../qualification/hcsn-reflected-comparison/EVIDENCE.json) is bound to its
[result identity](RESULT_IDENTITY.json) and [cloud lifecycle](CLOUD_EXECUTION_RECEIPT.json).
Source, inputs, effective-coordinate preflight and all saved updates were
independently checked; regression and realization analyses use the original
saved records. See [the result review](RESULTS_REVIEW_ZH.md).

At the fixed endpoint, BP search and plain BP have byte-identical checkpoints
and predictions: development CE .8825013837894863 and1133/1495 correct.
Direct finishes at CE .8831634244285529 and1133 correct, against initial
.8831609065662771 and1135. Training windows are respectively17.048734187,
2.783270812 and18.219592977 seconds. Those windows include round artifacts but
exclude final evaluation, compilation, allocation and transfer. The observed
Direct method has no quality or timing advantage in this experiment.

A shared maximum direction norm did not enforce equal actual proposal sizes.
The previously linked `reflected_normalized_bp_20261221` source is absent from
the audited main commit `f3f73e2a24371ddea2d72e50733649bb4c50d298`; the bounded
ref/source lookup did not recover it. The independently implemented
[20261222 normalized-BP continuation](../reflected_normalized_bp_20261222/)
addresses this issue with its own source and execution identity. It is a new
follow-up, not a recovered historical implementation or an original fourth arm.

The [target realization bound](DIRECT_REALIZATION_BOUND.md) and
[drive-residual propagation bound](DRIVE_RESIDUAL_PROPAGATION.md) explain the
remaining mathematical link between a descending artificial target and a
freely running candidate. Their assumptions and numerical scope are explicit.

## Restore the original evidence

The 21,510,946-byte archive is retained in the recorded Git commit and complete
recovery repository. Restore it into a fresh directory outside the source tree:

```sh
python qualification/hcsn-reflected-comparison/restore_evidence.py --output /tmp/hcsn-reflected-evidence
```

For a shallow checkout, pass `--repository` pointing to a complete recovery
repository. The restorer checks the original byte length, SHA256 and Git blob
identity before writing. It preserves every original result and performs zero
scientific executions. The ridge/RLS and CE consumers accept the restored file
through `--archive`; their protocol and recorded results remain unchanged.

## Frozen original protocol

| Arm | Direction | Selection |
| --- | --- | --- |
| `bp_search` | Native full166 VJP projected and transformed to effective upper32; negative mean CE gradient times .01 | Shared eight-point actual free-forward search |
| `direct_search` | Reachable fixed-head CE targets, forced reflected law and current-anchor constrained drive regression | The same eight-point search |
| `plain_bp` | Same effective BP rule and direction cap | Legal fixed update at tau=1, without an improvement gate or candidate forwards |

Every direction has a single infinity-norm cap .01. Search uses the fixed order
`[-1,-.5,-.25,-.125,1,.5,.25,.125]`. All legal candidates are evaluated. A candidate
must decrease current-batch mean CE by more than1e-10 and must not reduce its
correct count. The smallest CE wins; exact ties retain the listed order. Plain BP
has a different query budget and is reported separately.

Only positive Call/Risk gains use an inverse softplus on installation. Unchanged
gains skip this inversion, preserving zero edits bit for bit. The gain floor is
checked on both requested and actually installed coefficients; an invalid
roundtrip rejects the whole candidate without clipping. Every legal candidate
and checkpoint is compared with the original initializer on all134 frozen raw
coordinates.

## Native commands

The root builds the std-only entry point using a generic Linux binary, without
`target-cpu=native`, and records source/compiler/binary identities. For example:

```sh
rustc --edition=2024 -O tools/hcsn/reflected_comparison_20261221/comparison.rs -o comparison
```

Execution is five separate processes, with all output directories initially
absent. The outer owner binds input, source, binary, host, CPU-affinity and
preflight identities before launching them:

```sh
./comparison preflight initializer.f64le fit_inputs.bin preflight
./comparison initial initializer.f64le fit_inputs.bin development_inputs.bin preflight initial
./comparison arm bp_search initializer.f64le fit_inputs.bin development_inputs.bin preflight bp_search
./comparison arm direct_search initializer.f64le fit_inputs.bin development_inputs.bin preflight direct_search
./comparison arm plain_bp initializer.f64le fit_inputs.bin development_inputs.bin preflight plain_bp
```

Each arm restarts from the original initializer, never from the preceding arm or
the earlier full166 pilot endpoint. The initializer is an explicit166-value
little-endian binary64 research array, not an old model wire format. Original
fixtures are restored from the pinned parent archive by the outer owner. No
official-test file is used.

Preflight reads only fit sample17. It saves64 effective-coordinate FD comparisons
at1e-5 and1e-6, each with actual plus/minus CE values and requested/installed
coordinates. `perturbations/` contains all128 actual parameter arrays;
`PERTURBED_PREDICTIONS.csv` has two rows per check, plus then minus, with complete
features/logits. The baseline is the sole retained primal used by its VJP. The
threshold is `abs(analytic-FD)/(1+abs(analytic)+abs(FD)) <= 5e-6`.

`PASSED` is written only after successful qualification and summary/receipt
writes. Subsequent native stages require its exact marker and initializer-byte
identity. The outer owner also validates the successful preflight summary/work
and hashes before each stage. Previous750 whole-network qualifications are
inherited and are not rerun here.

The initial stage evaluates fit256 and exposed development1495 once. Each arm
uses `(37*(32*round+j)+17)%1000` for its24 training batches, saves its final
checkpoint, and only then reads development for one fixed endpoint evaluation.
The final fit panel is `(37*i+17)%1000`, i=0..255; these examples are included in
training and are not a holdout. Development never selects a direction, candidate,
round count, or endpoint.

## Evidence and work accounting

Each stage writes `INVOCATION.json`, atomic `WORK.json`, `SUMMARY.json` and
`TIMING.json`. Arms save `INITIAL.f64le`, `UPDATE_00.f64le` through
`UPDATE_23.f64le`, `FINAL.f64le`, and endpoint prediction CSVs. Every round saves
the32 indices/labels, baseline predictions, directions, selection, effective
coordinates and timing. BP also saves its full166 mean raw gradient and the
effective32 gradient. Search candidates retain their actual parameter arrays,
requested/installed coefficients, complete predictions, CE, accuracy and
eligibility. Invalid candidates retain reasons, with no invented predictions.

Direct receives the driver's already-computed32 retained primals. Its extra
target/reachability/forced-law/regression work is recorded in the round's
`direct/` files and `DIRECT_WORK.json`; see [DIRECT_METHOD.md](DIRECT_METHOD.md).
Expected numerical infeasibility returns an unusable proposal and leaves
eight explicit `not_attempted_unusable_direction` records. Structural failures,
unexpected law/phase failures and I/O failures abort with partial evidence.

Forward and VJP attempts are recorded before expensive calls, successes and
completed steps after return. An unfinished operation stays in `in_flight`;
its unreported internal work is unknown, not zero. `candidate_rejected` counts
illegal installations and evaluated candidates failing the acceptance gate;
acceptable but unchosen candidates are retained without being counted as gate
failures. Plain update attempts/applied counts are separate from search.

The two BP arms compute all166 parameter gradients and all input cotangents
before using effective upper32. Their measured cost is not a lower bound for an
optimized upper32-only implementation. Direct computes no body VJP/JVP, but it
uses the analytic output CE error and global free-forward feedback. It is not
globally derivative-free or an elimination of credit assignment.

Successful preflight uses1 retained forward,1 VJP and128 omitted forwards. Shared
initial and each final endpoint use1751 omitted forwards. Each arm uses768
retained training forwards. A fully usable/legal search arm adds6144 candidate
forwards; actual rejected or unused queries are reported instead of imputing
this cap. Direct's forced law, phase calls and all small solves are additional
work, not free operations.

Native timing scopes state exactly where their last receipt is written. Outer
process wall includes final receipts and exit; outer job timing also includes
input preparation and archival. Nested timing intervals must not be added again
to process totals. Fixed process order and one run cannot establish a stable
runtime advantage. Quality, actual work and complete cost must be assessed
together, and exposed development does not establish independent generalization.
