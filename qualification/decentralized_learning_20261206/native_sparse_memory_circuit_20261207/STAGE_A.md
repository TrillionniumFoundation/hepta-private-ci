# Native sparse hold/message profile: source stage A

This candidate ports one explicitly authored representation from the graded sparse-memory experiment. It is a streaming Q24 hold register, first-event/retry/heartbeat scheduler, and an actual 116-byte HMAC-SHA256 message/receiver boundary. It is a new profile, not an unchanged HCSN PDE or generic multi-event reliable transport.

Each source advance validates its own current input, emits only prior state, then updates the register. The profile permits 40 ticks and seven source IDs. The receiver consumes exactly two selected links, explicit scope/profile domains and caller-owned 32-byte keys; malformed, wrong-domain, stale/future/replayed messages fail before state mutation. Keys are omitted from Debug. Numerical observations always carry DENY_ALL. Caller keys/digests do not authenticate consent, useful work, a trusted clock, independent hardware or an administrator.

An episode scope must be assigned independently of future inputs for a causal channel claim. The runner in the next stage will derive it from a fixed source manifest's independent episode identifier, not the complete input-file hash. This corrects the prior research header's future-input dependency without changing or relabeling the old sealed result.

Tests exercise an independently calculated Python hashlib/hmac/struct packet, streaming prefix causality, atomic invalid-input refusal, all onsets0..36 under one actual lost event packet, step35/36 with three-tick delay under dense and retry policies, authenticated malformed messages, and replay/domain rejection. Test execution and validation status will be recorded after the complete runner stage is frozen. No PASS or deployment claim is made by this source-only commit.

The next stage will use the existing CellHead SUM-ridge and native Q24 evaluation with at most256 training samples/head. It will keep the uncertainty row and abstention rule frozen, as the existing learner requires. A successful numerical fit will remain separate from current permissions, publication, adoption and Evaluation-purpose authority.

Source staging: this library+tests change is independent of the subsequent example/experiment harness. No Cargo dependency, lockfile, sandbox configuration or existing public API behavior changes are required.
