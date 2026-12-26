# Can HIA carry the simultaneous verification decisions and updates?

Keep the [pre-existing selective flight audit](../direct_flight_audit/PLAN.md)
for all 256 upload coalitions and the independent private control.
Run the original schedule with 252 warmup, 4,608 primary and only the
needed opposite-arm calls. Preserve the original gate, evidence, price
rules, timing of releases, logical communication and all external
scoring. Do not access the full evaluator's responses. This is a
reproducibility and performance comparison on a known public fixture.

## Scope

Place the 256-column shared profile support table and eight frozen
action masks in one mutable buffer. Four little-endian 64-bit words
per row represent the 256 policies. Use a HIA v9 program compiled to
a local machine image, a matching optimized C implementation with
the same buffer layout and the original Python integer implementation.
For each batch the chosen backend must provide all eight decision
masks before any request is made. After those responses, it must
derive the participating columns from frozen decisions, cell membership
and observed action and apply all support changes in place. A later
decision must actually consume the resulting state. The independent
private-update path, evidence suppression, wire accounting, fee checks,
simulator, projection and audit counters remain host operations.
Report any implementation limitation.

## Verification and costs

Bind toolchain and program hashes before measured execution.
Check status and state on empty updates, the last slot and column,
all-zero and full masks, direct clears, multiple updates to the same
target, transfer-only positive evidence, and invalid shapes and indices.
Reject structurally invalid event collections before writing any rows.
Retain the immutable state on rejected frames. Require bit-exact
equality after every freeze and every update, exact replay of every
actual selected trace and all 257 paths' lower bounds, changes,
feasibility, scan counts, ambiguity and wire costs. No native artifacts
or individual responses are committed.

Measure local assembly, compile/link and load separately. Run each
backend on the complete selective retrieval and assessment at least
twice, reversing method and reduction order. Report total wall and
process CPU, including initial simulator setup, all tool calls,
processing, validation instrumentation and accounting, with build
costs reported separately. Also replay the actual sequence in memory
to isolate pure decision/update and interface cost, using at least
nine rotated warm repeats on identical prepacked data. Show medians
and raw aggregate samples. Include the time to produce input frames.
Use HIA only as evidence of executable portability unless it beats
both controls in warm median and end-to-end time on each run. No
claim of verifier soundness, foundation-model learning or live payment.
