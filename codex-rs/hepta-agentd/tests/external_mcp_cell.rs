#![cfg(target_os = "linux")]
//! Actual ordinary effect-owner MCP -> public capture -> separate Memory Replay
//! -> selected matrices/FinalUse/WAL -> dual-gated writable Cell owner. Explicit
//! fixture tensors, teacher SSE and keys are not quality or production readiness.
type TestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;
#[allow(dead_code)]
#[path = "support/cell_head_publication_fixture.rs"]
mod cell_support;
#[allow(dead_code)]
#[path = "support/terminal_publication_owner.rs"]
mod support;
#[allow(dead_code)]
#[path = "support/cell_head_semantic_selection.rs"]
mod selection_support;
#[allow(dead_code)]
#[path = "support/native_q24_publication_fixture.rs"]
mod q24_publication;
#[allow(dead_code)]
#[path = "support/native_q24_artifact_fixture.rs"]
mod q24_artifacts;
#[allow(dead_code)]
#[path = "support/native_cell_artifact_fixture.rs"]
mod artifact_support;
#[allow(dead_code)]
#[path = "support/native_cell_owner_fixture.rs"]
mod state_support;
#[path = "support/native_q24_learning_fixture.rs"]
mod q24_learning;
#[allow(dead_code)]
#[path = "support/native_q24_final_use_fixture.rs"]
mod final_use;
#[path = "support/native_capture_effect.rs"]
mod effect;
#[allow(dead_code)]
#[path = "support/native_capture_driver_host.rs"]
mod host;
#[allow(dead_code)]
#[path = "support/native_capture_observer.rs"]
mod observer;
#[allow(dead_code)]
#[path = "../src/native_terminal_owners_test_support.rs"]
mod owners;
#[allow(dead_code)]
#[path = "support/native_public_mcp_fixture.rs"]
mod mcp_support;
#[allow(dead_code)]
#[path = "support/external_mcp_live_fixture.rs"]
mod external_live;
#[path = "support/external_mcp_cell_physical.rs"]
mod physical;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_external_mcp_trains_one_row_through_separate_q24_and_dual_cell_owners() -> TestResult<()> {
    tokio::task::LocalSet::new().run_until(async {
        let mut live = external_live::ExternalLive::start(external_live::Scenario::Single).await?;
        let result = physical::check(&mut live).await;
        live.shutdown().await;
        result
    }).await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_external_zero_calls_refuse_a_training_observation() -> TestResult<()> {
    refused(external_live::Scenario::Empty, /*physical_calls*/ 0,
        "requires exactly one call", /*terminal_consumed*/ true).await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_external_multiple_calls_refuse_subset_selection() -> TestResult<()> {
    refused(external_live::Scenario::Multiple, /*physical_calls*/ 2,
        "refuses multiple calls", /*terminal_consumed*/ false).await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_external_failed_call_refuses_a_successful_label() -> TestResult<()> {
    refused(external_live::Scenario::Failed, /*physical_calls*/ 1,
        "failed or incomplete call", /*terminal_consumed*/ false).await
}

// Each top-level test runs in its own nextest process. No second process home
// is installed inside one test, and the original OnceLock guard is preserved.
async fn refused(scenario: external_live::Scenario, physical_calls: usize,
    reason: &str, terminal_consumed: bool) -> TestResult<()>
{
    tokio::task::LocalSet::new().run_until(async {
        let mut live = external_live::ExternalLive::start(scenario).await?;
        let result: TestResult<()> = async {
            let error = live.capture().await.err().ok_or("invalid external classification accepted")?;
            assert!(error.reason().contains(reason), "actual capture refusal: {error}");
            std::assert_eq!(error.attempt().turn_start_attempts, 1);
            std::assert_eq!(error.attempt().receipt_reads, 0);
            assert!(error.attempt().request_bytes > 0);
            if !terminal_consumed {
                live.drain_terminal(error.observed_turn_id().ok_or("original started turn id missing")?).await?;
            }
            std::assert_eq!(live.service.calls().len(), physical_calls);
            std::assert_eq!(live.response.requests().len(), if physical_calls == 0 { 1 } else { 2 });
            // No observed capability exists, so no Store/Replay, physical plan
            // or candidate can be constructed. Actual external calls above did
            // happen; the source refusal is not an effect rollback.
            Ok(())
        }.await;
        live.shutdown().await;
        result
    }).await
}
