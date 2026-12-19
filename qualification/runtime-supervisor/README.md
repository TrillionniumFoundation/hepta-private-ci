# Runtime Supervisor source qualification

The active implementation and ordinary test identities are documented in
[the recovery and qualification runbook](../../docs/modules/runtime.supervisor/RECOVERY_AND_QUALIFICATION.md).
This directory does not grant deployment, production mutation, or release authority.

From `codex-rs`, build the explicitly gated request adapter and run the ordinary fixtures:

```sh
cargo build --locked -p codex-hepta-supervisor --features qualification,production-authority --bin hepta-supervisor-production-caller
just test --locked -p codex-hepta-supervisor --features qualification,production-authority --lib --test authority_distribution --test production_caller --test qualification_256 --retries 0
```

The caller forwards the original signed request through the current client and
daemon validation. Lock snapshots observe the existing daemon mutex. The
256-agent fixture exercises registry and control requests without deploying
256 child processes. These are source-test commands, not stored pass receipts,
target-host load qualification, independent acceptance, activation, or release.

The current writers retain controlled thread-local durability fault tests and
the explicit crash-probe API. The historical environment-driven fail/delay
mechanism and arbitrary target-host command-plan runner are not active entrypoints.
A target-host qualification plan must receive its own current source, binary,
host, and independently reviewed evidence bindings.

The complete dated implementation proposal is preserved only in
[the immutable original Git commit](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f8b593fe6bd8102183840950dbccce48d461e2d7).
The original generators, fault mechanism, host-plan runner, and receipt verifier
remain Git history, with no copies in the active tree. They must not be executed
as an installation, source-generation, or target-host qualification step.
