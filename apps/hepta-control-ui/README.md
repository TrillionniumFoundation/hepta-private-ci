# Hepta control UI

This source root contains the authority-free presentation core for `ui.control`.
It projects bounded runtime observations and constructs typed operation intents.
It neither issues authority nor writes an authoritative store directly.

## JavaScript compatibility core

The legacy object entrypoints remain compatibility surfaces and continue to
drop presentation-only fields from their outputs. The additive `Local` JSON
entrypoints are versioned, private-workspace internal exports for shadow
qualification. The export boundary is a repository convention, not JavaScript
enforcement. These entrypoints cap encoded input before parsing, require the
repository's lexicographic object-key order, reject duplicate, unknown, missing
or otherwise non-canonical fields, and return frozen primitive-only
projections. They are not registered module ingress or egress and have no
production caller. In particular, the local UI proposal is not
`OperationIntentV1`, which remains owned by `kernel.operations`; a registered,
separately authorized adapter must validate current state and construct that
contract.

`src/agentd_bridge.js` adds the narrow UI/Agentd module-port contract. A
trusted Agentd-owned adapter is injected with only `readRuntime` and
`submitProposal` methods. The bridge returns bounded runtime projections and
proposal-admission receipts; it never exposes the owner-only Agentd UDS,
credentials, HOS2 `D` identity, capability handles, or final-use grants.
`submitProposal` is deliberately not an effect executor: physical execution
and terminal confirmation remain with the canonical Agentd/operations owners.
The bridge is a contract adapter with test coverage, not a claim that a
production Agentd caller has already been composed.

## Rust and WebAssembly application

The source root also contains a Rust presentation core in `rust/core` and a
browser application in `rust/web`. The WebAssembly entrypoint in
[rust/web/src/app.rs](rust/web/src/app.rs) creates the DOM application and binds
the session, operation, and chat presentation flows to a same-origin HTTP
transport under `/api/ui-control/v1/`.

[rust/web/src/transport/browser.rs](rust/web/src/transport/browser.rs) performs
actual browser fetches with bounded deadlines, same-origin credential handling,
redirect rejection, and the applicable CSRF/session request fields. This is a
source-level application and transport implementation; the JavaScript local
exports described above remain a separate compatibility surface.

A matching authenticated backend, packaged deployment, and target-browser
end-to-end evidence remain required. The native gateway's read-only
`/api/hepta/runtime` route is a different interface and does not implement these
session or mutation APIs. Neither frontend supplies FinalUse authority or writes
the authoritative operation store.

## Retained Robrix restoration checkpoint

The reviewed original source at `85c03628f108290a02ae1ee48a6b5711352cbc38`
adds a separate Rust/Makepad renderer under `rust/robrix-ui`. Its bounded
`robrix_chat` presentation namespace does not replace the current shared
`chat` and `chat_transport` modules or the DOM application described above.
The renderer can display local drafts and source-bound read-only observations;
it does not attach an authenticated production chat owner, issue grants, sign
requests, or turn draft text into a delivered message.

The optional native-gateway bundle interface is distinct from
`/api/ui-control/v1/`. It verifies a bounded immutable asset selection before
serving it. With no bundle, the existing read-only root shell remains available
under its existing runtime requirements. Host/Origin checks are browser-origin
constraints, not user authentication. Owner-status observations are
point-in-time data and do not grant effect authority.

The original Makepad revision, SDK overlays, font manifests and license notices
remain bound to the retained source. The build must include the two actual
`apps/hepta-ui-shared` Rust inputs, including their bytes in the new source
identity and preserving their relative layout in both browser and desktop
staging. A new source identity does not inherit any historical screenshot,
browser, compiler or hosted result.

The current JavaScript compatibility entrypoints and their test command remain
in place. Both shared chat public types and the `robrix_chat` alias are retained. Restoration of the old UI workflow is not automatic. Its toolchain,
mixed SDK probes and browser diagnostics need an explicit current execution
plan; the existing font-diagnostic structural test also consumes that workflow.
The historical Makepad probe paths must be rebound to the actual generated
layout before those probes can be used. Normal Cargo resolution and complete
locked metadata validation now cover both Rust workspaces. Independent UI npm
installation, compilation and selected acceptance checks remain pending.

