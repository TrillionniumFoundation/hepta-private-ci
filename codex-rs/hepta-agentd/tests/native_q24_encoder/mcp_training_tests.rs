//! Actual complete Native request -> unique observed MCP class -> original
//! selected matrices/FinalUse/WAL/dual objective/writable owner. Numeric tensors,
//! teacher SSE and authority keys are fixtures, not quality or deployment claims.
use std::collections::BTreeMap;
use codex_hepta_infer_worker_host::native_app_server::*;
use codex_hepta_neuron::{NativeMcpProjectionFailureV1, TrajectoryActionMapV1,
    native_mcp_single_call_label_v1, native_mcp_single_call_schema_v1};
use crate::{TestResult, final_use, live};
use crate::cell_support::{digest, id};
use crate::q24_artifacts::Q24Artifacts;
use crate::q24_publication::milliseconds;

pub fn profile(live: &live::Live, scope: &str, server: &str) -> TestResult<NativeCellReplayProfileV1> {
    Ok(NativeCellReplayProfileV1::new_with_label_mode(live.consumer.clone(), scope.into(),
        digest("fixture:q24-capture"), digest("fixture:q24-declared-teacher"),
        TrajectoryActionMapV1 { source_schema_digest: native_mcp_single_call_schema_v1(),
            label_to_action: BTreeMap::from([(native_mcp_single_call_label_v1(server, "visible_add")?, id("left"))]) },
        NativeCellReplayLabelModeV1::SingleSuccessfulMcpCall)?)
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_single_mcp_call_trains_one_row_through_selected_q24_and_dual_owner() -> TestResult<()> {
    tokio::task::LocalSet::new().run_until(async {
        let (live, _mcp, service) = live::Live::start_mcp(live::McpScenario::Single).await?;
        let result: TestResult<()> = async {
            crate::strict_combination::check_label_mode(&live, &final_use::runtime()?,
                NativeCellReplayLabelModeV1::SingleSuccessfulMcpCall).await?;
            std::assert_eq!(service.calls().len(), 1);
            std::assert_eq!(live.server.received_requests().await.unwrap_or_default().iter()
                .filter(|request| request.url.path().ends_with("/responses")).count(), 2);
            Ok(())
        }.await;
        live.shutdown().await;
        result
    }).await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_zero_mcp_calls_reject_without_entering_selected_encoder() -> TestResult<()> {
    run_rejection(live::McpScenario::Empty, NativeMcpProjectionFailureV1::CallCount).await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_multiple_mcp_calls_reject_without_entering_selected_encoder() -> TestResult<()> {
    run_rejection(live::McpScenario::Multiple, NativeMcpProjectionFailureV1::CallCount).await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_failed_mcp_call_rejects_without_entering_selected_encoder() -> TestResult<()> {
    run_rejection(live::McpScenario::Failed, NativeMcpProjectionFailureV1::UnsuccessfulCall).await
}

// DriverHost binds the process Codex home once. The repository's nextest
// runner gives each top-level test its own process; distinct homes must not
// be initialized sequentially inside one test or rebind that production guard.
async fn run_rejection(scenario: live::McpScenario, expected: NativeMcpProjectionFailureV1) -> TestResult<()> {
    tokio::task::LocalSet::new().run_until(async {
        let runtime = final_use::runtime()?;
        let (live, _mcp, _service) = live::Live::start_mcp(scenario).await?;
        let result = reject(&live, &runtime, expected).await;
        live.shutdown().await;
        result
    }).await
}

async fn reject(live: &live::Live, runtime: &NativeQ24EncoderRuntimeV1,
    expected: NativeMcpProjectionFailureV1) -> TestResult<()>
{
    let (replay, _, _) = live.grant("fixture.mcp.rejection", live::seconds()? + 3600).await?;
    let profile = profile(live, "fixture.mcp.rejection", "native_projection")?;
    let mut fixture = Q24Artifacts::new(/*width*/ 1024)?;
    let contract = fixture.contract()?;
    let cell = fixture.candidate.head().cell_id().clone();
    let mut loaded = fixture.load()?;
    let prepared = replay.prepare_native_q24_encoder(&live.store, &live.control, &profile,
        fixture.session(&mut loaded), runtime.clone(), final_use::context(milliseconds()? + 60_000)).await?;
    let plan = prepared.plan().clone();
    let mut issuer = final_use::Issuer::new(contract.generation, /*authorized*/ true)?;
    let signed = issuer.signed(&plan, milliseconds()? + 30_000)?;
    let mut encoder = prepared.into_shared_encoder(&mut issuer.worker, &signed)?;
    let error = replay.observe_cell_head(&live.store, &live.control, &profile, &mut encoder,
        NativeCellObservationTargetV1 { contract: &contract, cell_id: &cell }).await
        .err().ok_or("non-unique successful MCP observation was accepted")?;
    let NativeCellObservationErrorV1::Projection(ref parsing) = error else {
        return Err(format!("expected direct bounded MCP parsing refusal, got {error:?}").into());
    };
    std::assert_eq!(parsing.failure(), expected);
    assert!(error.encoder_attempt().is_none());
    let projection = live.observed.mcp_projection().ok_or("original projection missing")?;
    let attempt = error.projection_attempt().ok_or("failed parsing lost cost")?;
    std::assert_eq!(attempt.payload_bytes(), projection.payload().len() as u64);
    std::assert_eq!(attempt.decode_attempts(), 1);
    std::assert_eq!(attempt.events_decoded(), projection.event_count() as u64);
    assert!(attempt.events_checked() <= attempt.events_decoded());
    let driver = encoder.into_driver();
    std::assert_eq!(driver.work().authorized_backend_entries, 0);
    std::assert_eq!(driver.work().projection_invocations, 0);
    assert!(driver.execution_receipt().is_none());
    assert!(driver.last_failure().is_none(), "the actual driver was never invoked");
    drop(driver);
    issuer.readback(plan.digest(), /*expected_sequence*/ 0)?;
    Ok(())
}
