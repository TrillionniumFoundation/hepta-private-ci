# Reconstructed capture → authenticated learning → FinalUse source map

## Provenance and reconstruction limit

This report reconstructs the completed capture inspection from retained conversation evidence after the local execution environment became unavailable. It is **not the original report's bytes** and does not claim to reproduce the complete original 70-file manifest.

The original inspection was pinned to hepta-private-ci commit 5a56dcd08da438ee17a79e60ba2001e04d3f7db6. Before the outage, all 70 retained files were checked against that commit's Git tree. The original report was 15,474 bytes, SHA-256 e491faa1e168ff3fa9c75496b189d1d6e543bab1b4e60ac19d970fc87b13f5ce. Its complete manifest was 23,742 bytes, SHA-256 319ab18ac8962eb100f037a342877ddf946fcdb3ee928db6cff2e8ca6629acf4. Those original checksums are historical identifiers; their bytes were not available to reread at reconstruction time.

A separate reconstruction manifest preserves 35 complete source SHA-256 values and three SDK Git blob IDs that were visible in the retained evidence. The ROG native checkout was independently observed at a679b4e66d102b004f54533893b50f3fa1d55a00. Its object store did not contain the old 5a56 commit. Reads used GIT_NO_LAZY_FETCH=1 and protocol.allow=never; no implicit fetch was permitted. The reconstruction process copies current Git-object bytes into the historical-source folder only where they exactly match a retained old SHA-256. A changed current file is recorded as changed, not silently substituted for the original.

Consequently, this is an exact historical source map plus a separately recorded partial recovery of its evidence. It is not a new full audit of the current main branch.

## What exists, and what is still disconnected

Several real components exist: typed Codex protocol streaming; actual native provider execution and terminal reconciliation; durable local lifecycle records; tool governance receipts; authenticated production Decisions; purpose-specific Memory Replay grants; a source-revalidating terminal-cell trainer; and durable artifact publication.

These components did not form a continuous external-agent capture and learning product at the inspected commit. Four distinctions determine where a valid implementation can connect them:

1. A turn-start FinalUse grant authorizes an exact execution effect. It does not grant training access, establish independent useful outcome, or adopt a learned model.
2. A production Decision's support commitment and a Memory source-support commitment bind different objects. One cannot replace the other without destroying the original signed identity.
3. H7 qualification deliberately accepts exactly start and terminal observations. It actively rejects Feedback and is not a partially enabled production training ledger.
4. Physical completion from the same controller is not an independently observed useful outcome. The production learning writer authenticates Observer evidence and checks separation from the original Generator.

The SDK notification race found during the inspection was fixed in a separate patch. Its final original-module plus regression qualification had 39 passing tests. Those protocol fixtures establish notification order, failure cleanup, and ownership behavior; they are not external user activity or training evidence.

## Concrete source paths

Paths below are relative to the repository. Prefix codex-rs/ is omitted in rows after the SDK.

