# Original owner and real Notes process crash qualification

This is a source-bound qualification recipe. Results must record actual commit
and binary digests; the existence of the recipe or an ignored test is not a
passing receipt. Production Root/issuer wiring, native guest, power loss and
physical display/input are separate qualifications.

## Implementation paths

| Module | Responsibility |
| --- | --- |
| `hepta-memory/src/production_notes_previous.rs` | Match the explicitly selected old target/op ID to the original retained operation and expose only original recovery/retirement |
| `hepta-agentd/src/notes_recovery_process.rs` | Verify and seal helper bytes, create the private pair, bound startup, constrain child lifetime, restart only after its own observed reap |
| `hepta-agentd/src/production_writer_host.rs` | Associate predecessor recovery with the fixed current Notes destination without registering an old effects dispatcher |
| `hepta-agentd/src/notes_organ.rs` | Run the existing finite Notes control/reconciler after successful explicit predecessor attachment |
| `hepta-agentd/src/production_notes_crash_owner_tests.rs` | Original SQLite/FinalUse path with actual companion Session/App/helper processes and deliberate response loss |
| Desktop `ui/core/src/notes_store.rs` | Application-owned durable document, one pending receipt and exact last retirement acknowledgement |

## Scoped regression and compile commands

From `codex-rs`, use the repository's locked toolchain, dependencies and
`just test` recipe. The recipe runs the existing nextest wrapper with the
local profile and `--no-fail-fast`; these commands do not change its gates:

```sh
just test --locked -p codex-hepta-memory --lib -E 'test(notes_explicit_previous)'
just test --locked -p codex-hepta-memory --lib -E 'test(objective_sender::gate_tests::)'
just test --locked -p codex-hepta-agentd --lib --no-run
```

These are commands to run against the final assembled source. Restoring this
document or the test modules is not a record that they compiled or passed.
The last command compiles the library tests without executing them.

The memory tests use an explicitly simulated application channel. They verify
that absent, queued and mismatched operations are rejected before channel I/O,
attachment leaves the source cut unchanged, discovery is unnecessary, old
dispatch is refused, and committed source retirement can resume after the
original SQLite owner is closed and reopened. They are not real app tests.

The five `objective_sender::gate_tests` schedules retain their original
two-second sender deadline, twenty-millisecond pending-writer observation
and five simultaneous pool connections:

| Schedule | Required observation |
| --- | --- |
| Cancelled checkpoint with a controlled late completion | The same writer cannot commit an intervening occurrence; the fixture retains the exact captured cut |
| A writer already waiting on SQLite | Its transaction may begin after cancellation, but commit is refused and no probe table or new cut survives |
| Initial and replacement pool connections | Every implicit mutation is refused after the shared commit gate is fenced |
| Read-only reconciliation | The current cut can be read/confirmed without unfencing the generation or rearming either ticket |
| An exact-cut recovered generation | It keeps the exclusive store guard after checkpoint refusal; competing open and recovery remain refused |

The late-completion fixture writes only a test-owned in-memory value. It is
not an external checkpoint publisher. These schedules exercise the actual
temporary SQLite store and current permanent gate but do not qualify a
protected production checkpoint service, native process cleanup or power loss.
The twenty-millisecond check observes the transaction waiting behind the
checkpoint; it does not set a completion deadline for SQLite recovery.

## Actual companion test

The restored Linux companion case remains explicitly ignored by default.
Build the same Desktop source's `trill-session`, `trill-app-window` and
`trill-notes-recovery` beside each other. Record that source revision and all
three binary digests; do not substitute a different helper after startup.
The helper must include the
`TRILL_NOTES_RECOVERY_READY_V1` startup marker. Start an isolated test-owned
Xvfb/display, then use absolute paths:

```sh
TRILL_NOTES_PROBE_ISOLATED=1 \
HEPTA_NOTES_SESSION_BIN=/absolute/pinned-build/trill-session \
HEPTA_NOTES_CRASH_QUALIFICATION_OUTPUT=/absolute/evidence/notes-crash-owner.json \
just test --locked -p codex-hepta-agentd --lib \
  -E 'test(notes_actual_app_crash_original_owner_reopen_and_helper_ack_restart)' \
  --run-ignored ignored-only --nocapture --test-threads=1
```

The test uses a temporary Fleet and real original SQLite writer, an explicitly
test-only source authority/verifier and FinalUse issuer, and three actual
Desktop binaries. It sends one complete real effect through the original
dispatcher, discards that effect response, waits for the app's saved state,
SIGKILLs only its retained Notes child pidfd, and asks the same original Session
to reap it. It closes every original writer/store handle and reopens against
the independently retained exact current cut with that same fixture authority.

A second real Session creates a fresh current target. Its previous receipt
query must still return null. The original writer then attaches only the old
operation through the independent real helper. Its actual Observe receipt
must move source state from `Indeterminate` to `Committed`. A test wrapper
drops the first retirement response only after the helper has returned from
its durable retirement. After killing and reaping that helper, the same
original source retries its exact ACK against a second helper and receives
`already_released`.

Assertions cover exactly one effect entry and one fixture grant request, no
old dispatcher, unchanged fresh-incarnation document, unchanged old text and
revision across retirement/helper restart, exact target/payload/receipt hashes,
and two helper starts. Output includes real binary digests, source cuts, actual
application/retirement responses and the Session logs. It explicitly marks
production authority, native kernel, power-loss and pixel qualification false.
Read test logs on a failure; do not remove old locks, reset identity, manually
edit the source ledger or mark an unknown effect as failed to force a pass.

The finite Notes source entry and these tests establish no static-link result.
Agentd still has an App Server dependency; its validated finite runtime profile
does not prove code exclusion, the historical 8 MiB ELF / 16 MiB LOAD thresholds,
or native guest availability. Preserve the original full-daemon size rejection
and any failed or incomplete native run as separate evidence. Only a new
receipt for the exact assembled binary and requested qualification can close
those remaining items.
