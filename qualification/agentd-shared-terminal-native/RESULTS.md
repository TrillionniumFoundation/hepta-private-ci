# Native shared terminal owner qualification — 2026-11-30

## Result and scope

The native Agentd owner now has a tested path from the existing production intuition learning sink through signed Outcome admission, dataset freezing, separately attested Replay provenance, fixed terminal Cell training, durable artifact publication, owner-pinned loading, and read-only prediction. The same live owner also supports exact historical Decision and Outcome receipt queries after an original reply is lost and its evidence expires.

This is a component qualification using temporary real Fleet layouts, SQLite Memory stores, durable ledger/witness files, the actual artifact owner, and synthetic test credentials and observations. The native tests construct the real AgentdConfig and run the actual shared terminal owner. They send readiness notifications from the fixture; they do not start an App Server, contact an external AI provider, demonstrate real user A-to-B held-out improvement, select a production release, or execute FinalUse.

The learner remains the existing constant-state terminal-value profile. It is not a language-model SFT pipeline or evidence that a foundation model has formed.

## Ownership and source contracts

- AgentdConfig requires a configured product intuition host and the exact same Arc<IntuitionPolicyLearningSink> held by that host. Identical trust in a second writer is rejected. The runtime checks this binding again against the actual AgentdState before receiving work.
- The existing sink retains its original LedgerWriter. A short synchronous callback owns each ledger operation; no standard mutex guard is held across a Memory await. The native caller rechecks Fleet readiness and samples the existing Agentd Unix millisecond clock after obtaining the ledger lock. Artifact use samples it again immediately before the durable owner boundary. Memory grants retain their separate Unix-seconds clock.
- The typed queue accepts at most the configured 1–64 requests. A full queue reports that the request was not admitted. Dropping a response future does not retract an admitted operation. Daemon admission and generation are checked before, at relevant owner boundaries, and after work.
- Production Decision.support_digest is preserved. TrainBound requires one independently signed relation per authenticated Decision, from that Decision's original Generator identity, covering the exact frozen dataset and current Replay policy/source/consumer/workspace/scope. The full signed relation set is retained and reverified through the same current ledger at train, publication, load, and use.
- A domain-separated source-use commitment binds both the Replay use and the exact signed relation set into the durable artifact manifest lineage. Another valid signature set for the same fitted bytes does not silently inherit that manifest.
- The legacy direct-support training method keeps its prior equality rule. The new typed relation does not weaken it.
- Published loading pins the original storage binding and authenticated artifact trust. Source, relation, ledger, or CURRENT failures close a loaded cache. Restoring an old clock value or an old file does not reopen that cache.
- A historical receipt reports a past durable fact. It does not renew a signature, grant Replay permission, create a usable model handle, select a release, or authorize an effect.

## Historical reply recovery

The artifact owner reconciliation from the preceding patch remains read-only and returns an existing exact ACK when current source or relation checks fail after a lost reply.

The ledger layer adds historical_decision_receipt and historical_outcome_receipt. Each matches the original predecessor, canonical request, original complete signed-evidence commitment, and stored event, then validates the real independently retained witness. It uses the existing canonical pure prepare path and never applies an append or advances a witness. Candidate permutations retain the ledger's established canonical identity semantics.

HistoricalAppendStateV1 distinguishes WitnessAcknowledged from LedgerCommittedUnacknowledged. A poisoned witness is unreadable until the existing owner lifecycle recovers it; this query does not repair or promote it. Unknown records return None; conflicting identities fail. The native HistoricalDecision and HistoricalOutcome requests preserve these distinctions.

## Native composition

The authorized embedding supplies the already configured product host, its retained learning sink, current Replay consumer configuration, and the real artifact owner:

~~~rust
let (bootstrap, handle) = SharedTerminalRuntimeBootstrapV1::new(
    identity.agent_id.clone(),
    identity.spawn_generation,
    replay_host,
    Arc::clone(&existing_intuition_sink),
    artifact_owner,
    queue_capacity,
)?;

let config = config
    .with_intuition_policy_host(existing_product_host)?
    .with_shared_terminal_runtime(bootstrap)?;
~~~

The normal Agentd runtime consumes the bootstrap once and supervises the required shared-terminal-owner task. The retained handle accepts typed requests; it is not a new public network protocol. Signatures, source grants, and opened artifact files come from the existing authorized composition. No signer or trust root is generated by the product implementation.

The ordinary environment-only CLI does not infer this owner composition or synthesize authority. Deploying a real capture/provider caller still requires its externally supplied trusted Generator/Observer/Evaluator evidence and Replay grant.

## Executed gates

All commands used the actual complete canonical Cargo workspace, with the original workspace membership and lockfile. This stage did not use the earlier reduced Agentd facade.

