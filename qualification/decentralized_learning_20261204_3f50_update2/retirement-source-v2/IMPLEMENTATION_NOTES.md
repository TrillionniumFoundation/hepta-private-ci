# Unpublished-operation retirement B1 — source revision 2

Status: **SOURCE_ONLY, preformat, not compiled or executed.** The separate Witness A qualification is unchanged and is not attributed to these B1 changes. The exact first revision and its review remain preserved.

## Why the first revision was incomplete

Root review identified a real liveness defect in v1's reuse of `write_create_only_or_exact`: a failed or interrupted write after `create_new` could leave partial bytes at the final `.retired` name. Both explicit retry and cold open decoded that final file before any reconciliation, so neither could finish or safely discard it. The v1 path-obstruction test did not cover this write interval. V1 is retained as `SOURCE_ONLY_OPEN_PARTIAL_CANONICAL_WRITE_LIVENESS`; it was not compiled, tested or deployed.

V2 changes five of the same ten candidate paths. It does not alter the original publication checkpoint writer, witnesses, receipts, CURRENT, withdrawal-chain rules or the underlying A fix.

## Atomic terminal installation and recovery

The new profile is explicitly Unix-only and requires a filesystem supporting same-directory atomic hard-link creation plus file and directory `fsync`. Non-Unix hosts return `RetirementNotPermitted` before retirement filesystem effects. An existing terminal record on an unsupported cold-open host is refused, not silently discarded. Ordinary Service startup and publication without retirement keep their existing platform behavior. Hard-link failure on Unix is also an error; there is no fallback that overwrites a name.

The original lifetime exclusive OS writer lock and an exclusive mutable Host borrow cover the entire CURRENT check through terminal installation. The contract still assumes one canonical owner store, no external replacement of its lock inode and no hostile raw filesystem mutation or downgrade to code that ignores retirement.

The exact new write order is:

1. Revalidate actual contiguous original checkpoint, real withdrawal prefix advancement, current writer and authenticated CURRENT at the original predecessor.
2. If the final record is already present, require its exact canonical bytes and original checkpoint, sync that file, clean this operation's reserved staging name, sync the directory and read back the same historical record.
3. Otherwise remove only a regular file at `<operation-digest>.retiring`; this name is disposable staging and never evidence of retirement. Symlinks, directories and special files are refused. An existing hard link is only unlinked at this reserved name; its inode is never truncated.
4. Create the staging file with `create_new`, write all bytes and sync the complete file. Failure here leaves no new canonical record.
5. Atomically install `<operation-digest>.retired` with `hard_link`. This is create-only. If the destination exists, require exact bytes and sync it; unknown, conflicting or partial canonical bytes are never overwritten or repaired.
6. Remove the staging name, sync its directory and perform the existing exact retirement readback. Only then may the Service release its recovery fence.

A pre-install interruption leaves a disposable prefix or complete staging file, which a later explicitly authorized retirement rebuilds after rechecking the actual owner state. An interruption after installation can leave the complete canonical record and a second link, or only the complete canonical record with uncertain directory durability. Explicit retry and cold reconciliation sync the exact canonical record and directory and remove residual staging. Any cleanup, sync or readback error keeps the uncertainty fence. Original phases and historical receipts stay unchanged.

This is a source ordering argument under the stated OS/filesystem contract. The authored fixtures exercise real files and reachable boundary states. They do not execute power-loss injection or make a universal claim about arbitrary filesystems.

## Exact authority and history boundary

The existing Service remains the real caller, accepting only operation ID and trusted host time. It resolves the actual installed withdrawal registry, storage binding and owner checkpoint. No client-supplied retirement receipt, replacement head, phase or invented dataset digest is accepted as authority. Public retirement receipts always carry DENY_ALL.

`owner_trust_digest` and `retiring_writer_lease_digest` in the terminal record describe history from this trusted store. They are not portable signatures or current grants. Current writer, storage binding, withdrawal scope and actual frontier prefix are still checked independently. A legitimate same-store trust or lease rotation need not equal those historical values; that does not authorize cross-store import, arbitrary scope migration or unverified copying of records. Existing valid checkpoint bytes must still match exactly. No withdrawal frontier is rolled back.

First retirement still permits only Prepared, PayloadDurable or RegistryDurable with CURRENT at its exact predecessor or the original authenticated genesis absence. Already-CURRENT or WitnessDurable/ACK states remain refused. A later valid CURRENT does not invalidate an already established historical retirement. Every original effect route, including PFT sidecar/contract guards, rejects the retired operation; an old retained transaction cannot revive it. The Service's ordinary publish-error path does not reconstruct a recovery fence for a known retired operation, while uncertain reads stay fenced.

## Authored tests and qualification boundary

The original seven new normal tests and one child-only ignored entry remain. V2 adds two normal tests, for nine new normal tests in total on Unix. No existing original package test or original skip rule is removed or filtered.

The two added tests use real temporary owners and original signed configurations. They cover partial and complete uninstalled staging files, cold open refusing to treat staging as authority, normal authorized retirement after that cut, a complete installed canonical record with a residual hard link, cleanup failure after canonical installation, exact retry, symlink refusal, nontruncation of another hard link, and partial canonical refusal with byte-for-byte preservation even when a complete staging file exists. Original checkpoint/phase and the Service recovery fence are asserted throughout.

All nine new tests are definitions only. The sole native owner must run the full original package gate against the final formatted identity, require all nine names and the real process-lock parent, and account for three named child-only skips: the original two plus the new retirement child. The source review does not predict or substitute actual execution counts. No models, training, pressure jobs or benchmarks are requested.

The coherent production transition, effect guards, startup reconciliation and meaningful failure controls exceed the line-count guidance after natural formatting. They are kept together because publishing a retirement writer without its guards would be unsafe, while guards with no creator would be unused partial behavior. No assertion is removed and no formatting is compressed to meet a threshold.

**B2 remains OPEN:** a candidate that already became CURRENT but is not acknowledged when withdrawal advances requires its own recovery rule. B1 does not convert it into an unpublished abort. Garbage collection, external tamper recovery, arbitrary store migration and rollback are not supplied by this change.
