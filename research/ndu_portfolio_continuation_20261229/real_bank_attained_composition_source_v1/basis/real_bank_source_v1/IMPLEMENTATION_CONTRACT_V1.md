# Real I/S dual-version bank — implementation contract V1

Status: SOURCE_ONLY. Author AST/import/checkpoint/model/forward/test/provider/owner/ref calls are all zero.
This is a new Linux little-endian CPU namespace. Source129 and design acceptance ba1a4d4da9ce1bda928b229ce54186c89591dccf are preserved.

## 1. Public interface and real scope

acquire_bank(owner, request, *, work, trace) accepts the exact original JointOwner, exact BankRequest, exact inherited Work and fresh caller trace.
BankRequest holds a predeclared fresh run ID, frozen repository root, existing private-input root and the new source-generation SHA.
The same owner creates this explicit new run. There is no second owner, old-credit reuse, replacement ID, restore, epoch increment, acknowledgement or retry.
The new registry is not FourRegistry. This objective is not the old H36 completion/quality objective, and old controller admission has not been extended.

Exactly two components each contain image and speech against the same original target words and valid speech prefix.
Both use the original two step-100 parents. Component 0 stays unchanged; component 1 changes only decoder.2.bias by the declared CPU F32 addition of 1/16.
Four real independent original model instances are strictly loaded. Each has 22 F32 parameter tensors; allocated element counts are 68592/285024. All 88 storages must be distinct, finite and frozen in evaluation mode.
Six complete parameter passes preserve exact tree/tensor identities; only the two declared biases may differ between versions.
Actual before/after bias words are retained. No ideal real-difference or improved-quality claim is made. Equal predictions remain valid.
No stored prediction replaces a forward, and no output/test statistic selects the edit.

## 2. Original inputs, sources and execution path

The original manifest SHA remains b6d2861c39b179be92944c1842d0c64b5b23891ef7f0e81fa43b5845c487b998.
Its actual file lengths/SHA, selected checkpoint records and original configurations are checked; complete target tensors must reproduce the pinned original input-tree digests.
No private file is downloaded. Present availability and eventual installed Python/Torch/native environment are unobserved.
Actual loaded first-party sources are hashed against the inherited table. The new source-generation digest binds all 13 new files, including that table.
This checks observed file bytes, not hostile runtime monkeypatching or hardware attestation. The inherited trusted single-thread owner/library model remains.

ObservedAdapter delegates once to the exact original NeuralAdapter.execute_admitted; it does not implement an alternative numerical model.
Original JointForward.register/execute and JointOwner.admit_batch/complete_batch execute setup(1 ticket), initialize(5), readout(5), close(1).
There are eight real adapter calls: four stem initializations and four decoder readouts. Five logical members do not mean five OS processes.
There is no native planner, WAIT, TAIL, text/video inference, full-model convenience forward, optimizer or training.

The new run explicitly reserves (2477056 dense MAC, 8 neural calls, 184 events, 39040 logical output bytes), 12 operations and 64 MiB retained payload.
Original adapter hooks must match each quote. The bank sums actual committed bridge records and requires all eight attempts/returns.
The original resource-price projection is 278009600 ticks. Full physical/economic fee stays null.
Loading, editing, hashes, state copies, validation, serialization and SQLite have separate CPU/wall observations. They are not silently priced as zero in a future NDU objective.
Step timings overlap; do not sum nested timings as an independent total fee. Peak RSS is cumulative process Linux KiB, not a per-stage allocation or OS quota.

## 3. Noncircular durable close

The bank is constructed only after all four real readout outputs commit.
It includes complete target/output F32 words, all five bindings, actual registration/readout frontiers, tickets/outboxes, parameter/source identities and the declared close intent.
The intent binds the pre-frontier, expected revision 4, fixed close operation and zero-resource coordinator quote; it says close has not yet been observed.
It contains no future enclosing snapshot state/payload digest. It cannot certify its own yet-uncommitted transaction.
The original close transaction stores bank/edit canonical text inside the coordinator payload and stops it.

