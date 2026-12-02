# Isolated Windows credential coordination qualification

This is a native Win32 counterexample and a transaction prototype for the
credential lifetime problem identified at Hepta main
`7898157a33d95e552891c40e203448f961e08129`. It does not modify the production
Rust sandbox, migrate its accounts, or establish the cause of the historical
CI failure. Those remain separate validation requirements.

## What executes

`Run.ps1` compiles `Native.cs` with the PowerShell runtime already installed on
a disposable GitHub-hosted Windows runner. It uses real `NetUserAdd`,
`NetUserSetInfo(1003)`, machine-scope DPAPI and `CreateProcessWithLogonW`, with
local domain `.`, logon flags zero and a harmless absolute-system `cmd.exe /d
/c exit 0` child. It does not mock an authentication failure code.
The child starts suspended; its actual process-token SID must match the newly
owned account before the primary thread resumes. API success under the
runner's own identity cannot satisfy this check.

The negative scenarios reproduce the account/store ordering in the source.
They are an independently implemented Win32 adapter, not execution of the
original Rust crate or the full helper/runner sandbox pipeline. The positive
prototype puts credential selection, any one required refresh, and native
authenticated process creation in the same synchronous broker thread while
holding the principal transaction mutex. It releases the guard before waiting
for the command to finish. A parent never owns a mutex while waiting for an
elevated helper to acquire that same mutex.

| Scenario | Required observation |
| --- | --- |
| Initial admission | Both newly owned identities can create a real native process |
| Missing identity guard | An empty SID cannot authorize password update or deletion; original native logon still succeeds |
| Two homes, shared principals | Process B rotates passwords and succeeds; home A's unchanged records fail with 1326 |
| Bounded retry race | Each identity has two real failed attempts around one refresh, with B rotating before the second attempt |
| Protected refresh to logon | B demonstrably times out on the held mutex; A authenticates successfully; B proceeds after release |
| Concurrent transactions | Distinct processes using the same home and different homes authenticate under the shared transaction |
| Abandoned owner | A killed, owned worker leaves an abandoned mutex; a new transaction explicitly observes abandonment and recovers |
| Cleanup | Every account created by this run is deleted and verified absent |

The account pair represents online/offline identities only for authentication.
It does not install or change production firewall, WFP, restricted-token,
desktop or filesystem sandbox policy. Passing this qualification cannot prove
that those policies or the production IPC handshake are correct.

## Ownership and evidence

The parent refuses to run outside a GitHub-hosted Windows Actions environment.
Account names are `H649` plus a fresh 12-hex run prefix and `o`/`n` suffix.
Creation must return success for a new account; an existing name is never
reset. Each created account receives this run's random owner marker. Its SID
and marker are checked before every update, native logon and deletion. The
test never uses `CodexSandboxOffline`, `CodexSandboxOnline` or the runner's
account as a sandbox identity.

Only the test's newly created private directory receives restrictive ACLs.
The only group-membership addition is its own newly created regular accounts
to the existing Users group. Global account-lockout policy is read, recorded,
and never changed; an unsuitable threshold fails admission before account
creation. All normal and exceptional paths attempt worker and account cleanup.
An abrupt host termination relies on disposal of the hosted VM and is not
reported as successful cleanup.

Passwords are generated in memory and persisted only as DPAPI ciphertext in
the private fixture directory, which is removed afterward. Passwords and
encrypted credential files are excluded from command-line arguments, events,
stdout and uploaded artifacts. The dedicated artifact directory contains only
sanitized per-process event journals and `summary.json`, including source
hashes, runtime identity, Win32 results and cleanup status. It never contains
the private state/credential directory.

The workflow has a ten-minute bound and does not modify or bypass any existing
required CI check. Original failed runs and subsequent changes stay separate.
No account operation has been run on a user's current machine for this work.

The first native run at `873f050e` failed in the adapter's initial SID lookup:
PowerShell converted a null argument to an empty string. Its failed cleanup
status remains in `evidence/native-873f-failure.json`, copied unchanged from the
hosted artifact. The adapter now uses a separate initial lookup method, while
mutation methods reject missing SIDs; real native controls check that a missing
SID cannot change or delete the owned account. That first failure is not a
successful account-cleanup result or evidence for the historical 1326 cause.

## Observed hosted result

The native matrix passed at source commit `5789cf8d` in
[run 46807459064, job 143208960961](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46807459064/job/143208960961).
The ten original sanitized artifact members are in `evidence/native-5789/`;
the provenance file binds their SHA256 values to the original artifact.
There were 42 real authentication attempts: 30 successes with the expected
child token SID and 12 actual 1326 results in the negative and stale-record
paths. Both newly created accounts were deleted and verified absent.
The held transaction excluded the competing password change, and abandonment
recovery succeeded. Machine-scope DPAPI with the original flags value of 5
round-tripped on this runner. Executed Windows CRLF source hashes are recorded
alongside the Git LF hashes; the conversion was checked byte for byte.

## Production repair remains open

All password-changing production paths would have to participate in the same
machine-principal transaction. A setup-only lock or CODEX_HOME-scoped lock is
insufficient. Production integration also requires a reviewed elevated-helper
ownership protocol, authenticated IPC, bounded waiting, mutex security
descriptor, cross-session behavior, crash recovery and compatibility with old
clients. This prototype intentionally does not choose a new account naming
scheme or silently rewrite existing per-home credentials.

The preserved historical review and native failure evidence are in the e649
audit qualification. Its original source-level result must not be replaced
with the outcome of this adapter. The production `cli-sandbox_cloud_config`
test and deterministic race through the repaired production call path are
still needed before closing the production blocker.

## Primary source mapping

- [Original provisioning and per-home credential write](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7898157a33d95e552891c40e203448f961e08129/codex-rs/windows-sandbox-rs/src/bin/setup_main/win/sandbox_users.rs).
- [Original credential selection and refresh](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7898157a33d95e552891c40e203448f961e08129/codex-rs/windows-sandbox-rs/src/identity.rs).
- [Original bounded retry and native process creation](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7898157a33d95e552891c40e203448f961e08129/codex-rs/windows-sandbox-rs/src/elevated/runner_client.rs).
- [Original machine-scope DPAPI adapter](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7898157a33d95e552891c40e203448f961e08129/codex-rs/windows-sandbox-rs/src/dpapi.rs).
- [Original failed Windows job](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46630727918/job/142584412952).
- [Microsoft account password update contract](https://learn.microsoft.com/en-us/windows/win32/api/lmaccess/nf-lmaccess-netusersetinfo).
- [Microsoft authenticated process creation contract](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-createprocesswithlogonw).
