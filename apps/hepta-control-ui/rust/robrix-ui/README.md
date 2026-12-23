# Hepta Robrix-derived UI

This is a retained Rust/Makepad renderer under development. It adapts runtime-used
Robrix source at `f2208f16184e1b2d8307dc9f98375e47b1fcd677`, using its pinned
Makepad `337566c8b25d47f7e4fff6a202157b65bf183330`. See `UPSTREAM.json` for exact
source regions, hashes and modifications, and `licenses/ROBRIX-MIT.txt` for the
copyright/permission notice. No Matrix protocol or SDK implementation is included.

The earlier R3 import source is
`integration/r3-repairs-and-locks-20261106` at
`17c6b903a5d5d470b72035f95bb6e087291d7e04`, retained in
[DISPOSITION.json](DISPOSITION.json). The existing core/web packages,
authenticated DOM controller and compatibility contracts remain available.
This provenance does not transfer source qualification or close branch ancestry.

The same Rust widget modules build for native and WASM. Conversation navigation,
virtual message timeline and composer are primary; Console is an internal tab.
The Console currently reports its unported operational controls. It does not
pretend those controls are preserved by a placeholder. Existing native owner,
recovery and platform implementations remain in their original crates for reuse.

`presentation.rs` reads the existing bounded `ChatWorkspace` and applies fenced
local actions. It does not introduce a runtime, credentials, a signer, a message
ledger or an authenticated bridge. Sending remains unavailable without external
owner composition. Queue acknowledgement is never model completion. Local drafts
are not transcript messages. Core observer fixtures must remain visibly fixtures.

## Commands and evidence limits

From `apps/hepta-control-ui`, `npm run build` produces the Makepad Web package,
`npm run dev` builds and serves it locally, and `npm start` serves that artifact.
The build resolves the pinned Makepad checkout from Cargo metadata, verifies its
tracked bytes and compiles its packaging tool from an isolated Git archive with
a committed exact tool lock. Cargo cache contents are never patched. It rejects an
unqualified nightly instead of silently claiming reproducible output. Current
recorded compile input is nightly `1.101.0-nightly (c36f14571 2026-10-01)`;
this is a build input record, not host qualification.

Prepare the pinned licensed fonts through the original supported entry:

```sh
python3 tools/prepare-fonts.py
python3 tools/run-desktop.py --offline
```

The original graphics-free package selection is also available directly:

```sh
rustup run 1.99.0 just --justfile ../../justfile test --locked --manifest-path ../apps/hepta-control-ui/rust/Cargo.toml --config-file ../apps/hepta-control-ui/rust/.config/nextest.toml -p hepta-robrix-ui --no-default-features --lib --retries 0
```

Native development: `python3 tools/run-desktop.py --offline` from the application
directory uses Rust 1.99.0 and a per-invocation source/resource tree after font
preparation. Direct unprepared Cargo execution is not resource-complete. Linux requires the official Wayland/X11/ALSA development
libraries. The historical cloud native check stopped at missing `wayland-client.pc`;
package installation was not permitted by its filesystem/root environment.

Pure presentation tests use repository `just test`, package `hepta-robrix-ui`,
`--no-default-features --lib`. Disabling graphics for these tests does not qualify
the renderer. Standard `wasm32-unknown-unknown` check and no-threads release
packaging have succeeded locally. The first actual hosted browser run exposed
a missing ListScrollBar definition, asynchronous font-loading diagnostics and
an unsupported no-thread MSDF worker. The narrow hash-checked draw overlay uses
the existing synchronous SDF path only on non-atomic WASM, defers only registered
Loading font errors and retains native/atomic behavior. Browser requalification
must demonstrate readable glyphs after real font transfers, not just no console
errors. A subsequent real screenshot still showed glyph blocks despite completed
font transfers. The pinned wasm32 DrawVars ABI had four bytes of tail padding
between dynamic and native shader fields; a separate exact-hash platform patch
moves that padding before the array without changing native layout or capacity.
Actual-type offset/slice probes and screenshot OCR are necessary regressions,
not full visual approval. A later intermittent large-font failure was reproduced
with the actual WASM HTTP callback: its body allocation grew memory, detaching
JavaScript views before the next signal message was serialized. The owned
packaging helper now refreshes those views at `ToWasmMsg.reserve_u32`, before
reading the capacity header. The change is exact-shape checked, recorded in the
bridge manifest and preserves the strict static schema/CSP path. This repairs a
platform message boundary; new actual-browser glyph checks still decide whether
the product rendering is qualified. Actual browser/native visual acceptance, keyboard/IME,
assistive technology, light-theme parity and mobile Web input remain unqualified.
The pinned framework disables mobile Safari/Android keyboard binding; this is a
real implementation gap, not a supported mobile-chat claim.

## Web runtime inventory

The WebGL host explicitly retains its drawing buffer on every browser. At source
`4092ddc7`, the discarded-buffer WebKit resize subject became black in both the
page capture and the surrounding Xvfb display captures; the otherwise identical
retained-buffer subject stayed visible. This is a presentation repair, not an OCR
workaround. The false setting remains a diagnostic comparison, while the real
product runs the complete three-browser interaction matrix with retention.

Retention may consume additional storage and reduce driver optimizations. Runtime
evidence records actual drawing-buffer dimensions and DPR; `width × height × 4`
is one RGBA surface's size equivalent. It is not measured extra GPU memory or
a guaranteed minimum increase: the driver may reuse storage or maintain multiple
buffers.
The diagnostic compares consecutive resizes and scrolls with RAF cadence and CPU
submission samples. These observations do not establish performance neutrality;
target-host performance and power costs remain to be measured.

Application layout, state and event logic are Rust. The WASM package contains
Makepad's JavaScript platform/ABI loader, input, WebGL and browser integration.
That framework glue is distinct from application UI logic. The owned packaging
step removes automatic crash uploads, removes the viewport zoom restriction (actual canvas pinch behavior remains unverified), externalizes the
bootstrap and keyboard CSS, and retains a restrictive CSP. Static bridge emission
is required because upstream runtime `new Function` conflicts with that CSP;
this packaging acceptance remains under review until the browser tests pass.

International fonts currently contribute about 49.5 MB of the package; first
qualification preserves them. Font coverage/loading optimization and complete
third-party font notices remain review items. No production deployment is
qualified by a compile or by old egui/DOM screenshots.

## Original-App composition in this source candidate

The optional `native-host` and `native-presentation` modes share one event-loop
admission guard. The original App adopts one `ChatSource`; an embedded caller's
existing draft/history owner is never shadowed by a fresh default workspace.
The native presentation adapter observes the caller's composition and does not
construct a runtime, signer or alternative message ledger. See
[NATIVE_COMPOSITION.md](NATIVE_COMPOSITION.md) for that retained contract.
Its historical source observations are not results for this new composition.

Existing `hepta_control_core::robrix_chat` callers and the new `chat` path refer
to the same renderer model; the original shared-chat types are reexported with
their existing identity. Optional Objective actions require the host-installed
exact session/window/draft-bound port. Local-only workspaces still refuse send.
Accepted tab selection retains the navigation-closing regression, and stale or
composing actions do not close it.

Use `npm run test:robrix:rust` for the graphics-free library selection and
`npm run test:rust` for the standalone all-target workspace entry. Both use
Rust 1.99.0 and repository `just test`. Neither command qualifies a native window,
browser pixels or physical input. The automatic UI workflow remains archived;
current explicit source/merge evidence is still required for acceptance.
