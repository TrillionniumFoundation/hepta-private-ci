# HEPTA Rust UI product foundation

The shared application is implemented in Rust/Makepad under `rust/robrix-ui`.
`rust/core` owns bounded presentation/chat state. The retained `rust/web`
application keeps its authenticated DOM controller, recovery and same-origin
`/api/ui-control/v1/` client. Robrix is the default owned bundle entry. Generated
Makepad JavaScript and the static WASM loader are platform boot/render/input glue.

## Product status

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

The Robrix principal/signer/Agentd dispatch composition is absent. Drafts and
owner-fixture messages are not live chat. Send and Console mutations remain
disabled. The retained JavaScript Agentd adapter is a separate contract boundary.
The optional Robrix native-host/native-presentation adapters remain in the shared
package; they do not supply an installed product native application or a signed
gateway-v2 backend. Shared native resource catalogs and notices are font contract
inputs, not an installed native application.

See [MAIN_INTEGRATION.md](MAIN_INTEGRATION.md) for the current main import and
[PORT_SOURCE.json](PORT_SOURCE.json) for historical imported source identities,
[CHAT_DESIGN.md](CHAT_DESIGN.md) for the visual design, and
[UPSTREAM.json](rust/robrix-ui/UPSTREAM.json) with the retained licenses for
Makepad/Robrix provenance. Historical source descriptions in the imported
workspace describe that earlier branch, not qualification of this product tree.

## Build and run

From this application directory:

```sh
npm ci --ignore-scripts --no-audit --no-fund
npm run build
npm start
```

The static developer preview listens on localhost:4175. It does not authenticate
users or dispatch business operations. `npm run dev` rebuilds first. `npm test`
keeps all existing JavaScript contract tests. `npm run test:rust` uses Rust 1.96.0
through the repository `just test` entry and the explicit standalone UI config,
with the existing 60-second case budget and zero retries. After building,
`npm run test:tooling` runs the complete SDK/tooling suite and `npm run test:python`
runs the Python tool regressions. `npm run desktop`
uses the resource-complete staged shared renderer; native platform development
libraries are required. This is separate from installed product native integration.

UI stable checks use Rust 1.96.0 plus the WASM standard target. The owned packager
requires exact `nightly-2026-10-02`, rust-src, and
`rustc 1.101.0-nightly (c36f14571 2026-10-01)`. Hosted UI checks retain
just1.58.0/nextest0.9.146. Select the UI toolchain explicitly. The gateway builder
reads and verifies the canonical `codex-rs/rust-toolchain.toml` release pin.
The standalone UI pin does not override that backend release. Its source receipt includes that manifest
and the backend lock. The UI workflow does not rewrite either toolchain manifest.

The required Linux Chromium projects use the hash-pinned official
157.0.8099.0 headless shell, which includes the upstream response-completion fix.
Set `HEPTA_CHROMIUM_EXECUTABLE` to the verified installation before running
browser qualification. [BROWSER_COMPATIBILITY.md](BROWSER_COMPATIBILITY.md)
documents installation, exact source provenance, the unchanged real UI gates,
and the additional 60 stream scenarios plus 36 hard negatives. Firefox and
WebKit retain the existing Playwright pin.

The builder verifies SDK patches, lockfiles, generated bridge and source/resource
identities. The preview rejects stale artifacts. Do not bypass source guards.
All theme/layout/interaction logic remains Rust.

## Fonts and resource preparation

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

## Verification boundaries

The source branch had actual three-theme wide/compact browser fixtures and
disabled-click/draft-retention evidence at 97c0631364cd6e731d0fdf89fbceaa9b34e4d258.
Those results do not qualify this product port. The source+merge product workflow
must rebuild and recapture the exact new tree. SDK tests do not replace pixels.

The product missing-owner regression in `e2e/robrix-product-status.spec.mjs`
exercises timeout, navigation and background cancellation at both 1280 and
640 pixels. `tools/hold-owner-response.mjs` pauses the original owner response
at the CDP Fetch response stage and checks its status, bounded body and digest.
The runtime request keeps its original network path; its expected 503 response
must finish completely. Each scenario still verifies the exact owner request
cancellation, Rust-rendered state, screenshots and console/network evidence.
The source-head and merge-head cloud runs must pass all six cases for a new
candidate to qualify.

IME routing guards observed preedit for composer/search, navigation/edit keys,
stale owners and outside pointer events. Physical IME, inside-field selection
cancellation, hidden cached-page focus, full touch lifecycle and assistive
technology remain platform tests. Pointer-capacity exhaustion is fail-closed
and restart-only. Room switching retains text but still resets caret/selection.
No native-window/package or real owner integration success is claimed here.

## Retained compatibility contracts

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
  limits, cancellation, and truncation checks remain required. The cloud job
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
  and set `HEPTA_CHROMIUM_EXECUTABLE` to the returned executable path; an absent or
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

## Original route control and historical source records

The incoming Page.Route control is preserved in
`tools/hold-owner-route-response.mjs` and runs through
`e2e/robrix-product-status-route.spec.mjs` with
`playwright.product-route.config.mjs`. Its six original real gateway cases keep
their response-object, exact-handler, bounded settlement, cancellation, console
and pixel assertions. The live source/base workflow requires this entry as well
as the unchanged six CDP cases and unchanged HTTP boundary driver. Results remain
separate under `test-results/product-route-status`.

The current pin owner requires `HEPTA_CHROMIUM_EXECUTABLE`; the historical
`HEPTA_PRODUCT_BROWSER` setting is not a second launch policy. Both original and
current pin regressions verify the actual current owner and same running-image
checks. `test:robrix:rust` retains the explicit two-package/no-default selector,
while `test:rust` keeps the current full workspace/all-targets gate.

[CI_BOUNDARY.md](CI_BOUNDARY.md) describes active commands and dependencies. Exact
incoming source records are archived under `history/814/`; inactive-workflow
statements, old pins and old pass counts there are historical. All current
compatibility, DOM, Objective and native interfaces remain in their owning
modules. Source records do not establish new runtime qualification.
