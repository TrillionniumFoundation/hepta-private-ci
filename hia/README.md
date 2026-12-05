# HIA components and current qualification

## Current implementation

Published implementation: `b4b6af33079862b9dd2592e8c750abf421a13aad`, tree
`2e5e97a6596fc2c3b553150d45861a84b4008cb2`.
The current change moves assistant text composition into
[assistant_text.hepta](assistant_text.hepta) under the existing `hia-native`
feature. HIA chooses citation/plan child-call order, plan-mode routing,
empty results and final-tail handling. Rust keeps the original child parsers,
owned strings and vectors and executes validated native commands.

The [ABI contract](assistant_text_buffer_contract.json) defines an exact
64-byte request and 96-byte reply. The complete u64 return, request echo,
command and advancing phase are checked before caller effects. Invalid frames
and insufficient capacity leave output untouched. Empty visible text does not
discard extracted citations or plan segments. Reusing a parser after finish
retains the original behavior.

[toolchain.json](toolchain.json) configures **38 build modules**, including
35 opt-in caller kernels and three retained oracle-only kernels. There are
36 borrowed-buffer profiles and two scalar profiles. Eight build owners
configure 35 links (9 + 7 + 3 + 8 + 1 + 1 + 5 + 1). The installed CLI gate
requires 32 symbols; `uuid_find`, `utf8_stream` and `inline_hidden_tag`
remain library-only. These counts describe build and link membership, not
whole-product implementation coverage.

## Observed current results

The compiler remains pinned to Hepta
`0de5657a80f96b138525ac7ee9ce11712a83a10d`; Rust is 1.96.1.
The complete current record is
[verification.json](verification.json#current_qualification).

| Gate | Observed result and scope |
| --- | --- |
| Fresh native-selfhost build | All 38 configured modules built; B1/B2/B3 share SHA256 `76fe758bc49499046169a5b4798c31d57366344c23530b35bc489e4008639273` |
| Current raw ABI suites | Nine suites, 4,196 calls passed; 1,016 belong to assistant composition |
| Complete original Rust assistant oracle | 190 streams and 30 empty cases; 916 public calls and 1,433 actual child calls matched, including ordered traces |
| Public stream-parser crate | Native 93 passed, default 70 passed; zero skipped in both selections |
| Stream-parser strict Clippy | Both selections passed with all targets and warnings denied |
| Original foundation script | Fresh/cached receipt admission and 205 selected tests passed after the cache correction below |
| Original caller and installed scripts | Separate 24-step campaign; completed selections are recorded individually, without claiming the whole campaign passed |

These test selections overlap and are not added into a workspace total.
The first component campaign failed because an existing `similar` build
artifact lacked its defining-crate receipt for the new native38 policy.
The failure remains recorded. After that campaign ended, only that package
in the owned build cache was cleaned; the unmodified original foundation
script rebuilt it and passed. No synthetic receipt or relaxed admission was
used.

The build report SHA256 is
`99560f738bcb4238ecdf3bcb48f609c42bd99c3972440fb5880c185e3cb19d4a`.
The first campaign report, including its failed foundation checks and passed
component checks, is
`b87897dee0bb00bdbe3910f8e7337316c9eb6f53bf1984bcb646ad1cd01a2eaa`.
The assistant raw/original-oracle report is
`a63b8527af2513dbd7a1883a7ead1f393b8f511f158144910519cc095ca92056`.

## Build, compatibility and retained oracles

Use the existing [native workflow](../.github/workflows/codex-hia-native.yml)
and its original budgets. A current build must bind the exact source,
toolchain lock, build driver, Cargo helper, images and link receipts.
Previous receipts do not qualify a changed input.

The current template renderer uses the v9 parse/render ABI. The shared
historical `codex_hia_template_render` symbol has a different v8 protocol.
The separate historical job checks out exact
`74d1c0ebeced1b72a0ee74e375a0ace623762b01`; it must use that revision's
library and harness. Current v9 execution cannot qualify the historical v8
wire format.

`utf8_boundaries`, `uuid_matches` and `template_parser` are retained
oracle-only kernels. Their current caller replacements are respectively
`utf8_prefix`, `uuid_find` and `template_parse`.
[joint_module_roles.json](joint_module_roles.json) records source identities,
roles and link sites. Immutable owner histories and the existing original
fixtures remain available. Earlier per-increment narratives are accessible
in Git history; earlier CI and local measurements retain their exact source
scope in the verification record.

## Remaining work and retirement

All fifteen capability groups in [migration.json](migration.json) remain
unclosed. Thirteen are pending and two have partial opt-in callers.
Current component results do not qualify complete Core/UI/installed behavior,
the full current and historical workflows, the mandatory three-baseline
network gate, all required platforms and host combinations, complete
workspace/product behavior, integrated performance or the default release.

The default Rust dispatch remains active. Existing implementations and
required regression assets can be removed only when their corresponding HIA
replacement and required consumer, installation and platform checks pass.
The current source and evidence do not establish whole-Codex replacement or
legacy retirement readiness.
