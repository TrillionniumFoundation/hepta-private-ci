# Exact-source verification receipt

`authbus-ownership-verification.yml` checks the source commit selected by the
workflow and records the results outside its checkout. The ownership and
transaction model is described in [OWNERSHIP_AND_FAILURES.md](OWNERSHIP_AND_FAILURES.md).

## Source and execution identity

The checkout reference and `AUTHBUS_EXPECTED_SOURCE_SHA` use the same expression:
the pull request head when present, otherwise the event commit. A pull request's
`GITHUB_SHA` can identify GitHub's synthetic merge commit; the receipt retains
that event identity separately and compares the actual checkout with the
explicit expected source. The observed commit and tree must also equal the
identities recorded before the checks started.

The workflow uses read-only repository permissions, the checked-in dependency
lockfile, the repository's `just fmt --check` and `just test` entrypoints, and
the current setup-ci and verified V8 resolver. It preserves the 90-minute macOS
job budget and retains each completed suite's log before starting later suites.
Native tests, lint and diagnostic commands keep their actual exit statuses.
The final source check rejects changes to tracked files, the index or the
untracked-file set.

## Required observations

`verification-manifest.json` records all nine required steps: format, receipt
tests, AuthBus, lint, the owner workload, Evidence, Bao, Agentd and the final
source check. Every step must have both a successful raw outcome and a successful
conclusion. Continued failures, skipped or cancelled steps, missing logs and
mismatched identities make `candidate_verified` false.

Each required artifact is a nonempty bounded regular file. The reader opens
the leaf without following symlinks, hashes the bytes through that same
descriptor, and compares its initial, final and named file identity. It also
checks that the runner-owned evidence directory is still the opened directory.
The commit/tree text and their recorded hashes come from the same reads.
This assumes the runner controls the directory's ancestors. The reader does
not claim to validate an arbitrary hostile ancestor tree.

The original seven receipt regression cases remain in place. Additional cases
exercise replacement during reading, a symlink swap before opening, growth
during reading, special or oversized files, malformed observations, and the
distinction between a PR head and an event merge commit. The receipt records
GitHub run and attempt identifiers and runner platform. Uploading an artifact
alone cannot establish that any native suite passed. GitHub's terminal job and
run conclusions remain necessary execution evidence.

## Current source and regression bindings

| Constraint | Current source and regression |
| --- | --- |
| A live worker retains both writer leases after the caller drops its handle | `owner_process_tests::live_worker_retains_owner_after_original_handle_is_dropped` now probes a fresh process before release and after orderly reopen/close. |
| A retained lower-level host keeps cross-process ownership until its final handle closes | `owner_process_tests::retained_host_keeps_process_exclusion_until_closed_and_dropped`; the host stays crate-private. |
| A killed owner cannot authorize removal of its retained witnesses | `owner_process_tests::kill_nine_preserves_stale_witnesses_until_explicit_fixture_recovery` checks the exact child and unchanged witness identities before private fixture recovery. |
| Trigger fault injection changes the intended schema object in one transaction | `authority_schema_tests::missing_and_replaced_authority_triggers_fail_closed_on_reopen` verifies both the absent trigger and the requested replacement before reopen. |
| Revocation can be tested through the current sealed issuer interface | `authbus_outbox_sealed_tests::revoked_sealed_snapshot_quarantines_without_mutating_issuer_metadata` loads a private `MessageIssuerRegistrySnapshot`, then exercises the original ACK and quarantine predicates through its immutable handle. Existing low-level inert-metadata tests remain intact. |
| Every legitimate durable Bao state can reopen without becoming active | `lease_lifecycle_recovery_tests::every_durable_lifecycle_state_round_trips_without_becoming_active`. |
| A newly issued lease must be active | `lease_lifecycle_recovery_tests::nonactive_new_issue_observations_are_rejected_without_partial_publication`. |
| Delayed renewal cannot revive a terminal or revocation-unknown lease | `stale_renewal_cannot_resurrect_terminal_lease` and `reconciling_one_operation_does_not_clear_another_unknown_operation` in `lease_lifecycle_recovery_tests`. |
| Persisted metadata and operation targets remain valid | `lease_lifecycle_recovery_tests::malformed_retained_metadata_and_missing_operation_target_fail_closed`; uncertainty is refreshed only after the reconciled operation state is written. |

The current owner uses retained writer-lease witnesses. Its explicit stale
witness recovery behavior is preserved. The historic public pool constructor
and automatic POSIX-lock release expectations are not prerequisites for these
current tests. Current issuer metadata remains a low-level value; production
callers that require trusted provenance retain the sealed snapshot interface.

## Interpreting results

Owner histograms include queue time through publication. Evidence ACK latency
measures enqueue-to-ACK, including retries. The `owner_latency` workload records
actual enrollment/reopen behavior and executable peak RSS separately from
compilation. The receipt applies to its observed source and macOS job; Linux,
Windows, later commits, production latency targets and target-host durability
require their own results. An absent result after timeout or cancellation remains
missing evidence.

Bao's lease registry and AuthBus's authority checkpoint retain separate state
owners. The lifecycle recovery checks preserve existing indeterminate persistence
and Windows ownership handling. Production activation, external exporter wiring
and target-platform durability are separate gates; this workflow does not deploy.
