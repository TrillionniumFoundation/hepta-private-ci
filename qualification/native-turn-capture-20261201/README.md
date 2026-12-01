# Native observed-turn capture: actual original package qualification

Tested source: **17d027acc3ed977ec6210d3e0abd1e90013486e5**. Actual post-fix/fmt source: **88b0cfd71964f40e41a143bde6902008782036e3**, tree **6a5fe44487cd031677fd6fcbf36853d67a5c7108**. Parent main is **b738c187016371a60165fdf82ca2a57112f5082a**; the later main a50 has not been tested by this execution.

Desktop accepted job **1a22f716b8e-4d5a-3c4** completed with exit 0, no cancellation and no timeout. It cleared the original worker package's cached artifacts, built the real Codex CLI and authority helper from the original workspace, ran the entire worker package, then ran the required scoped fix and explicit-base formatting. No tests followed fix/fmt.

| Actual command | Result | Wall seconds | Child CPU seconds |
| --- | --- | ---: | ---: |
| cargo clean -p codex-hepta-infer-worker-host | 0 | 1.318564 | 0.990405 |
| cargo build --locked -p codex-cli -p codex-hepta-infer-worker-host --bin codex --bin test_final_use_issuer | 0 | 914.081034 | 1795.904107 |
| just test --locked -p codex-hepta-infer-worker-host --retries 0 --test-threads 2 | 104 passed, 0 skipped | 559.882277 | 1117.595960 |
| just fix -p codex-hepta-infer-worker-host --locked | 0 | 305.523853 | 571.042011 |
| just fmt --base b738c187016371a60165fdf82ca2a57112f5082a | 0 | 0.720511 | 0.683738 |
| git diff --check | 0 | 0.033447 | 0.055457 |

The test body took **3.980 seconds**. The existing real Agentd + source-built CLI + HTTP-SSE integration passed in **2.765 seconds**, retaining all previous current-source correction/tombstone/final-use controls. Its added checks exercise actual frozen submitted parameters, actual matching typed terminal notification, full durably settled output, a full observation cache that preserves the ordinary model call, and journal replay that creates no new observation. Two additional methods check payload/transport/identity/terminal mismatch, unsuccessful settlements and capacity removal/reuse.

These are native authorization, observation and fixture results. The HTTP response is controlled test data, not an external teacher model evaluation. This is not a quality, training-speed or proof-of-useful-work claim. Costs are observed host-process costs, not an ownership payment proof.

## Exact tooling changes

The real tools changed six files, all retained in SOURCE_AFTER_TOOLS with exact SHA256 values. Five are the capture stage's source/tests: formatting and removal of an unnecessary reference when classifying an observed error. The sixth is a preexisting quarantine test's unused Clone. The complete binary diff and original index diff are included. Final source bytes were read and published directly; the post-tool commit is not falsely represented as a second test run.

## Preserved raw evidence

[NATIVE_TURN_CAPTURE_GATE.tar.xz](NATIVE_TURN_CAPTURE_GATE.tar.xz)

- Bytes: **60116**
- SHA256: **237f84ac69ad57f37da0d6b9bef7f0e7ab2fa4525c595ebefbe9510ec1d3222d**
- Git blob: **501bbc3d33f937f3355604deb1eb5e4d8901811d**
- Members: **30**; all **26** original manifest entries verified before export
- Accepted archive job: **1a22f9cab9f-4d5a-447**, exit 0

The archive includes every command's full raw log and cost record, original source manifest, actual executable hashes, full post-tool source, full diff, the exact execution operator, the original evidence helper, authoritative terminal job state and qualification boundary. The source-built CLI itself and the large build cache are not archived; hashes and original immutable source identify them. The original package test log is 91125 bytes, SHA256 **cfef980ef6bbe1800c9f4938ea33c06f8d75a9a867a59da72d985bd85925c8d3**. The complete run took **1783.878170461 seconds**.

## Authorization and scope

The process-local NativeObservedTurnV1 has a private constructor and no Deserialize. Only actual successful correlated observation followed by current owner checks and successful durable settlement can publish it. It grants **DENY_ALL**. Model alias is not an immutable provider weight-version proof. Terminal data is not the entire token/tool trajectory. Cache payload limits are not RSS bounds or erasure guarantees for already-held Arcs.

The request may contain additional Memory context whose original source permission only authorized inference. A new owner grant on the captured document cannot replace each source's separate Replay permission. The next bridge must either retain and revalidate all those original permissions or refuse context-bearing records. This stage introduces no sharing/Replay permission, text encoder, learning, adoption or FinalUse authority. A later bridge will be qualified separately.
