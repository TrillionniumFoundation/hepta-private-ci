# Original App composition for a fixed external workspace

`native-presentation` adds an external-workspace composition mode to the existing
Robrix-derived Makepad `App`. It is a candidate Linux development interface. It
does not install a `NativeHost`, a Chat owner, a signer or an Objective writer.
An unattached `PresentationCommand::RequestSend` retains its original refusal.
The separately installed current Objective port is described below.
An independently authenticated host may opt into the bounded `poll_chat`,
`request_send` and `request_interrupt` port. The default remains unavailable;
socket connectivity and runtime health never enable these controls.

The intended caller is Desktop's existing Session projection. That caller moves
its one `DraftBook`, reducer and Bridge into a `NativeChatComposition`; the
original App borrows the chosen original `ChatWorkspace`. The Desktop adapter
is a separate repository change and must pin the actual published commit that
introduces this API. The older presenter-only commit does not provide it.

## Source and ownership

This change starts from Hepta
`56630b12b8a4c69fff2c47b95b36d88a7389c39f`, tree
`15ff893b92898185ea709e847b244e4d66ae2bf4`. Makepad remains exactly
`337566c8b25d47f7e4fff6a202157b65bf183330`, root tree
`c6e18be7754f9634492ec5251bac3e8b4f7e09b7`. No SDK source or Cargo lock is
changed by this interface. Robrix copyright and MIT notices remain in
`licenses/ROBRIX-MIT.txt`.

`ChatSourceSlot` is initially empty. `AppMain::after_new_from_script` adopts one
source before the SDK dispatches the first event. A composition supplies its
existing workspace directly: that path never constructs an empty standalone
workspace or copies the draft into a renderer-owned String. Standalone and
existing owner-host launches still construct the original default workspace or,
only with `ui-fixtures`, the original fixture. A second adoption is refused
without evaluating its constructor. Live style reapplication retains the
existing `#[rust]` source and input router.

The immutable and mutable workspace methods must return the same object for
the App's lifetime. The first Desktop adapter selects one Personal, Research or
Build slot before startup and retains the entire `DraftBook`. Switching between
those Desktop slots is absent: independent workspaces can have coincident
`RoomKey` values, so a safe switch needs a scope/generation binding that also
fences late input events. Original conversation navigation within the selected
workspace still uses the original presenter epochs. This is not the complete
three-slot Desktop UI.

The original App owns exactly one `ImeRouter`. Event dispatch, pointer gating,
composing state, focus synchronization and adaptive-layout holding remain in
the original modules. The client does not normalize keys in parallel or install
another input route. Native IME and mobile acceptance require their own device
tests. On Linux, the composition includes an AccessKit Unix adapter for AT-SPI.
It walks the SDK's active widget visitor after Draw, so cached inactive layout
branches are omitted. Text fields, original buttons, room choices and labels are
projected with their actual focus, enabled state and clipped bounds. Caret and
selection offsets follow the same pinned SDK grapheme segmentation as TextInput.
Assistive actions enter a bounded mailbox, then use original widget actions or
TextInput edits on the UI thread. The current RoomKey and IME guard are checked
again; stale node identities cannot act on a different room. This bridge still
requires real AT-SPI/Orca execution against the selected binary.

The original native editor snapshots the SDK's complete valid editor state before
input. A rejected over-limit/NUL edit restores that text, selection and undo
history as one transaction. A checkpoint is never retained across a room or
principal epoch; it is never taken from active IME preedit. The original focus,
composition and adaptive-layout router remains the sole event path.

`ComposerTransaction::edit` ignores a `Changed` action while the actual SDK
editor is composing. The preview stays in the editor and does not publish an
`Edit` command, change the workspace draft/title, replace its saved editor
checkpoint, or trigger rejection rollback. After the SDK ends composition,
commit and cancellation use the ordinary room-fenced edit transaction. A
cancelled preview leaves the committed workspace draft intact; the completed
editor state can then become the next checkpoint. The composer transaction
tests draw a real SDK editor, establish its focus, and dispatch actual SDK
preview/commit/cancel events. They verify this publication boundary and editor
state preservation; physical IME and platform focus acceptance remain separate
window tests.

Without `native-ime-sdk`, the unchanged-text full-state commit is handled after
the SDK ends preedit, even when it emits no separate Changed action. The actual
RoomScreen requires the same live input, focus and room identity before and
after dispatch. With `native-ime-sdk`, the existing typed edit outcomes retain
their scope token, sequence and before-state checks; raw full-state replacement
is refused. These are separate packet contracts, not interchangeable input
routes. The Web bridge keeps the owner's accepted or rolled-back state for
trailing input from the same completed composition.

