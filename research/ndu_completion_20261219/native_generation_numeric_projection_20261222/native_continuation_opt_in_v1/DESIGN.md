# Native complete-continuation opt-in: source-only candidate

## Outcome and exact parent

This candidate connects the already integrated complete-payoff constructor to both existing Native generation loops. It adds no new executor, numeric provider, evaluator, grant, dispatch token or completion validator. It has not been compiled or run.

The exact patch parent is `b0ead07a5b12353935b4915f07644c05b5d2e014`. All six replaced files were independently fetched in full at that ref and are byte-identical to the corresponding files at `7620b5287dd426978898feab13b74b7f134d7934`. All three new destinations returned an actual Git 404 at the patch parent. SOURCE_MAP.json gives every original/new blob, full byte count and SHA256.

The original constructor `start_generation_continuation_v1` is already present at that parent. This patch does not duplicate or change it. Its admitted-model digest comes from the original session's full finite-model projection.

## The missing edge and the implemented edge

Previously both `run_generation_inner` and `run_generation_exact_inner` unconditionally constructed `GenerationExecutionSessionV1::new(config, profile.model())`. The complete continuation API was therefore available in the NDU crate but was not consumed by these actual Native loops.

Two explicit library methods now accept `NativeGenerationContinuationV1`:

- `AppServerModelDriver::run_generation_with_continuation`.
- `AppServerModelDriver::run_generation_exact_candidate_with_continuation`.

The input contains an independently selected `expected_scope` and a complete `GenerationContinuationPayoffsV1`. It is consumed once before the first plan/begin. The wrapper verifies that the declared physical-profile digest is the actual selected Native profile digest. The existing NDU constructor then validates task, initial observation, utility, all nonzero scope identities, full state/action slot counts, legal Emit positions and finite payoff ranges before constructing the original session.

The transition probabilities/support, state order, action indices, modeled cost units, budget, horizon and utility kind remain those of the original profile. Only terminal utility g and refinement utility charge c can change. Both loops retain that same session for every later plan/begin/observe call. There is no operation that replaces g/c after an action.

Missing current-input provider remains an error. Both new methods use the same borrowed binding session, original policy check and timeout as the existing with-provider methods.

## Exact objective and indispensable supplied information

For the expected-value profile the original finite recursion is
V(s,r,b) = max of legal Emit g(s), and legal Refine [-c(s,a) + sum p(s'|s,a) V(s',r-1,b-k(s,a))].
The original solver also requires a feasible completion on each positive-support successor. For an entropic profile its continuation term is the original risk-averse certainty equivalent
-log(sum p exp(-eta V))/eta; eta and the utility kind come from the selected profile. This candidate never forces eta=5 or converts a current Q24 head score into complete future g/c.

The host must supply:

1. A fixed ordered structural Native profile, including transition law and all physical-caller semantics.
2. The full terminal vector with None exactly at illegal Emit slots, and every ordered refinement charge.
3. The expected objective, utility-unit, physical-profile, value-producer, task and initial-observation identities, with the utility kind/eta.
4. The existing current-input/Cell provider and NDU policy for every actual effect.

The initial observation in these original Native loops is the task digest. Later observations remain hashes of successful actual output bytes. The JSON field mask is only the existing structural output projection. It is not certified as a sufficient state for a stochastic control problem, nor is the declared transition law calibrated here.

The per-step Q24 consequence model still supplies registered utility/resource numbers to the original NDU feasibility evaluator. That numerical admission objective and the finite DP's declared scalar utility are separate contracts. Binding both to one request does not prove that their units, learned predictions or objectives coincide. A deployment must supply that semantic relationship explicitly; there is no automatic scalarization or future-model producer in this patch.

## Model identity through the actual effect

The original constructor returns a private `GenerationContinuationReceiptV1`. The loops retain that returned receipt; they never accept an externally supplied realized-model digest.

For the opt-in path each private query contains:

- the complete original query, including principal/generation/model, task, prompt, previous actual output, current DP snapshot, selected action and full current action catalog;
- the complete continuation scope, utility bits, initial snapshot and slot counts;
- the actual admitted-model digest from the original session.

The model digest covers all g/c slots, including unvisited slots. Changing an unvisited payoff changes this query even when the selected action and value are unchanged. A receipt from another session/profile/task cannot attach. A second attachment is rejected.

The existing projection consumes these exact complete bytes; its separate canonical stem-source digest remains separate. The existing NDU objective hashes the complete query digest, current Cell observation and actual use binding. The existing gate therefore binds the model through Admission, native reservation payload, claimed dispatch, fresh FinalUse evaluation and the same-revision original journal record. The complete query bytes and digest are already saved in that FinalUse evidence. No new journal schema or authority field is required.

For V2, local Emit still runs the existing LocalSeal binding. Its original decision digest is combined with the actual local binding digest, which now includes the same continuation query. It still seals exactly the previous successful native output. No decoder/model dispatch is added for Emit.

## Default behavior and existing limits

No-argument/default and existing with-provider methods pass None. The same original Session::new receives the same profile model. `with_continuation(None)` returns the query without parsing or reserializing it. Existing prompt bytes, profile digests, query bytes, stable request namespace, output schema and owner behavior are retained.

No source outside the nine explicit targets is modified. The original effect claim/enter/abort order, cancellation handling, failed-action modeled charges, actual-output validation and completion evidence remain intact. Changed input cannot manufacture an authority token or turn a forecast into observed completion.

The original finite-model caps and query 128 KiB cap are unchanged. The existing numeric encoder's 65,536-byte/fixed-shape caps also remain. The opt-in envelope adds bounded identity bytes; an insufficient selected encoder shape rejects rather than truncating or silently expanding a grant. There is one original solver call per successfully started run, not one per step, and no new model call for a FinalUse recheck.

## Six meaningful new cases

Four unit cases check actual original DP/begin behavior, profile/task/observation and complete-slot rejection, unchanged default query bytes, an unvisited payoff changing the digest despite an unchanged decision, and cross-session/double-attachment rejection.

Two integration cases call the actual Native library loops using the concrete `NativeProjectionStepProviderV1<NumericCellPort>`, the original Q24 stem/heads, original Cell journals and the existing local SSE App Server facilities. Test instrumentation logs the real provider's returned result; it does not fabricate a receipt.

The fixed new payoff table selects Refine 0 at modeled value F64(0.8-0.1), instead of the original profile's Refine 1. V1 must produce two native sends and completion. V2 must produce exactly one native send, then a local observed-candidate seal. Both reject an incomplete table before the provider or journal changes. They check actual saved FinalUse query/model identities, actual output association, Cell revision progression and cold journal readback. V2 independently reconstructs the local decision binding from its actual logged local result.

These are fixed test models and local-server outputs, not deployed weights or multimodal semantic validation. TEST_PLAN.json gives six exact names and requires nonempty exact-name selection. Existing qualifications do not cover them.

## Publication and execution status

- Production group: 17 hunks, +199/-8, including the new 74-line helper.
- Test group: 4 hunks, +398/-0, including two new test files.
- Both groups contain fewer than 500 changed lines.
- All six old-file patches were reconstructed forward and backward without fuzz. New-file patch payloads equal the supplied full UTF8 sources.
- Immutable blob creation/full readback only. No host filesystem access, H dispatch, Cargo, AST/import, model invocation, branch/commit/ref mutation or execution result is asserted.

Root must review and integrate the exact parent deltas, then compile the real crate and list/run the six named cases through the existing execution owner. Actual outcomes remain null. A real registered complete-future-value producer and its state/law calibration remain deployment obligations after this source interface is connected.