| Gate | Result | Evidence basename |
| --- | --- | --- |
| Full native library check | Passed | native-check-v2 |
| Real owner / signed relation / production intuition regressions | 14 executions passed, 1 existing profile test ignored | native-integration-v1 |
| Native owner lifecycle and complete fixed-terminal flow | 7 selected tests passed; 219 other unit tests excluded by the name filter | native-unit-v2 |
| Native flow plus lost-response historical reconciliation after real expiry | 8 selected tests passed; 219 other unit tests excluded by the name filter | native-history-v1 |
| Scoped Agentd Clippy fix | Passed; all 23 stage source files unchanged | native-fix-v1 |
| Final formatter, explicit canonical base | Passed; all 23 stage source files unchanged; diff check passed | native-final-fmt-base |

The 14 integration executions comprise 12 distinct tests because the pre-existing commit-boundary target includes two product-host tests also executed in their own target. No new test was ignored. The existing ignored terminal profile is an explicit local history/concurrency measurement.

The first native unit run exposed an incorrect fixture assumption: Fleet lifecycle generations increment across transitions, while spawn_generation identifies the process launch. That fixture was corrected to read the actual current control generation. The production fence was unchanged. The complete corrected native selection then passed.

The historical ledger implementation also passed its independent full library gate: 129 passed and one existing ignored test. Its final production bytes were imported unchanged and compiled/exercised by the native gate above.

Commands:

~~~text
cargo check -p codex-hepta-agentd --lib --locked --offline

just test -p codex-hepta-agentd \
  --test decision_replay_binding \
  --test terminal_cell_owner \
  --test intuition_policy_product_v3 \
  --test intuition_policy_commit_boundary \
  --locked --offline

just test -p codex-hepta-agentd --lib shared_terminal_runtime_tests --locked --offline
just fix -p codex-hepta-agentd --locked --offline
just fmt
just fmt --base a679b4e66d102b004f54533893b50f3fa1d55a00
~~~

Environment: Rust 1.96.0 (ac68faa20), Cargo 1.96.0 (30a34c682), just 1.58.0, cargo-nextest 0.9.103; Linux x86-64; two build jobs, a 20 GiB job memory limit, incremental compilation disabled, and debug information disabled for dev/test builds. These shared-host runs establish functional behavior, not a latency SLO.

Cargo.lock SHA-256 remained ee145e508a3f27d8cb39ef903365c751a5ffbf95e971aac0e37210dfbe371219. Registry archives were checked against the lockfile. The matching local V8 150.4.0 sandbox archive and bindings were copied read-only into the private build area and hash-pinned.

## Source identity

The canonical starting point was a679b4e66d102b004f54533893b50f3fa1d55a00, the durable bridge PR stacked on the ACK fix and main ba8f68bf75d2cefd8238a6af7fac6f626796b0e7. The initially sparse checkout lacked the compile-time docs/modules/MODULES.json input; the same canonical commit's docs were materialized, with the Git blob checked, before the successful full library gate. No Rust source was altered to bypass that failure.

The final tested native and historical integration is preserved in local checkpoint a5a844ec892cd5ca46e3164feeb5a3e09f4c442e (tree 091c7ede03633026106dbc7fdcf754b5b36acb3f). The scoped Clippy command left every stage source byte unchanged. It proposed two unrelated pre-existing cleanups in cell_split_owner_tests.rs and cognitive_context.rs; these were saved in native-fix-v1.patch and excluded from this change by restoring their exact checkpoint bytes.

Every gate records the exact command, working directory, tool environment, source SHA-256 map, start/end time, process exit status, log digest, and whether the source bytes changed during the run. Immutable local Git checkpoints preserve the earlier tested stages. The default final formatter saw no uncommitted Rust files because the tested source had already been committed. A second formatter invocation used the explicit canonical base to include all committed stage changes; it passed with zero byte changes. Both invocation logs are retained. The final handoff records these results separately; tests are not silently attributed to different source bytes.

## Remaining boundaries

The test evidence does not supply an external user's training consent or an operational Observer. It does not establish cross-user statistical independence, hidden holdout performance, global Neural Circuit scheduling, consensus rewards, or a proof of useful computation for a general model.

Training-code, runtime, device, schema, and normalization manifest pins remain caller-managed assertions. The signed source relation proves who attested the relation, not the semantic truth of that attestation.

Model and candidate handles are process-local. Durable artifact files and historical receipts survive owner recovery, but this stage does not add a fully serialized cold-process learner reconstruction protocol.

All model outputs remain DENY_ALL. Production selection, adoption, paid service accounting, and FinalUse remain separate owners and gates.

## Lossless log archive

The original nine raw logs are now stored in `native-raw-logs.tar.gz` to preserve compiler output without treating it as editable prose. `native-raw-log-index.json` maps each original path to its archive member and records its exact original Git blob, SHA-256 and byte count. Every extracted member was compared byte for byte with commit `f01e71275f83d212a88b37a416850e1d41435db0`. Existing result records and their digests are unchanged.

Extract the archive with `tar -xzf native-raw-logs.tar.gz` from this directory. The original plain logs remain in that historical commit.

The original strict Bazel Clippy failure and the subsequent owner-resident model correction are documented separately in [the owner correction report](../agentd-native-owner-model/RESULTS.md). Earlier scoped checks are not a claim that the failing strict gate had passed.
