# Persisted HIA Cell state under the existing owner transaction

This package connects the previously qualified HIA Q24 vector-state artifact to
version-bound, persisted state and idempotent receipts. It does not accept models
or create another candidate-adoption owner. The companion joint-adoption package
owns snapshot acceptance and can call this adapter inside its final consumer
transaction. The standalone qualification uses an explicitly synthetic caller.

## Artifact and numerical identity

`NativeKernel` validates the retained manifest, archive and every archive member,
the current HIA source, recorded Core identity and native shared-library bytes.
Only the pinned Linux x86-64 artifact is loaded. The source is
`../cell_biomimetic_kernel/vector_state_q24.hepta`, the archive is
`../cell_biomimetic_kernel/evidence/vector_state_run_01/native_artifacts.tar.gz`.
All exact identities are in `hia_state.PINS` and each native receipt.

The artifact was compiled with Hepta `1f42d962952a9ab76ac9d09be453d074e587b7fb`.
This package executes those archived machine bytes again. It does not perform or
claim a fresh compile, self-hosting, current-compiler qualification, live RX-byte
attestation, a complete Rust sparse tick, parameter training or RSI.

The numerical operation is round-to-nearest-even Q24 decay plus correlation,
followed when necessary by global radial L1 scaling and truncation toward zero.
The state satisfies `sum(abs(e_i)) <= 4 * 2**24`. The adapter admits production
widths 5–256. The previous isolated arithmetic qualification also covered widths
1–4; this adapter does not extend the production width contract.

The two-pass native implementation checks every input before writing outputs.
Each row's output occupies a separate fourth word, so the second pass does not
overwrite another row's inputs. The host supplies one exclusively owned, live,
exactly sized buffer for the synchronous call. Invalid bounded numerical frames
return without mutating that frame. This is not a general proof of native memory
safety or arbitrary-pointer validity.

## Caller contract

Call `install_schema(conn)` before beginning a transaction. It creates only the
three adapter-owned state, step-receipt and reset-receipt tables. All mutation
functions require an existing transaction and never begin, commit or roll it back.
The owning caller must roll back the whole transaction on every exception.

The exact binding fields are:

| Field | Meaning |
| --- | --- |
| `cell_id` | Stable state identity, at most 512 UTF-8 bytes |
| `snapshot_digest` | Digest of the owner's accepted cohort, including dependent versions |
| `owner_generation` | Owner generation represented by this state |
| `width` | Fixed vector width, 5–256 |
| `kernel_digest` | `NativeKernel.identity_digest` |

The caller validates the accepted snapshot and its current fence. Merely supplying
a digest does not confer acceptance authority. A checksum detects accidental
corruption and binds semantics; it is not an authentication mechanism against a
privileged writer that can rewrite all rows and checksums.

`create_state_in_transaction(conn, binding)` explicitly initializes zero state or
reads an existing matching state. It never zeroes an existing state implicitly.
`read_state(conn, binding)` returns its cursor, eligibility and state digest.
`advance_in_transaction(conn, binding, request, kernel)` consumes these exact keys:
`invocation_id`, `expected_cursor`, `expected_state_digest`, `decay`, `drive`,
`activation`. It obtains the old eligibility from the persisted state, executes
the native transition, and stages both the next state and complete receipt.

An exact duplicate returns the historical receipt without another native call,
even if later steps have committed. Reusing its invocation ID with changed input
is refused. A different request with an old cursor or digest is refused. An
unknown commit outcome must be reconciled with the original request, rather than
reconstructed from the newer cursor.

State and the owner's final consumer receipt can commit in one SQLite transaction.
After a crash before commit, pure native computation may repeat; this design
deduplicates committed state effects, not every execution of pure machine code.
It does not extend exactly-once guarantees to external actions.

## Explicit model-version transition

A changed accepted snapshot, owner generation, width or kernel digest cannot
silently inherit the old eligibility. `reset_in_transaction` records a named,
caller-approved zero reset with old and new bindings, prior state digest and
reason. It preserves the monotone event cursor and records the loss of the trace.
It neither proves compatibility nor accepts the new snapshot. More sophisticated
transport of eligibility requires its own mathematical and empirical contract.

## Reproduction and evidence boundary

From the repository root:

```sh
python qualification/cell-hia-state-integration/qualify.py --output /path/to/new/run
```

The output must not exist. The runner uses real child processes, SQLite WAL with
`synchronous=FULL`, actual native calls and an independent exact `Fraction` oracle.
It records the original inputs, native journals, full receipts, child exits,
SQLite files and a final report. The fixed engineering qualification covers:

- Four widths, 64-step histories, restart after step 23 and old-receipt replay.
- Abrupt process exit after native execution, after staged state/receipt writes,
  and after commit before a reply.
- Two writers racing on distinct stale requests and on one identical request.
- Joint rollback with the caller's consumer marker, native numeric refusal,
  conflicting replay, corrupted rows, and explicit reset with replay.
- Refusal of changed source, manifest, archive and cached artifact identities.

These are finite engineering checks, not independent task-performance samples.
They do not establish power-loss behavior on every filesystem, distributed
consensus, independent evaluation credentials or a production-installed owner.
