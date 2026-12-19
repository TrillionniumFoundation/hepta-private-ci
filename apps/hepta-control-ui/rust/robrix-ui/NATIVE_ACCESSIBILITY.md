# Linux native accessibility source and qualification boundary

The `native-presentation` profile restores the original AccessKit adapter and
its four vendored crates. The retained upstream is AccessKit commit
`405d578cdfd8496ee79020d24cfaac8c29a8a48f`. The vendor contains the original
53-file upstream inventory, a complete patch, licenses and the retained tests.
`HEPTA_UPSTREAM.json`, `HEPTA_PATCH.diff` and the separate native dependency
notice manifest describe exact bytes; none is a runtime attestation.

## Existing owner and input contracts

The adapter belongs to the existing presentation window. Its tree observes the
current SDK widgets and active room. Its bounded mailbox queues actions back to
the UI thread; it does not create an authenticated host, Objective permission,
chat writer or durable operation receipt. A successful D-Bus queue response
does not prove that a later UI edit was accepted.

The adapter rechecks the active room epoch, widget identity, focus/composition,
expected text and exact text ranges before applying the original SDK action.
The existing typed IME transaction, Objective routing, current controls and
owner shutdown logic remain authoritative. Editable actions do not create a
second keyboard or input-method pipeline. The original mailbox limit is 32.
Tree construction performs at most 4096
widget traversal steps per pass. Text construction can add a `TextRun` for each
line, so this is not a bound on the total number of accessibility nodes. Edited
text remains bounded by 16 KiB.

Closing the presentation, including resource failure, drops the adapter. Later
events do not drain its accessibility action queue.

## Dependency roots and staged previews

This is the standalone Cargo workspace in `apps/hepta-control-ui/rust`.
Its four `[patch.crates-io]` entries bind the retained common, consumer,
AT-SPI common and Unix crates. A downstream Cargo root must repeat these
overrides at its fixed Hepta revision. Successful checks of the separate
`codex-rs` workspace do not qualify this UI workspace.

The generated web workspace already relocates these paths. Desktop previews
now retain the repository-relative layout for current shared Rust sources and
the native notice/resource manifests inside each invocation-owned temporary
directory. Only the four explicit patch paths are resolved to their existing
source roots. The original lock file and Cargo command are unchanged. A
failure removes only that invocation's stage, and the original child execution
still finishes before its stage is removed.

The workspace lock must be regenerated and checked by the official resolver
against the final integrated source. The vendored standalone Cargo.lock is
retained historical input, not evidence of a newly resolved UI build.

## Explicit SDK profiles

The default Makepad Git revision remains
`337566c8b25d47f7e4fff6a202157b65bf183330`.
`native-clipboard-sdk` is a separate opt-in profile. It requires the existing
reviewed, complete SDK override and the exact request-scoped clipboard patch;
enabling a feature flag alone does not qualify that SDK. The existing
preparation/verification tools reject mixing this candidate with the independent
typed preedit profile. No global SDK replacement is introduced here.

Clipboard requests retain their original single pending ticket and bounded
deadline. Late replies must still match the same room, widget, text and text
runs; focus changes, input and composition cancel the pending request.

## Required validation

Source restoration and filesystem staging checks are distinct from native
qualification. The original common, consumer and AT-SPI tests, the UI package
tests and the actual Linux Unix-adapter build remain required through their
original entry points. The Linux UI/native-host/native-presentation feature
scope must be checked explicitly; a headless build does not compile the adapter.

Keep the current Objective, room, typed IME and snapshot tests unchanged. The
restored generated-workspace tests and XRes boundary tests retain their
original assertions. The new staging regressions exercise the real temporary
workspace and relative include paths without invoking Cargo or a display.

The original private X11/AT-SPI accessibility and editable-text smoke programs
remain the real display qualification. They keep their existing budgets and
retained child/window identity checks. Clipboard qualification additionally
requires the exact prepared SDK profile. Physical IME behavior, Wayland and
human assistive-technology behavior are not proven by these source or mock
tests.

After any source formatting of the vendor, run the original provenance
refresher against the fixed upstream Git objects and retain its full-byte
comparison. Do not replace provenance hashes by hand or treat a formatter
result as proof that the adapter ran.
