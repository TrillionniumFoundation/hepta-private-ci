# Withdrawal frontier retention

The artifact owner persists its original physical withdrawal frontier and can
retain a local numbered floor. The caller authenticates the source, supplies its
complete scoped history and independently retains a freshness floor. Local
retention adds restart constraints; it grants no source authority, notice
distribution, remote erasure or FinalUse capability.

## Select the opening contract explicitly

| Service entry point | Contract |
| --- | --- |
| `open` | Retains unmarked compatibility initialization. An existing numbered floor is still validated; an existing enablement marker selects anchored checks. |
| `open_with_durable_withdrawals` | Requires the Unix numbered floor, but an unmarked store may initialize one. An existing marker selects anchored checks. |
| `enable_anchored_withdrawals` | Explicitly initializes or adopts local floor state from the authenticated supplied frontier. Returns only after floor, CURRENT, marker and directory synchronization. |
| `open_with_anchored_withdrawals` | Requires prior enablement, actual CURRENT, the floor namespace and every committed floor record. It does not initialize missing acknowledged state. |

The host must retain its decision to use require-existing reopen on subsequent
starts. A deleted marker cannot be inferred by an older unmarked compatibility
call. Explicit adoption authorizes initialization; it must not be used as an
automatic fallback when strict reopen fails. A malformed existing marker is
never replaced by adoption.

The owner writer fence remains the serialization authority. Startup resolves
enablement once before opening the host and again after acquiring the original
writer and observation-exclusive fences. The second check catches enablement
completed by a preceding owner. Anchored startup keeps the observation guard
until its local durability work is complete, or retains it for the original
publication recovery requirement.

## Physical records

| Path | Meaning |
| --- | --- |
| `writer/withdrawal-floor-v1/NNNN.v1` | Immutable exact numbered prefix. `0000.v1` is genesis; each following record names the corresponding retained prefix. |
| `withdrawal.CURRENT` | The original canonical complete withdrawal snapshot, bound to the storage owner. This is separate from artifact publication CURRENT. |
| `withdrawal.pending` | The original publication intent binding the actual predecessor bytes to the exact target bytes. |
| `withdrawal.next` | Staging for the original complete target snapshot. |
| `writer/withdrawal-durable-enabled-v1` | Independent immutable enablement marker, outside the numbered floor namespace. |

Numbered floor records use `HEPTA-ARTIFACT-WITHDRAWAL-FLOOR-V1` and bind artifact
registry ID, withdrawal scope, storage binding, sequence and exact chain head.
They are at most 4096 bytes. The existing 4096-source-record bound permits 4097
numbered entries including genesis. Names must be contiguous and every retained
record must match the corresponding complete supplied prefix; a matching latest
head cannot conceal an earlier mismatch.

The marker uses `HEPTA-ARTIFACT-WITHDRAWAL-ANCHOR-V1` and binds registry, scope,
storage binding, initial record count and the digest of that initial prefix's
canonical original snapshot. It is bounded at 4096 bytes and remains unchanged
after adoption. Actual `withdrawal.CURRENT` identifies later committed prefixes.
This layout does not reinterpret the historical `WITHDRAWAL-FRONTIER.v1` pointer
or its differently named floor/staging files as current records.

Original snapshot decoding verifies the scoped record sequence and canonical
encoding. Each floor read validates regular/private/single-link state and the
opened FD against the original and current path device/inode before and after
reading. Marker reads use the same checks. Existing exact files are synchronized
through their validated handles. Symlinks, hard links, nonprivate modes, unknown
entries, gaps, foreign bytes and partial immutable records remain errors.
Protected ancestors and independently authenticated source input remain host
responsibilities.

## Startup validation and commitment

For require-existing reopen, a missing marker is rejected before host creation.
Once the original fences are held, the owner inspects the existing CURRENT,
pending and next bytes without repairing them. It requires the supplied frontier
to extend actual CURRENT and validates the marker against CURRENT's exact initial
prefix. Every numbered record through actual CURRENT must already exist. A
shorter contiguous directory is therefore not accepted as an interrupted write
when its missing suffix has already been committed.

