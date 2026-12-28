# UI CI boundary after source composition

The live `.github/workflows/ui-product-foundation.yml` retains the complete
restored current recipe. Its exact-source and separately identified base-merge
lanes remain active, with read-only permissions, obsolete-run cancellation,
two-history fetch checks and immutable merge identities. The exact historical
85c recipe is a text fixture, never a second executable workflow.

## Source and test ownership

| Contract | Current entry |
| --- | --- |
| Compatibility JavaScript | `npm test`, the three original explicit `.test.js` files |
| Full standalone Rust UI | `npm run test:rust`, workspace/all-targets and zero retries |
| Original Robrix selector | `npm run test:robrix:rust`, two packages/no default features and zero retries |
| SDK/tooling | `npm run test:tooling`, all original `.test.mjs` modules |
| Python tools | `npm run test:python`, all original `test_*.py` modules |
| Live CI/source/base | `scripts/test_ui_product_foundation_ci.py`, all 14 current tests |
| Historical CI/real Git | `scripts/test_ui_product_foundation_ci_historical.py`, all 8 original tests |
| Current owner control | Six CDP scenarios and complete CDP control regressions |
| Original owner control | Six Page.Route scenarios, normal-route regression and mandatory separate configuration |
| Browser transport | Original 60 stream controls and 36 hard negatives with source-bound SDK methods |
| Native composition | Current headless/native-presentation lanes and original JUnit selectors |

The historical script keeps original commit
`85c03628f108290a02ae1ee48a6b5711352cbc38`, exact action and transport blobs,
full dependency checks and every original assertion. The fixture
`test/fixtures/ui-product-foundation.85c03628.yml.txt` has SHA-256
`1593ea0c27030672472b0554d3dc5d426e984ee8cf6bc3190fb71d02492d8f94`.
Both Python suites are explicit live steps. The original historical font-recipe
assertion remains beside the current active-recipe assertion.

## Toolchains, generated source and owners

Standalone UI commands and exact compiler verification retain 1.96.0. Makepad
retains `nightly-2026-10-02` and its exact compiler identity. The gateway builder
independently reads and verifies the canonical backend manifest and includes it
in its source receipt. The UI stable/WASM compilers do not override that owner.

The complete current UI Cargo.lock is retained with the current workspace,
explicit core dependencies, AccessKit source patches and native-presentation
features. The old 164-package lock cannot represent those existing inputs. No
lock format or checksum is synthesized. Locked metadata, generation and Rust
execution remain the sole build owner's validation steps.

Both build staging paths preserve actual shared `chat.rs` and `chat_transport.rs`
bytes in their compiler-relative geometry. Current absolute patch relocation,
native resources and per-invocation cleanup remain unchanged. The original
staging regression supplies and verifies those real shared inputs.

`chat` exposes every shared type; `robrix_chat` aliases that same current module,
without a second state/owner instance. Objective ports, ChatSource adoption,
transcript fences, IME refusal and no-owner Send refusal are unchanged. Accepted
tab actions close navigation; stale or composing actions retain the original
refusal and leave navigation open.

## Browser and transport dependencies

The current Chromium helper, installer and running-process verification remain
the product launch policy. It requires `HEPTA_CHROMIUM_EXECUTABLE` and checks
both selected file and actual opened process image/version/revision. The
historical product-only setting is migrated to this required owner. Optional
baseline font diagnostics cannot inherit product launch options silently.

The CDP control retains its original response, bounded bytes and digest. The
Page.Route control retains its verified original response object. Both keep
five-second control budgets, bounded records, exact request/handler ownership
and cleanup semantics. Each has two real consumers: a control regression and
actual product cases. The route configuration inherits the pinned product
configuration, changing only spec and output/report locations. Scenario and
server timeouts remain unchanged; both mandatory steps preserve failure evidence.

Current HTTP/HTTP2 fixture/proxy/driver, pin helper, all original fixture tests
and both artifact child modules remain present. The HTTP driver uses real
transport and exact source-bound SDK methods with a synthetic WASM export sink;
it does not qualify Rust rendering, gateway ownership, font adoption or pixels.
Those separate original gates remain mandatory.

## Evidence scope

The incoming source-retention document remains byte-for-byte in
[history/814/CI_BOUNDARY.md](history/814/CI_BOUNDARY.md), alongside its README and
integration record. Its old inactive-workflow status describes that snapshot;
the later restored live recipe is retained in full here.

Private Python/Node results are separate from Rust/compiler-descendant,
generated-SDK, metadata, actual-browser and hosted source/base acceptance.
No deadline, skip or assertion is relaxed. Combined runtime qualification still
requires the exact new source and original immutable runtime inputs.
