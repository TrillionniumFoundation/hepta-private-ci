# Staged canonical owner inputs: scope and acceptance

Base: `bd2442cc15755eb5c79178181706693a638e3a9d`, the final head of the dependency/numerical repair branch before this work. The entire `codex-rs` subtree was reconstructed and checked against its exact 10,472 Git blobs. A copied Rog workspace had 371 differences; these were replaced with exact base blobs, and three extra copied files were removed. Other active checkouts and their compute caches were not modified.

## Concrete defect

The preloaded invocation requires a `SparseTick.ndu_digest` before the actual NDU evaluation, and an evaluation candidate and signed context-use evidence before intuition selection and context compilation. `sparse_tick` also returns a real checkpoint which the old owner port discards. An offline fixture can predict these identities by running the same algorithms in advance; that is not an adequate dynamic product construction API.

## Change

The original V1 path remains explicit. A new staged invocation provides the initial objective, utility, prompt, frozen policy, and context requests, plus a trusted owner builder. Ordinary `ObjectiveStart` dispatch now calls the provider's `build_plan`; the default delegates to the original `build`. `RegisteredSoftwareInvocationProviderV1::new_staged` allows its actual model prediction and recovery path to use the new construction mode.

The neural builder is called only after `evaluate_candidates_with_policy` returns its actual `NduEvaluationReceiptV2`. The evaluator builder is called only after the real intuition receipt selects a candidate and the real context compiler returns a context receipt. The original live prediction is retained by immutable internal shared ownership and lent to the late evaluator; no `Clone` capability was added to the producer observation type. Signatures and host trust still pass through the existing independent or bounded-purpose evaluators.

Complete sparse computation state stays private to the worker. Only a Ready outcome, after canonical and runner final currentness checks, can return an envelope-bound read-only state containing the actual configuration, tick, signal receipt, and checkpoint. This output carries no publication/adoption authority. Error, abstention, slow path, timeout, and currentness failure do not return partial state.

## Acceptance probes

- Change utility support after fixture construction: the neural builder must see the new complete NDU receipt, derive numerical drive from its actual evaluated candidates, and produce a matching checkpoint.
- Supply an unusable preloaded evaluation candidate and change context: the staged evaluator must consume actual selection and compiled context, and the real signed evaluator must admit them before Ready.
- Reject foreign neural predecessors, builder errors, and signatures bound to the wrong candidate, context, or run.
- Do not call the evaluator on abstention or slow path.
- Hold the late evaluator across the overall timeout: no prepared state escapes, and the blocking worker keeps its semaphore permit until it actually finishes.
- Rotate a prior owner's generation while the evaluator waits: the final currentness fence rejects the partial computation.
- Exercise the bounded provider dispatch with a provider whose legacy `build` panics and whose `build_plan` returns a staged plan; validate and prepare it against the same durable generation/fence path used by ordinary RunStart.

These are real Rust owner-kernel and cryptographic protocol tests using test signing keys. They are not model measurements, evidence of learning improvement, a daemon boot, or proof that a production owner composer is already configured.

## Explicit remaining boundaries

1. The frozen policy request is still constructed before decision. This patch does not introduce a dynamic sparse-checkpoint-to-policy update or alter policy source/capture timing.
2. Checkpoint publication remains an external authoritative neuron-owner operation. `AgentdNeuronOwner` and `SparseJournal` already exist; construction of that owner is not proof that a daemon has activated it. Its inference contract requires a real `InferenceControlModelPort` feature receipt. A future bridge must preserve its model-adapter validation, witness, current frontier, and prepare/commit authority instead of writing these prepared raw drive vectors or checkpoints directly into its journal. No automatic durable checkpoint adoption or daemon neuron-journal startup was added here.
3. Host-owned Rust builders are trusted code. The API supplies no ledger, dispatch, or checkpoint writer, but cannot sandbox a malicious implementation that captures unrelated capabilities. Builders must obey the read-only construction/evidence contract; timeout does not terminate an already-running blocking callback.
4. The existing Agentd independent evaluator accepts signed public V2 bundles without requiring the sealed ProductRunner qualification receipt. This patch preserves that evidence strength and does not equate a valid signature with measured estimator/cohort provenance.
5. A later sealed-receipt bridge must first rely on complete receipt-integrity protection, revalidate current signatures, and bind the qualification publication and full decision to this run/context/iteration. The current selected candidate is an action/proposal ID, not automatically a policy/artifact ID. Subject kind and payload identity must be frozen before qualification; copying a StableId string cannot establish that equivalence. No silent fallback to legacy signed-bundle consumption is acceptable in that stronger mode.

## Validation provenance

The first implementation manifest and full test stdout/stderr are retained under the isolated Rog `staged-inputs-v1` directory. The command is the repository's actual `just test -p codex-hepta-agentd --lib -E 'test(intelligence_product::)' --test-threads 2`, with Rust 1.96.0, two build jobs, an isolated Cargo home/target/TMPDIR, and offline dependency resolution. The first attempt passed 19 of 19 selected tests (8 new staged tests and 11 existing tests); 302 unrelated library tests were filtered out. The complete real crate and dependencies compiled in 6m31s, the selected tests took 2.227s, and the command exited 0 after 394.203s. This is not a full 321-test run. The as-tested 13-file manifest SHA256 is `2311525efdc08d1c2afa6dca21ab1870dfefc44e46c5d44c0438a92c60e04c2f`. Formatting follows the successful necessary behavioral validation; no behavior tests are repeated merely for formatting.

## Review stages

1. Typed staged inputs and read-only prepared computation, shared ingress validation, and the compatibility-default provider method. This is the smallest coherent API stage; original providers remain valid.
2. Real owner-port dispatch, purpose-specific late evidence validation, final-fence state binding, ordinary RunStart dispatch, and the registered software provider's staged constructor.
3. Dedicated regression and integration test modules, with execution receipts and exact source manifests.

These stages separate the review; only the complete final behavioral implementation was executed by the 19-test gate. No claim is made that each intermediate review commit was separately built or tested. The test helper and test modules are separate from production code and explicitly use protocol fixtures, not model outcomes.

## Final housekeeping and evidence

The repository-required project-scoped just fix -p codex-hepta-agentd exited 0 in 207.269 seconds; warnings remain. It suggested two unrelated existing-source changes, which are preserved in the evidence archive and restored to the exact base. The final 13-file patch contains only the intended behavior plus Rustdoc and mechanical formatting changes. Actual just fmt exited 0 in 0.265 seconds. The archive preserves the exact executed source, full original test/Clippy/formatter command records and logs, and the executed-to-final diff. Both preparation failures are recorded in VALIDATION.json. No behavior tests were repeated after fix or format.

See source_manifest.json for final code identities, VALIDATION.json for scope and counts, and evidence.tar.gz for the original records. The archive contains no executable installer; inspect it before extracting and use a dedicated directory.
