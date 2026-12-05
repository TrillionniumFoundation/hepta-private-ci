# HIA components and current qualification

## Current implementation

Published implementation: `c5e39f6076089bdac824f0207d9a2db15bd719b8`, tree
`3b386ac18e38033720f3e07438fb3c075e265bf4`.
The current change adds [stream_text_helpers.hepta](stream_text_helpers.hepta)
under the existing `hia-native` feature. HIA owns generic empty queries,
complete citation and plan collection phases, last-plan extraction decisions,
and plan-segment mapping. Rust retains original parser instances and owned
containers and executes checked native commands. The original eager
push/finish iterator expression remains in place.

The [ABI contract](stream_text_helpers_buffer_contract.json) defines a 64-byte
request and a 96-byte reply. The full u64 return, complete request echo,
reserved fields, command domain and collector phases are checked before
effects. Invalid input and short output leave output unchanged. Logical
counts remain full u64; large public text is processed by the original
containers and child parsers. Allocation-failure timing is not qualified.

[toolchain.json](toolchain.json) configures **39 build modules**: 36 opt-in
caller kernels and three retained oracle-only kernels. There are 37
borrowed-buffer profiles and two scalar profiles. Eight build owners contain
36 links (9 + 7 + 3 + 8 + 1 + 1 + 6 + 1). The installed CLI gate now
requires 33 symbols; `uuid_find`, `utf8_stream` and `inline_hidden_tag`
remain library-only. These counts describe build membership and do not
measure whole-product coverage.

## Observed current results

The compiler remains pinned to Hepta
`0de5657a80f96b138525ac7ee9ce11712a83a10d`; Rust is 1.96.1.
[verification.json](verification.json#current_qualification) binds each result
to the exact source above.

| Gate | Observed result and scope |
| --- | --- |
| Fresh native-selfhost build | All 39 modules built; B1/B2/B3 SHA256 `76fe758bc49499046169a5b4798c31d57366344c23530b35bc489e4008639273` |
| Current raw ABI suites | Ten suites, 5,140 calls passed; 944 belong to the new helper |
| Complete original Rust helper oracle | 170 text inputs and 16 generic empty cases; 526 public results matched |
| Original Rust assistant oracle | 916 public results and 1,433 ordered child calls matched on the new build |
| Public stream-parser crate | Native 100 passed, default 74 passed; zero skipped in both |
| Strict Clippy | Both feature selections passed with all targets and warnings denied |
| Independent source/build custody | 352 input identities, all 39 HIA sources, 117 namespaced artifacts, three compiler images and eight build owners verified |

The selections overlap and are not added into a workspace total.
The first build failed because checked arithmetic lacked an explicit
`trap` effect. That failure remains recorded. The declaration was corrected
and a fresh output directory produced the qualified build. No test
expectation, compiler admission or time budget was weakened.

The build report SHA256 is
`7738dfe4fca471c79bf8968a140c301e8181477026ac9f5fcae32ea2f885a65b`.
The successful 19-step component report is
`30ac5ecf8e48e89cb27834a6a6ff2a0099a7e205d4828ef7dbf651cca71e4d23`.
The helper raw/original-oracle report is
`c33ad7f8646e7b910ef53e6344caa9b23f976fa107452262093584a5e361bf80`.

## Original caller campaign retained separately

The preceding native38 implementation completed all 24 original caller
scripts within the original 60-minute budget: 23 steps passed, including the
installed CLI gate requiring 32 symbols. The full CLI/arg0/TUI selection
reported 4,469 passed, three failed and one timed out, with six original
skips; the whole campaign therefore failed.

The three failures involve absolute versus home-abbreviated paths when
temporary files are under the home directory. The queue timeout was traced
to a real CLI child exiting before its daemon probe after SQLite returned
code 778 on `/tmp`. The original source and assertions were unchanged.
The failures and their source-bound report remain in the verification
record. They do not qualify current native39 callers or its 33-symbol
installed gate.

## Build and retained oracles

Use the existing [native workflow](../.github/workflows/codex-hia-native.yml)
with its original budgets. Every current raw gate binds the exact toolchain
lock, source files, builder, Cargo helper, compiler images and link receipts.
Historical profile membership and defaults remain intact; current workflow
steps explicitly select `full-native39`. Observer imports and libraries
follow that selected profile.

The current template renderer uses a v9 protocol. Its historical shared
symbol has a different v8 protocol and is checked in a separate job at
exact `74d1c0ebeced1b72a0ee74e375a0ace623762b01`. The historical job's
bytes are unchanged. Current v9 results do not qualify the old wire format.

`utf8_boundaries`, `uuid_matches` and `template_parser` remain oracle-only.
[joint_module_roles.json](joint_module_roles.json) records their original
identities and replacements. Required original fixtures and immutable
owner histories remain available; earlier increment descriptions are in
Git history.

## Remaining work and retirement

All fifteen capability groups in [migration.json](migration.json) remain
unclosed: thirteen pending and two with partial opt-in callers. Complete
current/historical workflows, original consumers and installation,
the mandatory three-baseline network gate, platforms and host combinations,
workspace/product behavior, integrated performance and the default release
still need qualification.

The default Rust dispatch remains active. Superseded implementations and
required regression assets can be removed after their corresponding HIA
replacement and required consumer, installation and platform checks pass.
Current evidence does not establish whole-Codex replacement or retirement
readiness.
