# Staged Cell / async Sequence Reader bridge V1

This library integration consumes an already selected complete Cell definition
table, an admitted immutable feature sequence/artifact, the existing ordinary
`Assigned` inference owner, and the original Unix authorizer/worker. It does not
activate Agentd, issue authority, create reservations, settle tokens, select a
cohort, adopt learned parameters, or implement a Cell/Circuit admission owner.

## Input and model contracts

The input is a bounded canonical serialization of already admitted Q24 sequence
features, not raw text/image/audio requiring a physical stem Encoder. Its tag,
complete sequence identity digest, original expiry, dimensions, all Q24 values,
mask, and every x/y/time coordinate are decoded. Rebuilding the immutable V3
sequence must equal the held source in full, without truncation. The Cell source
frontier must equal the admitted sequence's original source-frontier digest.
Scope/principal/purpose/Cell-Circuit compatibility still requires real external
host admission; comparing hashes alone does not establish those facts.

The original scalar Reader cannot satisfy the Cell width of 5..=256. This
profile explicitly defines `drive = scalar * e_index` and `prediction = 0` at
a fixed width/index. All zero coordinates are part of this model definition.
The new head, manifest and runtime identity bind that profile and the codec/
projection source fingerprint, alongside C's actual executable profile. Scalar
weights remain the actual artifact's weights. The complete new request is
fixed before acquisition. The original numerical Reader runs once, then the
declared projection produces an observation; B creates its new full receipt.
No old scalar receipt is padded, relabelled or accepted under a different digest.

The Cell operation digest stays `request.input_digest`. It binds the complete
original input, snapshot, revision/epoch, mask, encoding and definition. The
independent admitted source-use digest stays `snapshot.source_digest`; V2 and
FinalUse bind both. The original V1 and V2 wire formats are unchanged.

## Staged owner lifecycle

1. `prepare_deferred_step` runs the original enter/encode path without writing.
   Exact completed operations return the stored receipt immediately. A fresh
   opaque, non-cloneable token binds the complete cohort and original snapshot.
2. The host selects the existing ordinary owner for the exact complete plan.
   The bridge validates its binding, requires `Assigned`, and rejects preexisting
   worker/control facts before Cell pending. No assignment is created here.
3. `admit_deferred_step` rechecks the original cohort/snapshot, then uses the
   witnessed Cell journal admission with `host_queue_age = None`. The original
   pending, capacity, reset, epoch and uncertain-write rules remain active.
4. E synchronizes its original 40-byte attempt fence before its first issuer
   await. Denied, unsupported, disconnected and cancelled attempts remain fenced.
   D returns an unclaimed grant and the existing worker owns the sole claim.
5. After B's worker/control intent writes and real Unix/FinalUse checks, the
   private Cell backend samples the original Cell clock, checks its independent
   deadline and queue bound, then calls the original numeric Reader. No await or
   durable write occurs between that sample and the synchronous numeric call.
   C retains its source-expiry check. These checks do not manufacture a missing
   source/Cell/Circuit lease or waive the new operation's revocation checks.
6. After synchronous dispatch returns, including errors, the original queue
   sample is recorded through the existing Cell owner. An uncertain write is
   propagated for `recover_journal`; no zero or recovery-time replacement exists.
7. The bridge reads the original control and matching worker completion facts,
   then uses the unmodified Cell recover/decide/commit. Original state and receipt
   commit atomically; late resolution retains measured usage and abstains.

`recover_cell_step` never contacts the issuer, acquires a grant, submits/reserves,
executes a model, or resets state. If cancellation/process loss left no original
queue sample, it returns `UnmeasuredQueueCost` and retains pending. Missing or
uncertain two-WAL facts remain unresolved. Such states are not retry permission.
The caller must retain the original raw input, exact selected profile/source,
complete ordered cohort, persistent Cell clock epoch and original owner files.

The acquisition file requires independently opened handles for contenders, not
cloned/duplicated/inherited aliases manipulating shared locks/seek/bytes. The
host owns stable file-to-request mappings and directory-entry persistence.
Concurrent duplicate physical owners for one logical partition are unsupported.

## Measurements and evidence scope

The queue sample starts before Cell admission and includes journal writes,
issuer wait and B intent writes up to the numeric backend boundary. It does not
include earlier caller queue time. Model latency covers synchronous scalar
provider evaluation, RSS observations and projection. Neither is full host wall
time or energy. The supplied resource sample retains only its own semantics.

Reported known numeric Vec payload is `8 * (4*rows + 2*width + 2 + 2*features)`:
four Reader scratch vectors, two scalar/two projected outputs, and two input
copies in the new execution segment. It is not allocator overhead, all host
allocation, simultaneous-live bytes or a physical peak; sampled RSS is separate.

Functional fixtures use real Unix transport, original verifier, actual Q24
Reader, full control/worker WALs and witnessed Cell journals. Their issuer,
source and reservation selections are test fixtures, not deployed authority.
Cold reopen tests mean same-process drop/open, not an independent OS restart.
The Cell state contains a sparse checkpoint and execution receipts, not optimizer
state or training-observation consumption. No RSI or plasticity claim follows.
