# G1: retained policy originals in the unique native owner

Source: `2b01f3cd5ab21fa7064f022070645e73c144b90a` (12 files, 388 changed lines).

The existing unique learning owner now retains the exact witnessed product Decision and original signed evidence under the same writer mutex. Native consumers obtain those originals through a typed owner request. The deque is bounded to 64 decisions and 128 candidate identifiers per decision; eviction, restart, or ambiguous episode identity returns unavailable for a fresh capture. This is process-memory retention, not a durable archive.

The durable consumer's cold Outcome recovery is separate from fresh capture construction. A real fixture commits 64 further product decisions to evict the first original, verifies that new capture is unavailable, and still recovers the prior independent Outcome ACK with no provider retry, observer submission or ledger append.

## Actual verification

The required scoped gate is `just test -p codex-hepta-agentd -p codex-hepta-infer-worker-host`. The final run passed 502 tests and skipped 6 existing ignored cases. The initial run passed 498 and failed 4 because the CLI binary was missing. All failed attempts remain in the compressed raw logs. A first CLI invocation used a nonexistent Cargo path and failed before compilation; the next invocation used the installed Cargo and built the actual G CLI successfully.

The new binary's SHA-256 is `8f5b1d4f2c515ebfa5e5c56b48659567f7a805652ed7eeda97111baffda45174`. Its frozen source patch, source manifest, exact build command and completion identity are included. It must not be described as the earlier ABC CLI.

Scoped `just fix` and `just fmt` both exited 0. The fully reviewed post-test delta contains formatting and one unused mutable binding removal. The two known unrelated compaction auto-fixes were restored exactly. No tests were run after that formatting step for G1.

`FINAL_RECEIPT.json` lists each skipped test with its actual reason. The unchanged source annotations are independently retained in `ignored-source-provenance.json.gz`; the skipped tests are not counted as passes. All compressed artifacts bind both stored bytes and their decompressed original bytes in `artifact-bindings.jsonl`.

## Explicit remaining scope

The G1 integration driver still uses the established compatibility RunStart fixture. A separate G2 phase must execute real signed canonical ObjectiveStart, the actual seven owner algorithms/product writer, same-owner original lookup and actual native consumer. This receipt does not close ordinary production provider availability, live qualification, a positive parameter candidate, subsequent adopted-cell use, FinalUse issuance, reward, full useful-work cost or a foundation model result.
