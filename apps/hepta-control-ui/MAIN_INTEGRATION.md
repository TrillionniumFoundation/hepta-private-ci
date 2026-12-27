# Current Rust UI integration

This source composition starts from `585d9d04aaf5b4a7aad92af0269df3a0c4704a83`.
The incoming source is the ordinary Rust branch
`integration/r3-repairs-and-locks-20261106` at
`17c6b903a5d5d470b72035f95bb6e087291d7e04`.

The current core/web implementation, JavaScript contracts, dependency versions,
browser journal durability and worker graphics setup are retained. Source
selection does not prove that the complete original R3 branch is an ancestor of
main. Original-history consolidation and branch retirement require separate
exact-tip checks. HIA branches are outside this integration.

## Owning sources

| Area | Current responsibility |
| --- | --- |
| `src/control.js`, `src/runtime-client.js`, `src/agentd_bridge.js` | Existing compatibility contracts and the narrow injected Agentd adapter |
| `rust/core` | Bounded chat state, typed owner observations, canonical encoding and controller semantics |
| `rust/web` | Retained authenticated DOM application, same-origin session transport and recovery |
| `rust/robrix-ui` | Shared Robrix-derived Rust/Makepad widgets and optional native adapters |
| `tools/build-robrix.mjs` and exact SDK patch manifests | Owned WASM packaging, source/resource guards and static platform glue |
| `test`, `e2e`, explicit UI nextest configuration | Contract, SDK, resource, process-lifetime and actual-browser checks |
| `codex-rs/hepta-native-gateway` | Separately reviewed gateway composition and read-only status boundary |

The gateway integration retains both supported entry modes. An explicit valid
bundle serves its verified immutable assets; an invalid selected bundle fails.
Without a bundle, valid existing runtime state preserves the legacy HTML shell.
Missing legacy state is never manufactured for a preview. The owner-status
adapter uses a weak link to an already-owning host, has bounded single-flight
inspection and cannot mint authority, reopen a store or dispatch chat.

## JavaScript reference boundary

The retained JavaScript `RuntimeClient` and `NativeShellRuntime` are compatibility
references imported by their corresponding contract tests. The active Robrix
application uses the Rust `runtime_status::RuntimeClient`. The control package
does not export the JavaScript reference modules as an installed runtime API.

These references preserve the original sequential request, view and injected
adapter examples. Their asynchronous methods do not provide the Rust client's
epoch fencing or a pre-await reservation for concurrent requests, and ambiguous
failures do not establish a durable unknown-operation record. The native-shell
updater example likewise does not qualify concurrent or uncertain real updates.
Reference tests and source mapping therefore do not transfer Rust product,
browser, platform-permission, updater or deployment qualifications.

## Toolchain and commands

Stable host commands use Rust 1.96.0. The independent WASM packager still uses
`nightly-2026-10-02` and
`rustc 1.101.0-nightly (c36f14571 2026-10-01)`.
The exact upstream packager lock, SDK patch before/after hashes, resource catalog,
font pins and browser pins remain unchanged. The gateway builder reads the
canonical backend toolchain manifest instead of substituting the WASM compiler.

From `apps/hepta-control-ui`:

```sh
npm ci --ignore-scripts --no-audit --no-fund
npm test
npm run test:rust
npm run build
npm run test:tooling
npm run test:python
```

The existing Node tests keep their own entry. The Rust entry invokes the
repository `just test` recipe with the explicit UI manifest/config, the current
60-second case budget and zero retries. SDK tests require the current build;
synthetic transport fixtures do not replace actual Rust adoption or browser
pixels. Browser/production-gateway suites retain their original assertions,
timeouts, source identities and original-request completion requirements.

The dedicated UI workflow must qualify both the exact source and its separately
identified merge candidate. Native-window rendering, installed packaging,
physical IME, accessibility and real authenticated owner composition require
their corresponding evidence; compilation or a NotAttached observation does not
establish them.

## Historical provenance and deliberate compatibility choices

`PORT_SOURCE.json` is an unchanged historical import record. Its old main,
toolchain and source-tree identities are not the current integration baseline or
a current pass receipt. Historical screenshots keep their exact bytes and
provenance for regression tests; they are not new rendering evidence.

The historical `rust/core/tests/generate-differential.mjs` imports JavaScript
reference modules absent from the current application. It remains part of the
original R3 history; it is not installed as a broken current generator and its
dependencies are not restored over the current contracts. The existing checked
differential fixture and Rust tests remain unchanged.

The original R3 versions of `apps/hepta-browser/src/journal.js` and
`worker-driver.js` would remove current journal snapshot/terminal fencing,
directory durability, recovery handling and the headless EGL vendor path.
Their reviewed current implementations are retained. Per-path identities and
dispositions are recorded in the consolidation ledger; no blanket conflict side
selection is used.

## Preserved 814 record and current UI closure

The complete earlier 85c source-selection record is retained byte-for-byte in
[history/814/MAIN_INTEGRATION.md](history/814/MAIN_INTEGRATION.md). Its 1.95.0 pin,
counts and old execution status describe that snapshot. The live recipe is the
current `.github/workflows/ui-product-foundation.yml`. The exact 85c workflow
remains a text fixture with its independent original regression module.

The current CDP owner-response control and original Page.Route control have
separate mandatory product entries. Both use the same actual pinned browser,
source-bound gateway and original six width/scenario combinations. Neither is a
fallback for the other. The shared `robrix_chat` export aliases the actual current
chat module, preserving current Objective/native-presentation owners, the incoming
public namespace and the original accepted-navigation regression.

No new Rust build, browser capture, native-window result or hosted acceptance is
claimed by this source merge. The combined source must pass the current standalone
UI gates and the backend toolchain selected by the canonical manifest.
