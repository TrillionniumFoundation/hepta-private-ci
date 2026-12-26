# Matrix restart recovery validation

The active Supervisor changes restore the durable Matrix retry window after exact main-process adoption and before companion orphan recovery can charge another failure. Main-process budget ownership remains in the canonical restart API. Recovered exhaustion is reflected in configured/degraded/error status, and successful orphan adoption clears a stale exhaustion error.

The tests use real persistence with the existing fake process driver: exhausted recovery, a missing orphan consuming the retained window, an active adopted companion, a release without a Matrix command, and unchanged main/peer behavior. VALIDATION.json distinguishes actual failing-before/passing-after runs from test-harness compilation failures and earlier platform validation.

The final six changed Rust files are copied exactly from the native-Linux-tested local source revision be82c19bf7eee38770e85ba033955bc7914f8a36. The local revision's complete audit history, including the test-only red revisions, is stored as an encoded Git pack. These are local audit commits rather than additional remote branches.

Decode matrix-audited-history.pack.b64 with Python's base64.b64decode after stripping its trailing newline. Require a decoded size of 41,265 bytes and SHA256 1fb0ffaeaf2215472f2742e338455f5885aa2be77a16be6d8e5011b39e3b1b66. In a repository containing baseline 95d87814eab0d4c1389a5d7e6cfa081cbeec7183, pass the decoded bytes to git index-pack --strict --stdin to recover the original commit objects without changing refs. The pack was independently decoded and strictly indexed before publication.

The earlier 95d native Linux run passed 360 tests, with two existing skips. Its macOS arm64 checks passed seven Supervisor durability and two PlannerStore disk tests. The final Matrix revision passed all 342 Supervisor/control-plane library tests on native Linux with qualification enabled. Those are separate source scopes; no final Windows or all-repository pass is claimed.