`MAIN_INTEGRATION.md` and `PORT_SOURCE.json` retain historical source-selection
records. Their earlier branch status and counts are not the current source
inventory or a current pass receipt. Physical IME, assistive technology,
native packaging, authenticated backend composition and production acceptance
remain separate obligations.

## Historical CI and package checkpoint

[CI_BOUNDARY.md](CI_BOUNDARY.md) retains the restoration checkpoint selectors and historical assertions. The current manual command additions are listed below. At that checkpoint the compatibility test command selected the same three JavaScript files as Lane B; the existing test glob is retained. The original Robrix Rust command is named `test:robrix:rust`; historical mixed diagnostics are not silently included in that compatibility selector. The old product-foundation workflow remains inactive, with its bytes retained as a hashed text fixture. The normal independent UI lock update retained serde 1.0.230, serde_json 1.0.157 and the exact Makepad revision. The backend update added only the three gateway dependency edges while preserving all 1530 resolved package identities and checksums. Both complete locked metadata commands passed for that recorded checkpoint. This is not a validation receipt for the new composition; its compilation and UI acceptance require fresh evidence.

## Source-bound Linux browser profile

The retained `98b40cb04a23a36a07212ef7d826024f37536057` product profile
selects Linux x86_64 Chrome Headless Shell `157.0.8099.0`. The existing
installer checks the exact archive length and SHA256 and then checks the
executable SHA256. These hashes bind selected bytes; they are not vendor
signatures or a current download result.

For an explicitly scheduled product check, `HEPTA_PRODUCT_BROWSER` selects
that executable for `playwright.product.config.mjs`. The configuration checks
a supplied path's digest. Every product case separately verifies the running
browser through a bounded open handle to `/proc/<pid>/exe`, its reported
version/revision and its process identity, then records the result with the
existing UI and gateway source identities. Omitting a path does not waive these
runtime checks or qualify a different bundled browser.

The profile retains the six existing status/cancellation cases and includes the
existing ten SDK transport arms. The SDK arms use a synthetic export sink;
they do not prove Rust font adoption, pixels or owner authority. Current strict
response completion, body/hash, single-flight, console and lifecycle assertions
remain required. Passive API event records retain their request path and phase;
a network failure record is never successful response completion.

The optional font-diagnostic comparison remains a separate profile. Its
bundled baseline removes inherited product launch options; its fixed arm uses
the pinned executable. A baseline observation is not product acceptance.
That earlier restoration did not activate its automatic UI recipe or download
a browser. Its mixed diagnostic cases remain outside the compatibility command.
The later Source16d workflow described below is a separate, explicitly retained
execution plan; no old browser result qualifies it.

This is source restoration, not a new browser, Windows, native or production
qualification. Previous browser-regression descriptions and CI results remain
historical. A fresh source-bound execution plan is required before using these
checks as current acceptance evidence.

## Current manual validation and optional composition

Stable host commands use Rust 1.99.0. The WASM packager independently retains
`nightly-2026-10-02` and its exact compiler, SDK, source and resource guards.
The earlier archived UI recipe remains a historical fixture. The Source16d
product workflow described below retains its source/merge execution plan;
no command below is a pass receipt or a new browser/native/product qualification.

From this application directory:

```sh
npm test
npm run test:robrix:rust
npm run test:rust
npm run build
npm run test:tooling
npm run test:python
```

The existing `test:robrix:rust` name runs the complete graphics-free core/renderer
library selection through repository `just test`. `test:rust` adds the standalone
workspace and all targets with its explicit nextest configuration, a 60-second
case budget and zero retries. Tooling and Python suites remain explicit entries;
`npm run check` includes both old and new checks. Compilation is separate from
actual graphics, font, physical IME and accessibility acceptance.

The original App adopts exactly one standalone workspace or caller-owned native
presentation composition before its first event. The optional Objective port is
installed only against an existing matching authenticated owner session, window,
presentation epoch, room and draft. It does not create a grant or signer. The
default bundle remains unattached. Closing or replacing a workspace retires its
callbacks; queue admission is never a completed transcript message.

