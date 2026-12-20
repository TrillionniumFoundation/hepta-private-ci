# Running the native generation contract

The existing `hepta-infer-worker` executable installs the finite generation
controller when both flags are supplied:

```text
--output-generation-profile /absolute/path/profile.json
--output-generation-session-id 9
```

All ordinary native configuration remains required, including the existing
Agentd identity/generation, model, absolute journal, request identity, local
capacity and independent final-use authority configuration. The task is read
from stdin. The profile format and its structural scope are documented in
[NATIVE_GENERATION.md](NATIVE_GENERATION.md).

The profile file is read once, with a 128 KiB limit. JSON parsing and structural
errors are rejected before opening the final-use authority or durable journal.
The explicit `schema_version` selects the implementation: V1 generates again
on Emit; V2 requires the `seal_observed_native_candidate` mode and the complete
nested V1 structure contract, then seals the last successful Refine locally.
No additional CLI flag changes a V1 profile's semantics. The full V2 envelope
digest enters the actual Refine prompt and durable completion binding.
Numerical model validity and feasible completion are checked later, during
execution-owner admission and before native reservation or model execution.
Partial flag groups, relative profile paths, zero
session IDs and duplicate generation flags are rejected. The profile is owned
by the invocation for every later action and output validation.

The actual task/profile combination must also pass conservative prompt-capacity
admission before the execution owner is created. Every declared action envelope
must fit after reserving twice the maximum output bytes for the prior JSON
candidate. This uses actual JSON escaping and the maximum version width. It can
reject generous bounds even when a typical short response would fit. A 16 KiB
output declaration leaves no space for the 32 KiB prompt envelope and is
rejected. Such admission errors produce the ordinary CLI error before any
modeled charge, native reservation or provider call.

After execution admission, the CLI prints a JSON report with attempted actions,
logical costs, observed native outputs and the final output digest. An attempt without a native
observation has `execution: null`; its identity and cost are retained alongside
the report's stop reason. V2 Emit also has `execution: null` because it makes no
model call; its separate `completion` contains the original source, exact bytes
and owner phase. Only Committed completes this mode; a Prepared receipt is not
success. It exits successfully only when the
declared output structure is completed. A failed/indeterminate report is emitted
before the unsuccessful exit. Preserve the exact task, profile, request identity
and journal for recovery; an unresolved native step is never automatically
replayed.
An already committed V2 receipt is historical local readback, including its
original optional usage. It needs no new inference grant and authorizes no
external delivery. The CLI still requires its ordinary authority configuration
and all new Refine calls use the existing final-use path. Changed parameters
under the same business identity conflict rather than obtaining a new key.

The profile's output byte limit is an acceptance check after a native response.
Logical budget units constrain the admitted finite actions; they do not impose
provider token, billing or device-memory limits.

`--context-query` and `--intelligence-*` cannot currently be combined with this
mode. A multi-step intelligence integration needs independently admitted owner
bindings for each step. The generation profile does not mint those bindings or
install an `AgentdIntelligenceInvocationProviderV1`.

## Process-test environment

The CLI integration tests select `integration_test_use_workspace_launcher` in
[BUILD.bazel](BUILD.bazel). The existing
[crate macro](../../defs.bzl) otherwise uses a direct `rust_test` for an
unsharded integration test. The
[Mac CI job](../../.github/workflows/bazel.yml) creates an owned short
`/private/tmp/bz.*` directory and supplies `CODEX_BAZEL_MAC_TEST_TMPDIR`.
The [workspace launcher](../../workspace_root_test_launcher.sh.tpl) converts
that setting to a canonical `TMPDIR` before starting the test. The direct
`rust_test` path does not perform that conversion.

This package opt-in keeps the same public integration-test targets, test bodies
and assertions while giving their real Unix sockets the existing CI temporary
directory policy. Native Cargo qualification separately uses an owned short
canonical temporary directory with mode `0700` as its runner's `TMPDIR`;
Cargo does not invoke the Bazel launcher. The tests retain all path-owner and
final-use checks.