| Stage | Existing entry | Actual capability | Remaining boundary |
|---|---|---|---|
| Python SDK | sdk/python/src/openai_codex/client.py, async_client.py, _message_router.py, _run.py | Launches and controls Codex App Server and streams typed turn/item notifications. The convenience run result raises on failed turns. | No Hepta training consent, source policy, learning signer, durable ingestion cursor, or learning-owner caller. Capture must preserve typed failures rather than only successful final text. |
| HMI | hepta-codex-adapter/src/hmi_events.rs | Exact active thread/turn text and terminal projection; lag/disconnect closes unknown. | Presentation is not full tool trajectory capture or guaranteed reconnect replay. |
| Real native execution | hepta-infer-worker-host/src/bin/hepta-infer-worker.rs → native_app_server.rs::AppServerModelDriver | CLI requires an explicit native profile and independent Unix FinalUse authority. Uses actual Agentd/App Server, bounded execution, durable request identity, same-operation reconciliation. | Does not append authenticated learning Decision/Outcome records or create Replay access for provider transcripts. |
| Physical terminal | native_app_server.rs::observe_event → hepta-codex-adapter::adapt_observed_event | Opaque observed events bind request, thread, turn, connection, App Server version and home. Succeeded, failed, interrupted and unknown remain distinct; cumulative output tokens cannot regress. | Provider termination does not prove usefulness, correctness, independent reward or permission to train. |
| Effect authority | final_use_authorizer.rs::UnixFinalUseAuthorizer::claim_exact | Asks an independently operated Unix endpoint for the exact runtime.codex.turn_start grant, synchronizes revocation and verifies/consumes it. Worker owns no issuer key. | Returns SignedFinalUseGrant, not SignedLearningEvidenceV1. This verifier cannot be reinterpreted as a Generator or Observer. |
| Actual Core tools | core/src/tools/lifecycle.rs; ext/extension-api/src/contributors/tool_lifecycle.rs | Actual callbacks distinguish completed with success marker, blocked, failed with handler-executed flag, aborted and indeterminate. Start has finalized arguments; finish has status, not result body. | SFT requires an authorized result-content source too. Some aborts have no matching start; missing evidence cannot be called a complete successful trace. |
| Tool governance | ext/hepta-governance/src/install.rs → GovernanceState::terminal | Checks actual attempt ownership, admitted action, exact tool identity and durable receipt. Replay cannot finish the original attempt. | Product install is shadow by default pending its gate. Governance facts do not convey training consent or an independent reward value. |
| Durable H7 lifecycle | hepta-agentd/src/qualification_writer.rs → ext/hepta-memory/src/local_turn_writer.rs → hepta-memory/src/h7_trajectory_store.rs | Qualified host uses actual Core durable client/turn identity, generation, lease and compact fence. SQLite chain and terminal recovery are real and idempotent. | Qualification-only start/terminal shape; no complete tools/content, production caller, external effects, training grant or independent Observer. |
| Retrieval assignments | hepta-agentd/src/cognitive_context.rs → cognitive_retrieval_learning.rs | Configured concrete LedgerWriter sink records retrieval assignment evidence. | This is not complete teacher capture or generic signed terminal feedback. |
| Actual policy Decision | intelligence_ingress.rs → intuition_policy_serving.rs → intuition_policy_service.rs → intuition_policy.rs::commit_v3 | Trusted invocation provider supplies authenticated policy/scoring/assignment and an exact Decision signature. Candidate completeness and actual propensity are retained; unique writer validates signature and durable append. | Existing IntuitionPolicyLearningSink owns the writer. A second actor must share that exact owner; reopening or duplicating the ledger is invalid. |
| Production learning ledger | hepta-learning-ledger/src/production.rs::append_decision/append_outcome | Generator/Observer roles, objective, payload, identity, windows, completeness and independence checked. Durable writer advances separately retained witness before ACK. | Actual provider terminal alone supplies neither signed schema; exit status cannot manufacture reward, finality or completeness. |
| Source permission | hepta-memory/src/shared_experience.rs | Local owner grants exact verified source revision to exact consumer/workspace and Recall or scoped Replay. Read checks policy and Memory together; revoke appends a successor. | Private use receipt is a snapshot, not permanent authority. Recall is not Replay. No automatic grant issuer for arbitrary SDK transcripts was observed. |
| Terminal-cell training | hepta-agentd/src/shared_terminal_cell.rs::AgentdSharedReplayHostV1::train | Real source read, frozen actual dataset, exact Decision/source support equality, existing tabular fitter, post-fit revalidation. | At 5a56 its construction/calls were integration tests. The profile is a bounded constant-state terminal-value cell, not text SFT or a foundation model. |
| Durable publication | Follow-on shared_terminal_publication.rs bridge | Exact payload/dataset/manifest lineage, actual artifact owner, externally signed current head, first-load storage/trust pinning, current source/registry checks and historical ACK recovery. | Publication and DENY_ALL numeric prediction do not constitute independent adoption, effect FinalUse or Chain reward. Native daemon integration is a separate stage. |

The actual source is richer than “no capture exists.” The precise missing composition is complete authorized trajectory → authenticated causal data → the same learning owner → same-candidate evaluation/adoption → independent useful use.

## Why the two support digests cannot simply be equated

The real policy path's production_decision_from_authenticated computes Decision support from:

- host policy binding;
- authenticated intuition decision;
- policy decision receipt;
- candidate completeness receipt.

Its signed Decision also carries original run snapshot, objective, policy, complete candidate IDs including the explicit abstain candidate, selected candidate and selected propensity.

SharedExperienceUseV1::source_support_digest instead commits to:

- actual Memory owner;
- stable Memory identity;
- exact Memory revision;
- exact content hash.

Replay policy identity separately binds that source to consumer Agent, consumer workspace, Replay purpose, parameter scope and artifact consumer. Policy revision is a live dependency.

Therefore a genuine intuition Decision normally does not have a support hash equal to a Memory support hash. Replacing the first field to force equality would invalidate its existing Generator signature and discard the causal policy commitment. The relation must be explicit and independently checked while retaining both original values.

## Implemented next relation boundary

