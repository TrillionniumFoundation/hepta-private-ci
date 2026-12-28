# Selected policy resident preservation

The original G3 snapshot is retained at bb0a2c9886163699dd1306751889ec2187db980e. This follow-up repairs the availability bug independently identified in the selected-policy adoption path.

## Actual counterexample

After an actual local canonical/native training and policy adoption, an additional AdoptPolicy request used the original stale revision and the untrained abstain action. On the unmodified production implementation, the request returned UnsupportedCell and removed the outer resident handle. The next covered read returned model is not resident. Two actual test attempts recorded that behavior while the selected revision and journal bytes stayed unchanged. The first regression compile failure is also preserved.

## Narrow repair and validation

Only the precise unsupported-cell payload error restores the outer resident, after the original source, dataset, ledger and registry checks. The result becomes typed UncoveredCell. The same integration then performs the next covered read, which returns the already learned Q32 value 4294967296. Original host identity, handoff bindings, model generation, policy revision, qualification, ledger and witness bytes remain unchanged by the invalid probe.

An independent control revokes the actual Replay grant. That request is rejected by the source check and the subsequent covered read reports model is not resident. This verifies that source invalidation still discards the handle.

The final Agentd gate passed 338 tests and skipped 6 existing opt-in or subprocess-entry tests. The receipt lists each skip and reason. Scoped fix and standard fmt both completed; no Rust tests ran after that formatting phase. The exact tested and formatted Agentd trees, original failure, new CLI build identity, JUnit, every phase's full stdout/stderr, and post-test style patch are bound by SHA-256.

## Claim boundary

The fixture uses a local mock Responses provider and explicit synthetic qualification with DENY_ALL authority. This repair does not close ordinary production provider configuration, governed positive parameter adoption, independently measured user utility or durable selected-policy recovery. See FINAL_RECEIPT.json and artifact-bindings.jsonl for the complete evidence.
