# Fence malformed critical AppServer lifecycle notifications

## Result and scope

The AppServer client no longer silently drops decoding failures for `turn/started`, `item/started`, `item/completed`, or `turn/completed`. These failures now produce an observable disconnection and InvalidData, terminate the original receive worker, and fail its pending requests. Initialization cannot construct a connection after the same failure. Error messages contain a fixed method name and do not expose the notification payload. Unknown notification names retain the existing forward-compatible behavior.

Native validation passed **5 client tests, with 26 filtered out**, and **1 actual native-driver integration, with 0 filtered out**. The driver case used the previously pinned source-built Codex executable, actual AppServer and agentd components, synthetic provider responses, and an independent test-only signer. It made exactly four provider calls; replay made no additional call, and a failed provider turn produced no capture. Scoped fixes and final formatting passed. The original terminal job status confirms exit 0 and complete, durable output.

This follow-up is based on PR #8060, commit `77624dfafc8e230bb1e5310eba6a98589be41c1d`. It modifies four Rust paths: the client decoder/worker, the client test module declaration, a new actual-transport test module, and the existing driver integration fixture. It changes no dependency, compiler feature, CLI export schema, production configuration, or owner authority. The parent capability implementation remains byte-identical.

## Why this change is required

The parent final-answer capability requires a complete observed message lifecycle. Previously, the inner `ServerNotification::try_from` conversion returned None for every failure, including recognized lifecycle messages. Both a started and a completed item could therefore disappear before the collector saw either one. A collector cannot infer an entire missing pair from the remaining events alone.

The new fallible helper distinguishes the four recognized critical names from unknown methods. The receive worker sets its terminal error and exits rather than continuing to a later apparently valid terminal. Pending RPCs cannot settle successfully on that worker, future requests are rejected, and the event stream closes. The existing bounded-event terminal reason also preserves this disconnection if its ordinary event queue is full. Outer JSON-RPC decoding already failed closed; this patch repairs the inner typed conversion.

## Tests and original attempts

The fixed protocol and commands are in `PROTOCOL.md`.

Attempt 01: original job `1a24b601853-e37d-13deb`, key `hepta-native-critical-lifecycle-dcd208d0bfcd-test-v1`. The first client-target compilation exited 101 after 378.677147921 seconds. Five diagnostics identified one new-test issue: a glob import inherited `pretty_assertions::assert_eq` ambiguously alongside the standard prelude macro. No selected test ran. The fixture-only repair explicitly imports that macro. The original source snapshot, compiler output, receipts, and job status are retained; this failure is not presented as a passing negative test.

Attempt 02: original job `1a24b66b8ed-e37d-13e1d`, key `hepta-native-critical-lifecycle-dcd208d0bfcd-test-v2`. It used the same isolated source and cache under the original inode-checked exclusive lock. Every stage completed with exit 0:

| Stage | Wall seconds including compilation |
|---|---:|
| Initial `just fmt` | 0.580091605 |
| Client test selection | 22.992323203 |
| Actual driver integration | 84.961084040 |
| Scoped client `just fix` | 193.052898833 |
| Scoped worker `just fix` | 30.443345754 |
| Final `just fmt` | 0.585026418 |

These are Rust validation and build costs, not training-performance measurements.

Client nextest run `0b2c3ba8-736b-4158-9ba9-2056ab216784` reported 5/5 passed in 0.256 seconds. The selection includes the parser's four critical names and invalid phase, an initialized actual WebSocket that fences a pending request and rejects a later legal terminal, initialization-time failure, unknown-method compatibility, and the existing bounded-event overflow guard.

Driver nextest run `4f979ac5-d6ca-4865-8cf0-d74447d7a7f8` reported 1/1 passed in 5.248 seconds. The fixture retains the parent's commentary-plus-final Summary case, unknown phase refusal, multiple-final refusal, and replay check. It adds a nonretryable synthetic `invalid_prompt` provider failure. The failure has an observed terminal but no observation-owner record. The capture refusal counters do not misclassify that failed turn as a newly accepted record or a capacity refusal. All four provider calls and four synthetic issuer uses are explicit in the fixture.

The malformed-wire WebSocket tests and the actual failed-provider driver scenario are separate checks. This is not represented as one malformed-message injection through the whole driver stack. The parent collector loss tests and the driver's original observation-result guard cover the adjacent composition boundary; `STATIC_REVIEW.md` records the independent source review of that composition.

## Exact tested and final source

Both test stages used identical stored ten-file source snapshots. The only post-test source change was Clippy's mechanical replacement of an existing closure:

```rust
.map(|observed| observed.into_response())
// became
.map(RemoteAppServerObservedResponse::into_response)
```

This equivalent method reference is outside the newly added decoder logic. Its precise diff is archived, and the tested and final source digests are both recorded. The worker fix and final formatting made no further changes. The ten-path native scope guard passed. Tests were not rerun after fix/fmt, following repository instructions.

The native copy originates from upstream `22e1d3ddd5817519451fcd27f14a05970a0958dd` plus the separately frozen parent stage. Its honest local projection commit is `58c1ca25fc5b0ac92787a37e740943ad791c6a09`, explicitly not an upstream commit. The unchanged AppServer child executable SHA256 is `d9d167943ecbe9efad7c5e412212713b932b6d6abcaf120d0a93df9c58fb342d`; the changed client is compiled into the validation process.

## Boundaries

This closes the specified typed-lifecycle decoder gap in the reviewed client path. It establishes neither arbitrary protocol completeness nor support for all platforms and feature combinations. The parent final-answer capability remains process-local and deny-all. No production grant, training admission, foundation-model learning result, or proof-of-useful-work claim follows from these synthetic tests. No real conversation or production credential is included.

`SOURCE_MANIFEST.json` binds the four final Rust blobs. `native/` preserves both original attempts, full exact-source snapshots, raw logs, runners, native manifests, and original job identities. `EVIDENCE_MANIFEST.json` binds the archived evidence. The test lock was released before the next collaborator began its independent operator integration.