The shared Linux Chromium pin accepts `HEPTA_CHROMIUM_EXECUTABLE` and retains
`HEPTA_PRODUCT_BROWSER` as a compatibility alias. Different explicit paths fail;
missing or changed binaries cannot select a bundled fallback. Every product case
still checks the actual opened browser process image and version/revision. The
optional baseline comparison removes inherited launch options and remains
diagnostic evidence only.

The product test uses `tools/hold-original-owner-response.mjs` to pause and then
continue the original bounded owner response without replacing it. All owned
callbacks drain before detachment, and cleanup errors propagate. The runtime
request remains unintercepted and must finish fully. The old Page.Route helper
and its original contract test remain available separately.

## Explicit Robrix bundle behavior

An explicitly selected verified bundle serves the Robrix application at gateway
`GET /`. The gateway snapshots and hashes its selected assets before serving
them; the manifest digest selects bytes and is not signing authority. The
existing no-bundle shell and read-only runtime API remain compatibility paths.

With an explicit bundle, the gateway can serve the UI even when legacy runtime
state is missing. `/healthz` and `/api/hepta/runtime` then return 503, while the
additive `/api/hepta/owner-status` returns actual `not_attached` until an existing
production host is explicitly wired. The no-bundle startup path still requires
compatible existing runtime state and preserves the legacy `GET /` HTML shell.
An invalid or stale explicitly selected bundle fails instead of falling back.

The default Robrix bundle has no attached principal, signer or Agentd dispatch
composition. Drafts and owner-fixture messages are not live chat. Send remains disabled without the separately described exact
host-owned Objective composition. Console mutation controls remain unavailable. The retained JavaScript Agentd adapter is a separate contract boundary.
The optional Robrix native-host/native-presentation adapters remain in the shared
package; they do not supply an installed product native application or a signed
gateway-v2 backend. Shared native resource catalogs and notices are font contract
inputs, not an installed native application.

See [MAIN_INTEGRATION.md](MAIN_INTEGRATION.md) for historical selection and current composition, and
[PORT_SOURCE.json](PORT_SOURCE.json) for historical imported source identities,
[CHAT_DESIGN.md](CHAT_DESIGN.md) for the visual design, and
[UPSTREAM.json](rust/robrix-ui/UPSTREAM.json) with the retained licenses for
Makepad/Robrix provenance. Historical source descriptions in the imported
workspace describe that earlier branch, not qualification of this product tree.

## Robrix build and resource preparation

From this application directory:

```sh
npm ci --ignore-scripts --no-audit --no-fund
npm run build
npm start
```

The static developer preview listens on localhost:4175. It does not authenticate
users or dispatch business operations. `npm run dev` rebuilds first. The stable
host entries select Rust 1.99.0; the exact independent WASM nightly and original
SDK/resource pins remain as described above. After a matching build,
`npm run test:tooling` discovers the complete `test/*.test.mjs` suite, including
its actual SDK probes. `npm run test:python` discovers every `test_*.py` tool
regression. These complete entries retain the original source coverage.

Latin is followed by unmodified Noto Sans SC Regular/Bold, complete WenKai
tertiary fallback and emoji. Rare/out-of-subset characters can retain the prior
face; this is not uniform pan-CJK sans. The new pair is 16,874,504 bytes under a
17,000,000-byte cap. Immutable hashes, provenance, copyright and OFL1.1 are in
`rust/robrix-ui/resources/fonts/`.

`npm run build` and `npm run desktop` prepare the same verified cache. Set
`HEPTA_CJK_FONT_CACHE` for a shared cache; use `HEPTA_FONTS_OFFLINE=1 npm run build`
or `python3 tools/run-desktop.py --offline` after preparation. Missing/corrupt
resources fail explicitly. There is no runtime HTTP font fetch. Downloads are
byte-bounded with atomic writes; the 60-second timeout is per socket operation,
not a whole-transfer deadline. Each desktop invocation retains its own staged
resource tree for the child lifetime. Direct unprepared native Cargo builds
fail a missing/length diagnostic; the supported wrapper verifies full hashes.

### Historical fixture provenance

The incoming source document records three-theme wide/compact fixtures and
disabled-click/draft-retention evidence at
`97c0631364cd6e731d0fdf89fbceaa9b34e4d258`. That is a historical observation,
not qualification of this candidate. Any explicitly selected source/merge
validation must rebuild and recapture its exact tree; SDK tests do not replace
pixels. The original six owner-status cases retain real completion,
cancellation, screenshot and console/network assertions through the retained
original-response helper. Physical IME, touch, accessibility and native packaging
require separate host qualification.

