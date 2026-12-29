# Integrated native compatibility: compile-only protocol V1

## Scope and source

The frozen Git source is `ae92131b1a97681f06a7f43464061aa375f513bc`. The private worktree is `/Users/qianqi/hepta-f83-continuation-20261227/work-integration-compile`. Neither this preparation nor the command modifies the integration worktree.

This is one compatibility check after the ordinary integration of the observable-source C03 successor, DirectPair owner, and native Memory feedback extractor. It does not execute their earlier controls. The merge already removed one exact duplicate `pretty_assertions` dev-dependency; the earlier failed integration readback remains historical evidence.

The selected package test targets must be compiled because the new extractor tests are under Neuron's `cfg(test)`. Neuron as merely a transitive library dependency would miss them. Learning Ledger's actual library remains a dependency of the selected packages; its unchanged test target is not selected separately.

## Exact command

Working directory: `WORK/codex-rs`.

```text
/opt/homebrew/opt/rustup/bin/cargo check --locked --offline --all-targets -p codex-hepta-agentd -p codex-hepta-intelligence-eval -p codex-hepta-neuron --features codex-hepta-intelligence-eval/direct-pair-memory-host
```

There is exactly one invocation, no automatic retry, no `just test`, no nextest invocation, no CLI build prerequisite, and no old numerical control. `--all-targets` type-checks test/example/benchmark targets that Cargo selects under the explicit and default feature sets; it does not run those targets. Ordinary dependency build scripts and procedural macros can execute as part of compilation. This is not a zero-process claim.

No `--all-features`, dependency version change, patched checksum, substituted registry, or environment-based test bypass is introduced. The full original Cargo workspace and lock are preserved.

## Actual source preparation and format

The first preparation attempted a full docs prefix and failed before source materialization when an unrelated architecture document was not locally available in the partial Git clone. The second checked a broad tools prefix and explicitly refused missing unrelated research objects. Their original scripts, stderr, and durable exit records remain unchanged.

The successful third preparation materialized the full `codex-rs` and root `.cargo` trees, root files, and exact external inputs from the already frozen actual owner input inventory. This includes the previously required compile-time docs/modules input. It required local Git object availability with lazy fetch disabled, then compared every actual materialized byte with its Git blob. It did not fabricate missing files or fetch other research archives.

The actual result is 10,841 source/configuration files and 116,376,521 bytes. The sole applicable instructions file is root `AGENTS.md`. The prior input inventory is used to find external build inputs, not to substitute old Rust bytes for the merged source.

A normal scoped `just fmt --base 7e07b9ad99d9be4d59cd7f60026b414f53514ac9` has already completed successfully on this private copy. Its selected Rust paths were the five actual extractor integration paths. The resulting `FORMAT_OVERLAY.patch` has zero bytes, and every source byte remained unchanged. This completed formatter invocation is separate from the prospective compile command.

The final freeze retains an independent original-byte snapshot and Git object identity for every materialized source input. The runner verifies current bytes and snapshots before and after the command, along with the exact Git head, empty source diff, external configuration absence, the toolchain identities, and all execution-source bindings.

## Environment, cache, and ownership

The command uses:

- `RUSTUP_TOOLCHAIN=1.96.0`, matching the repository toolchain file.
- `CARGO_BUILD_JOBS=4`.
- A fresh, private `CARGO_TARGET_DIR=/Users/qianqi/hepta-f83-continuation-20261227/integration-compile-target-v1`.
- PATH `/opt/homebrew/opt/rustup/bin:/opt/homebrew/bin:/Users/qianqi/.cargo/bin:/usr/bin:/bin:/usr/sbin:/sbin`.
- `PYTHONDONTWRITEBYTECODE=1`, `PYTHONOPTIMIZE=0`, `GIT_NO_LAZY_FETCH=1`, and `GIT_TERMINAL_PROMPT=0`.

The observed inherited `CARGO_HOME`, `RUSTUP_HOME`, `RUSTUP_TOOLCHAIN`, `RUSTC_WRAPPER`, `RUSTFLAGS`, and `CARGO_ENCODED_RUSTFLAGS` were unset. The runner requires the same incoming values before applying its explicit command overrides. The effective default Cargo home candidate is `/Users/qianqi/.cargo`; neither `config` nor `config.toml` existed there at preparation. Their continued absence is checked. Credentials files are neither read nor printed.

The command reuses normal Cargo registry/source caches under the existing installation, with Cargo's ordinary locking and locked/offline resolution. It neither deletes cache locks nor copies/relabels another gate's target or binary. It does not claim a hermetic whole-machine environment or feature/binary identity with prior package runs.

The selected executable files, their resolved paths, and actual version-only command outputs are recorded in `TOOLCHAIN.json`. Version inspection is not a compilation or test run.

## Natural completion and records

The actual owned-command collector is copied byte for byte from the already reviewed `owner_execution_v1.py` (SHA256 `3965bd0240cdde35e0d017b64b737228c50703c249f268da987610bc614d1eea`). It starts one owned child in a separate session, retains its PID and full stdout/stderr, and uses `wait4` for natural completion. It waits for an already-started child even if collection fails and records an unresolved identity if termination cannot be established.

The preliminary planning suggestion of a 1,800-second limit is not used. The frozen invocation and owned command have no timeout and issue no termination signal. This follows the repository instruction to let Rust commands and locks complete naturally. The durable job is monitored; lock waits remain part of the actual command wall time. No additional gate is launched merely because it waits.

The runner saves its own start and finish receipts even after ordinary binding or collection failures. The helper retains command stdout/stderr and the primary infrastructure exception. A failed final receipt is also printed to the original durable stderr; it is not converted to success.

Reported CPU is the actual kernel `wait4` user/system accounting for this owned command and kernel-accounted children. Wall time includes cache waiting, build scripts, and compilation in that command. Neither phase wall time nor unrelated calls are subtracted into a fabricated CPU quantity. Daemon/orphan-tail termination and full lifecycle cost are not claimed. No runtime model binary, prediction, JUnit pass count, benchmark timing, utility, or production adoption is inferred from `cargo check`.

## Acceptance and failures

Acceptance requires the actual command terminal exit 0, saved command receipts without infrastructure errors, and identical frozen source/configuration/toolchain/execution inputs before and after. The check's result is reported separately from every prior runtime or mathematical control.

A source mismatch, unsupported build target, offline missing dependency, compiler error, or collection failure is preserved with its actual prefix and command result. There is no automatic retry or silent file repair. Any concrete source or environment successor must be separately described and reviewed before another check. No old numerical experiment is replayed to resolve a compile-only issue.
