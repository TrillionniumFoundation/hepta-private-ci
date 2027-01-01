# Source and caller join

Canonical credit requested: exactly two fixed-85f paths in DELTA.json. All support reads are zero new credit.

Research applicability: 7db5844140eb7433add4b0f50677f6d1f0b4d8a8 has the exact same complete runtime/memories.rs, phase2.rs and stream_events_utils.rs bytes as fixed 85f. Main was independently read at 80306dd205a53b0c2900053697ea7f7823807dd9. Its runtime file differs in exactly one line, adding the argument comment /*nanoseconds*/ at line 1590; the selector, rank update, transaction boundaries and tests are unchanged. MAIN_LINE_DELTA.json records that literal difference. This is a fixed-ref applicability conclusion, not a moving-main qualification.

Full support reads:
- memories/write/src/phase2.rs 1–627: actual selector→filesystem sync→consolidation-agent consumer; lease/heartbeat/finalization/shutdown paths.
- memories/write/src/phase1.rs 1–900: startup claims, bounded extraction concurrency, actual request, output validation/redaction, transactional success/no-output calls, token metrics.
- memories/write/src/runtime.rs 1–389: actual model stream and thread start/submit/shutdown. Token usage is observed model telemetry, not a calibrated monetary or NDU cost.
- memories/write/src/lib.rs 1–147 and control.rs 1–116: existing limits, filesystem helpers, clear behavior and source tests.
- core/src/stream_events_utils.rs 1–556: completed-response citation parsing→record_stage1_output_usage, actual tool/non-tool completion paths. No phase-2 lease or shared selection transaction protects this writer.
- core/src/memory_usage.rs 1–43: shell-read metric only; not the durable ranking writer.

The original attempt to print lib/control/runtime and phase1 together was truncated and credited no semantic reading. Each was subsequently read in bounded complete ranges. The erratum and final ranges are retained. Another accidental full runtime-object print was truncated; it added no coverage and does not replace the earlier complete 1–5691 read.

No general claim is made about every writer in the repository. The demonstrated real writer is sufficient for this specific concurrent ranking schedule. No model/provider/H/Rust/SQL execution occurred.
