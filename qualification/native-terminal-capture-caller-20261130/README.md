# Public native driver capture

The native worker was using its process spawn generation when checking the generation returned by Agentd's run handoff. Fleet increments its lifecycle generation when the spawned process becomes Running, while control requests continue to authenticate the original spawn generation. The real public fixture therefore stopped before physical dispatch.

This layer retains the complete run handoff fence, revision and generation, from the first run-status read; rechecks both after preparation; and compares dispatch against that admitted run generation. The process control binding remains the exact spawn generation. It does not loosen either generation check.

The actual AppServerModelDriver now exposes run_intelligence_with_learning with an explicit host-supplied optional learning composition. It first invokes the existing durable driver. Only a matching persisted terminal with verified correlation and observed-ready owner reaches capture. Prepare binds the existing acknowledged Decision and current Memory grant; the external existing Observer signs the complete Outcome and its relation. Timeouts and cancellation are bounded, and a possibly committed append retains its exact signed intent for historical reconciliation.

## Actual public-path test

The integration test constructs the public AgentdConfig, launches public Agentd run, uses the public Agentd client and actual AppServerModelDriver, and observes the local fixture provider's real response requests. It exercises the successful censored Outcome and recovery after the append response is cancelled. An explicitly stale run revision leaves the original ContextAttached receipt unchanged and sends zero teacher and Observer requests. A successful physical run reaches terminal revision equal to attached revision plus two: one dispatch and one terminal. Retrying capture does not rerun the physical teacher.

The tested combined checkpoint is b3676a4b7180e5651c58383f2768decd4136d2cc: 1 public integration passed, and 14 owner tests passed with 219 filtered. Both package all-target strict lint passed. Scoped fix changed only an unused test import and an unnecessary borrow, followed by another strict lint pass at 6de9db8cc843236a35cb1b73ab2faedbe8c4808b. Explicit repository formatting produced final source checkpoint 27b75a68b0af7bbca6632293abee147c011f5e6d; no extra test run after mechanical formatting is claimed.

## Layer size

Seven source files contain 1,371 additions and 7 deletions: production changes are 397 additions and 7 deletions; the public test is 315 lines; its three actual daemon, Observer, and final-use fixture helpers are 657 lines; BUILD adds 2 lines for the existing real CLI runfile and shared fixture compilation input. The durable-owner credential fixture is already extracted into the prior owner layer and is actually used by both test families.

The generation correction and wrapper are kept with the public test because the test is the real callsite that exposed and verifies the defect. Fixture code is not a production issuer, signer, or trust creator.

## Limits

The fixture's Outcome is censored and has no useful-value label. Passing this gate proves the caller/owner integration under explicit local qualification credentials; it does not prove a live user's authorized enrollment, useful training, full tool/action capture, cross-user adoption, or FinalUse of a learned Cell.

The caller retains signed attempts in memory. Complete caller-process loss still needs the separate durable capture journal and Observer query protocol. The companion owner report records the current cross-store permission and time-window boundaries.

See [the complete owner validation and original archived logs](../native-terminal-capture-owner-20261130/README.md), [this layer's source identities](SOURCE_IDENTITY.json), and [validation summary](VALIDATION.json).
