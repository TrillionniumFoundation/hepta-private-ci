# HIA components and current qualification

## Current native42 Responses stream-state implementation

[responses_stream_state.hepta](responses_stream_state.hepta) adds HIA decisions
for the ordinary Responses SSE lifecycle under `hia-native`: retaining and
replacing the latest business error, choosing the EOF error, preserving current
transport/timeout errors, continuing after malformed or empty frames, and
stopping after failed sends or completion. Metadata send acknowledgements resume
the same frame; a completed-send acknowledgement cannot authorize another poll.

The [64-byte request and 96-byte reply contract](responses_stream_state.buffer_contract.json)
binds the phase, observation and owned error/input/send-ticket evidence. Rust
checks the complete echo, legal phase/observation/action combination and next
state before applying a returned command. HTTP/TLS, serde, asynchronous polling,
timers, channel sends, payload ownership, metadata extraction/deduplication and
diagnostics remain Rust. The WebSocket lifecycle is not migrated by this unit.

The implementation parent is `de408a285f86d02bfcf3270ee92636c3526c4598`.
This is a parent identity, not a claim that the new module exists in that commit.
The [increment record](verification.json#responses_stream_state_increment) binds
the exact new file bytes and Git blobs; its HIA source is 15,206 bytes with SHA256
`ad2d23f86faef4825091ba7e1fb9dff09d8ab4c63ee3939c7fd53ff8e740a9a3`.

The current profile contains **42 modules, 39 opt-in links, 40 borrowed-buffer
entries and two scalar entries across nine build owners**. The installed CLI
gate requires **36 symbols**. These are build and link counts, not a measure of
whole-product migration. Earlier profiles retain their original definitions.

| Gate | Current native42 observation |
| --- | --- |
| Normal B1/B2/B3 selfhost and all 42 modules | Passed; fixed-point compiler identity verified |
| Responses stream-state raw ABI | 8,692 real calls passed: 4,018 successes and 4,674 required refusals; zero skipped |
| Sequence and input coverage | 669 sequences; all phase/observation/evidence combinations, return domains and memory guards |
| Nine existing raw suites and response-dispatch raw ABI | Passed on the same full-native42 artifacts |
| assistant_text and stream_text_helpers original-owner gates | Failed on x230 because the required Rust reference compiler was unavailable; unchanged gates must run on a Rust-equipped host |
| Ordinary native/default API and new sequence/wire tests | Pending; 12 new sequence tests and 13 new wire tests are present |
| Strict Clippy, formatting, receipt mutation and complete workflow | Pending for the new implementation |
| Installed CLI, platforms, whole product and default release | Unqualified; legacy retirement remains false |

The raw gate binds all 42 modules and all three compiler images. Its immutable
original-owner fixture contains the complete source read from GitHub at the
recorded 918 revision/path; compressed bytes, original bytes, SHA256 and Git blob
are fixed, so shallow CI checkouts need no network fetch. The contract is a frozen
input; its creation-time qualification labels are not a live result ledger.
Actual outcomes and remaining gates are recorded in
[verification.json](verification.json#responses_stream_state_increment).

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
Those package results do not qualify the new native42 implementation.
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
Those closed predecessor tasks are not listed as current native42 blockers.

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
original budgets. The current workflow explicitly selects `full-native42`.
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
