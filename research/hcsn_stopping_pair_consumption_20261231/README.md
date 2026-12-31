# Two real stopping heads in one native owner

This stage connects the directly authored three-observation baseline and the directly authored unbounded stopping candidate to one existing durable artifact owner. It adds the explicit ordinary-worker profile `hcsn-stopping-comparison`. The actual CLI starts the configured colocated Agentd, waits for its normal readiness and Fleet promotion, loads both registered payloads, and returns an exact initial-state comparison.

## Fixed scientific contract

Both payloads use a fixed hidden binary state, conditionally IID observations correct with probability 3/4, terminal correctness reward 1, and observation cost 1/64. The objective is complete-episode return, not a changed evaluation horizon.

| Artifact | Canonical payload SHA256 | Initial value | Expected observations |
| --- | --- | --- | --- |
| Three-observation baseline | 15cd567711ca98e3df27c62dcfa4fb99bf26213e83263f4bdadab235ddcf3728 | 413/512 | 19/8 |
| Unbounded stopping candidate | e6c90bf0dae86c27b17aefe2d5bfec81a4a6d157d261094a68582b9ee3aa9fd6 | 393/448 | 39/7 |

The exact supplied-law difference is 253/3584. Each artifact retains its own complete manifest, runtime, compatibility, authoring and parameter identity. The baseline state includes its observation count: equal beliefs at different observation counts are not interchangeable.

## Actual consumption path

`hepta-infer-worker --profile hcsn-stopping-comparison --query-config ABSOLUTE_JSON --query-config-digest HEX`

The pinned query descriptor has schema `hepta.native-worker.hcsn-stopping-comparison.v1` and contains the matching `agent_id`, `spawn_generation`, pinned shared `owner` descriptor, pinned current `registry_snapshot`, and separately pinned `candidate.manifest`, `candidate.payload`, `baseline.manifest`, and `baseline.payload`. Each pin is a `path` and a `digest`. Startup and query timeouts are bounded. Existing process identity, writer lease, independent retained CURRENT floor, learning ACK frontier and Fleet controls are still required; this command does not generate them.

The candidate uses the lattice decoder. The baseline uses the clocked three-step decoder. Both accept registered Model or Parameters artifacts only with explicit DatasetIndependent provenance and no training-dataset claim. A single actor transaction removes both resident entries, revalidates CURRENT and the complete manifests at the same native clock, requires the exact same objective, and evaluates candidate state 3 and baseline state 0. The CLI offers no state or cost override.

Every successful result has `authority: deny_all`. It identifies both actual payloads, manifests and inputs. A changed CURRENT or failed comparison does not restore the removed entries; restoring disk bytes requires fresh loading. A read-only comparison does not append a Decision, Outcome, Credit or dataset event.

## Qualification

The original 190-member workspace and its unchanged manifests/locks were used with Rust 1.96.0. The scoped nextest run `7dfbb70a-73cf-4b04-b4a2-b1e7f83ba3f1` completed **80 passed, 820 skipped, across four binaries**. This is scoped coverage, not a claim that all workspace tests passed.

The actual child-process test runs a freshly source-built ordinary worker against the real colocated Agentd bootstrap and Fleet readiness transition. The immutable executable copy is SHA256 `9969001e5001c8f0de02b6e0dbb027094a642267fe99bde7edcf391e95f361b7`. It loads the 1226-byte candidate as Model and the 1230-byte baseline as Parameters, returns 253/3584, leaves the learning ledger and witness bytes unchanged, and makes no configured model-provider request. Its authority and signatures are explicitly synthetic integration-test fixtures.

Additional tests cover all eight baseline states, rejection of a different valid observation cost, refusal to consume the baseline through the old lattice family, and cache destruction after CURRENT corruption following a positive comparison. Existing lattice owner revocation, trust and rollback tests remain in the scoped run.

`just fmt`, the actual worker build, `just test`, and scoped `just fix` completed successfully. Candidate source bytes did not change after tests or fix. An unrelated clippy edit was preserved in private evidence and exactly restored. Bazel compile data was updated for the real baseline fixture and formatted; this stage did not run a new Bazel build or test.

## Remaining boundaries

This comparison executes exact Rust CPU arithmetic under the supplied observation law. It is not a HIA execution result, independent empirical evaluation, policy selection, model adoption, task effect or general RSI result. Publication is separate from selection and next-task use. Existing independently signed evaluation, actual ledger dataset, selector and final-use gates are not replaced by the mathematical comparison.

The next production step is an explicit DatasetIndependent authored-publication producer bound to the actual Generator Decision/ACK and externally signed CURRENT. It must preserve these distinctions and must not relabel direct parameter authoring as dataset training.

See [QUALIFICATION.json](QUALIFICATION.json), [SOURCE_MANIFEST.json](SOURCE_MANIFEST.json), the [baseline artifact](../hcsn_stopping_three_step_20261231/README.md), and the [first native candidate consumer](../hcsn_lattice_consumption_20261231/README.md).
