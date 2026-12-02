# Windows sandbox logon error 1326: source and CI evidence

Reviewed source: `TrillionniumFoundation/hepta-private-ci` at
`7898157a33d95e552891c40e203448f961e08129`.

Status: **a credential-coordination defect is supported by the source; the
cause of the particular failed CI invocation remains unconfirmed. No Windows
account, password, firewall, ACL, or host configuration was changed for this
review. No native Windows reproduction was executed.**

## 1. The observed failure

Original GitHub workflow run: `46630727918`; Windows job: `142584412952`.
The job ran Windows Server 2025, runner image `windows-2025-vs2026`, image
version `20261123.321.1`, and repository main `7898157a...`.

The CLI test `sandbox_fetches_and_enforces_cloud_managed_permission_profile`
failed at `cli/tests/sandbox_cloud_config.rs:148`, reporting:

```text
status=Some(1); stdout=;
stderr=windows sandbox failed: CreateProcessWithLogonW failed: 1326
cloud bundle requests=["/backend-api/wham/config/bundle"]
```

The native test reported 29.45 seconds, zero passed, one failed, zero ignored.
The job prints this same test log twice, once when the test fails and again in
its final log-tail collection. Those are not two separately observed failures.
The exposed log does not include the first logon attempt, refresh event,
password epoch, successful account updates, or the helper's per-home logs.

The compact Bazel execution artifact is `15480413365` (5,598,438 archive bytes),
with SHA256
`3da1683d39bfc03756b00962a31a8035dd7a2d7ffc87bbd93fe6db9149f3cd81`.
Its single compressed file was decoded using the field definitions in the
official Bazel **9.0.0** `src/main/protobuf/spawn.proto`, matching the pinned
repository `.bazelversion`. The raw stream contains 100,823 entries and 3,784
spawn records. The decoder reads the artifact and writes derived local JSON;
it does not run any recorded command or inspect credentials.

The actual failed subprocess was:

```text
external\bazel_tools\tools\test\tw.exe
codex-rs/cli/cli-sandbox_cloud_config-test.exe
```

Its execution interval in SpawnMetrics is **2026-12-01 11:18:41.793 to
11:19:11.456 UTC**, exit code 101, execution wall time 29.663 seconds. The
178.179-second total metric includes framework overhead and must not be
confused with active test time. Three other local test actions overlapped:

| Target | TEST_SHARD_INDEX | Start UTC | End UTC |
| --- | --- | --- | --- |
| core:core-all-test | 8 | 11:18:23.610 | 11:19:13.533 |
| core:core-all-test | 6 | 11:17:36.621 | 11:19:17.638 |
| core:core-all-test | 5 | 11:17:36.363 | 11:20:17.876 |

The artifact also has a later TestRunner record with the CLI target label and
exit code zero. Its executable is **xml.exe**, converting the failed test log
to XML with arguments `29` and `101`; its duration is 0.092 seconds. It is not
a successful retry of the CLI test. Neither the overlapping test actions nor
the delayed console log alone proves that a competing password reset occurred.

## 2. The source-level failure mechanism

All paths below are under `codex-rs/windows-sandbox-rs/src/` at the fixed commit.

1. `setup.rs` defines fixed machine-local principals `CodexSandboxOffline` and
   `CodexSandboxOnline`. Full and provisioning payloads reuse those names for
   different `codex_home` directories.
2. `bin/setup_main/win/sandbox_users.rs::provision_sandbox_users` generates two
   new passwords on every provisioning call. `ensure_local_user` tries
   `NetUserAdd`; on any non-success it calls `NetUserSetInfo` level 1003 for the
   same local username. The supported existing-user path therefore replaces
   that account's password. Both online and offline accounts are updated,
   regardless of which network identity the immediate command needs.
3. `write_secrets` writes those passwords as DPAPI-protected blobs to this
   payload's `CODEX_HOME/.sandbox-secrets/sandbox_users.json`. Other homes'
   stored credentials and markers are not updated or invalidated.
4. `identity.rs::select_identity` accepts compatible local marker/user-file
   versions and decrypts the selected local record. It does not compare a
   machine-level credential generation or perform account authentication.
   `require_logon_sandbox_creds` obtains that identity, performs the separate
   ACL refresh helper, and returns the already selected credentials.
5. `elevated/runner_client.rs::spawn_runner_transport` later passes the returned
   username, domain `.` and password directly to `CreateProcessWithLogonW`.
   No account-mutation guard spans credential selection through this call.

This makes cross-home stale credentials possible even without concurrent
execution:

```text
setup(A): set account password pA; persist encrypted pA in home A
setup(B): set the same account password pB; persist encrypted pB in home B
load(A): compatible A marker/file still return pA
logon(A): pA no longer corresponds to the last successful account update
```

Concurrency additionally allows a different setup to reset the password after
the first caller has selected fresh credentials but before its logon. The same
home can also experience cross-process interleavings between account updates
and the ordinary `std::fs::write` of the user file. A complete native proof
still needs to observe the OS authentication results under these schedules.

## 3. Existing protections do not close this interval

| Existing mechanism | Actual scope | Remaining gap |
| --- | --- | --- |
| setup singleflight | In-process `OnceLock<Mutex<HashMap<...>>>`; key is the entire serialized payload | Different homes, cwd/roots/proxy payloads and separate processes have different flights |
| setup marker | Protected file in the current home; empty during full setup, final version after completion | No global account generation and no invalidation of another home's marker |
| `lock_sandbox_dir` | Sets directory ACLs | It is not a concurrency lock |
| `Local\\CodexSandboxReadAcl` | Held only by `ReadAclsOnly`; skips another ACL helper when already present | Neither provisioning nor logon holds it; `Local` is also session-scoped |
| one credential retry | First 1326/1312 can delete the current home user file, run setup and retry once | Another password reset can intervene after refresh and before the second logon |

