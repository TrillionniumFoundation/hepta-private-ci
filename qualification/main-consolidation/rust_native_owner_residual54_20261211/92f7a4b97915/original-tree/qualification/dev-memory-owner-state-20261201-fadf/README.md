# Separate development Memory owner: private state preparation

This stage adds an explicit Unix operator command,
`hepta-dev-memory-owner --initialize <absolute-root>` or
`--status <absolute-root>`. Ordinary Agentd startup does not invoke it.
It initializes or inspects private signed owner state. It does not listen on a
socket, open Memory, grant a mutation capability, import a capture, run training,
issue payment, or establish user consent.

The operator must provide a canonical mode `0700` owner directory containing
mode `0600`, single-link regular files `owner.json` and `signing.key`.
The key is exactly 32 raw Ed25519 secret-key bytes. It never appears in command
arguments, inspection JSON, or error messages. The running effective UID must
match the opened root's owner before configuration, key, lock, or state access.
Configuration names the domain `hepta.dev.native-record-memory.owner.v1`,
owner UID, separate non-root client UID, endpoint group and absolute socket
path, public verifying key, exact lease identity, and initial
`CognitiveRecoveryAnchor`. The initial cut is an operator input; this stage
does not independently check a database. Configuration identity includes its
exact bytes and whitespace.

The endpoint parent must already be an owner-held mode `02710` directory
outside the private key root with the configured group. The operator must
arrange client group membership. This prepares a separate access boundary
without making the private root reachable by the client. Client UID separation
is configuration validation here; no actual cross-UID socket request or Memory
access is exercised in this state-only stage.

Initialization creates an exclusive root lock and signed `current.json` with
a fresh OS-random stable token. Reopening verifies exact configuration identity,
the public key and signature, lease scope, and canonical digest shapes.
Unsigned inspection output omits the token. Status may inspect an expired lease
because it is informational and never grants authority. An existing lock is
never replaced. An unresolved `current.next` is never deleted or repaired.
Writes use a private create-only temporary file, file sync, descriptor-relative
rename, and directory sync. A persistence error can leave files and fences the
current process; it does not imply no write occurred or justify automatic retry.

The lock serializes callers for one root. It does not protect against a
malicious owner, an operator cloning or rolling back the entire root, or raw
SQLite writers under a future Memory owner's UID. There is no production
rollback protection claim. Stored records remain distinct from live observed
turns; capture JSON cannot restore `NativeObservedTurn` through this code.

## Qualification status

The initial source epoch completed the actual repository formatter and diff
check locally. The subsequent effective-UID guard and existing `rustix`
`process` feature were prepared through GitHub after executor loss.
Formatting, compilation, the three real CLI subprocess controls, and Bazel
qualification for this corrected source are pending. A later local formatting
attempt ended with an exec-server disconnection; its execution state remains
unknown and was not restarted. No local Cargo was available.

`generate_lock.py` freezes product commit
`f641cc8c7e154c2298b2229da0c6a55d79d2e752`, verifies its exact source and
the owning formatter, runs unchanged `just bazel-lock-update` and
`just bazel-lock-check`, and queries the actual new binary target.
It retains original and generated locks, selected original source inputs,
complete command output, diff, status, and a byte manifest on failure too.
It executes no native package test, model, user trajectory, or archived
executable. Checkout and setup costs are outside its measured child-command CPU
and wrapper wall scope.

Subsequent native qualification must run the complete affected Agentd package
and all three actual CLI controls, then `just fix` and `just fmt`,
with source and executable identities retained and no tests after formatting.
A generated lock change must be reviewed and included before that source is
frozen. Signed Unix requests, current-cut transitions, fresh challenge checking,
revocation, actual cross-UID processes, and a sealed Memory consumer follow in
separate source stages.

Each command saves a create-only intent before invocation. The 40-minute job
limit can terminate the runner before its preservation block or upload finishes.
An intent without completion or incomplete artifacts remains unknown; cleanup
and complete evidence are not assumed to survive a hard job termination.
