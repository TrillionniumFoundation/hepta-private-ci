# Hepta Robrix-derived Rust UI

This package adds the Robrix-derived renderer from
`integration/r3-repairs-and-locks-20261106` at
`17c6b903a5d5d470b72035f95bb6e087291d7e04` to the current control UI
workspace. The existing `core` and `web` packages, authenticated web controller
and npm commands remain available.

The widget code derives from Project Robius/Robrix at
`f2208f16184e1b2d8307dc9f98375e47b1fcd677` and uses Makepad at
`337566c8b25d47f7e4fff6a202157b65bf183330`. Exact upstream source attribution
and adaptations are recorded in [UPSTREAM.json](UPSTREAM.json), with the
copyright and permission notice in [licenses/ROBRIX-MIT.txt](licenses/ROBRIX-MIT.txt).
Matrix protocol, SDK, account and authentication implementations are excluded.

## State and authority

The renderer borrows the existing bounded `ChatWorkspace`. Conversation
navigation, the virtual message list and drafts share that state. Local drafts
are separate from transcript messages. A queue acknowledgement never represents
model completion. Send remains unavailable without an externally composed,
authenticated owner. The Console exposes observations and describes unavailable
controls.

The optional `native-host` and `native-presentation` adapters preserve caller
ownership. The presentation adapter does not create credentials, a signer, a
runtime or an alternative message ledger. See
[NATIVE_COMPOSITION.md](NATIVE_COMPOSITION.md) for the original composition
contract and the distinct native verification requirements. Its historical
source observations do not qualify this integration revision.

## Desktop development

From `apps/hepta-control-ui`, prepare the two pinned, licensed CJK fonts:

```sh
python3 tools/prepare-fonts.py
python3 tools/run-desktop.py --offline
```

The launcher uses Rust 1.96.0 and a separate temporary workspace for each
invocation. It installs only the verified font bytes into that workspace and
removes only its own staged files when the child exits. Generated font files
are build resources and are not committed. Linux also needs the platform
libraries required by the pinned Makepad revision.

Pure presentation tests can run without graphics through the repository test
entry:

```sh
just test --manifest-path ../apps/hepta-control-ui/rust/Cargo.toml -p hepta-robrix-ui --no-default-features --lib
```

This command exercises the package's non-graphics behavior. It does not qualify
a native window or browser rendering. The workspace keeps its current serde,
JSON, hashing, Unicode and WebAssembly dependency pins; its Cargo lock is
generated through Cargo.

## Validation boundary

This import preserves the original Rust implementation and source attribution.
Historical screenshots, compilation reports and test results are not transferred
to the current commit. Current default and optional-feature builds, rendered
glyphs, real keyboard/IME interaction, accessibility, browser packaging and
production owner composition need their own results. Browser packaging helpers
and product gateway integration are reviewed separately during branch
consolidation; the existing npm build remains the current web entry.
