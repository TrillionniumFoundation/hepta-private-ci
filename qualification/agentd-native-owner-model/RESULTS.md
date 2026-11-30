# Owner-resident model correction

## Actual CI failure

The original native owner used a caller-held `Arc<tokio::sync::Mutex<PublishedSharedTerminalModelV1>>` and kept the guard across asynchronous Replay checks. The original Linux and macOS Bazel Clippy gates rejected that code under the repository's `await-holding-invalid-types` configuration and `-D clippy::await-holding-invalid-type`. Earlier scoped Clippy evidence did not establish this strict gate.

## Change

The runtime owner stores the model bytes. Public process-local model handles contain only the original owner identity and an opaque slot identity; cloning a handle does not retain a model after its owner stops. The owner bounds resident models at 64, removes entries whose caller handles have all been dropped, and refuses another load while all slots remain live.

Prediction removes its model from owner storage before asynchronous checks. A source or ledger error drops that model. Owner cancellation is selected during the check and also drops it. Only a successful prediction followed by fresh live admission can restore it. A generation or readiness failure clears resident entries. The existing current Memory, ledger, artifact and trust checks remain in place.

Cancelling a caller's response future still does not retract an already admitted operation. This patch distinguishes that established queue contract from stopping or dropping the owner itself.

## Verification

The exact original repository Clippy configuration and Rust 1.96.0 were used with:

```text
cargo clippy -p codex-hepta-agentd --lib --locked --offline -- -D clippy::await-holding-invalid-type
just test -p codex-hepta-agentd --lib shared_terminal_runtime_tests --locked --offline
```

The strict Cargo library Clippy gate passed with unchanged stage source. The complete original Bazel CI remains a separate gate and is not represented by this scoped command.

The original eight selected native owner regressions passed, with 219 other unit tests excluded by the unchanged name filter. The test process ran for 4.933 seconds after compilation; all three stage source files were unchanged. The scoped required fix/format results and final source hashes are recorded alongside this report.

The real fixed-terminal flow regression now also checks rejection by a second valid owner, destruction after source withdrawal despite a cloned handle, and refusal after shutdown. These remain synthetic qualification credentials over the real Memory/ledger/artifact components. No live-user capture, independent usefulness, selection or FinalUse is claimed.

## Original log preservation

The nine original native logs were archived byte for byte rather than edited to satisfy spelling checks. `native-raw-log-index.json` records each original path, exact Git blob, SHA-256 and size, plus its archive member. Every member was decoded and compared with its original tracked bytes before plain log paths were removed. The existing result records retain their original source and log digests.

The original log files remain available in commit `f01e71275f83d212a88b37a416850e1d41435db0`. The archive does not rewrite that history or relabel failed attempts as successful.