## Build and preview lifetime

The owned browser build/preview wrappers currently require POSIX `flock` and
Python 3. The kernel lock descriptor is inherited by mutating compiler children;
parent interruption cannot permit a second writer while a child is still alive.
The last descriptor closing releases ownership automatically. The persistent
lock file is not an ownership sentinel and must never be removed to unlock it.

Preview startup recovers any interrupted publication, briefly holds a shared
lock while checking every manifest hash and loading bounded immutable buffers,
then releases the lock before listening. Existing previews keep their selected
snapshot through rebuilds; a second preview may start on another port. Restart a
preview to display a newly built version.

Builds clear only their internal generated package under exclusive ownership,
then verify unique same-filesystem staging against `patches/web-asset-paths.json`.
An fsynced journal pins the new and previous manifests before either rename.
Startup recovery verifies retained resources and completes only recognized
publication states; unknown paths, symlinks or changed pins fail closed.
Interrupted cleanup may leave an inert owned backup, without blocking later
builds. Journal initialization failure leaves the previous artifact usable.
The unused Lunar archive retains immutable provenance but is not packaged.

## Read-only product entry and completion ledger

Build the owning Rust UI, then use a source-built product executable:

```sh
python3 tools/run-product.py --hepta /absolute/path/to/hepta --state-root /absolute/state/directory
```

The wrapper prepares the current bundle and derives its digest automatically;
`--no-build` reuses only a source-current bundle. This does not initialize state,
create keys, attach a writer, or qualify the old release/install handshake.
The task-only `ui_product_preview` Rust example invokes the same gateway entry;
`tools/run-product-preview.py` supplies an empty temporary state directory for
honest missing-owner browser tests. It creates no SQL/HMAC fixture or owner.

- Implemented Rust views: responsive conversations, local drafts, theme/input
  controls, and a read-only Console. Refresh observations is an explicit GET-only
  action; opening/resizing Console does not initiate owner scans or polling.
- Legacy observation: the existing schema-v5 runtime DTO is still supported, with
  a 256 KiB client cap. Oversize/malformed data is unavailable, never truncated.
- Modern owner observation: `hepta.owner-lease-observation.v1` carries only
  `not_attached`, a generation/disposition observation, or a fixed failure enum.
  Its client cap is 4 KiB. JSON integer generations stay unsigned64 through raw
  bytes and Rust serde; JavaScript Number conversion is unsupported. This wire
  range is not a claim that SQLite accepts every u64 generation.
- Actual owner composition: a higher-level adapter must supply a weak link to an
  already-open host. The gateway adds no Agentd dependency and does not bootstrap
  one. Idle providers retain no strong host reference. An active async inspection
  temporarily retains its upgrade; its two-second response deadline is not SQL
  cancellation or owner-shutdown proof. A timed-out scan retains its single-flight
  permit until completion, returning Busy to further requests instead of spawning
  additional scans. Dispositions are point-in-time metadata, not current authority.
- HTTP boundary: loopback Host/optional Origin checks cover assets and APIs. They
  prevent browser-origin confusion and are not user authentication. Commands,
  signing, principal admission and production chat remain unavailable.
