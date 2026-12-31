//! One real ordinary tool turn; no extra teacher capture for the numerical path.
use codex_hepta_agentd::{CellHeadObservationHostV1, NativeQ24EncoderSelectionsV1};
use codex_hepta_contracts::{ActionId, GovernanceMode, GovernanceReceipt};
use codex_hepta_infer_worker_host::{ExternalMcpCellErrorV1, ExternalMcpCellReplayV1};
use codex_hepta_neuron::{CellPartitionOwnerV1, CellStateOwnerV1, TrajectoryHeadErrorV1,
    canonical_shared_encoder_input_digest_v1, external_mcp_single_call_schema_v1};
use codex_hepta_types::{AuthorityPosture, Digest32};
use serde_json::{Value, json};
use crate::{TestResult, external_live, final_use};
use crate::cell_support::id;
use crate::q24_artifacts::Q24Artifacts;
use crate::q24_learning::CurrentLearning;
use crate::q24_publication::{Q, milliseconds};
use crate::state_support::{NativeCellState, PARAMETER_SCOPE};

pub async fn check(live: &mut external_live::ExternalLive) -> TestResult<()> {
    let original_params = serde_json::to_vec(&live.params())?;
    let original = live.capture().await?;
    std::assert_eq!(original.request_payload(), original_params);
    std::assert_eq!(original.authority(), AuthorityPosture::DENY_ALL);
    std::assert_eq!(original.governance_mode(), GovernanceMode::Shadow);
    std::assert_eq!(live.service.calls().len(), 1);
    std::assert_eq!(live.response.requests().len(), 2);
    let physical = &live.service.calls()[0];
    let projection: Value = serde_json::from_slice(original.public_projection())?;
    std::assert_eq!(projection["started"]["id"], physical.call_id);
    std::assert_eq!(projection["completed"]["id"], physical.call_id);
    std::assert_eq!(projection["started"]["arguments"], physical.arguments);
    std::assert_eq!(projection["completed"]["arguments"], physical.arguments);
    std::assert_eq!(projection["completed"]["result"], json!({
        "content":[{"type":"text","text":"sum = 7"}], "structuredContent":{"sum":7},
    }));
    assert!(!std::str::from_utf8(original.public_projection())?.contains("not-part-of-public-projection"));
    let (sequence, receipt): (i64, GovernanceReceipt) = serde_json::from_slice(original.effect_receipt_payload())?;
    let action = ActionId::for_tool_call(original.thread_id(), original.turn_id(), &physical.call_id);
    let stored = live.evidence.get_action_evidence(&action).await?.receipt.ok_or("actual effect ACK missing")?;
    std::assert_eq!(stored.receipt, receipt);
    std::assert_eq!(stored.seq, sequence);
    std::assert_eq!(original.receipt_sequence(), sequence);
    std::assert_eq!((original.attempt().turn_start_attempts, original.attempt().mcp_events,
        original.attempt().receipt_reads), (1, 2, 1));

    let (replay, grant) = live.grant(&original, PARAMETER_SCOPE).await?;
    let error = ExternalMcpCellReplayV1::from_replay(replay.clone(), &live.store,
        live.profile("other.parameter.scope", "native_projection")?).await
        .err().ok_or("ungranted Replay scope accepted")?;
    assert!(error.parse_attempt().is_none());
    assert!(error.encoder_attempt().is_none());
    let unknown = ExternalMcpCellReplayV1::from_replay(replay.clone(), &live.store,
        live.profile(PARAMETER_SCOPE, "unknown-server")?).await
        .err().ok_or("unknown tool class accepted")?;
    assert!(matches!(&unknown, ExternalMcpCellErrorV1::AfterParse { source, .. }
        if matches!(source.as_ref(), ExternalMcpCellErrorV1::Trajectory(TrajectoryHeadErrorV1::UnknownAction))));
    std::assert_eq!(unknown.parse_attempt().ok_or("unknown label parse cost")?.decode_attempts, 4);
    assert!(unknown.encoder_attempt().is_none());
    let bound = ExternalMcpCellReplayV1::from_replay(replay.clone(), &live.store,
        live.profile(PARAMETER_SCOPE, "native_projection")?).await?;

    let mut fixture = Q24Artifacts::new(/*width*/ 1024)?;
    let mut learning = CurrentLearning::load(&mut fixture)?;
    let state = NativeCellState::from_current(fixture.candidate.head(),
        fixture.bundles.current().ok_or("actual bundle missing")?, learning.contract.normalization_digest,
        &live.consumer)?;
    let before = state.owner.snapshot(&state.scope)?;
    let base_payload = fixture.base.payload_digest();
    let adapter_payload = fixture.adapter.payload_digest();
    let mut loaded = fixture.load()?;
    let mut update_host = CellHeadObservationHostV1::new_strict_q24(&fixture.artifacts, &fixture.bundles,
        (&mut learning.head, &mut learning.semantics), (&fixture.selector.verifier, &learning.selection),
        state.config(&live.consumer))?;
    let contract = update_host.current_contract()?;
    let session = loaded.session(&fixture.artifacts, &fixture.bundles, &mut fixture.head,
        NativeQ24EncoderSelectionsV1 {
            base: (&fixture.selector.verifier, &fixture.base_selection),
            adapter: (&fixture.selector.verifier, &fixture.adapter_selection),
        });
    let prepared = bound.prepare_q24_encoder(&live.store, session, final_use::runtime()?,
        final_use::context(milliseconds()? + 60_000)).await?;
    let original_request = prepared.request().clone();
    std::assert_eq!(original_request.request_id.as_str(), original.request_id());
    let expected_input = original_params.iter().map(|byte| i64::from(*byte) << 16).collect::<Vec<_>>();
    std::assert_eq!(original_request.input_features_q24, expected_input);
    std::assert_eq!(original_request.input_digest, canonical_shared_encoder_input_digest_v1(&expected_input));
    let plan = prepared.plan().clone();
    let mut issuer = final_use::Issuer::new(contract.generation, /*authorized*/ true)?;
    let signed = issuer.signed(&plan, milliseconds()? + 30_000)?;
    let mut encoder = prepared.into_shared_encoder(&mut issuer.worker, &signed)?;
    let mut wrong_generation = contract.clone();
    wrong_generation.generation = wrong_generation.generation.next()?;
    let error = bound.observe_cell_head(&live.store, &mut encoder, &wrong_generation, &state.scope.cell_id).await
        .err().ok_or("wrong actual generation accepted")?;
    assert!(error.encoder_attempt().is_none());
    let observed = bound.observe_cell_head(&live.store, &mut encoder, &contract, &state.scope.cell_id).await?;
    std::assert_eq!(observed.features().request_id(), &original_request.request_id);
    std::assert_eq!(observed.features().input_digest(), original_request.input_digest);
    std::assert_eq!(observed.features().encoder_digest(), contract.encoder_digest);
    std::assert_eq!(observed.features().generation(), contract.generation);
    std::assert_eq!(observed.encoder_attempt().owner_calls, 1);
    std::assert_eq!((observed.parse_attempt().decode_attempts, observed.parse_attempt().lifecycle_records_checked), (4, 2));
    // Independent scalar oracle for this fixture's two complete affine rows.
    // Truncation occurs once per dot product; padding after the original request is zero.
    assert!(expected_input.len() < 1024);
    let base0 = (i128::from(Q / 8) * i128::from(Q)
        + expected_input.iter().map(|x| i128::from(*x) * i128::from(Q / 1024)).sum::<i128>()) / i128::from(Q);
    let base1 = (i128::from(-Q / 16) * i128::from(Q)
        + i128::from(expected_input[0]) * i128::from(Q / 2)) / i128::from(Q);
    let expected_feature = (i128::from(Q / 16) * i128::from(Q)
        + base0 * i128::from(Q) + base1 * i128::from(Q / 2)) / i128::from(Q);
    std::assert_eq!(observed.features().features_for_cell(&state.scope.cell_id),
        Some([i64::try_from(expected_feature)?].as_slice()));
    let lineage = &observed.trajectories().provenance()[0];
    std::assert_eq!(lineage.source.schema_digest, external_mcp_single_call_schema_v1());
    std::assert_eq!(lineage.source.occurrence_id.as_str(), original.request_id());
    std::assert_eq!(lineage.action_id, id("left"));
    std::assert_eq!(lineage.source_record_digest, Digest32::of_parts(&[
        b"hepta.external-mcp.exact-memory-row.v1\0", replay.source_use().memory().content.as_bytes(),
    ]));
    let request = state.request(observed.trajectories().digest(), observed.source_bytes())?;
    // The external adapter requires both existing numerical gates.
    let refused = observed.propose(&live.store, &mut update_host, &state.definition, &state.owner, &request).await
        .err().ok_or("single-gate host accepted external proposal")?;
    assert!(refused.update_cost().is_none());
    drop(update_host);
    let mut update_host = CellHeadObservationHostV1::new_dual_q24(&fixture.artifacts, &fixture.bundles,
        (&mut learning.head, &mut learning.semantics), (&fixture.selector.verifier, &learning.selection),
        state.config(&live.consumer))?;
    let empty: CellPartitionOwnerV1 = CellPartitionOwnerV1::new(/*max_partitions*/ 1, /*max_receipts_per_partition*/ 4)?;
    assert!(observed.propose(&live.store, &mut update_host, &state.definition, &empty, &request).await.is_err());
    let proposal = observed.propose(&live.store, &mut update_host, &state.definition, &state.owner, &request).await?;
    let candidate = proposal.prepared().ok_or("actual dual-gated candidate missing")?;
    assert!(candidate.q24_objective_change().ok_or("represented objective gate missing")?.is_strict_decrease());
    let runtime = candidate.runtime_objective_change().ok_or("actual output objective gate missing")?;
    assert!(runtime.is_strict_decrease());
    std::assert_eq!(runtime.dataset_digest(), observed.trajectories().digest());
    std::assert_eq!(runtime.candidate_head_digest(), candidate.candidate().head().head_digest());
    let cost = proposal.update_cost().ok_or("actual update cost missing")?;
    std::assert_eq!((cost.solver_invocations, cost.objective_checks), (1, 1));
    let runtime_cost = cost.runtime_objective.as_ref().ok_or("actual output work missing")?;
    std::assert_eq!((runtime_cost.checks(), runtime_cost.rows_started(), runtime_cost.rows_completed(),
        runtime_cost.head_evaluations()), (1, 1, 1, 2));
    let reused = observed.propose(&live.store, &mut update_host, &state.definition, &state.owner, &request).await?;
    std::assert_eq!(reused.prepared(), proposal.prepared());
    let retry_cost = reused.update_cost().ok_or("retained update receipt missing")?;
    std::assert_eq!((retry_cost.solver_invocations, retry_cost.objective_checks), (0, 0));
    let retry_runtime = retry_cost.runtime_objective.as_ref().ok_or("retained runtime result missing")?;
    std::assert_eq!((retry_runtime.checks(), retry_runtime.rows_started(), retry_runtime.head_evaluations()), (0, 0, 0));
    assert!(retry_cost.replayed_receipt);
    std::assert_eq!(reused.parse_attempt(), observed.parse_attempt());
    std::assert_eq!(proposal.publication_source().dataset_digest, observed.trajectories().digest());
    std::assert_eq!(proposal.authority(), AuthorityPosture::DENY_ALL);
    std::assert_eq!(state.owner.snapshot(&state.scope)?, before);
    assert!(bound.observe_cell_head(&live.store, &mut encoder, &contract, &state.scope.cell_id).await.is_err());
    let driver = encoder.into_driver();
    std::assert_eq!((driver.work().authorized_backend_entries, driver.work().projection_invocations), (1, 2));
    std::assert_eq!(driver.weight_binding().base_payload_digest(), base_payload);
    std::assert_eq!(driver.weight_binding().adapter_payload_digest(), adapter_payload);
    let execution = driver.execution_receipt().ok_or("actual WAL acknowledgment missing")?;
    std::assert_eq!(execution.plan_digest, plan.digest());
    std::assert_eq!(execution.metric_sequence, 2);
    std::assert_eq!(execution.results[0].drive_q24.as_slice(), observed.features().feature_vector_q24());
    drop(driver);
    drop(update_host);
    issuer.readback(plan.digest(), /*expected_sequence*/ 2)?;
    live.store.revoke_shared_experience(&live.owner, &grant).await?;
    assert!(replay.read_observation(&live.store).await.is_err());
    assert!(observed.revalidate_source(&live.store).await.is_err());
    assert!(proposal.revalidate_source(&live.store).await.is_err());
    std::assert_eq!(state.owner.snapshot(&state.scope)?, before);
    Ok(())
}