A separate implementation now exists in shared_terminal_source_binding.rs with integration tests in decision_replay_binding.rs. It was built in an isolated ROG directory using actual Memory and LedgerWriter dependencies and a generated Agentd facade. The six focused tests passed with zero skipped. This result excludes the complete daemon; the native-owner agent is responsible for full runtime integration.

The typed DecisionReplayBindingV1 preserves:

- exact frozen dataset digest;
- original authenticated Decision record ID, event digest and support digest;
- source owner, policy ID/revision and source support digest;
- actual consumer Agent/workspace;
- Replay parameter scope and artifact consumer.

The Generator supplies SignedLearningEvidenceV1 over a domain-separated canonical payload. The module neither creates a signer nor grants a source policy. It checks exactly one relation per authenticated Decision, exact dataset record membership, valid existing Generator signature, and equality of the original principal, controller, credential chain, signing key, scope and authority epoch. Missing/duplicate/extra relations, substituted support, another dataset, another owner/workspace/scope or policy revision, invalid role/signature/window, and a changed legitimate signing identity are rejected.

The module returns a canonical digest of the complete signed relation set. The caller must retain the certificates and revalidate against the current source and the same ledger's activated verifier. An old cloned Memory receipt cannot independently prove a current grant. Likewise, a valid signature authenticates the attestation, not its empirical truth.

The production native owner is being composed around Arc<IntuitionPolicyLearningSink>, using pointer equality with the already configured intuition policy host. Its asynchronous source reads occur outside the short synchronous writer lock. The new TrainBound request uses the relation check; candidate and publication lineage retain its digest and full evidence. No second writer or issuer is introduced.

Independent review also identified that the original actor draft used seconds while the real intuition commit boundary uses now_ms. The owner agent is changing native checks to milliseconds and refreshing the clock after awaits at actual ledger/owner use. It is also retaining known committed-but-unacknowledged ledger receipts separately from acknowledged receipts. These fixes require their own full native validation; the six relation tests do not establish it.

## Required real inputs and their owners

| Required input | Existing owner/verifier | What an execution terminal does not supply |
|---|---|---|
| Current exact-revision Replay permission for consumer, workspace and parameter scope | CognitiveStore owner authorization and read_shared_experience | Tool or model execution consent and Recall permission are different purposes. |
| Original complete Decision and signed source relation | Existing Generator in activated learning trust, sole LedgerWriter | A selected output does not reveal the complete candidate set, selection propensity or signer authority. |
| Useful outcome with unit, evidence support, timing, censoring and correction rules | Independent Observer verified by LedgerWriter::append_outcome | Same-controller physical completion does not establish independent reward. |
| Evaluation evidence bound to the actual frozen candidate and prepared context | Existing evaluator and AgentdSignedEvaluationV1 | Generic qualification signatures cannot be replayed for another model or context. |
| Actual consumer adoption plus exact effect FinalUse | Existing selection/effect owners | An artifact registration or numeric DENY_ALL prediction grants no effect token. |
| Durable acknowledged capture and recovery of full status/content events | Not yet composed on this path | SDK queues and bounded in-memory Agentd event buffers are not durable lossless ingestion. |

Existing native FinalUse issuer configuration authenticates the effect role. Existing learning trust can authorize Generator/Observer keys. No inspected production callback automatically turns native tool completions into a correctly bound independent Observer attestation. Accepting an already trusted signature is implementable; inventing that signer, its permission, the useful outcome or another human's use is not.

## Failure and withdrawal rules

Missing or invalid authority must reject before admission of an authenticated learning fact. Blocked, failed, aborted, indeterminate, lagged or disconnected activity must remain so. Source-side unknown results require reconciliation of the same operation rather than another provider/tool effect. Stable event identity and acknowledged ingestion are still required for complete trace capture.

Historical durable ACKs remain audit facts after source withdrawal. Current train/load/predict/use must still fail when permission, signer, source or registry is stale. The publication bridge returns a historical receipt inside an error when current source validation fails; it does not construct a usable model handle. The same behavior must cover a now-invalid Decision/Replay relation.

Revocation of source access does not itself remove information already learned by a model. Descendant artifact revocation and parameter unlearning remain separate operations.

## Status boundary

This work improves actual protocol delivery, production identity composition and source-bound learning admission. It does not claim a continuous external-agent capture deployment, independent real-user FinalUse, general online SFT, a self-organizing foundation model, or useful-work reward settlement. Those are concrete remaining integrations and empirical demonstrations. Tests use explicitly labeled fixture keys and observations to verify code, never to impersonate those external inputs.