- Font transport: only manifest-verified static TTF/OTF assets permit private
  caching with mandatory origin validation (`private, no-cache`). Every
  revalidation receives this gateway's selected bytes with HTTP 200; stable font
  paths do not prove a cached bundle generation. Other assets, API observations,
  errors and rejected/unlisted font paths retain `no-store`. This avoids
  [Chromium's no-store stream completion regression](https://issues.chromium.org/issues/568852319),
  also reproduced in [Playwright #42742](https://github.com/microsoft/playwright/issues/42742),
  without changing bounded SDK reads or the strict original-request audit.
- Product HTTP acceptance uses the reviewed Linux Chrome Headless Shell
  `157.0.8099.0` pin. Chromium `153.0.8010.12` can report a completed bounded
  `no-store` API stream as `ERR_ABORTED`; the original request audit continues to
  reject that terminal state. API responses retain `no-store`, and SDK byte
  limits, cancellation, and truncation checks remain required. An explicitly selected qualification run
  verifies the downloaded archive and executable, then each of the six original
  product cases hashes its actual browser process through `/proc/<pid>/exe` and
  records its version/revision alongside the exact UI/gateway source identity.
  The same acceptance run also executes the ten existing SDK transport controls,
  including complete, truncated, explicit-abort and both response-size limits.
  The optional diagnostic comparison keeps its original bundled baseline; a
  baseline observation is not product acceptance. Qualification is scoped to that
  Linux browser environment and does not establish compatibility with old Chromium
  releases or native/mobile device readiness. To run the product suite, install
  the pin with `python3 tools/install-font-diagnostic-browser.py <fresh-directory>`
  and set `HEPTA_CHROMIUM_EXECUTABLE` (or the compatibility alias) to the returned executable path; an absent or
  different running executable fails qualification.
- Optional font diagnostics bind the SDK's transport request ID to the actual
  public request ID observed inside the Rust Web shim before response emission.
  Snapshot version 2 then requires adoption, parsing and natural glyph emission
  to retain that mapping and the selected font digest. Missing, late, reused or
  mismatched IDs fail the diagnostic. The recorder stays disabled during normal
  product operation; it does not load fonts or grant product acceptance.
- Fixture demonstrations: rendered fixture transcripts are not live owner wiring.
  A real NotAttached response is not a fixture success-state or production readiness.
- Platform/evidence limits: bundle loading is currently Unix-only; Windows needs
  its own anchored reader. The new status view requires current source/merge
  browser captures. Physical IME/accessibility, native product closure, installed
  packaging and room caret/selection retention remain open.

## Source16d native ports and product workflow

The combined source retains `.github/workflows/ui-product-foundation.yml` from
Source16d, including its separate source-head/base-merge browser and native
presentation lanes, complete original Rust library selections, strict Clippy,
fresh JUnit/receipt checks and read-only lock-generation evidence. Stable UI
consumers explicitly install and verify Rust 1.99.0. The independent WASM
nightly remains unchanged, and gateway builds read the canonical backend
toolchain instead of inheriting the UI pin.

The native library commands use the standalone UI manifest and its explicit
nextest configuration; no original test filter or minimum is reduced. Package
`npm test` still selects the existing JavaScript compatibility contracts,
`test:tooling` discovers the full MJS suite, and `test:python` discovers every
Python tool regression. The retained 85c/6e571 recipes and their hash-bound
tests remain historical records, separate from the active Source16d assertions.

The optional native presentation now retains the source's authenticated-host
chat, interruption, history, approval and finite Notes callback interfaces,
original IME edit transactions, native resource registration and Linux
AccessKit bridge. The default callbacks remain unavailable. The renderer
contains no independent signer, runtime owner or grant issuer. The exact
Source16d port implementation and its fixtures do not establish a production
Desktop or Root/Agentd composition in this repository.

## Composer ownership in the combined interface

The current authenticated Objective port and the original text-host port are
distinct interfaces. Installing an Objective port still requires the exact
existing session, window, presentation epoch, room and draft binding. While
that port is installed for the current room, the shared Send button, Cancel and
Refresh use that Objective owner. Original text-host polling, Send/Stop,
history and approval dispatch are fenced for that room, so a host advertisement
cannot replace its owner. Removing the Objective binding restores the original
text-host routing rules; it does not authorize a host or create an envelope.

With no Objective binding, the optional original host retains its existing
default-refusing text, interruption, history and approval callbacks. Notes has
its separate explicit capabilities and callbacks in both modes and still uses
the same draft. Its room/epoch, visibility, composition, bounded-input and
receiver checks remain required. Neither a displayed capability nor a queued
callback proves a persisted effect.

The App continues polling the current Objective port outside Draw and closes
it before calling the native composition's client cleanup. Cleanup remains
once-only. Both ports operate on the same stable workspace; an embedding must
not substitute a new workspace with coincident room identifiers.

See [NATIVE_COMPOSITION.md](rust/robrix-ui/NATIVE_COMPOSITION.md) for
the exact owner routing and resource contract. Source-bound host tests, real
browser pixels, native window/IME, AT-SPI and connected owner acceptance each
retain their own gates. This source union does not transfer historical passes.
