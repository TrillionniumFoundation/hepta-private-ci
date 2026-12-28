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

## Robrix source restoration proposal and current boundary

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
in place. Restoration of the old UI workflow is not automatic. Its toolchain,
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

## CI and package follow-up

[CI_BOUNDARY.md](CI_BOUNDARY.md) records the exact current selectors and the retained historical assertions. The compatibility test command selects the same three current JavaScript files as Lane B. The original Robrix Rust command is named `test:robrix:rust`; historical mixed diagnostics are not silently included in that compatibility selector. The old product-foundation workflow remains inactive, with its bytes retained as a hashed text fixture. The normal independent UI lock update retained serde 1.0.230, serde_json 1.0.157 and the exact Makepad revision. The backend update added only the three gateway dependency edges while preserving all 1530 resolved package identities and checksums. Both complete locked metadata commands passed. Compilation and UI acceptance remain pending.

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
The retired automatic UI workflow remains only in original Git history; this
change does not activate it, download a browser or select these mixed diagnostic
tests in the compatibility command.

This is source restoration, not a new browser, Windows, native or production
qualification. Previous browser-regression descriptions and CI results remain
historical. A fresh source-bound execution plan is required before using these
checks as current acceptance evidence.
