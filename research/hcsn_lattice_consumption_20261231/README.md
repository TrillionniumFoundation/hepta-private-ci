# Actual lattice parameters through the ordinary worker

This change connects the directly authored stopping head to the existing durable Model/Parameters artifact owner and to an explicit ordinary `hepta-infer-worker` profile. The numerical backend is Rust exact integer arithmetic. It does not claim an HIA image identity.

## Artifact and domain

The original artifact is [HEAD.json](../hcsn_lattice_stopping_20261231/HEAD.json), 1,226 bytes, SHA256 `e6c90bf0dae86c27b17aefe2d5bfec81a4a6d157d261094a68582b9ee3aa9fd6`. Its directly authored finite-state policy assumes a fixed hidden binary state, independent observations correct with probability 3/4, zero transition hazard, unit terminal classification utility, and observation cost 1/64.

The consumer binds the complete registered V2 manifest, exact HEAD bytes, authoring code and theory digests, objective, belief domain, normalization, runtime and CPU device profile. It accepts only `Model` or `Parameters` with `DatasetIndependent` provenance and no source datasets. The metadata field named `training_code_digest` holds the actual authoring-code digest; no BP or dataset-training receipt is produced.

The query input is an explicit index into the artifact's nine declared belief states. It returns the artifact's rational value, action, expected observation count, success probability and state transitions. Unsupported states fail closed. The pure transition helper does not attest that an observation actually occurred. Model time counts observations; `validated_at_ms` is the owner's authority clock.

## Actual caller

```text
hepta-infer-worker --profile hcsn-lattice-query
  --query-config /absolute/query.json
  --query-config-digest <SHA256>
  --state 3
```

The strict query descriptor uses schema `hepta.native-worker.hcsn-lattice-query.v1`; it contains `agent_id`, `spawn_generation`, four pinned files (`owner`, `manifest`, `registry_snapshot`, `payload`), and bounded `startup_timeout_ms` and `query_timeout_ms`. Each file descriptor contains an exact canonical absolute `path` and nonzero `digest`. Inputs are size bounded, opened without following symlinks, and must be unaliased regular files.

The profile loads the existing shared process descriptor, restores the durable owners, starts actual Agentd, waits for its actor activation and real health/Fleet promotion, then sends `LoadLattice` and `PredictLattice` to the same actor. It is an explicit colocated process profile; it does not add a remote query RPC to an already running separate daemon.

The learning store must already have an independently retained acknowledged frontier. Zero/zero is not a valid `Acknowledged` recovery anchor. A read-only lattice query creates no genesis, Decision, Outcome or new learning receipt.

## Lifecycle and authority

The existing actor owns the decoded state and enforces its shared resident-model capacity. Handles cannot cross actors. Each query rechecks readiness, Fleet generation, the current artifact view, original trust/lease and the complete manifest. A failed use destroys the resident state; restoring old files cannot revive the stale handle. A new explicit load is required.

The artifact host freezes trust and lease for its lifetime. Scheduled signer revocation is checked on use; changing trust requires a newly constructed owner. This implementation does not invent a hot-reload trust authority. The returned authority posture is `deny_all`.

## Executed qualification

The original 190-member workspace retained its Cargo manifests and locks. The scoped command was:

```text
just test -p codex-hepta-neuron -p codex-hepta-agentd
  -p codex-hepta-infer-worker-host --lib --bin hepta-infer-worker
  --offline --locked --test-threads=1
  -E 'test(lattice) | test(pen_) | test(shared_terminal_runtime_tests) | test(cli::tests)'
```

Rust 1.96.0 and the repository's nextest recipe ran **71 tests: 71 passed, 821 skipped, across four binaries**. This is selected package coverage, not all-workspace coverage. `just fmt` and scoped `just fix` for the three packages and their relevant binaries completed successfully. No Cargo dependency changed. Bazel fixture/runfile declarations were updated and buildifier passed; this stage did not execute a Bazel build or test.

The successful ordinary-worker process test used a separately copied, source-built executable so nextest could not replace the binary under test. It started the real daemon, required actual Fleet promotion, loaded the canonical HEAD and returned state 3 with action 2, value 1965/2240 and expected steps 195/35. Its provider received no requests and the pre-existing learning ledger/witness bytes remained unchanged. Test authority and the prerequisite acknowledged Decision were explicitly synthetic fixtures; this is not a production signing or outcome claim.

Additional executed tests covered both Model and Parameters in the live actor, all nine exact states, full-profile substitutions, malformed/cross-owner inputs, scheduled head/writer signer revocation after a positive query, signed-CURRENT corruption, changed-owner trust, clock rollback and permanent cache invalidation. The ordinary CLI process test used Model; Parameters was qualified through the actual actor.

The first compilation caught a missing reply match arm. A prior process test rejected its invalid zero/zero acknowledged fixture. A later formatter attempt exposed a missing original buildifier manifest, and an executable guard detected nextest's replacement of a mutable target binary. Those failures remain in the private qualification archive. No recovery rule was relaxed. After the passing run, clippy only collapsed one test fixture's nested condition into an equivalent let-chain; final formatting completed. Production source remained byte-identical to the passing run. [SOURCE_MANIFEST.json](SOURCE_MANIFEST.json) records final source digests.

## Remaining production boundary

Publication, proposal acceptance, materialization, parameter consumption, active Cell adoption, independent task outcome and RSI gain are different states. This change closes actual read-only consumption for this fixed head. It is not a general foundation model, a multimodal agent, device control, or a measured RSI improvement.

The next producer step still needs an explicit task/episode and unchanged cost identity, independently supplied outcome/evaluation, original compatible Cell owner evidence, process-bootstrap parameter-proposal resources, and an ordinary authorized caller. The existing private Agentd learning-producer submission façade still lacks that ordinary caller. Neither loading this head nor its mathematical proof supplies those missing authorities or outcomes.