Only an exact contiguous target suffix beyond actual CURRENT may still be absent.
For a valid transition, the original pending intent fences independent readers
before the numbered floor advances. The owner persists and synchronizes all
required floor entries, completes CURRENT using the original next/rename and
directory synchronization protocol, and removes the intent only after exact
completion. Existing immutable records are revalidated and resynchronized;
corrupt bytes are never truncated into an expected record.

During explicit adoption, absent unmarked state is allowed only after the
supplied input and any existing bytes are validated. The marker is created last,
with create-only mode 0600, then its FD, writer directory and store root are
synchronized before a service is returned. A failure before marker creation
does not establish successful enablement. A partial marker is a failure requiring
explicit handling, not permission to overwrite it. A complete exact marker from
an uncertain synchronization can be checked and synchronized again.

Strict validation precedes withdrawal staging or repair. The existing host's
other layout/open responsibilities retain their own contract; this is not a
blanket promise that opening every arbitrary damaged store has no unrelated
filesystem effect.

## Exact pending recovery

The original `withdrawal.pending` and `withdrawal.next` protocol remains active.
Before rename, retained pending bytes must be an exact prefix of the intent for
actual CURRENT and the configured target, and retained next bytes must be an
exact prefix of that target. A next record without an intent or foreign staging
bytes are rejected without repair. CURRENT, pending and next are reread unchanged
before the pure inspection returns.

If a complete intent already names actual CURRENT, the caller first supplies
that exact target to finish recovery. It cannot combine that cleanup with a later
extension. After recovery settles, a separate installation may extend the
frontier. Original readers refuse unresolved staging. Exact partial staging can
be completed by the same fenced writer; partial immutable floor records cannot.
This preserves the current recovery protocol rather than the historical rule
that refused every partial staging file.

## Live installation and failure state

`install_withdrawal_frontier` first checks drain state, scope and the complete
in-memory prefix. A stale, shorter or forked input fails before assignment.
For an accepted extension, the service retains the newer memory frontier and
sets its withdrawal-uncertainty flag before performing durable work. Anchored
validation runs before creating new withdrawal staging bytes.

If that validation or subsequent persistence fails, the service does not restore
older memory and thereby make already-withdrawn data eligible again. The newer
frontier and uncertainty state remain; current-view acquisition, revalidation
and publication continue to be fenced until exact recovery succeeds. The same
frontier may be retried after the concrete obstruction is resolved. This differs
from the historical implementation's old-memory rollback and draining flag.

Ready status is a process-local observation, not a filesystem monitor. The
existing guarded service paths recheck settlement and the physical anchor when
used. Historical receipt lookup is separate from a grant of current authority.
No historical numbered floor is garbage-collected by this implementation.

## Loss detection and remaining recovery ownership

A required missing marker, missing namespace, missing CURRENT or missing floor
entry through actual CURRENT is an error before withdrawal staging. When the
marker survives, compatibility opening APIs also enforce those anchored checks.
Prior-prefix corruption and linked files cannot be hidden by a complete latest
record. The new tests exercise these losses and compare the retained store's
paths, inode/mode/link metadata and complete bytes before and after rejection.

The marker fixes the initial adoption prefix, not an external monotonically
increasing counter. A complete surviving floor plus an authenticated extension
can still complete an older CURRENT through the original exact recovery path.
Coordinated rollback of marker, CURRENT and floor records requires an independently
retained freshness floor to detect. An initially forgotten notice cannot be
reconstructed during adoption. The host must preserve its require-existing mode
choice even if the local marker disappears.

The file/directory synchronization implementation remains Unix-only; these
contracts do not establish a Windows power-loss profile. Source regressions
describe real owner-directory, restart, pending-prefix, private-file and failure
state scenarios; their presence is not an execution or physical power-loss result.
Cross-owner distribution, source signatures, affected-artifact CURRENT publication,
consumer grants and irreversible effects retain their existing owners.