The host's advertised chat availability is bound to the exact rendered room.
Original Send/Stop widgets emit typed intents after IME dispatch; the receiver
revalidates the room and capability before queuing host work. The host must still
revalidate its authenticated scope and original signed envelope at dispatch.
The signed-input limit is separate from the larger local-draft limit. No
optimistic transcript, runtime owner or signing key is introduced in the UI.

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

## Original lifecycle, two launch modes

`run_native` retains the existing `NativeHost` mode. Its owner, draw witness,
invalidation and safe-close callbacks remain in `native_host/render.rs`.
`run_native_presentation` selects the external-workspace mode. Both call the
same original `app::app_main` through `native_launch` and share its thread-local
admission guard. Reentry on that thread cannot replace a pending launch. This
is not a cross-thread lock or proof of the operating system's permitted UI
thread; callers must honor the existing Makepad event-loop requirements.

Enabling both Cargo features compiles both modes; it does not activate both in
one App. There is no empty `NativeHost` implementation for the new mode. Native
presentation never calls `observe_rendered`, creates a readiness witness or
represents a Session observation as owner authorization.

The resource callback runs in the original `app_main!` configure phase, before
script registration and App construction. The original
`SignalToUI::set_ui_signal` is then installed as the client's waker. Its bounded
worker may notify the UI when a response is available. A 250 ms UI timer covers
coalesced signals and reevaluates silent observations. A timer or signal never
renews the recorded receipt age of an old response.

`OwnedComposition` invokes client cleanup once on window close or Shutdown;
drop also covers failed adoption and abnormal loop exit. It marks the callback
as consumed before calling it, so unwinding cannot invoke it twice. The callback
must release only its client channels without waiting for blocking I/O. This is
not Session, Agentd or run cancellation. An existing request already in flight
can still complete. No total transport deadline is introduced by this API.

The launcher reports success only after adoption and Shutdown with no reported
resource error. This is an event-loop result, not proof of readable pixels, an
IME session, device authority, admitted chat or completed external operations.

## Console through the existing widgets

### Finite Notes controls beside the original composer

An embedding may return `Some(NativeNotesView { status, can_write, can_refresh,
can_cancel })` from `NativeChatComposition::notes_view`. The default returns
`None`, which hides the Notes panel and refuses all Notes actions. The optional
panel uses the same original RoomScreen and the sole `ChatWorkspace` draft;
there is no second editor, transcript, operation ledger or generic tool runner.
Its explicit buttons are **写入笔记**, **核对结果** and **取消笔记任务**. Status is a
bounded host projection (at most 4096 UTF-8 bytes), never optimistic saved text.
The host puts a compact human-readable state first; technical target/revision
details wrap inside an 88-pixel-high scroll area. Notes actions and the sole
composer remain outside that area so a long status cannot push them downward.

The original widget dispatch and presentation receiver both check the exact
rendered `RoomKey`, current presentation epoch and active room. Notes actions
also require the Conversations tab, closed navigation and inactive composition.
Write requires a nonempty original draft within the original signed-text limit
and rejects `InputLimit`; readback needs no new draft. Each action respects its
separate advertised capability. Authenticated model-chat Send availability does
not grant Notes availability or vice versa.

The callbacks are `request_write_note(RoomKey)`,
`request_notes_refresh(RoomKey)` and `request_notes_cancel(RoomKey)`, each
returning `Result<(), String>` with a refusing default. Implementations must
recheck current room/epoch, composition, closed-client state and original owner
availability before queuing the existing finite Notes path. Write reads the
same original draft without clearing it. Refresh queries the retained original
identity; cancellation uses the existing owner and is not a rollback guarantee.
All callbacks remain nonblocking and create no signing key or new authority.
A callback error is a local presentation notice and cannot settle an operation.

The source guide describes an external Desktop embedding through its existing
`ObjectivePanel` and Objective bridge. This repository's scanned composition
implementations are the library and its fixtures; that description is not proof
of a registered production Desktop caller here. Any embedding must retain its
original conversation draft and context. Fresh document observations may show the exact target,
revision, bounded digest and pending-receipt/freshness state; observing a run's
terminal status alone is not an exact persisted application receipt or durable
original-writer result. Independent readback and crash recovery keep their
original operation and incarnation identities.

The existing native AccessKit visitor discovers these visible button/label
widgets and preserves the same room/IME action fences; no parallel accessibility
or input pipeline is added. Focused control tests cover missing/unavailable
hosts, IME composition, hidden/stale rooms and epochs, draft bounds and unchanged
default callback refusal. Actual connected Notes effects, persisted readback,
pixel layout and assistive-technology operation need their separate full host
and real-window gates.

`poll_console` runs outside Draw and without a live mutable workspace borrow.
It must be nonblocking: consume already received responses, apply the existing
reducer and freshness rules, and return a view. Desktop keeps host task/context
observations outside the original Chat history; local notices and draft captures
never become transcript messages.

