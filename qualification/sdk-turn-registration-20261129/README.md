# Python SDK turn registration: lossless local handover

The SDK could lose an entire fast turn when completion arrived before `turn_start` registered the returned ID. Pending replay could also race live completion, while cancellation of an asynchronous await left a late local queue without an owner. A second `turn/start` may steer an existing turn; cleanup must preserve every accepted owner of that queue.

This change reserves the starting thread before the RPC, replays pending notifications before publishing the live queue, retains transport failure across registration, cleans all unclaimed partial events when a start settles, and uses opaque local registration claims to retire only a cancelled wait's ownership. Public sync/async method signatures are unchanged. Cancellation neither resends nor interrupts the remote request.

## Source and verification

Canonical base: `TrillionniumFoundation/hepta-private-ci` at `5a56dcd08da438ee17a79e60ba2001e04d3f7db6`. All three preimages were verified against that commit. The independent local projection commit is not upstream ancestry.

The final suite passed **39 tests: 27 unchanged original tests and 12 focused regression cases, with no skips or deselection**. Tests use the actual SDK client, router, models and async wrapper with deterministic protocol peers; no live provider or external user's session is represented. Before the fix, the earlier eight-case regression set failed while the 27 original tests passed. Independent review found further partial-trace and shared-owner defects in the first candidate; their failing controls are also retained. Those staged test populations are explicitly different.

The original `just fmt`, pinned Ruff lint and format checks, and whitespace check all passed after testing. Formatting preserved all four modified ASTs. No tests were rerun after the final formatting step, as required by the repository. `SOURCE_AND_VALIDATION.json` binds final source bytes and exact command outcomes. `VALIDATION.tar.gz` preserves the complete commands/stdout/stderr, staged negative controls, exact server source demonstrating steering, original eight-case source projection, implementation patch, and full audit. `FILES.json` verifies each archive member.

The implementation patch has 496 additions and 15 deletions across four files; approximately 130 lines are production changes and 366 are regression tests. The tests retain distinct ownership and cancellation races rather than weakening coverage to reduce the line count.

## Remaining integration boundary

This closes concrete in-process trace loss and local ownership bugs. It does not create durable external-agent capture, a Replay permission, online training, independent-use feedback, model efficacy, or Chain useful-work authority. A never-settling RPC remains a never-settling RPC; the cleanup follows its actual result and does not claim remote termination.
