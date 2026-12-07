# HIA components and current qualification

## Current native44 request retry

[request_retry.hepta](request_retry.hepta) owns retry eligibility, the full-u64
retry budget and the checked next attempt under `hia-native`. The ordinary
request loop, Provider and Core compaction/memory callers consume its decision
before random backoff, telemetry, sleep or another request. A malformed native
reply returns an error without falling back to a Rust policy decision.

The [64-byte request and 96-byte reply contract](request_retry.buffer_contract.json)
binds the entire request and validates canonical fields, reserved words, result
eligibility and the exact next attempt before effects. Rust retains
floating-point jitter/backoff, `Duration`, asynchronous sleep, HTTP/TLS,
authentication and transport/payload effects. Pre-existing extreme backoff
behavior is outside this increment.

The current implementation is an unpublished candidate based on
`20afaa829be6796ae36c630ce878838cfd714b03`; its code was frozen for caller tests at tree
`559e4d7cd9a1a3343f6d6a12abb5a4d2211f05c3` before this metadata update.
The [increment record](verification.json#request_retry_increment) binds the exact
source and reports. HIA source SHA256 is
`03316045c7bfc63be0aa4865f4141141154fba1475d7c60c1aaf0cb5e959e413`.

The profile contains **44 modules, 41 opt-in links, 42 borrowed-buffer entries
and two scalar entries across ten build owners**. The installed CLI gate
requires **38 symbols**. Earlier profiles and their defaults remain intact.

| Gate | Native44 observation |
| --- | --- |
| Normal B1/B2/B3 selfhost and all 44 modules | Passed; compiler remains the pinned fixed point |
| Strict request retry raw ABI | 89,296 calls passed: 88,070 successes and 1,226 required refusals; zero skipped |
| Build/source/archive receipt mutation | 128 checks passed |
| Complete original Rust request policy | Both real client selections passed: 57,920 eligibility comparisons and 225 ordinary-loop scenarios in each selection |
| Complete client/API packages, strict lint/fix/fmt | Native client 10 / API 248; default client 2 / API 217; zero skipped, both strict lint/fix/fmt passed |
| Existing Core compaction/memory policy modules | Eight tests per feature selection planned separately; this is not the complete Core suite |
| Bazel dependency update/check | Both original recipes passed; MODULE.bazel.lock remains byte-identical |
| Complete workflows, installed CLI, platforms, whole product and default release | Unqualified; legacy retirement remains false |

The raw ABI reference is Python bound to the complete immutable Rust fixture.
Its pass does not mean that the original Rust owner, or Core's native-refusal
branches, were executed by that raw gate. Ordinary integration tests provide
separate execution evidence.

The explicit dependency-source domain is now sealed for the reviewed
codex-api/client package trees and client test dependency. Its seven retained
and fourteen new unit controls passed; real Git-tree controls reject changes
to every one of the 34 current packages for both historical domains. The old catalog,
both historical source domains, type sources and third-owner public comparisons
remain required. Matching source hashes alone do not qualify behavior.

The [retained full native42 replay](verification.json#native42_full_workflow_failure)
failed: 112 of 119 executed validation blocks passed, with seven failures.
They concern linker resources, temporary-directory quota, unreviewed current
dependency trees and the original job time limit. Three dependent gates skipped;
later fix/upload steps were not reached. Current allocator/TMPDIR adjustments
and a separate successful allocator diagnostic do not replace that failed run.

The 15 product capabilities remain unclosed. Existing native Hepta host/runtime
owners must be integrated and qualified through the actual Codex consumers.
Hepta branch convergence, generated release inputs, installation and self-rebuild
remain separate work. The default Codex release still requires its Rust owners.

## Historical native43 Responses WebSocket lifecycle

[responses_websocket_state.hepta](responses_websocket_state.hepta) selects the
single-request WebSocket lifecycle under `hia-native`: request sends, polling,
frame processing, metadata and event acknowledgements, completion, and whether
the outer connection is kept or retired. Special wrapped error codes retain
their priority over HTTP status. Ordinary 429/503 wrapped errors remain terminal
HTTP errors; this module adds no HTTP fallback or cross-request retry policy.

The [192-byte request and 224-byte reply contract](responses_websocket_state.buffer_contract.json)
binds the complete request, full string lengths and prefixes, phase, observation,
payload evidence and pending-send ticket. Rust validates the whole reply before
effects. The existing consumer-first pre-dispatch and worker-first running
`biased` selections are preserved. HTTP/TLS, the socket pump, asynchronous
scheduling, timers, serde, payload ownership, metadata and telemetry remain Rust.

The implementation parent is `ac25a73c6c49509e84bbea83c83ae077b219fb42`.
The [increment record](verification.json#responses_websocket_state_increment)
binds the new content; the parent does not contain this new module. Its HIA source
is 45,108 bytes, SHA256
`2d520c813cc5e22f1884bebf74cdf28717b6a73e57c02b08d45e71a9faca1dea`.

The current profile contains **43 modules, 40 opt-in links, 41 borrowed-buffer
entries and two scalar entries across nine build owners**. The installed CLI
gate requires **37 symbols**. These counts describe build membership. All earlier
profile memberships and defaults remain intact.

| Gate | Current native43 observation |
| --- | --- |
| Normal B1/B2/B3 selfhost and all 43 modules | Passed; fixed-point compiler identity verified |
| Strict WebSocket lifecycle raw ABI | 77,280 real calls passed: 72,334 successes and 4,946 required refusals; zero skipped |
| Sequence and input coverage | 668 sequences, 5,318 transitions, every u16 status and 512 concurrent calls |
| Source/build custody | All 355 bound inputs independently rechecked unchanged |
| Original semantic reference | Raw gate uses Python; a separate real complete-original Rust API run passed 215/215 tests including the same 16 ordinary-entry cases |
| Frozen native43 API and strict lint/fix/fmt | 248 native and 217 default tests passed; same complete tree published at 5d8e397d |
| Complete workflows, installed CLI, platforms, whole product and default release | Unqualified; legacy retirement remains false |

The native43 postfix at `5d8e397d4ec50901ba249207796e9b79e98ad32f` matches the tested
complete tree `5277018dfa97b4e4811f024394f68db2cf4e0036`; tests executed before
publication, with unchanged source bytes. See the [content qualification](verification.json#final43_content_qualification).

The current workflow sets `TMPDIR` to `runner.temp` and pins
`MALLOC_ARENA_MAX=2` while keeping the original
2 GiB oracle address-space limit and every original gate budget. On exact ac25,
a separate diagnostic with only this allocator setting passed the original
522,858-call unified gate after a linker resource failure. This diagnostic does
not replace that failed workflow run or qualify a new whole workflow.
The historical-native17 job body remains byte-exact.

## Historical native42 Responses SSE lifecycle

[responses_stream_state.hepta](responses_stream_state.hepta) owns ordinary SSE
poll/frame/send decisions, last-business-error retention and replacement,
EOF error selection, current transport/timeout termination, and stopping after
failed sends or completion. Metadata acknowledgements resume the same frame.
The [64-byte request and 96-byte reply](responses_stream_state.buffer_contract.json)
binds the phase, observation and owned error/input/send evidence.

The independent [final42 package qualification](verification.json#final42_qualification)
is bound to commit `ac25a73c6c49509e84bbea83c83ae077b219fb42`, tree
`9e006c54e08ce205823738b8a3cdc4061e899fed`.

| Gate | Exact ac25 native42 result |
| --- | --- |
| Fresh normal full-native42 build | All 42 modules; all three compiler images match the fixed point |
| Complete codex-api package | 221 native and 199 default tests passed; five binaries each; zero skipped |
| Formatting, strict Clippy and project fix | Passed in both feature selections; source unchanged |
| SSE lifecycle raw ABI | 8,692 calls, including 669 sequences; zero skipped |
| Response dispatch raw ABI | 14,373 calls passed; zero skipped |
| assistant_text and stream_text_helpers original Rust owners | Complete original code executed; public observations matched |
| responses_stream_state receipt mutation | 124 checks passed |
| Whole workflow, original CI provisioning and installed product | Full replay failed separately; package results do not establish these qualifications |

The earlier x230 attempts without a Rust compiler and the 600f test failure are
retained in their source-bound records. The latter exposed an omitted expected
initial rate-limit snapshot in a new spawn-path test; ac25 verifies the complete
snapshot and sequence without changing production spawn behavior or poll count.
Native42 package results do not qualify native43 source changes.

## Historical native41 response-dispatch implementation

Initial implementation commit: `918b8065094a87d18cab06ebe080d551caa8ed96`, tree
`993ef88598e840e1a230e0c527e05c6a84ea0586`.

[responses_dispatch.hepta](responses_dispatch.hepta) owns event-name dispatch,
required-field admission, tool-call ID precedence and failure-code classification
for the ordinary SSE and WebSocket callers when `hia-native` is enabled.
The fixed [112-byte observation and 128-byte reply](responses_dispatch.buffer_contract.json)
carry the full original length, byte prefix/tail and field-presence bits. This
preserves arbitrary name lengths, empty strings and signed payload indices.
Rust retains JSON parsing, owned payloads, messages and asynchronous transport.
The default build keeps the original Rust classification behavior.

This increment also fixes a pre-existing panic for unrepresentable retry-after
seconds. Such input now leaves the original retryable error intact without a
delay. Valid seconds and the existing fractional-millisecond truncation remain
unchanged.

The historical full-native41 profile contains **41 modules and 38 opt-in links** across nine build
owners. `codex-core/hia-native` forwards to the new API owner, and the installed
CLI gate now requires 35 symbols. All earlier profile definitions remain intact.

| Gate | Historical native41 observation and source |
| --- | --- |
| Normal B1/B2/B3 selfhost and all 41 modules | Passed with the pinned compiler |
| Response dispatch raw ABI | 14,373 calls passed; zero skipped |
| Nine existing raw ABI suites on the initial full41 build | Passed on 918; retained with that source record |
| Complete codex-api native/default tests on de408 | 196 native and 187 default passed; zero skipped; five binaries per selection |
| Formatting, strict Clippy and just fix on de408 | Passed in both feature selections |
| Receipt mutation gate on de408 | 122 checks passed for responses_dispatch |
| Complete workflow, installed CLI and whole product | Pending |

The initial [918 implementation record](verification.json#responses_dispatch_increment)
is retained unchanged. The independent [final41 qualification](verification.json#final41_qualification)
is bound to commit `de408a285f86d02bfcf3270ee92636c3526c4598`, tree
`15f536e803c708ad099faf4a9ab92b0e56fcdf3c`, and includes a fresh native41 build,
14,373 raw calls, complete package tests and the 122-check receipt gate.
Those package results remain scoped to de408; successor implementations require their own qualification.
Default release migration and legacy retirement remain incomplete.

## Historical native40 output-text implementation

Published implementation: `f24dab2d7ac19b098087713863f4cf9a1802fb67`, tree
`e2a386604a2b7061118ccdd879ecb1284b1e7793`.
That historical increment added [output_text_helpers.hepta](output_text_helpers.hepta)
under the existing `hia-native` feature. HIA owns the decisions for formatted
text truncation, plain text truncation, content-item truncation and signed
byte-to-token approximation. Rust retains original child calls, content
variants and owned containers and executes checked native commands.

The [ABI contract](output_text_helpers_buffer_contract.json) defines an exact
64-byte request and 96-byte reply. The full u64 return, complete request echo,
reserved fields, command domain and counters are checked before effects.
The complete original default production token stream is unchanged.
Large Unicode and mixed-content inputs keep their original container behavior.
Allocation-failure timing and OOM equivalence are unqualified.

The historical full-native40 profile configured **40 build modules**: 37 opt-in
caller kernels and three retained oracle-only kernels. There are 38
borrowed-buffer profiles and two scalar profiles. Eight build owners contain
37 links (9 + 8 + 3 + 7 + 2 + 1 + 6 + 1). The installed CLI gate requires
34 symbols; `uuid_find`, `utf8_stream` and `inline_hidden_tag` remain
library-only. These counts describe build membership and do not measure
whole-product coverage.

## Historical output-text results

The compiler remains pinned to Hepta
`0de5657a80f96b138525ac7ee9ce11712a83a10d`; Rust is 1.96.1.
[verification.json](verification.json#previous_source_increment_40) retains the
component source freeze, extended profile build and publication readback
separately.

| Gate | Observed result and scope |
| --- | --- |
| Fresh native-selfhost build | All 40 modules built; B1/B2/B3 SHA256 `76fe758bc49499046169a5b4798c31d57366344c23530b35bc489e4008639273` |
| Existing raw/profile gates | All eleven original suites passed on the extended full40 profile |
| Complete original output-text helper oracle | 1,547 public calls and 1,037 observations matched; complete output was 39,986,746 bytes |
| New helper raw ABI | 1,224 calls passed, with no required case skipped |
| Original helper default source | All 1,134 production tokens unchanged |
| Output-truncation/protocol/context consumers | Native 332 passed; default 328 passed; zero skipped in both |
| Strict Clippy, original fix and fmt | Both feature selections passed; source and captured Cargo artifacts unchanged |
| Independent source/build custody | 328 inputs, all 40 module artifacts, three compiler images and eight owners with 37 links verified |
| Publication reconciliation | All 10,215 physical tracked files and 26 exported files matched the exact tree and Git modes |

Selections overlap and are not added into a workspace total. Component
qualification took 1,247.464 seconds within its original 3,600-second budget.
The complete original owner is compiled from its published full Rust file,
with actual Cargo dependency artifacts captured separately for reference and
native owners. Earlier dependency-capture failures remain recorded.

The component report SHA256 is
`65a044ea33c327d336b4317438a9cc41bd6643e2f64233bc03455428adf94a01`.
The complete public report is
`6d022dc63c0e40b90aaf5dd355dbf56e9bea5c09422ea46803f486cb094f58ee`.
The extended-profile report is
`4c97bfee4a4809afbd7020346b34d31988edb26a71031150a9d536d4574cca4e`.
The independent full-build readback is
`6cd1db01f90f2e2b0a2c21b5b6125ed5f4214ed87758e3ec73e2deb6625a890b`.

## Historical complete-workflow failures retained

The native39 failures below are retained history. The subsequent native40
complete-workflow closure at `84bd4e794cc0a95d8a3caed2eaee9ad65b16d360`
is preserved in [the native40 record](verification.json#previous_source_increment_40).
Those closed predecessor tasks are not listed as current native43 blockers.

The preceding native39 full workflow processed all 123 original steps
within its 60-minute budget. It executed 112 of 115 validation blocks;
three downstream blocks were skipped by their original failure conditions.
The whole workflow failed at steps 33, 85, 86, 92 and 115.

Two caller gates rejected the lexical symlink workspace path against a
resolved physical root. Two complete-original gates rejected actual changes
to the workspace Cargo manifest and lock. These old and current dependency
domains require explicit separate qualification. The original Core policy
tests reached their unchanged initialization timeouts. A separate trace of
the actual original startup binary observed 49.531266 seconds in 34 completed
`fsync` calls before the original 60-second deadline. A new storage
environment must pass the original gates independently.

The same native39 run passed all 4,473 CLI/arg0/TUI tests with six original
skips. That closes neither the failed whole run nor the native40 installed
gate. Its complete failed report remains
`143f5f491e20cc7001ec45ca5f9e21501fd53ee83c20ab6abf8b79366969fc50`.
Earlier native38 failures remain in their exact source-bound history.

## Build and retained oracles

Use the [native workflow](../.github/workflows/codex-hia-native.yml) with its
original budgets. The current workflow explicitly selects `full-native43`.
Historical profile membership, corpora and defaults remain intact.
Every current raw gate binds the toolchain lock, source files, builder,
Cargo helper, compiler images and link receipts.

The current template renderer uses a v9 protocol. Its historical shared
symbol has a different v8 protocol and is checked separately at exact
`74d1c0ebeced1b72a0ee74e375a0ace623762b01`. That historical job's bytes
are unchanged. Current v9 results do not qualify the old wire format.

`utf8_boundaries`, `uuid_matches` and `template_parser` remain oracle-only.
[joint_module_roles.json](joint_module_roles.json) records their original
identities and replacements. Original fixtures and immutable owner histories
remain available; previous increment metadata is retained in Git history.

## Remaining work and retirement

All fifteen capability groups in [migration.json](migration.json) remain
unclosed: twelve pending and three with partial opt-in callers. Complete
current/historical workflows, original and current dependency domains,
original consumers and installation, the mandatory three-baseline network
gate, platforms and host combinations, workspace/product behavior,
integrated performance and the default release still require qualification.

The default Rust dispatch remains active. Superseded implementations and
required regression assets can be removed after their corresponding HIA
replacement and required consumer, installation and platform checks pass.
Current evidence does not establish whole-Codex replacement or retirement
readiness.