The result uses the existing desktop and narrow-layout Console labels in
`robrix/home.rs`. Refresh uses the existing buttons after the original input
dispatch and only while Console is visible and composition is inactive.
`request_refresh` queues only the caller's read-only observation request. A
queued or in-flight refresh stays pending; it is not a successful response.
This interface adds no executable Console commands.

Console view text is capped at 32 KiB. Truncation preserves UTF-8 and appends an
explicit omission notice. It bounds a transient view, never a durable receipt,
source envelope or Chat history. Existing response and queue limits still apply.

## Original resource and notice inputs

`apps/hepta-native/resources/NATIVE-ASSETS.json` remains the contract: 29 assets,
15 notice texts and the exact Liberation corresponding-source archive.
`NATIVE_RESOURCE_MANIFEST_JSON` exposes those original catalog bytes, not font
payloads or a rendering attestation.

The omitted notice texts are restored byte-for-byte from
`768c52943abbf473c96ec72d4b30de1f57c4e824`, tree
`b30915a2498bfd98342ac1826f278b47c8855133`. All 15 match the current catalog's
existing lengths and SHA-256 digests. The already-present CJK OFL is unchanged.
`apps/hepta-native/resources/NOTICE_SOURCE.json` records each original Git blob,
digest and disposition. Prepare their original `notices/` paths with the
[offline packaging command](../../../hepta-native/README.md#native-packaging-notices).
No old native runtime, owner, backend lock, build script
or qualification receipt is imported.

The old asset generator expects 30 assets including excluded artwork; its build
wrapper depends on the old complete native product. It must not be run as this
caller's builder. The caller prepares the current assets from its actual
resolved Git packages, verifies lengths/hashes, preserves the notices and exact
source archive, then sets the real `Cx.package_root` before App creation. No
runtime resource fetching is added.

The new feature follows the existing externally packaged native-host path in
`build.rs`, without copying fonts into Cargo's Git checkout. Outside Draw, the
renderer verifies that the original registered resources are Loaded and reports
an error on missing data. Preflight and Loaded state do not prove the bytes that
later produce pixels: the SDK can first read a font by its compiler-recorded
absolute source path. Filesystem changes between preflight and later reads are
also outside this check. Actual font consumption and readable CJK pixels remain
independent acceptance gates.

## Verification and remaining gates

The product workflow retains its existing source/base-merge browser lanes. The
separate `native-presentation` job runs both source-head and base-merge with the
current Rust 1.99.0 and normally generated locked Cargo graph. It explicitly tests the headless
`--no-default-features --features native-presentation` and the Linux package
with `--features ui,native-host,native-presentation`, then runs Clippy with
warnings denied. Both complete library command vectors also specify the
standalone `rust/.config/nextest.toml`; neither selection is reduced. The job
records source/tree, lock, tool versions and raw output. Default headless tests
alone do not cover this feature.

The normal command vectors are retained in the hash-checked fixture
`test/fixtures/native-composition-commands.6e571e5d.json`, with original workflow
blob `8e112acbb251feba73174e9616d66027de0c004c`. The fixture does not reactivate a
workflow and contains no archived diagnostic workload. Its Python contract
test preserves exact command and UI-config checks against that original source.

The UI's original installer pins official nextest **0.9.146**. Two explicit
profiles retain the complete `--lib` selection with zero retries and emit
separate JUnit reports, including skipped cases. The new JUnit gate first
requires an absent output path, then binds the resulting report to the original
execution receipt, unchanged source identity, exact unfiltered command, raw log
hash and execution interval. It requires all five new headless test names and,
for the UI build, all eight names including the three launch tests. Missing,
skipped, failed, retried, duplicate or same-prefix replacement cases fail even
when older presenter tests pass. Nextest omits the root `skipped` attribute in
some valid reports; the gate checks testcase status and names independently.
Its synthetic XML/receipt rejection tests are separate Python gate tests, not
execution of the Rust tests or renderer.

Authored regressions cover the same draft allocation across adoption, unchanged
Send refusal, once-only cleanup, reentrant launch rejection, failed adoption,
unwinding and bounded UTF-8 text. Lifecycle tests use a test event-loop closure
to exercise actual admission/cleanup; they do not open a window. Compiling the
UI checks real App and Makepad APIs but does not qualify graphics or input.

Desktop separately needs the actual published Git dependency, normal Cargo lock
generation, default/shared/native gates, original Session socket/reducer tests,
and a complete resource bundle. Earlier egui-only evidence cannot qualify this
composition. A real native window, actual font use, physical IME, assistive
technology, Web integration, mobile devices, bare metal and full Desktop
workspace navigation each remain separate gates. Chat Send remains unavailable
until its independent original authority and durable owner are connected.
