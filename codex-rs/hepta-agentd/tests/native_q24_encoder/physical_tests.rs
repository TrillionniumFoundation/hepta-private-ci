use codex_hepta_contracts::FinalUseError;
use codex_hepta_infer_worker_host::native_app_server::*;
use codex_hepta_infer_worker_host::neuron_microbatch::NeuronMicrobatchErrorV1;
use codex_hepta_neuron::{SharedFeatureBatchV1, canonical_shared_encoder_input_digest_v1};
use codex_hepta_types::AuthorityPosture;
use crate::{TestResult, final_use, live, physical_checks};
use crate::cell_support::id;
use crate::q24_artifacts::Q24Artifacts;
use crate::q24_publication::{Q, milliseconds};

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_selected_tensors_execute_for_original_native_request_under_real_owners() -> TestResult<()> {
    tokio::task::LocalSet::new().run_until(async {
        let live = live::Live::start().await?;
        let result: TestResult<()> = async {
            let runtime = final_use::runtime()?;
            crate::strict_combination::check(&live, &runtime).await?;
            valid_generations(&live, &runtime).await?;
            physical_checks::final_use_rejections(&live, &runtime).await?;
            physical_checks::completed_work_does_not_keep_current_authorization(&live, &runtime).await?;
            physical_checks::source_and_component_rejections(&live, &runtime).await?;
            crate::source_changes::check(&live, &runtime).await?;
            std::assert_eq!(live.server.received_requests().await.unwrap_or_default().iter()
                .filter(|request| request.url.path().ends_with("/responses")).count(), 1);
            Ok(())
        }.await;
        live.shutdown().await;
        result
    }).await
}

async fn valid_generations(live: &live::Live, runtime: &NativeQ24EncoderRuntimeV1) -> TestResult<()> {
    let (replay, _, profile) = live.grant("fixture.q24.valid", live::seconds()? + 3600).await?;
    let complete_input: Vec<i64> = live.observed.request_payload().iter().map(|b| i64::from(*b) << 16).collect();
    assert!(!complete_input.is_empty() && complete_input.len() < 1024);
    // This closed-form expectation uses the explicit fixture tensors and every
    // original byte, including zero-pad semantics; no saved hidden is supplied.
    let first = complete_input.iter().sum::<i64>() / 1024 + Q / 8;
    let second = complete_input[0] / 2 - Q / 16;
    let expected = vec![first + second / 2 + Q / 16];
    let mut fixture = Q24Artifacts::new(/*width*/ 1024)?;
    let mut previous: Option<SharedFeatureBatchV1> = None;
    for expected_generation in [8, 9] {
        if expected_generation == 9 { fixture.advance_head()?; }
        let contract = fixture.contract()?;
        let cell = fixture.candidate.head().cell_id().clone();
        if let Some(old) = &previous {
            assert!(fixture.head.predict(&fixture.artifacts, old, milliseconds()?).is_err());
        }
        let base_digest = fixture.base.payload_digest();
        let adapter_digest = fixture.adapter.payload_digest();
        let mut loaded = fixture.load()?;
        let deadline = milliseconds()? + 60_000;
        let prepared = replay.prepare_native_q24_encoder(&live.store, &live.control, &profile,
            fixture.session(&mut loaded), runtime.clone(), final_use::context(deadline)).await?;
        std::assert_eq!(prepared.request().request_id, id("native-q24.actual"));
        std::assert_eq!(prepared.request().generation.get(), expected_generation);
        std::assert_eq!(prepared.request().input_features_q24, complete_input);
        std::assert_eq!(prepared.request().input_digest, canonical_shared_encoder_input_digest_v1(&complete_input));
        let original_request = prepared.request().clone();
        let plan = prepared.plan().clone();
        let mut issuer = final_use::Issuer::new(contract.generation, /*authorized*/ true)?;
        let signed = issuer.signed(&plan, milliseconds()? + 30_000)?;
        let mut encoder = prepared.into_shared_encoder(&mut issuer.worker, &signed)?;
        let mut wrong_id = original_request.clone();
        wrong_id.request_id = id("retagged.native.request");
        assert!(encoder.encode_for_cells(&wrong_id, std::slice::from_ref(&cell)).is_err());
        let mut changed_bytes = original_request.clone();
        changed_bytes.input_features_q24.push(/*value*/ 0);
        changed_bytes.input_digest = canonical_shared_encoder_input_digest_v1(&changed_bytes.input_features_q24);
        assert!(encoder.encode_for_cells(&changed_bytes, std::slice::from_ref(&cell)).is_err());
        let observed = replay.observe_cell_head(&live.store, &live.control, &profile, &mut encoder,
            NativeCellObservationTargetV1 { contract: &contract, cell_id: &cell }).await?;
        std::assert_eq!(observed.features().features_for_cell(&cell), Some(expected.as_slice()));
        std::assert_eq!(observed.features().request_id(), &original_request.request_id);
        std::assert_eq!(observed.features().input_digest(), original_request.input_digest);
        std::assert_eq!(observed.features().generation().get(), expected_generation);
        std::assert_eq!(observed.features().encoder_digest(), original_request.encoder_digest);
        std::assert_eq!(observed.encoder_attempt().owner_calls, 1);
        std::assert_eq!(observed.trajectories().provenance()[0].action_id, id("left"));
        previous = Some(observed.features().clone());
        // Calling the same public Encoder owner again is not a new work credit.
        assert!(encoder.encode_for_cells(&original_request, std::slice::from_ref(&cell)).is_err());
        let driver = encoder.into_driver();
        std::assert_eq!(driver.work().authorized_backend_entries, 1);
        std::assert_eq!(driver.work().projection_invocations, 2);
        std::assert_eq!(driver.work().matrix_macs_upper_bound, 1024 * 2 + 2);
        assert!(driver.work().source_owner_checks >= 4);
        std::assert_eq!(driver.weight_binding().base_payload_digest(), base_digest);
        std::assert_eq!(driver.weight_binding().adapter_payload_digest(), adapter_digest);
        let receipt = driver.execution_receipt().ok_or("missing actual durable execution receipt")?.clone();
        std::assert_eq!(receipt.plan_digest, plan.digest());
        std::assert_eq!(receipt.metric_sequence, 2);
        std::assert_eq!(receipt.results[0].drive_q24, expected);
        std::assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
        drop(driver);
        std::assert_eq!(issuer.authority.claim(&signed, &plan.final_use_binding()).err(),
            Some(FinalUseError::AlreadyClaimed));

        // A second real preparation with exactly the same source/owners/plan
        // also hits the original durable worker replay barrier.
        let again = replay.prepare_native_q24_encoder(&live.store, &live.control, &profile,
            fixture.session(&mut loaded), runtime.clone(), final_use::context(deadline)).await?;
        std::assert_eq!(again.plan().digest(), plan.digest());
        let mut again_encoder = again.into_shared_encoder(&mut issuer.worker, &signed)?;
        assert!(again_encoder.encode_for_cells(&original_request, std::slice::from_ref(&cell)).is_err());
        let again_driver = again_encoder.into_driver();
        assert!(matches!(again_driver.last_failure(), Some(NativeQ24EncoderErrorV1::Worker(
            NeuronMicrobatchErrorV1::PlanReplayed))));
        std::assert_eq!(again_driver.work().projection_invocations, 0);
        assert!(again_driver.execution_receipt().is_none());
        drop(again_driver);
        issuer.readback(plan.digest(), /*expected_sequence*/ 2)?;
    }
    Ok(())
}
