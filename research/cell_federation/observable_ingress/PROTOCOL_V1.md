# Observable text capture — pre-execution protocol V1

Date: 2026-12-28 UTC. Source base: f452403f2d9df70990d6709ce1ca08dfaab90eee.
This qualification exercises the existing HMI WebSocket request/event path and its new private completed-text observation. All peers are bounded local protocol fixtures. It executes no external teacher, agent tool action, Memory model, Cell training, HIA kernel, useful-work scoring, or serving adoption.

## Fixed command and scope

From the source root, run once:

```sh
just test --locked --offline -p codex-hepta-codex-adapter --test-threads 1 --retries 0
```

Use the existing repository wrapper, the local nextest profile, Rust 1.96 and the existing work-runtime/codex-rs/target build cache. The source tree retains its own complete Cargo.lock. No dependency or lock edit is part of this change. Cargo's normal build locks are respected. The collector retains original command output, exit status, source inventory before/after, actual JUnit and executable identities. Build wall time is reported separately from nextest case durations. Neither is an external-agent inference latency measurement.

The ten new HMI test functions have fixed assertions and finite branches; the complete adapter package also runs its existing tests. No automatic retry is requested. An unexpected build/test failure is retained before any fix. Final scoped Clippy/fmt follow successful verification; their exact source changes are reviewed without rerunning the already completed campaign merely for style.

## Ten new controls

| ID | Fixed control | Required observation |
| --- | --- | --- |
| H01 | Two complete Unicode items and the actual matching submitted input | Before terminal refuses; repeated capture preserves origin, content and provenance; different input/request refuses |
| H02 | Completed turn carrying only deltas | Completeness refusal |
| H03 | Delta after final, with/without a genuine replacement final | Refusal without replacement; exact replacement text with it |
| H04 | Actual UserMessage carries different text from admitted input | Identity refusal |
| H05 | One pending request observed in two different turns | Identity refusal; no mixed successful observation |
| H06 | Real loopback failed/interrupted/disconnected sequences | Original text retained; no successful completed capture |
| H07 | Stop-output and owner revocation after complete observation | New capture fenced; original immutable value unchanged |
| H08 | Five mismatched scopes and a caller-forged public terminal body | Scope mismatch fenced; public body cannot replace private text |
| H09 | Two submissions on one connection | First complete capture succeeds; second delta-only turn cannot inherit finality |
| H10 | Complete first item plus started-only second item, with/without final | Started-only refuses; genuine final restores both complete items |

The ten tests create 15 new loopback connections and issue 16 actual submission RPCs. Their peer input-start sequences include the deliberate extra second turn in H05. The existing four HMI regressions run as part of the package and are reported separately from these new controls; package-wide counts come from actual JUnit, not this prospective table.

## Interpretation

The captured item order is the adapter's first-text-observed order. An ItemStarted-only event records completeness but does not reorder the existing display buffer. The captured input is the submitted visible text observed through this channel; system/developer instructions, previous conversation, hidden model state and other provider internals are not reconstructed.

The host remains responsible for authenticated channel ownership. This immutable observation is not a durable source-use grant, a display receipt, an independent outcome, a teacher propensity, or a learning update. Replay storage/admission and the separate direct paired utility path must consume actual owner authority. Cloning or serializing the observation supplies neither permission nor another independent useful-work sample.
