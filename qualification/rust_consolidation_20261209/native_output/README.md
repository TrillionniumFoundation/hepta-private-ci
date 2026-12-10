# Native reply retention and capacity fixture validation

This batch restores the bounded native reply collector to the audited current code. It keeps the current learning capture and owner protocols. It does not merge the complete Windows rollup.

The original seven message regressions compiled and failed against the unchanged production blob. The repaired collector passes all seven. The final complete infer-worker library run passes 125 tests, with no skipped tests and zero retries. The existing 60-second watchdog remains in place.

An earlier full run passed after one retry of the capacity test. The final argument grouping then had 124 passes and one capacity timeout with retries disabled. These results remain in raw evidence. Timestamp-only profiling placed the cost in filling and reopening a real 64MiB ledger, not in message collection. The final fixture precomputes a repeated digest, uses legal descending group sizes for the tail, and compares complete file bytes instead of hashing the same file twice. It retains actual durable group appends, synchronization, reopening, and all refusal/no-effect/no-mutation assertions. The final capacity test takes 48.607 seconds.

The final commands are recorded in validation.json. They are scoped just fmt, just fix --locked -p codex-hepta-infer-worker-host, and just test --locked -p codex-hepta-infer-worker-host --lib --test-threads 4 --retries 0. The normal CLI test fixture was built locally with cargo build --locked -p codex-cli --bin codex. All source blobs, timestamps, tool versions and original-log hashes are recorded.

Raw JSON files are exact original receipts. Log and temporary phase-instrumentation files are gzip compressed with deterministic metadata. validation.json records hashes of both original bytes and stored artifacts. Failed initial harness attempts are preserved and are not counted as the seven assertion failures.

This evidence covers the Linux native execution recorded here. It does not replace repository-required CI or establish a Windows/macOS result.
