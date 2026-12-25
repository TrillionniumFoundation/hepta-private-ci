# Dev Memory owner RPC: exact dependency preparation

This stage prepares the repository dependency lock for the explicit existing
Tokio `net` feature in the separate development owner service.

Frozen product: `9e0ccd802e425e369934ac583b84117850eb8002`.
This includes source stage B and its four state controls, on top of the exact
`22b55227b758b90ba0078afc915f9fc7272ba5cd` rollback-fixture diagnostic parent.
It does not include or claim execution of the later privileged cross-UID fixture.

## Product boundary

The explicit `hepta-dev-memory-owner --serve <root>` CLI retains a private
owner-root lock and handles bounded Unix frames. It checks actual peer UIDs,
signs the complete typed request and state, and serializes Begin, Check, Ack,
and operator revocation. Ordinary Agentd still has no new Memory capability.

The key directory and signing file remain 0700 and 0600. The separately
configured endpoint directory is owner-held 02710 and its socket is 0660.
Configuration and the initial cut are explicit operator inputs. These are
development authority settings, not evidence of external user training consent.

A Begin with an unknown reply remains Pending. If an Ack never became durable,
Pending remains. If Ack became durable but its reply was lost, the owner can be
Ready while the client remains UNKNOWN. The persisted exact `last_ack` supports
read-only reconciliation by request nonce, request digest, pending operation,
cut, and receipt digest. An unrelated Ready state is never enough to repeat
or declare success for an unknown write.

Ack is a report from the authenticated configured client. This stage does not
independently check a SQLite mutation or a teacher's answer. It never reconstructs
a live observation from stored JSON, opens a Memory database, or grants ordinary
AppServer tools a general mutation capability. The lock protects one owner root;
it does not prevent an operator from cloning or rolling back that entire root,
or isolate a malicious same-UID owner. Network timeout does not preempt fsync.

## Actual preparation protocol

The workflow checks out the exact pull-request head with its immediate product
parent and independently fetches the fixed formatter baseline
`a468dec1a7b91e39c82b82f989c292853ce87294`. The baseline is used by the original
two-tree formatter diff; its availability does not depend on guessing ancestor
depth. The driver requires the frozen product to be an ancestor and rejects
any preparation changes to product Rust, Cargo, Bazel definitions, module,
module lock, or justfile before running commands.

It executes the unchanged repository sequence:

1. Record actual Just and Bazel versions.
2. Run original `just fmt --check --base <fixed-baseline>`.
3. Run original `just bazel-lock-update`.
4. Run original `just bazel-lock-check`.
5. Query the real `//codex-rs/hepta-agentd:hepta-dev-memory-owner` target.
6. Run `git diff --check` and reject any output change outside the generated
   `MODULE.bazel.lock`.

Every invocation has a create-only command intent saved before it begins.
Complete original command logs, results, selected source bytes, original and
generated module locks, source status/diff, and a manifest are retained on
failure as well. The 40-minute job limit can interrupt the runner before
preservation or upload; an incomplete intent or missing artifact remains UNKNOWN.

This workflow performs no native package tests, cross-UID process test, model
inference, training, or user capture. It does not count a source-format check
as native qualification. Measured wrapper wall and waited child CPU exclude
checkout, baseline fetch and tool setup; a persistent Bazel server may also be
outside waited-child CPU. They do not represent total host or useful-work cost.

## Status and next gate

The Rust source and state controls completed actual Rust 1.96 rustfmt parsing
and format preparation. The original project formatter, dependency generator,
compiler and native tests for this B source are pending at publication.

Any generated lock difference must be reviewed and included in the owning
source stage before full native qualification freezes the final product. If
the generated lock is unchanged, that fact still requires the actual original
command and an independent byte readback.

The later physical stage changes only its fixture and Bazel compile-time data.
Its Cargo declarations must be identical to this frozen dependency input;
it cannot reuse this lock result if it changes dependency inputs.

Full qualification will run the complete original Agentd package, retain all
original ignored identities separately from the two explicit privileged fixture
identities, and execute the true cross-UID parent case once from the same frozen
test executable. It then runs scoped fix and final format, without tests after
those steps. No such native execution is claimed here.
