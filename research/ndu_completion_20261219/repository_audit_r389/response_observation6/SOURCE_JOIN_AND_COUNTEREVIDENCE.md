# Media, metadata and completion source join

Fixed baseline: 85f378d4738b655294ff3b31647a2817ba87232c. Six complete files, 59,827 UTF-8 bytes and 1,511 lines. Their main counterparts at e336fc408c75453cd1f33fc5e8ca0b0b34c4896b are byte-identical; this is a ten-path identity check, not a new whole-repository main audit.

## What is actually connected

- core/src/event_mapping.rs converts typed ContentItem image/audio URL values into visible UserInput, and existing image-generation status/result into TurnItem. core/src/lib.rs exports parse_turn_item. Neither file decodes the media bytes or invokes a neural encoder/HCSN/NDU.
- core/src/prompt_debug.rs is publicly exported as build_prompt_input. The inspected real CLI debug prompt-input branch constructs LocalImage and text, starts the normal configuration/session infrastructure, calls it and prints the resulting prompt input JSON. This establishes a prompt-inspection caller, not proof of inference or training.
- responses_metadata.rs serializes transport/recovery metadata and compaction dispatch attributes. The definitions do not compute actual physical cost or NDU risk.
- core-api is a public facade. Re-exporting ServerNotification/turn types does not prove delivery/completion state; the next required full callers are bespoke_event_handling/turn_processor.
- response-debug-context intentionally omits HTTP bodies from telemetry strings but preserves non-HTTP details. Its three test definitions were read, not executed.

## Suspected cleanup error: not established

The local shape output = helper().await; shutdown = shutdown_and_wait().await; remove_thread; shutdown?; output could hide a primary error if shutdown could return a second error. At the separately pinned a5782b3b support snapshot, CodexThread delegates directly to SessionIo. submit_with_id maps send failure only to InternalAgentDied; shutdown_and_wait absorbs that error and waits for a shared unit-output completion. The inspected implementation therefore does not establish the proposed two-error counterexample. No patch or runtime-incident claim is made. Cancellation/drop cleanup and bounded completion time are not proved by this review.

## Boundaries left open

filter_extra_metadata filters reserved keys only; validate_extra_metadata has separate numeric/key/value validation. Caller-specific entry contracts need further source review before asserting an app-server cap defect. The compatibility-header comment does not independently bound all workspaces/extra JSON. The media notification path and the neural-byte input/fee chain remain distinct obligations.

All supporting partial ranges carry zero new canonical credit. No H, Rust compilation/test/fmt, model/provider call or ordinary Git ref was executed.
