> Historical source-selection record from
> `85c03628f108290a02ae1ee48a6b5711352cbc38`.
> The original body below is retained unchanged. References to “current main”,
> toolchain versions, imported counts and runs describe that original snapshot.
> They do not qualify the new composition, authorize old workflow execution,
> or supersede the current compatibility/DOM interfaces.

# Rust UI integration on current Hepta main

This change selects the existing Robrix-derived application and its read-only
gateway boundary onto current Hepta main. Chat and Console use the shared
Rust/Makepad renderer. An absent production owner remains `not_attached`; fixtures
cannot establish an owner, principal, signer or device-control permission.

## Frozen inputs

| Input | Commit | Tree |
| --- | --- | --- |
| Main base | `f8c9419df6ddeb36ff8b522a50219981fb8d9345` | `15c9d6ea07bf3832de82825a6cc1e8c958dd3d45` |
| Selected UI/font source, [#2884](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/2884) | `ec1ab573a68d383cca4b42826a59e2e2a5c34882` | `0d5d43ec34c05eecc58657819724046bb49756bc` |

The selected source is stacked on #1423 and #1418. This main integration selects
paths from its tree; it does not merge that older branch history. The historical
`PORT_SOURCE.json` remains unchanged as the earlier import record. Robrix and
Makepad upstream commits, original blobs, transformed blobs and licenses remain
in `rust/robrix-ui/UPSTREAM.json` and the owned SDK patch manifests.

## Selected file boundary

| Paths selected from the frozen UI source | Purpose |
| --- | --- |
| `apps/hepta-control-ui/**` | Shared Rust workspace, renderer, resources, owned package tools, browser regressions and provenance; 197 tracked source files before main adaptations |
| `codex-rs/hepta-native-gateway/Cargo.toml` | Existing workspace serde, SHA-256 and Unix descriptor capabilities needed by bounded status and verified assets |
| `codex-rs/hepta-native-gateway/src/lib.rs` | Explicit UI bundle options and read-only owner composition, retaining the legacy entry |
| `codex-rs/hepta-native-gateway/src/http_transport.rs` | Bounded response streaming and accepted-byte accounting |
| `codex-rs/hepta-native-gateway/src/http_origin.rs`, `src/http_origin_tests.rs` | Loopback Host/Origin boundary |
| `codex-rs/hepta-native-gateway/src/owner_status.rs`, `src/owner_status_tests.rs` | Weak read-only owner projection and bounded asynchronous inspection |
| `codex-rs/hepta-native-gateway/src/ui_bundle.rs`, `src/ui_bundle_reader.rs`, `src/ui_bundle_tests.rs` | Immutable manifest selection, path/size/digest validation and actual HTTP tests |
| `codex-rs/hepta-native-gateway/src/organ_request_tests.rs` | Existing gateway tests adapted to optional presentation state |
| `codex-rs/hepta-native-gateway/examples/ui_product_preview.rs` | Real gateway executable used by browser CI |
| `apps/hepta-native/resources/NATIVE-ASSETS.json`, `resources/notices/Noto-Sans-CJK-2.004-OFL.txt` | Existing shared font contract inputs; no product native host is imported |
| `.github/workflows/ui-product-foundation.yml`, `scripts/test_ui_product_foundation_ci.py` | UI-owned source/base-merge execution and strict dependency-trigger regression |
| `docs/modules/ui.control/TECHNICAL.md` | Current implementation and execution boundaries |

The main root `Cargo.lock` receives only the three gateway dependency edges to
already-locked `rustix 1.1.4`, `serde 1.0.228` and `sha2 0.10.9`. No package
version or external checksum is selected from the old backend lock. Cargo's
locked build and the canonical Bazel lock generation/check remain required.

Fleet, Memory, Supervisor, production initializer, issuer/journal replacements,
global CI workflows, root Rust toolchain changes and the old backend Cargo.lock
are outside this selection. The existing canonical CI helpers and synthetic
merge action are used without modification.

## Canonical adaptations

The gateway build reads the exact release channel in
`codex-rs/rust-toolchain.toml`, rejects moving aliases, invokes that toolchain and
checks the compiler reports the selected release. Its build receipt hashes the
same tracked toolchain manifest before and after compilation. The backend now pins Rust1.96.0 for Rama0.3 compatibility; the main import base
used Rust1.95.0. Standalone UI checks still select Rust1.95.0, and Makepad retains its separately verified
`nightly-2026-10-02` compiler. No host or Desktop OS pin changes.

`scripts/hepta_ci_dependencies.py` on main provides the existing owners, edges,
embedded inputs and opaque-input fields used by the UI closure regression.
`scripts/hepta_ci_exec.py` supplies the canonical source/base/tested identity
receipts. There is no replacement implementation of either helper in this port.

## Current product source map

| Responsibility | Implementation | Real verification entry |
| --- | --- | --- |
| Chat navigation, composer and Console tab | `rust/robrix-ui/src/app.rs`, `src/robrix/` and `src/presentation.rs` | Core/presentation nextest suite; `e2e/robrix-host.spec.mjs`, `e2e/robrix-sidebar.spec.mjs` |
| Bounded chat state and owner-facing presentation | `rust/core/src/chat_owner.rs`, `src/chat_timeline.rs`, `src/owner_view.rs` | Core owner/projection tests; explicitly labelled fixture rendering |
| Explicit Console reads and cancellation | `rust/robrix-ui/src/runtime_status.rs` | `e2e/robrix-product-status.spec.mjs` against the actual gateway executable |
| Existing-owner observation | Gateway `OwnerStatusProvider::from_weak` and `run_native_gateway_with_owner_status` | Gateway owner-status nextest tests; absent-owner real browser cases |
| Verified static assets and strict delivery | Gateway `UiBundle::load`, `ui_bundle_reader` and `http_transport` | Real Rust socket tests, browser response completion and manifest-byte checks |
| Font ownership and actual use | Owned Makepad font/network patches and strict browser audit | Same-version browser transport controls; optional Rust adoption/parse/natural-glyph diagnostics; normal screenshot checks |
| Shared native presentation seam | `rust/robrix-ui/src/native_host/` | Retained interface only; this import does not establish a product native owner or installation |

Without `--ui-bundle` plus `--ui-manifest-sha256`, startup continues to require
`HeptaRuntime::open_existing`. With both options and a verified manifest, the UI
may start while legacy state is unavailable. Legacy health/runtime endpoints
then return 503, and the independent owner projection returns `not_attached`.
The default CLI does not create an owner as a side effect. The optional weak
adapter only inspects an existing higher-level owner; it cannot reopen a store
or grant authority. Refresh is explicit, bounded and cancelled on navigation,
background or epoch change. Send and Console mutations remain disabled.

## Evidence boundary and remaining integration

The frozen font source has a successful real Rust/Makepad source/base UI run,
[39201727153](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/39201727153).
That run records real gateway font completion and browser pixels for its exact
tree; it does not qualify this new main integration. This branch needs its own
clean source and base-merge Rust, locked backend, resource and browser execution.
The optional diagnostic recorder is disabled during normal product rendering.

Production principal/signing/Agentd composition, authority-bound chat submission,
device operation dispatch through the existing owners, installed native packages,
physical IME/touch and assistive-technology acceptance remain distinct obligations.
No imported fixture or historical qualification record closes them.

## Review candidate validation

The default browser matrix now uses the same one-worker software-GL scheduling
as the populated fixture matrix. All six default cases, three engines, deadlines,
pixels and semantic assertions remain required. The next exact source and merge
lanes must determine whether the observed Firefox WebGL2 startup failure recurs.

A separate temporary CI job invokes the original `just bazel-lock-update` and
`scripts/check-module-bazel-lock.sh` using the existing pinned Bazel setup. It
retains the actual generated lock, source identities, inputs, raw generation
exit and complete diff for review. No generated lock is claimed yet; it must
be reviewed and committed before this candidate is eligible to merge. The
ordinary source-bound UI job and the repository blocking checks remain in place.

## Reviewed composition after source restoration

The historical record above remains byte-for-byte intact. This section describes
the combined source contract, without transferring any historical test result or
reactivating the archived UI workflow. Stable host commands select Rust 1.99.0;
the independent exact WASM nightly and upstream SDK/resource pins remain.

The current shared `chat` public types are still the original shared types.
`robrix_chat` remains a public alias for the renderer model, so existing callers
and the new original-App composition use one type and one state owner. The
optional Objective port requires an already-authorized host, its exact current
session/window/draft binding and nonblocking callbacks. The default bundle still
has no attached chat owner, signer or mutation authority.

The qualified browser and desktop staging geometry retains both actual
`apps/hepta-ui-shared` inputs. Workspace crate patches are relocated to their
original sources rather than resolved against a generated parent directory.
Both source identity and the existing resource/SDK guards remain required.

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
references imported by their corresponding contract tests. The explicitly built Robrix
variant uses the Rust `runtime_status::RuntimeClient`. The control package
does not export the JavaScript reference modules as an installed runtime API.

These references preserve the original sequential request, view and injected
adapter examples. Their asynchronous methods do not provide the Rust client's
epoch fencing or a pre-await reservation for concurrent requests, and ambiguous
failures do not establish a durable unknown-operation record. The native-shell
updater example likewise does not qualify concurrent or uncertain real updates.
Reference tests and source mapping therefore do not transfer Rust product,
browser, platform-permission, updater or deployment qualifications.

## Toolchain and commands

Stable host commands use Rust 1.99.0. The independent WASM packager still uses
`nightly-2026-10-02` and
`rustc 1.101.0-nightly (c36f14571 2026-10-01)`.
The exact upstream packager lock, SDK patch before/after hashes, resource catalog,
font pins and browser pins remain unchanged. The gateway builder reads the
canonical backend toolchain manifest instead of substituting the WASM compiler.

From `apps/hepta-control-ui`:

```sh
npm ci --ignore-scripts --no-audit --no-fund
npm test
npm run test:robrix:rust
npm run test:rust
npm run build
npm run test:tooling
npm run test:python
```

The existing Node test glob and the test:robrix:rust alias keep their own entries. The Rust entry invokes the
repository `just test` recipe with the explicit UI manifest/config, the current
60-second case budget and zero retries. SDK tests require the current build;
synthetic transport fixtures do not replace actual Rust adoption or browser
pixels. Browser/production-gateway suites retain their original assertions,
timeouts, source identities and original-request completion requirements.

The old automatic UI workflow remains archived. Any explicitly selected new
validation must bind both its exact source and separately identified merge candidate. Native-window rendering, installed packaging,
physical IME, accessibility and real authenticated owner composition require
their corresponding evidence; compilation or a NotAttached observation does not
establish them.


The product original-response control is in
`tools/hold-original-owner-response.mjs`; the previous Page.Route API and its
contract test remain in `tools/hold-owner-response.mjs`. Cleanup failures remain
test failures. The original six product cases and ten SDK transport arms keep
their response-completion, cancellation, identity and rendered-state assertions.
The shared Linux Chromium selector accepts `HEPTA_CHROMIUM_EXECUTABLE` or the
existing `HEPTA_PRODUCT_BROWSER` alias, rejects conflicting paths and checks the
same fixed bytes. Neither selection restores the archived automatic workflow.

## Earlier R3 selection record

The incoming source `0f95d3bfce3ff98a6b70fd4854f0fee9b4180cc2` retained the
following earlier selection record. Its baseline and branch identities describe
that source checkpoint; they do not replace the earlier frozen source record above or the
new candidate's exact source/merge receipts.

This source composition starts from `585d9d04aaf5b4a7aad92af0269df3a0c4704a83`.
The incoming source is the ordinary Rust branch
`integration/r3-repairs-and-locks-20261106` at
`17c6b903a5d5d470b72035f95bb6e087291d7e04`.

The current core/web implementation, JavaScript contracts, dependency versions,
browser journal durability and worker graphics setup are retained. Source
selection does not prove that the complete original R3 branch is an ancestor of
main. Original-history consolidation and branch retirement require separate
exact-tip checks. HIA branches are outside this integration.


### Retained compatibility provenance

The same earlier source recorded these compatibility choices. Current code
integration still requires per-path review and exact-tip ancestry checks:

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