The retry exists in both the capture path (`elevated_impl.rs`) and unified-exec
path (`unified_exec/backends/elevated.rs`). `refresh_logon_sandbox_creds` deletes
only the current home user file and calls `require_logon_sandbox_creds` again;
this causes full provisioning and rotates the shared account passwords again.
The second failure returns to the caller. Increasing the retry count would
hide some schedules but would not establish an invariant.

The separate WindowsApps exception for 1312 correctly avoids treating every
AppX activation failure as bad credentials. It is not relevant to a direct
`CreateProcessWithLogonW` error 1326 in this native CLI invocation.

## 4. Minimal native counterexamples to run on an isolated Windows CI VM

These are proposed validations, not results from this review. They must run on
a disposable administrator-capable Windows runner, with dedicated randomly
named test principals; they must never rotate the user's existing fixed Codex
accounts. Keep all production sandbox assertions and default security controls.

### A. Establish the shared-principal/per-home-store mismatch

- Use two fresh TempDirs, A and B, and one fresh test username (or fresh
  online/offline pair). Fail if either dedicated account name already exists.
- Invoke the original user provisioning/user-file logic with A. Read its
  credential through the original decoder. Verify a native logon succeeds.
- Invoke the same provisioning logic with B and the same dedicated principal.
- Verify B's new credential logs on and A's still-compatible stored credential
  no longer does. Capture the raw Win32 result immediately, without logging
  passwords or decrypted blobs.
- Clean up only the positively owned test accounts and temporary directories.

This is enough to prove the source-level lifetime mismatch natively. It does
not, by itself, show that the current one-time recovery can be defeated.

### B. Exercise the actual bounded retry under a deterministic race

- Exercise the original `retry_runner_spawn_once` with real native logon/spawn
  operations, not a stub that merely returns a chosen error code.
- Use a second process and barriers so B changes the dedicated account after
  A's first credential capture, forcing the first attempt to fail.
- Let the original refresh create/read a fresh A credential. Hold A before its
  second native logon; make B provision again; then release A.
- The unfixed implementation should report the second authentication failure,
  with exactly two native attempts and one refresh. A fix must make this
  protected schedule succeed or explicitly refuse conflicting ownership before
  starting the sandbox command.
- Run controls without B and with B operating on a different test principal.

Separate tests should cover two processes using the same home, two homes under
one real user, supported sessions, crash/abandoned-lock handling, both network
identities, and the full helper-to-runner handshake. Merely serializing a unit
test or changing its expected status would not validate the production fix.

## 5. Safe repair boundaries

The required invariant is that the credential chosen for logon remains valid
until the OS has created the authenticated runner/token, and that all supported
password-changing paths respect the same ownership protocol.

Adding a global mutex **only around setup** does not address sequential
cross-home stale stores. It also leaves the refresh-to-logon interval exposed.
Adding an in-process mutex or a mutex keyed by CODEX_HOME does not coordinate
the machine-wide principals. The read-ACL mutex cannot be repurposed as proof
of account coordination.

A bounded compatibility repair would require machine-principal coordination
across credential read, refresh if needed, and native authentication, with all
supported setup entry points participating. It must account for the elevated
helper being a separate process and the unified-exec path moving work between
threads: holding a thread-owned Win32 mutex in a parent and then waiting for a
child to acquire the same mutex can deadlock. A design must explicitly resolve
that ownership/hand-off issue, bounded waiting, abandoned ownership, security
descriptor, and ACL/non-elevated access requirements. It should release the
credential guard after token/runner creation, not serialize the whole command.

Alternative designs are stable protected machine/principal-scoped credential
storage, or principal names scoped to the real user and home. Both require an
explicit migration: DPAPI ownership, existing SIDs and firewall rules, username
length/collision checks, cleanup, ACLs and old clients cannot be ignored. Neither
is a justified quick untested password change in this audit.

Keep the historical CI failure open until the original native scenario and a
deterministic competing-provision reproduction pass on Windows under the chosen
repair. Preserve the original failed artifact. No public reward/scientific gate
is affected by this operating-system reliability finding.

## Primary sources

- [Original Windows CI job](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46630727918/job/142584412952).
- [Original compact execution artifact](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46630727918/artifacts/15480413365).
- [Fixed setup source](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7898157a33d95e552891c40e203448f961e08129/codex-rs/windows-sandbox-rs/src/setup.rs).
- [Fixed identity source](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7898157a33d95e552891c40e203448f961e08129/codex-rs/windows-sandbox-rs/src/identity.rs).
- [Fixed provisioning source](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7898157a33d95e552891c40e203448f961e08129/codex-rs/windows-sandbox-rs/src/bin/setup_main/win/sandbox_users.rs).
- [Fixed runner source](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7898157a33d95e552891c40e203448f961e08129/codex-rs/windows-sandbox-rs/src/elevated/runner_client.rs).
- [Bazel 9.0.0 compact log schema](https://github.com/bazelbuild/bazel/blob/9.0.0/src/main/protobuf/spawn.proto).
- [Microsoft NetUserSetInfo](https://learn.microsoft.com/en-us/windows/win32/api/lmaccess/nf-lmaccess-netusersetinfo): NULL server selects the local computer; level 1003 sets a user's password.
- [Microsoft CreateProcessWithLogonW](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-createprocesswithlogonw): creates a process in the supplied credentials' security context; this code uses logon flags zero, not the nonvalidating network-credentials-only mode.
- [Microsoft kernel object namespaces](https://learn.microsoft.com/en-us/windows/win32/termserv/kernel-object-namespaces): the `Local` prefix selects the current session's namespace.
