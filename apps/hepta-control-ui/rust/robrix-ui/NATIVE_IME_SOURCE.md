# Original editor transaction and explicit native IME source profile

The editor transaction uses the existing `ChatWorkspace`, `RoomScreen`,
`ImeRouter`, and pinned Makepad `TextInput`. It keeps accepted draft text,
selection, and undo history together. A rejected over-limit or NUL edit restores
that editor checkpoint without crossing its room or presentation epoch. The
default SDK remains `337566c8b25d47f7e4fff6a202157b65bf183330`.

For the default SDK, previews do not publish draft edits. A same-text full-state
commit is published only after the same focused widget has actually ended
composition. This restores the editor transaction that was absent from the
historical composition interface described in `NATIVE_COMPOSITION.md`.

The opt-in `native-ime-sdk` profile instead consumes production-time typed
Preview, Committed, and Cancelled outcomes. Their widget scope and sequence bind
the accepted edit chain. Rejection restores the last accepted checkpoint and
rotates scope, so already-produced successors cannot edit the new owner. The
current Objective send, cancel, refresh, binding, and shutdown routes remain in
place; this input profile does not install a host or grant execution authority.

## Exact SDK source requirements

The typed API is absent from the default SDK. Enabling `native-ime-sdk` requires
the separately prepared `preedit-callbacks` source profile under
`third_party/makepad-patches/preedit-callbacks`. Its original upstream tree is
`c6e18be7754f9634492ec5251bac3e8b4f7e09b7`; the four ordered, hash-bound patches
produce `8513ad050905a43f20b0de65cdfc49207787921f`.

Use the original `prepare-native-clipboard-sdk.py` and
`verify-native-clipboard-sdk.py` with `--profile preedit-callbacks`, an independent
SDK checkout, and complete original/candidate Cargo metadata for the same actual
product features. Their manifests require all resolved SDK packages and all
SDK-to-SDK dependency edges to use the one prepared tree. A platform-only patch,
retained Git copy, changed feature set, or alternate same-version package path
is refused. A Desktop caller must forward `hepta-native-preedit-sdk` explicitly.
This proposal does not supply that separate Desktop integration.

Use a separate lockfile and target directory for the explicit path-SDK profile.
Do not replace the default Git SDK, change a global Cargo configuration, or use
`--all-features` to combine the mutually exclusive clipboard and preedit SDKs.
The retained clipboard source/tools are the original independent profile; this
proposal does not enable its feature, AccessKit registration, or PasteText.

## Validation boundaries

The original 21 Rust test bodies remain, including both profile encodings of the
five RoomScreen regressions. The default SDK selects nine of those declarations;
the typed profile selects nineteen. A new deterministic display snapshot uses
the same real RoomScreen/SDK event path, without widget IDs, clock values, or
geometry in its output. Its expected snapshot must be generated and reviewed by
the actual test run; no expected output is manufactured by this source packet.

The original Python graph/preparation tests use temporary Git repositories and
synthetic Cargo metadata. They test the verifier and are separate from real SDK
resolution, Rust compilation, and UI execution. Exact patch application and a
matching source tree do not establish those later gates.

The complete default Rust/UI selection and the explicit prepared-SDK selection
must each run with their original test budgets and zero retries. The prepared
profile also retains the SDK's original composition/undo and window-focus
regressions. Physical X11/IBus, callback-style negotiation, focus retirement,
undo/redo, packaged fonts, accessibility, and raw OS IME session provenance need
their own actual evidence. A typed action replay test does not identify a late
raw native event as belonging to a retired IME session.
