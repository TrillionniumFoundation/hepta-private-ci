//! One exact physical observation reaches both native objective gates,
//! the real writable Cell owner and explicit publication. No additional
//! driver, feature batch, row DTO or teacher request is introduced.
use codex_hepta_agentd::{CellHeadObservationHostV1, NativeQ24EncoderSelectionsV1};
use codex_hepta_infer_worker_host::native_app_server::*;
use codex_hepta_neuron::{CellPartitionOwnerV1, CellStateOwnerV1};
use codex_hepta_types::AuthorityPosture;
use crate::{TestResult, final_use, live, observed_publication};
use crate::q24_artifacts::Q24Artifacts;
use crate::q24_learning::CurrentLearning;
use crate::q24_publication::milliseconds;
use crate::state_support::{NativeCellState, PARAMETER_SCOPE};

pub async fn check(live: &live::Live, runtime: &NativeQ24EncoderRuntimeV1) -> TestResult<()> {
    check_label_mode(live, runtime, NativeCellReplayLabelModeV1::FinalText).await
}

pub async fn check_label_mode(live: &live::Live, runtime: &NativeQ24EncoderRuntimeV1,
    mode: NativeCellReplayLabelModeV1) -> TestResult<()>
{
    let (replay, grant, final_text) = live.grant(PARAMETER_SCOPE, live::seconds()? + 3600).await?;
    let profile = match mode {
        NativeCellReplayLabelModeV1::FinalText => final_text,
        NativeCellReplayLabelModeV1::SingleSuccessfulMcpCall =>
            crate::mcp_training_tests::profile(live, PARAMETER_SCOPE, "native_projection")?,
    };
    let mut fixture = Q24Artifacts::new(/*width*/ 1024)?;
    let mut learning = CurrentLearning::load(&mut fixture)?;
    let state = NativeCellState::from_current(
        fixture.candidate.head(), fixture.bundles.current().ok_or("current bundle")?,
        learning.contract.normalization_digest, &live.consumer,
    )?;
    let original_state = state.owner.snapshot(&state.scope)?;
    let base_payload = fixture.base.payload_digest();
    let adapter_payload = fixture.adapter.payload_digest();
    let mut loaded = fixture.load()?;

    // Distinct original load/readback handles for the exact same current head.
    // No aliasing of one mutable head or fabricated generation is necessary.
    let mut update_host = CellHeadObservationHostV1::new_dual_q24(
        &fixture.artifacts, &fixture.bundles,
        (&mut learning.head, &mut learning.semantics),
        (&fixture.selector.verifier, &learning.selection), state.config(&live.consumer),
    )?;
    let contract = update_host.current_contract()?;
    std::assert_eq!(contract, learning.contract);
    let cell = state.scope.cell_id.clone();
    let session = loaded.session(&fixture.artifacts, &fixture.bundles, &mut fixture.head,
        NativeQ24EncoderSelectionsV1 {
            base: (&fixture.selector.verifier, &fixture.base_selection),
            adapter: (&fixture.selector.verifier, &fixture.adapter_selection),
        });
    let prepared_encoder = replay.prepare_native_q24_encoder(
        &live.store, &live.control, &profile, session, runtime.clone(),
        final_use::context(milliseconds()? + 60_000),
    ).await?;
    let exact_request = prepared_encoder.request().clone();
    let plan = prepared_encoder.plan().clone();
    let mut issuer = final_use::Issuer::new(contract.generation, /*authorized*/ true)?;
    let signed = issuer.signed(&plan, milliseconds()? + 30_000)?;
    let mut encoder = prepared_encoder.into_shared_encoder(&mut issuer.worker, &signed)?;
    if mode == NativeCellReplayLabelModeV1::SingleSuccessfulMcpCall {
        let unknown = crate::mcp_training_tests::profile(live, PARAMETER_SCOPE, "unknown_server")?;
        let error = replay.observe_cell_head(&live.store, &live.control, &unknown, &mut encoder,
            NativeCellObservationTargetV1 { contract: &contract, cell_id: &cell }).await
            .err().ok_or("unknown MCP mapping entered Encoder")?;
        assert!(error.encoder_attempt().is_none());
        assert!(matches!(&error, NativeCellObservationErrorV1::AfterProjection { source, .. }
            if matches!(source.as_ref(), NativeCellObservationErrorV1::Trajectory(
                codex_hepta_neuron::TrajectoryHeadErrorV1::UnknownAction))));
        let attempt = error.projection_attempt().ok_or("rejected mapping lost parse cost")?;
        std::assert_eq!((attempt.decode_attempts(), attempt.events_checked()), (1, 2));
    }
    let observed = replay.observe_cell_head(&live.store, &live.control, &profile, &mut encoder,
        NativeCellObservationTargetV1 { contract: &contract, cell_id: &cell }).await?;
    std::assert_eq!(observed.features().request_id(), &exact_request.request_id);
    std::assert_eq!(observed.features().input_digest(), exact_request.input_digest);
    std::assert_eq!(observed.features().generation(), contract.generation);
    std::assert_eq!(observed.features().encoder_digest(), contract.encoder_digest);
    std::assert_eq!(observed.encoder_attempt().owner_calls, 1);
    if mode == NativeCellReplayLabelModeV1::SingleSuccessfulMcpCall {
        let projection = live.observed.mcp_projection().ok_or("original public projection")?;
        let record = live.control.native_record("native-q24.mcp-actual").ok_or("original durable Native record")?;
        let record_digest = codex_hepta_infer_core::durable_control::capture::native_capture_record_digest_v1(record)?;
        let expected = codex_hepta_types::Digest32::of_parts(&[
            b"hepta.native-cell.original-record-public-mcp-source.v1\0", record_digest.as_array(),
            &(projection.payload().len() as u64).to_be_bytes(), projection.payload(),
        ]);
        let provenance = &observed.trajectories().provenance()[0];
        std::assert_eq!(provenance.source_record_digest, expected);
        std::assert_eq!(provenance.source.schema_digest, codex_hepta_neuron::native_mcp_single_call_schema_v1());
        std::assert_eq!(provenance.action_id, crate::cell_support::id("left"));
        let attempt = observed.projection_attempt().ok_or("actual parsing cost missing")?;
        std::assert_eq!((attempt.payload_bytes(), attempt.decode_attempts(),
            attempt.events_decoded(), attempt.events_checked()), (projection.payload().len() as u64, 1, 2, 2));
    } else {
        assert!(observed.projection_attempt().is_none());
    }

    let request = state.request(observed.trajectories().digest(), observed.source_bytes())?;
    let unadmitted: CellPartitionOwnerV1 = CellPartitionOwnerV1::new(
        /*max_partitions*/ 1, /*max_receipts_per_partition*/ 4,
    )?;
    assert!(observed.propose(&live.store, &mut update_host, &state.definition,
        &unadmitted, &request).await.is_err());
    let proposal = observed.propose(&live.store, &mut update_host, &state.definition,
        &state.owner, &request).await?;
    std::assert_eq!(proposal.projection_attempt(), observed.projection_attempt());
    let prepared = proposal.prepared().ok_or("actual dual-gated Cell owner returned no candidate")?;
    std::assert_eq!(prepared.request(), &request);
    std::assert_eq!(prepared.candidate().head().generation(), request.candidate_generation);
    let change = prepared.q24_objective_change().ok_or("strict objective gate was not executed")?;
    assert!(change.is_strict_decrease());
    std::assert_eq!(change.statistics_digest(), observed.trajectories().statistics().digest()?);
    std::assert_eq!(change.source_head_digest(), prepared.candidate().declaration().source_head_digest);
    std::assert_eq!(change.candidate_head_digest(), prepared.candidate().head().head_digest());
    let runtime_attempt = prepared.runtime_objective_attempt().ok_or("actual-output gate was not executed")?;
    let runtime_change = prepared.runtime_objective_change().ok_or("actual-output gate rejected")?;
    assert!(runtime_change.is_strict_decrease());
    assert!(runtime_change.candidate_data_loss_q48() < runtime_change.source_data_loss_q48());
    std::assert_eq!(runtime_change.dataset_digest(), observed.trajectories().digest());
    std::assert_eq!(runtime_change.source_head_digest(), change.source_head_digest());
    std::assert_eq!(runtime_change.candidate_head_digest(), change.candidate_head_digest());
    std::assert_eq!(runtime_change.authority(), AuthorityPosture::DENY_ALL);
    std::assert_eq!((runtime_attempt.checks(), runtime_attempt.rows_started(),
        runtime_attempt.rows_completed(), runtime_attempt.head_evaluations()), (1, 1, 1, 2));
    std::assert_eq!(runtime_attempt.retained_rows_bytes(), observed.trajectories().retained_rows_bytes());
    let cost = proposal.update_cost().ok_or("actual solver cost missing")?;
    std::assert_eq!(cost.solver_invocations, 1);
    std::assert_eq!(cost.objective_checks, 1);
    std::assert_eq!(cost.runtime_objective.as_ref(), Some(runtime_attempt));
    assert!(cost.elapsed_micros >= runtime_attempt.elapsed_micros());
    std::assert_eq!(proposal.publication_source().dataset_digest, observed.trajectories().digest());
    std::assert_eq!(proposal.authority(), AuthorityPosture::DENY_ALL);
    std::assert_eq!(state.owner.snapshot(&state.scope)?, original_state);

    let reused = observed.propose(&live.store, &mut update_host, &state.definition,
        &state.owner, &request).await?;
    std::assert_eq!(reused.prepared(), proposal.prepared());
    std::assert_eq!(reused.projection_attempt(), observed.projection_attempt());
    let replay_cost = reused.update_cost().ok_or("retained receipt cost missing")?;
    std::assert_eq!((replay_cost.solver_invocations, replay_cost.objective_checks), (0, 0));
    assert!(replay_cost.replayed_receipt);
    let reused_runtime = replay_cost.runtime_objective.as_ref().ok_or("runtime receipt missing")?;
    std::assert_eq!((reused_runtime.checks(), reused_runtime.rows_started(),
        reused_runtime.rows_completed(), reused_runtime.head_evaluations(), reused_runtime.elapsed_micros()),
        (0, 0, 0, 0, 0));
    std::assert_eq!(reused_runtime.result(), runtime_attempt.result());
    std::assert_eq!(reused_runtime.retained_rows_bytes(), runtime_attempt.retained_rows_bytes());
    let driver = encoder.into_driver();
    std::assert_eq!(driver.work().projection_invocations, 2);
    std::assert_eq!(driver.work().authorized_backend_entries, 1);
    std::assert_eq!(driver.weight_binding().base_payload_digest(), base_payload);
    std::assert_eq!(driver.weight_binding().adapter_payload_digest(), adapter_payload);
    let execution = driver.execution_receipt().ok_or("actual physical WAL ACK missing")?;
    std::assert_eq!(execution.plan_digest, plan.digest());
    std::assert_eq!(execution.metric_sequence, 2);
    std::assert_eq!(execution.results[0].drive_q24.as_slice(),
        observed.features().features_for_cell(&cell).ok_or("actual Cell features missing")?);
    drop(driver);
    drop(update_host);
    issuer.readback(plan.digest(), /*expected_sequence*/ 2)?;

    observed_publication::publish_and_readback(&mut fixture, live, &proposal, observed.features()).await?;
    std::assert_eq!(state.owner.snapshot(&state.scope)?, original_state);
    live.store.revoke_shared_experience(&live.owner, &grant).await?;
    assert!(proposal.revalidate_source(&live.store).await.is_err());
    assert!(observed.revalidate_source(&live.store).await.is_err());
    Ok(())
}
