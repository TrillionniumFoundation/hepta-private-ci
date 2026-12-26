# AuthBus ownership, command observations and failure recovery

This guide describes the current public `AuthBusAuthorityOwner`, its private
checkpoint host and SQLite store, and bounded Evidence delivery diagnostics.
It records source contracts and regression requirements, not execution success,
production activation or target-host qualification.

## Mutation owner and lifetime

The public owner issues separate admin, effect and read ports. The raw
`AuthBusAuthorityHost` and `AuthBusAuthorityStore` remain in private modules
with crate-private exports. The ports expose no raw pool. Plain
`IssuerRegistration` and `IssuerRecord` remain compatibility data; their
construction does not produce a `VerifiedIssuerHandle` from the current owner
or a verified retained registry.

One actual writer consumes the existing queue of 64 accepted commands. Capacity
is reserved before borrowed input is copied into an owned operation. Synchronous
queue insertion is the acceptance point. Cancelling a caller before acceptance
accepts no work. Cancelling its response waiter after acceptance does not cancel
the writer, undo a commit or release the resources retained by that command.

The owner retains both database and checkpoint writer leases. Each accepted
command retains the same authority state until its operation and checkpoint
attempt finish. A live `AuthBusAuthorityWorker` retains its owner. Ordinary
`Drop` remains nonwaiting: it drops the sender and detaches the same writer
task, without waiting or adopting stale files. Explicit `close(self).await`
drops the sender, awaits that same writer draining accepted commands, then
performs the final checkpoint and pool close while retaining the owner state.

Current private `create_new` lease witnesses bind retained-file and pathname
identities. They are not the historical POSIX process locks. Rejected duplicate
opens preserve the original two witnesses. Process death leaves stale witnesses
and does not authorize automatic replacement. The process-death regression
verifies the exact child exit and complete witness identity before removing only
its own test fixtures. Production stale-owner recovery stays explicit.
Unsupported persistent-owner platforms continue to fail closed.

## Observations preserve admission and return values

An owner-issued `AuthBusMutationObservation` holds a weak owner identity and
bounded shared state, not a lease, pool, port or admission capability. Clones
share one use. It cannot keep an owner alive or authorize a mutation.

`observation.scope(future).await` installs a Tokio task-local value while the
future is polled. The first directly polled command entering the same owner's
queue claims the observation before waiting for capacity. This binding neither
reserves capacity nor changes the permit, command order or cancellation rules.
Other-owner and subsequent same-owner commands retain their ordinary behavior
and do not overwrite this observation.

Nested scopes shadow the outer observer while polled and restore it on
completion or cancellation. Spawned tasks do not inherit the scope. A future
that never enters the matching queue leaves the observation available. The
scope returns exactly the original future's output, which may belong to a later
command or enclosing future. The snapshot is never inferred from that output.

Snapshot phases are `Available`, `WaitingCapacity`, `Accepted`, `Running`
and `Finished`. A missing disposition while pending is not success. A
successful read or checkpoint-only command can finish without a domain result.
The classical profile's `Ok(None)` trusted-time challenge is one such case.

| Actual observation | Domain disposition | Meaning |
|---|---|---|
| Capacity wait cancelled, writer unavailable, or preflight failed before domain entry | `NotStarted` | This command did not enter its domain operation; earlier dirty state still has its own recovery obligation. |
| The actual domain validation rejected the transition | `Rejected` | Preserve the original error. Trusted-time metadata may still advance. |
| The actual domain operation confirmed its commit | `Committed` | Keep that fact even when subsequent publication or a lease fence prevents acknowledgement. |
| Unknown storage/COMMIT outcome, entered writer abandonment, or uncertain compound-maintenance progress | `ReconcileRequired` | Read back the same durable identity and frontier before deciding whether retry is safe. |

The original `Result<T, AuthBusAuthorityError>` is unchanged. Storage errors
are not wrapped into new public mutation errors. The snapshot separately records
`returned_success`, `checkpoint_pending`, `owner_fenced` and
`waiter_cancelled`. Cancelling only the waiter does not overwrite the later
command result. An unknown COMMIT is never classified as a definite rejection.
Compound-maintenance errors remain conservative even if an earlier phase
committed and a later checkpoint succeeds.

## Publication and maintenance

The existing queue checks the owner lease, reconciles a previous dirty
checkpoint, checks the lease again, then enters the operation. The private host
records the domain result before its checkpoint attempt; the writer retains
the existing final lease check before replying. No alternate mutation path is
introduced.

Publication retains the current identity checks, bounded private-file reads,
temporary write, file synchronization, rename and directory synchronization.
A corrupt or rolled-back checkpoint cannot authorize another mutation.
Per-checkpoint test-only faults cover temporary creation, payload write, file
synchronization and the interval after rename; no global fault switch is added.

Maintenance preserves current bounded sweep/compaction, signed trusted-time
checks, queue serialization and live-dispatch handling. Periodic maintenance
does not perform restart recovery. Its observer records partial uncertainty
without changing the return value. An Evidence delivery ACK is not a provider
effect or quota settlement. A timeout retains the existing indeterminate quota
contract.

