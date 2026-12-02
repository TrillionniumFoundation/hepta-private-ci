# Bounded partial native qualification

## Result and exact scope

Native job `1a237c46a08-e37d-d3d` ran once with a 600-second process deadline and
two Cargo build jobs. Its authoritative final state is **timed_out, exit 124**;
logs are complete and durable, automatic retry is false, and the terminal
publication is confirmed. The original incomplete runner receipt is retained
without changing `complete: false`.

| Phase | Observed result |
| --- | --- |
| Worktree, sparse checkout, exact overlay | Passed |
| Pretest `just fmt` | Passed, 4.360855742 seconds |
| Entire `codex-hepta-automation` package | 136 passed, 0 skipped; 78.757 seconds in nextest; 523.633936549 seconds for the command including compilation |
| Agentd selected Circuit tests | Started dependency compilation; terminated by the original deadline before test execution |
| Final Automation/Agentd `just fix` and `just fmt` | Not reached; OPEN |

The four new shared-computation SQLite controls actually passed. They cover
all-member admission refusal, conflicting prior single computation, concurrent
connections, immutable late result retention with separate member adoption,
and corrupted group/member readback and reopen. These are owner-local storage
results, not qualification of the unexecuted Agentd owner controls.

Agentd's final log contains registry compilation and SIGTERM from the timeout.
It contains no successful Agentd test result, no reported Rust source error,
and no V8 build attempt. The absent result is not a failed control or a pass.
The three new Agentd tests remain source-only at this checkpoint.

## Commands and environment

The exact runner is [native_v1/run_native.py](native_v1/run_native.py). Native
working directory:
`/home/qian-qi/hepta-circuit-shared-head-17dd-source-v1/codex-rs`.
Target directory: `/home/qian-qi/hepta-circuit-recovery-17dd-target`.

```text
just test -p codex-hepta-automation --offline --test-threads 2
just test -p codex-hepta-agentd --offline -E 'test(~cell_circuit_runtime_tests) | test(~real_shared_owner) | test(~real_shared_indeterminate) | test(~previously_used_batch)' --test-threads 2
```

The second command's explicit union includes the new nested shared-owner tests;
no result is inferred merely from matching the filter. Automation deliberately
includes its integration binaries, including Circuit recovery/readback and
schema compatibility controls.

Explicit environment settings were the Cargo bin prefix in `PATH`, the target
above, `CARGO_BUILD_JOBS=2`, `CARGO_INCREMENTAL=0`, and
`CARGO_PROFILE_DEV_DEBUG=0`. Other variables were inherited. The native receipt
does not record inherited `RUSTFLAGS`, `CARGO_ENCODED_RUSTFLAGS` or TEST_DEBUG;
their omission is not evidence that they were absent. The prior A2 V8 archive
and binding environment was not explicitly applied in this attempt. Agentd did
not get far enough to test that prerequisite.

## Tested source identity

The input commit was `36cb03fb663e5edc8c5930c721d7fad5ba2b8e29` on the
composition branch. The native worktree started at
`976a066054d7ced46319d8a3d60373b250a46859` and applied the complete staged
overlay. Pretest formatting changed 20 files. Exact formatter bytes are now
source commit `c9c7f8ae21f6dccdec46f65c0deb8afb0858acb6`, following a
documentation-only commit; none were manually approximated.

The complete native inventory includes 10,528 materialized files and explicitly
lists 1,029 sparse omissions. Before testing and after successful Automation,
the inventory is byte-identical:

`ddccc2f0fbdc4fff21ffd35f98765df621723d43f5222f303ef1ff6d3638c658`.

[tested_source_identity.json](tested_source_identity.json) records all 68
overlay source hashes and the 20 original format changes. The full original
inventories, input and tested patches, phase logs, and receipt are under
[native_v1](native_v1). Each completed phase's saved stdout/stderr hashes were
checked against its original receipt; there were no mismatches.

The source/evidence exporter is a separate read-only action after the native
job's authoritative timeout. Export job `1a237d1dc65-e37d-e33` succeeded with
exit 0, without Cargo or source mutation. It verified all 68 current overlay
files against the tested inventory, observed no Rust processes, and acquired
then released the legacy `debug/.cargo-lock`. That was a point-in-time process
and lock check,
not a claim about later owners of the target.

The complete remote archive is
`/home/qian-qi/hepta-circuit-shared-head-partial-17dd-v1.tar.gz`, 1,699,217 bytes,
SHA-256 `8ee91ca7eb89faeb94b639c84d36f32efff663d0344dcc59b9bfaf1f409a5915`.
It was transferred using fixed-version bounded reads, verified per chunk and
as a whole, then all 90 archive manifest entries were checked. Source files in
that archive are the same actual repository source; they are not extra `.rs`
fixtures that formatters could accidentally discover. Original export records,
file versions, and the transfer check are included here.

## Read-only cache diagnosis

The combined run did not achieve the expected warm build reuse. A2 and this
run have exactly the same `Cargo.lock` SHA-256:
`db52cbec66d7b4c01ef549aed7f629047d3b364365874d75b2c340cd3d534847`.
Within this single run, moving from Automation to Agentd under the same source,
target and explicit environment compiled several registry packages again.
That observation does not establish which feature/profile/path fingerprint
caused the work.

Two subsequent read-only probes are recorded in
[cache_readonly_v1](cache_readonly_v1). They show that at probe time the target's
`debug` directory had locks and final binaries but no `deps`, `build` or
`.fingerprint` directory. The Cargo entry was the rustup ELF executable, not a
shell wrapper. One `cargo metadata --no-deps --offline --locked --format-version
1` call took 0.219667532 seconds, left Cargo.lock unchanged, and resolved both
`target_directory` and `build_directory` to the same shared target. No compilation
was performed by either probe.

These are current probe observations. They do not reconstruct inherited
historical environment or prove deletion, a separate build directory, a cache
bug, or the cause of recompilation. Cache root cause remains unproved. No new
native job was launched to chase this diagnosis.

## Remaining gates and scientific limits

Agentd's new controls must still compile and run on the final combined source;
the scoped final lint/format sequence is also incomplete. The previously green
Neuron 324 and Automation 132 snapshots do not fill these gates. This publication
does not merge or adopt the change.

Even successful Agentd controls would establish only the tested owner protocol.
Copied/rolled-back databases, cold backend-wide quiescence, authentic teacher
labels, permission to train across owners, independent holdout utility and
reward uniqueness require their own evidence. No numerical cost receipt or
shared-work digest supplies those capabilities.
