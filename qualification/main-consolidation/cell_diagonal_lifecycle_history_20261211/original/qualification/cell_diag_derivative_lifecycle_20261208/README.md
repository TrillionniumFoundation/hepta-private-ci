# Fixed-version diagonal derivative trace: stream, recovery and delayed teaching

This research module closes a lifecycle gap left by the derivative reconstruction study [#8211](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8211): a derivative trace must remain bound to the checkpoint, ordered state rows and terminal teaching objective when it is saved, restored or taught later.
It emits raw gradient proposal bytes. It neither updates parameters nor issues evaluation, custody, calibration or adoption authority.

## Result

One bounded Colab CPU campaign passed both frozen cases, all 17 refusal cases and all three pending-target checks.
Each case resumed a jointly stored state/derivative trace in a new Python process. Immediate and delayed proposals were byte-identical, even after the active state advanced from terminal ordinal 5 to ordinal 7.
The 92 parameter derivatives matched the previously archived original BPTT gradients with maximum absolute error `1.1102230246251565e-16`; all three archived finite-difference grids passed the frozen tolerances.
These are reused fixtures and oracles, with **zero new independent tasks**, zero optimizer calls and zero new BPTT/finite-difference execution.
See [RESULTS.zh-CN.md](RESULTS.zh-CN.md), [QA.json](QA.json) and the exact outputs in `evidence.tar.gz`.

## Implementation and scope

`diag_trace.py` calls the actual unmodified `Model._step`, `Model._head` and stable source loss from [commit 60f4d38498221be8083edd5e7ab19b8c7fcc8de8](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/60f4d38498221be8083edd5e7ab19b8c7fcc8de8/scripts/hepta_pred1/models.py).
The exact source file and frozen input arrays are inside `frozen-source.tar.gz`; the source checksum is checked before import and again at guarded API boundaries.
The module stores one derivative per encoder parameter and batch row, using the diagonal kernel's known parameter-to-hidden-coordinate mapping.
The frozen readout contributes its direct parameter gradients as well as the hidden-state teaching vector.

The model version binds source bytes, configuration, dimensions, optimizer step and every parameter's layout and original bytes.
State-changing operations, snapshot/restore and teaching reject a changed version. Copying `h`/`e` getters and the ordinal getter expose retained state; they do not perform a fresh model-identity check or issue a validity receipt.
Stream identity, row order and contiguous observation ordinals are enforced.
A terminal ticket binds immutable terminal state/derivative bytes, action, target evidence identity, separate mask/weight commitment and loss version.
Later observations do not replace the terminal state used by that ticket.

Snapshot hashes are caller-pinned byte commitments, not proof of trusted custody, authenticity, freshness or global anti-rollback.
A taught checkpoint rejects local duplicate teaching, but restoring an older pending checkpoint can reproduce the same proposal; an owner ledger is still required for global deduplication.
The Python implementation assumes no concurrent parameter mutation and is not an isolation boundary against malicious code in the same process.
The original coarsened loss legally permits all-allowed zero-information targets; keeping such a ticket pending is this interface's deliberately narrower policy.

## Evidence layout

| File | Purpose |
| --- | --- |
| `PLAN.json`, `PROTOCOL.zh-CN.md` | Frozen cases, identities, thresholds, mathematical assumptions and budgets |
| `PRE_EXECUTION_SOURCE_MANIFEST.json` | Exact 19-file input manifest verified before the first Model import |
| `diag_trace.py`, `experiment.py` | Executed implementation and one-shot lifecycle campaign |
| `frozen-source.tar.gz` | Exact self-contained pre-execution bundle, including original operator and reused NPZ fixtures |
| `evidence.tar.gz` | Unmodified 70-member cloud archive: inputs, bootstrap, raw logs, every successful state prefix and 45 result artifacts |
| `qa_readback.py`, `QA.json` | Independent byte/array/log verification; no model import or operator call |
| `control.tar.gz` | Resource plans, failures, execution/collection/release records and local QA/format logs |
| `COST.json`, `FORMAT.json` | Actual counted work and exact repository formatting scope |
| `PUBLICATION_MANIFEST.json`, `PUBLICATION_SCAN.json` | Published byte identities and credential/signed-URL scan scope |

For a separately authorized reproduction, extract `frozen-source.tar.gz` into a new empty directory with an installed compatible Python/NumPy, then run `python experiment.py` there.
The campaign creates its results directory exclusively and does not silently overwrite prior evidence.
The original run used Python 3.13.18 / NumPy 2.4.6 on Colab CPU. No dependency downloads or GPU were used.
Reproduction is additional work; it is not part of this publication's one-campaign result.

## Remaining integration work

The next owner-facing boundary should bind the checkpoint, ordered stream, terminal event and target authority before accepting a raw proposal, and persist an idempotency key with the state/trace record.
Any parameter-version change must explicitly close/restart or replay the derivative trace; silently continuing old eligibility is outside this module's theorem.
Target authenticity and training/evaluation separation remain external contracts. A gradient proposal is not independent EVAL evidence.
Rust PlasticityV3 integration and any Q32 representation require a separate declared approximation/error policy and evidence; this study changes neither.
No claim of improved learning, agent quality, optimal kernel choice or recursive self-improvement follows from this lifecycle equivalence result.