A separate postclose receipt comes from a single read-only transaction that observes the stopped coordinator, actual snapshot digests, committed close batch, all 12 tickets and every outbox.
It binds actual closed state to bank SHA without rewriting a prior caller exit or an unknown commit.
read_sealed_bank(owner, run_id, *, expected_objective, expected_source_generation, work, trace) can recover these originals without restore/ack/dispatch/model calls.
It requires the exact owner path/profile, run objective/limits, all bindings, epoch 0, revisions/status/pending fields, whole operation chains/batches and exact event order.
Final snapshot bytes/state digests and all unacknowledged outbox hashes are checked in the same transaction.
Each final model has the original adapter identity, two actual HCSN layer-state pairs, action_index 2, terminal phase and exactly one history output matching the outbox words.
Target bytes reproduce the original input identity; offline losses are rechecked with the original integer score_pair, with no model inference.

SealedBank is an immutable byte container, not a capability or producer attestation. A Prepared/True marker cannot authorize any actual owner operation.
The public reader derives the five bindings from the expected objective/source and checks real owner rows. It does not accept a fabricated quality object in place of that observation.
The bank remains independent-request I/S: same_context_multimodal=false and physical_joint_law=null.

## 4. Work, deadline and arithmetic

One caller Work is used everywhere; neither public entry creates another Work.
The original 100M hard limit and at-most-300-second absolute horizon remain. Prior caller reservations stay spent.
The conservative acquire logical bound is 93,248,532 units: at most 408 Meter steps plus 19,528 original score_pair unit charges, at most 19,936 Work.take entries.
These are bounded logical block/byte reservations, not a machine-instruction, CPU-second or completion-time guarantee.
Insufficient remaining budget/deadline may stop a valid acquisition after real owner admission. There is no refund or replacement execution.
Four preclose and four postclose original score_pair calls give eight loss checks, zero additional NN calls; exact loss numerator/denominator retains its original 313-bit bound.
The defined output is actual finite F32 words. No ideal-real neural or upstream calibration error is silently set to zero.

entry_units_before is sampled before the 98,304 entry charge; work_before is sampled after it.
Initial bounded counters below 2^63 plus this finite invocation stay below 2^64. This is local accounting, not global antirollback or proof of a sampling fact.
The fixed/elementary library counters must remain unchanged at final return; no NDU root is evaluated.

## 5. Failure and retention

Each local return is stored before its following checkpoint. A later deadline/cancellation keeps the return but leaves public returned=false.
The first observable exception and traceback are retained. New-layer close/rollback/annotation errors are bounded secondary objects; cleanup failure after otherwise successful work still fails.
Legacy execution/fail_batch/commit-unconfirmed behavior and original exception chains remain unchanged; this source does not claim to fix all legacy cleanup internals.
Partial create/register can leave a real partial run. Attempted stages, earlier returned objects and durable rows remain; unknown completion is never filled with zero.
If JointForward.register fails before returning a complete bridge, exact completed membership is not known from that return. The durable rows remain authoritative; no registration or forward is automatically retried.
Commit uncertainty permits same-run readonly observation only.

The caller trace preserves private originals, owner payload/outbox bytes, bank/edit/receipt, parameter identities, exceptions and native tensor/model returns.
The originals list alone has 64-file/16-MiB caps. It is not a general serializer, heap quota or completed transport.
Normal acquire retains 29 such records, at most 14,131,988 raw bytes. Source/model objects and overlapping copies are not mislabeled as published files.
Explicit new gates are bank256KiB/edit128KiB/receipt512KiB, controller snapshot1MiB, model snapshot256KiB, encoded output64KiB.
Original codec4MiB and owner64MiB limits are unchanged. A new readback cap failure may follow a real commit; it still cannot trigger a replacement run.
All raw targets, outputs, checkpoints and full bank payload are PRIVATE_REVIEW_ONLY. Source packets contain none of those actual bytes.

## 6. Remaining obligations

This is a real source acquisition path, not an always-deny stub, but no acquisition has been executed here.
Runtime must bind the real imported files, Torch environment, private inputs, owner, fresh run ID, OS resources and private capture before any actual.
Package import already requires Torch. The old Torch-free ordinary 512-MiB route is not assumed compatible.
Six ordinary metadata/failure tests are not eight-forward acquisition coverage.
No old167/oldH36 quality schema is forged. A future bank-to-family and new owner/controller objective admission remains required, with acquisition cost retained.
The bank alone proves neither quality improvement nor natural joint calibration nor global neural/dynamic-policy optimality.