## Bounded diagnostics

`owner.read().owner_diagnostics()` records attempts, waiting/running commands,
domain dispositions, waiter cancellations, abandoned commands, checkpoint
failures, conflicts and storage failures. Reading it performs no storage
mutation or checkpoint reconciliation. Counters saturate and reset with the
process owner.

Fixed histograms cover queue wait, complete operation latency and checkpoint
latency. Their quantiles are bucket upper bounds, not exact samples. No samples
or overflow produce `None`, not a fabricated zero or service-level objective.
Snapshots retain no request identity, payload, key or unbounded error string.
`error.blocking_reason()` supplies a bounded label even if construction fails;
that label alone does not establish a command's commit outcome.

`HeptaEvidenceStore::authbus_outbox_diagnostics()` reads at most 4,097 narrow
rows in one snapshot and rejects a store exceeding the declared 4,096-row bound.
It reports delivery states, pending age, backoff, lease retries, replay-checkpoint
pending state and retained enqueue-to-ACK latency. It does not load payloads,
claim, retry, acknowledge, settle or maintain delivery. The retained latency
window is neither a lifetime counter nor a provider round-trip measurement.

## Qualification and runner diagnostics

Use the current repository runner for the original applicable test targets:

```sh
just test --locked -p codex-hepta-authbus -p codex-hepta-authbus-p1-3-qualification --all-targets
just test --locked -p codex-hepta-evidence --all-targets
just test --locked -p codex-hepta-bao-adapter --all-targets
just test --locked -p codex-hepta-agentd --test kernel_evidence_product
python3 scripts/check-authbus-closed-world.py --check
python3 -m unittest scripts/test_check_authbus_closed_world.py
```

Strict AuthBus qualification retains all-target and all-feature coverage;
this is an explicit qualification requirement, not the default for local runs:

```sh
cargo clippy --locked --manifest-path codex-rs/Cargo.toml -p codex-hepta-authbus --all-targets --all-features -- -D warnings
cargo build --locked --manifest-path codex-rs/Cargo.toml -p codex-hepta-authbus --example owner_latency
```

The `owner_latency` example uses fresh private directories and fixture keys,
accepts 1..256 samples (64 by default), and measures actual owner enrollment,
bootstrap and reopen. It emits p50/p95/p99 durations, retained-state size,
process diagnostics and actual per-command observations. The macOS workflow
captures `/usr/bin/time -l` around the built example, excluding compiler
memory. This is a runner diagnostic, not a production SLA. It does not remove
fsync, add caching or reorder acknowledgements.

The inventory checker reads only its enumerated AuthBus capability-definition
files and verifies operation lists and privacy boundaries. It keeps legacy
inert issuer data distinct from verified capabilities. It is not the former
whole-workspace ban on issuer-data literals, a full Rust visibility analysis,
or runtime authorization evidence. Native tests and source receipts remain
separate requirements.

Linux and macOS owner qualifications retain the original 40- and 90-minute
job budgets, applicable commands and immutable-source checks. They use current
pinned tools and collect exact commit/tree identities, logs and diagnostics.
Historical one-off mutation/migration and fixed-old-commit snapshot workflows
remain retired; refs and historical evidence are retained. No workflow exports
an unrestricted source archive.

## Regression obligations and compatibility differences

| Obligation | Current regression and boundary |
|---|---|
| Worker lifetime and duplicate-open exclusion | `owner_process_tests`, actual public owner and dual retained leases |
| Failed second acquisition cleans only its own witness | `failed_second_lease_acquisition_releases_only_the_first_owned_file` |
| Issuer transaction failure preserves the predecessor | Original assertions adapted in `host_ownership_tests` |
| Domain result stays distinct from publication/fencing | `pending_checkpoint_blocks_new_mutation_and_is_not_a_rollback` and `observation_keeps_confirmed_commit_separate_from_publication_fence` |
| Cancellation preserves actual ownership and result | `owner_observation_tests`, `owner_scope_tests`, unchanged default queue regressions |
| Nesting, multiple commands and spawned tasks do not misbind | Four `owner_scope_tests` cases |
| Faults stay isolated and recoverable | Four per-instance publication fault stages |
| Partial maintenance is not a definite rejection | `maintenance_observation_tests`, unchanged current maintenance cases |
| Diagnostics leave delivery state unchanged | Seven original assertions in `authbus_diagnostics_tests` |
| Replay, unknown effects and signed settlement | Existing Evidence, Bao and Agentd suites |

Three historical mechanisms intentionally differ: no public cloneable raw SQLx
pool is restored; cancelling an accepted caller does not cancel the writer;
and process death does not automatically clear persistent lease witnesses.
Their lifetime, exclusion and uncertainty obligations are mapped to actual
current capability and process tests, without claiming identical historical
behavior.

Test names are source anchors until the exact formatted candidate has execution
receipts. Process-kill and injected-I/O cases do not establish target-host
power-loss durability. Documentation, source acceptance, execution, activation
and release remain separate facts.
