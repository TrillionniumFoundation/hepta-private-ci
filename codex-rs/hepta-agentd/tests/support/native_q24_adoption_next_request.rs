//! Next independent original request, cold-loaded new numeric generation,
//! real two-matrix execution/FinalUse/WAL and an admitted advisory head readout.
use codex_hepta_infer_worker_host::native_app_server::*;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_neuron::{CellHeadError, CellHeadV1, SharedEncoderRequestV1, canonical_shared_encoder_input_digest_v1};
use codex_hepta_types::AuthorityPosture;
use crate::{TestResult, final_use, live};
use crate::adoption_fixture::AdoptionFixture;
use crate::cell_support::id;
use crate::q24_publication::{Q, milliseconds};
use crate::state_support::PARAMETER_SCOPE;

pub struct NextRequest {
    pub observed: NativeReplayCellObservationV1,
    pub grant: SharedExperienceUseV1,
    pub profile: NativeCellReplayProfileV1,
    pub request: SharedEncoderRequestV1,
}

pub async fn consume(
    live: &mut live::Live,
    case: &mut AdoptionFixture,
    adopted: &NativeAdoptedCellHeadV1,
    runtime: &NativeQ24EncoderRuntimeV1,
) -> TestResult<NextRequest> {
    live.next_independent_turn().await?;
    let (replay, grant, profile) = live.grant(PARAMETER_SCOPE, live::seconds()? + 3600).await?;
    let original_head = case.fixture.candidate.head().clone();
    std::assert_eq!(original_head.head_digest(), case.transition.predecessor.runtime.head_digest);
    let candidate = case.proposal.prepared().ok_or("actual retained update")?.candidate().clone();
    let now = milliseconds()?;
    let files = case.fixture.publication.files_for_payload_at(&case.fixture.artifacts,
        &case.published.manifest.manifest.artifact_id, case.published.manifest.manifest.bytes_digest, now);
    case.fixture.head = codex_hepta_agentd::LoadedPublishedCellHeadV1::load(
        &case.fixture.artifacts, files.0, files.1, case.published.manifest.clone(),
        &case.published.source, now,
    )?;
    case.fixture.head_manifest = case.published.manifest.clone();
    case.fixture.candidate = candidate;
    case.fixture.renew_selections()?;
    let contract = case.fixture.contract()?;
    std::assert_eq!(contract.generation, case.transition.successor.runtime.generation);
    std::assert_eq!(case.fixture.bundles.current(), Some(adopted.receipt().successor_bundle()));
    let cell = case.state.scope.cell_id.clone();
    let complete: Vec<i64> = live.observed.request_payload().iter().map(|b| i64::from(*b) << 16).collect();
    assert!(!complete.is_empty() && complete.len() < 1024);
    let expected_feature = complete.iter().sum::<i64>() / 1024 + Q / 8
        + (complete[0] / 2 - Q / 16) / 2 + Q / 16;
    let base_payload = case.fixture.base.payload_digest();
    let adapter_payload = case.fixture.adapter.payload_digest();
    let mut loaded = case.fixture.load()?;
    let prepared = replay.prepare_native_q24_encoder(
        &live.store, &live.control, &profile, case.fixture.session(&mut loaded), runtime.clone(),
        final_use::context(milliseconds()? + 60_000),
    ).await?;
    let request = prepared.request().clone();
    std::assert_eq!(request.request_id, id("native-q24.next-independent"));
    std::assert_eq!(request.input_features_q24, complete);
    std::assert_eq!(request.input_digest, canonical_shared_encoder_input_digest_v1(&complete));
    std::assert_eq!(request.generation, contract.generation);
    let plan = prepared.plan().clone();
    let mut issuer = final_use::Issuer::new(contract.generation, /*authorized*/ true)?;
    let signed = issuer.signed(&plan, milliseconds()? + 30_000)?;
    let mut encoder = prepared.into_shared_encoder(&mut issuer.worker, &signed)?;
    let observed = replay.observe_cell_head(&live.store, &live.control, &profile, &mut encoder,
        NativeCellObservationTargetV1 { contract: &contract, cell_id: &cell }).await?;
    std::assert_eq!(observed.features().features_for_cell(&cell), Some([expected_feature].as_slice()));
    std::assert_eq!(observed.features().request_id(), &request.request_id);
    std::assert_ne!(observed.features().request_id(), case.observed.features().request_id());
    std::assert_ne!(observed.features().generation(), case.observed.features().generation());
    let driver = encoder.into_driver();
    std::assert_eq!(driver.work().projection_invocations, 2);
    std::assert_eq!(driver.work().authorized_backend_entries, 1);
    std::assert_eq!(driver.weight_binding().base_payload_digest(), base_payload);
    std::assert_eq!(driver.weight_binding().adapter_payload_digest(), adapter_payload);
    std::assert_eq!(driver.execution_receipt().ok_or("next actual WAL ACK")?.plan_digest, plan.digest());
    drop(driver);
    issuer.readback(plan.digest(), /*expected_sequence*/ 2)?;
    let expected = case.fixture.candidate.head().evaluate(observed.features())?;
    // The old serving API must reject this genuine new-generation batch. For a
    // numerical counterfactual only, use the retained real coefficients and
    // the same actual scalar feature; no SharedFeatureBatch is reconstructed.
    std::assert_eq!(original_head.evaluate(observed.features()), Err(CellHeadError::GenerationMismatch));
    let scalar = observed.features().features_for_cell(&cell).ok_or("actual next scalar")?[0];
    let old_logits = scalar_action_logits(&original_head, scalar)?;
    let new_logits = scalar_action_logits(case.fixture.candidate.head(), scalar)?;
    std::assert_eq!(expected.action_logits_q24.as_ref(), new_logits.as_slice());
    std::assert_ne!(old_logits, new_logits, "new head changed identity but not next-input numeric logits");
    let mut current = adopted.receipt().current_use(
        (&case.fixture.artifacts, &case.fixture.bundles, &case.state.owner),
        &mut case.published.head, (&case.fixture.selector.verifier, &case.selection),
    );
    let result = observed.predict_adopted(
        &live.store, &live.control, &profile, adopted, &mut current,
    ).await?;
    std::assert_eq!(result.output(), &expected);
    std::assert_eq!(result.request_id(), &request.request_id);
    std::assert_eq!(result.input_digest(), request.input_digest);
    std::assert_eq!(result.source_binding_digest(), observed.source_binding_digest());
    std::assert_eq!(result.attempt().owner_calls(), 1);
    assert!(result.attempt().output_returned_before_final_source_admission());
    std::assert_eq!(result.authority(), AuthorityPosture::DENY_ALL);
    Ok(NextRequest { observed, grant, profile, request })
}

// Independent one-feature fixture oracle: a single exact rational affine sum
// followed by Rust's signed division toward zero. It grants no old-head use.
fn scalar_action_logits(head: &CellHeadV1, feature: i64) -> TestResult<Vec<i64>> {
    std::assert_eq!(head.input_width(), 1);
    (0..head.action_width()).map(|row| {
        let numerator = i128::from(head.bias_q24()[row]) * i128::from(Q)
            + i128::from(head.weights_q24()[row]) * i128::from(feature);
        Ok(i64::try_from(numerator / i128::from(Q))?)
    }).collect()
}
