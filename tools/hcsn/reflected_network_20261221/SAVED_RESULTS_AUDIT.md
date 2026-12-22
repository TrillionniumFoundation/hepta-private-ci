# Independent saved-data audit: reflected network

Date: 2026-12-21. Outcome: **4,680 distinct composite checks, zero inconsistencies**. No model forward, native program, VJP, finite-difference evaluation, training step or oracle was rerun. All 78 files in the retained execution tree were unchanged after auditing. The machine-readable report is [SAVED_RESULTS_AUDIT.json](SAVED_RESULTS_AUDIT.json); the independent arithmetic script is [audit_saved_results.py](audit_saved_results.py).

## Reproduction

The script requires only the Python standard library. Supply the original bundle directory containing RESULTS.zip, INPUT.zip, RAW_RESULT_IDENTITY.json, FROZEN_EXPECTED.json, run_local_bundle.py and the complete retained execution tree. It writes only its own audit JSON in the selected output directory:

    python tools/hcsn/reflected_network_20261221/audit_saved_results.py \
      --bundle /path/to/reflected_network_v1 \
      --output-dir /path/to/new-audit-output \
      --repo-root /path/to/hepta-private-ci

The optional checkout argument also observes current frozen-source identities and checks the pinned historical raw model's numeric parameter tail. The successful RESULTS.zip intentionally excludes the two reconstructable binaries; for a repeat audit that also verifies their actual bytes, the original retained execution directory must contain them. This script never recompiles them. Missing evidence is an error, not an instruction to run a model.

The audit count is an inventory of meaningful comparisons: each whole-network or local FD row is one composite check, each evaluation row is one composite label/CE/prediction/readout check, and each SGD update is one complete 166-coordinate vector check. It is not a number of statistically independent samples. Complete group counts are in the JSON.

## Identity and scope

The result ZIP has SHA-256 94472892e6683380c82bc417c800b60b46fc2dcfd6655386feb2acaa89803dcd, 1,541,073 bytes and 76 members. Every member was checked byte for byte against the retained execution. The 28-member input ZIP, source-freeze receipt, all pinned sources, initializer, input fixtures, parent law archive, both compiled binaries and every process output stream were checked against their recorded identities.

The source commit is 4556b5f248d6c192203ce439cd6d0a684ed311db. Every observed frozen-source file in the current checkout matched the execution snapshot at audit time. The old kernel hash remained dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28; the reflected field/law dependency remained 8359cf5ee4edd65c6a9a2a56dfe85be061be1f75a1f47c2d2737f29f5e91f9cc.

The initializer SHA-256 is a009c7ad20d62c2f179f429fa87ac59add1a40bd5bfb8432aa4a48a2d186e0e9. Its exact binary64 values match the pinned historical inspection, the pilot's initial parameter snapshot, and the last 1,328 bytes of the pinned original trained raw checkpoint. Both input fixtures matched the frozen hashes, HCSNI01 format, counts, finite feature encoding and label range. Official test data was not opened.

## What was independently recalculated

| Saved evidence | Recalculation | Outcome |
| --- | --- | --- |
| 750 whole-network FD rows | Exact registered keys, analytic-gradient linkage, repeated-step analytic consistency, error denominator and threshold | All pass; maximum scaled error 5.418033918e-9 |
| 134 local FD rows | Exact law/phase/cell/channel/direction/step keys and local scaled-error arithmetic | All pass; maximum scaled error 4.583708770e-10 |
| Saved sample-17 gradient | 166+400 coverage; all matching FD analytic entries; independent CE and 90 head derivatives from initial-fit features/logits | Consistent; final-time five input gradients zero |
| Four evaluation CSV files, 3,502 rows | Input-label linkage, bounded/finite features, ten logits from saved head and features, CE, argmax, aggregate metrics | All readout logits reproduce exactly; maximum row CE difference 1.7763568394e-15 |
| 24 parameter snapshots and 3,984 gradient entries | Every full-vector SGD step; gradient/change norms; schedule endpoints; elapsed and reverse-step counters | All 3,984 coordinates reconstruct bitwise exactly |
| First training batch | CE and 90 mean head-gradient coordinates from its 32 saved initial-fit rows | Independently consistent |
| Final endpoint | Final bytes equal update 23; initial/final norms and changes by all parameter blocks | All 76 body and all 90 head parameters changed |
| Predictions before/after | Paired changed indices and correct-count reconciliation | Development 11 gains minus eight losses = net three |
| Process receipts | Source/stream hashes, successful phase order, prerequisite gate, complete counters and nested clocks | All consistent; no failed network phase or unknown work recorded |

The fit panel contains 256 of the 768 distinct examples used for training. It is a training panel, not a held-out evaluation. Recomputed fit CE changed from 0.8309671709835367 to 0.8280917655270139, but correct predictions changed from 195 to 194. Development CE changed from 0.8831609065662779 to 0.8798503950820756 and correct predictions from 1,135 to 1,138 out of 1,495. There were 26 development prediction changes, of which seven changed between two wrong classes. All changed indices are retained in the JSON.

No checkpoint was selected by development quality. The fixed final 24-update checkpoint was retained. The protocol prescribed one initial and one final development evaluation; the saved files, source schedule and counters agree. The development set had already been exposed in earlier work, and a single three-example net gain is not a claim of independent generalization or a win against a baseline.

## Evidence that cannot be reconstructed without another scientific run

The FD tables retain analytic derivatives and final finite-difference estimates. They do not retain the plus/minus model outputs, so this audit can independently recalculate error arithmetic and coverage, but not independently reconstruct the central differences themselves. B3/mixed full cotangent vectors are not separately retained. No missing perturbed forward was rerun.

The complete parameter trajectory and mean gradient at every update are saved. This proves exact agreement with the declared SGD update rule. Per-example training logits after update zero are not saved, so most mean gradients and batch losses cannot be independently regenerated from the archive. The first batch is an exception because its initial features/logits are present in the initial-fit evaluation.

Full probability trajectories, retained/omitted primal pairs and saturation states are not saved. Their mass extrema, equality and legality flags remain native reported summaries. The audit checks those summaries against gates, counters and source identity; it does not describe them as independently reexecuted. The largest recorded training/evaluation mass errors, 3.2196467714e-15 and 3.3306690739e-15, must be read with that scope.

## Work and nonoverlapping costs

Whole-network qualification used 1,503 omitted forwards, two retained forwards, two VJP calls and 96 reverse time steps. Training used 768 retained forwards, 768 VJP calls and 61,440 reverse time steps. Four evaluations used 3,502 omitted forwards. The total is 5,775 network forwards and 770 network VJP calls. The 13 local law evaluations, one law pullback, 256 phase observations and 16 phase pullbacks are separately accounted operations.

The four disjoint process phases total 49.758509492 wall seconds and 50.462201 CPU seconds. The full executor window through archive creation was 56.313383415 seconds. The 1.713327064-second archive timer is inside that window. Formatting was outside it and took 5.883285541 seconds. Native training took 3.428742760 seconds, nested within the 15.642069469-second pilot process that also performed evaluations. Native and phase timers are not summed twice.

The prior reflected-law qualification archive was reused, with its historical successful and failed evidence retained. It adds zero repeated law-qualification work to this execution. The inherited initializer's original training cost and unmeasured preparation/transport remain unknown, not zero. These clocks do not provide a from-scratch or quality-matched speedup claim.

The audit itself used 1.594550422 wall seconds and 1.523414200 CPU seconds before writing its JSON. Its script hash is bound in that JSON. Source evidence was never modified. See [RESULT_REPORT.md](RESULT_REPORT.md) for the scientific interpretation and limits.
