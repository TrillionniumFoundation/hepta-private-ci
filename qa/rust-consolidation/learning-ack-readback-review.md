# Learning owner ACK readback composition

Base: `7cf643bd6f1a636e4773b48a3439d5b8c4df874a`.

## Selected behavior

The #8803 source inventory found that `owner_acknowledgement.rs` was not part
of a Cargo module path. Its existing-file ACK reconciliation contract was
absent from the active implementation: the registered
`owner_checkpoint_durability.rs::reconcile_acknowledged_publication` called
the create-or-exact checkpoint writer. A retained acknowledged checkpoint
could therefore recreate a missing ACK without resuming the actual writer
transaction.

This change composes that contract into the active method. It requires the
Acknowledged phase, recovers the actual complete original checkpoint chain
through the existing host recovery API, and requires the recovered checkpoint
to equal the supplied one. The complete-provenance host still uses its
admission and historical registry validation. The method then opens the
existing canonical ACK path with the existing bounded read-only file helper,
requires exact canonical bytes, syncs the existing file and its directory
through the established platform helpers, and verifies the retained file
identity after syncing. There is no create-or-exact writer call on this path.

The explicit writer's `acknowledge` and `persist_publication_checkpoint` paths
remain unchanged. An actual saved WitnessDurable transaction may still be
resumed under the retained writer and acknowledged through all current
payload, withdrawal, witness, CURRENT, lease, and transaction guards. A
retained acknowledged checkpoint alone is not that continuation.

The active startup scanner retains its current namespace treatment and scan
limits. It invokes the strengthened reconciliation for every actual ACK it
finds. The entire orphan `owner_acknowledgement.rs` module is not registered:
it also contains overlapping recovery/scan methods and a different platform
sync helper API. Registering it wholesale would create duplicate methods and
could regress current auxiliary record handling.

## Real-file regression coverage

`owner_acknowledgement_readback_tests.rs` is registered as a sibling source
test module from the active checkpoint durability module. Its fixture uses
the real owner, admission, registry, payload, signed CURRENT, witness, and
checkpoint writers. The seven tests cover:

1. Remove the actual ACK under ordinary and complete-provenance hosts. A stale
   ACK readback must fail without creating or changing a checkpoint. Recovery
   must report WitnessDurable, and only resuming the real saved transaction
   through the explicit writer may write the ACK again. A WitnessDurable
   checkpoint itself is rejected by ACK reconciliation.
2. Remove each earlier phase independently under both host profiles. Both
   direct reconciliation and the actual startup ACK scanner must report the
   gap. Restoring the original inode and bytes permits reconciliation.
3. Inject a sync failure after the actual ACK has been read. The error remains
   Indeterminate and all checkpoint bytes stay unchanged. A real retry and
   startup scan use the same existing ACK and preserve the original CURRENT
   and registry.
4. Substitute noncanonical ACK bytes that decode to the same checkpoint.
   Exact readback must reject them without rewriting them.
5. Remove the actual complete admission. ACK readback must retain the
   complete-provenance recovery requirement.
6. Change an earlier original intent binding while leaving the ACK byte-exact.
   The full chain check must reject it without a write.
7. On Linux/macOS, port the orphan original-reader phase-gap assertion to the
   current real owner fixture: a readable ACK cannot cover missing Prepared;
   restoring the same inode does not revive the failed reader, while a fresh
   reader succeeds with the complete chain.

The existing actual service ACK sync-failure/retry/reopen tests in
`owner_service_observation_tests.rs`, the named revocation tests in
`owner_revocation_tests.rs`, and the dataset revocation tests are unchanged.
No test or production dependency, feature default, Cargo manifest, or Bazel
target is changed. The crate's existing source glob discovers the new test
file through its registered module.

## Validation and remaining limits

The cloud worktree has no `just`, `cargo`, `rustc`, or `rustfmt`. Static review
and `git diff --check` are available; native compilation, repository formatting,
and the real test results must be supplied by the root agent's native runner.
This review does not record any Rust test as passed.
Both `just fmt` and `just test -p codex-hepta-learning-artifacts` were attempted
in this worktree and exited 127 because `just` is not installed.

The native follow-up is `just fmt`, scoped `just fix -p
codex-hepta-learning-artifacts`, and `just test -p
codex-hepta-learning-artifacts`, retaining the existing service/revocation
suites along with the seven new readback tests.

This change uses the active one-argument `sync_recovered_owner_file` helper.
Its file/directory durability and identity verification remain the current
Unix implementation. The existing non-Unix helpers do not establish an
equivalent recovered-file sync guarantee. The orphan Windows two-argument
reopen-for-flush helper contract and its unregistered Windows tests remain a
separate integration boundary; no Windows durability or native execution is
claimed here.

This closes the identified source-level create-during-ACK-readback gap. It
does not mark the whole #8803 learning source directory, the original reader
profile, or the repository branch consolidation as functionally qualified.
