//! Test-only selected artifacts and independent fixture issuer. All numeric
//! work, grants, fences, control/worker WALs and Cell state owners are real.
use std::fs::File;

use codex_hepta_infer_core::durable_control::{Assignment, InferenceRequest, Reservation};
use codex_hepta_infer_core::neuron_feature_request_digest_v1;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use tokio::net::UnixListener;

use super::*;
use super::source_support::Fixture;
use crate::final_use_authorizer::NeuronFeatureGrantOutcomeV2;
use crate::sequence_reader_runtime_v1::unix_ms;

pub(super) type Kernel = HcsnProjectedNumeric32KernelV1;
pub(super) type Spec = CellJournalPartitionV1<Kernel>;
pub(super) type Run = CellPopulationRunV1<FileAnchorWitnessStore, Kernel>;

pub(super) fn selected_target(fixture: &Fixture, model: HcsnLeasedModelV1, projection: HcsnQ24Affine32V1) -> issuer::Result<(Spec, HcsnNumeric32ProviderV1)> {
    let generation = Generation::new(/*value*/ 2)?;
    let old = &fixture.definition;
    let mut runtime = old.runtime.clone();
    let native = HcsnLeasedConfigV1::new(model, runtime.normalization_digest, generation)?;
    runtime.generation = generation;
    runtime.calibration.generation = generation;
    runtime.config_id = id("fixture-selected-readout-generation2");
    runtime.encoder_digest = hcsn_leased_numeric32_encoder_digest_v1();
    runtime.head_digest = native.model().readout_digest();
    runtime.weights_digest = native.model().digest();
    runtime.native_config_digest = native.digest();
    let base = CellDefinitionV1 { cell_id: old.cell_id.clone(), bundle_digest: d("fixture selected successor artifact"),
        state_schema_digest: old.state_schema_digest, runtime, native, candidates: old.candidates.clone(),
        max_input_bytes: old.max_input_bytes, max_queue_age_micros: old.max_queue_age_micros, max_resident_bytes: old.max_resident_bytes };
    let provider = HcsnNumeric32ProviderV1::bind(fixture.provider.runtime().model_id.clone(), generation,
        projection, fixture.provider.runtime_profile().clone())?;
    let definition = HcsnProjectedNumeric32KernelV1::bind_definition(base, provider.projection().clone(), provider.runtime().clone())?;
    let mut scope = fixture.source.event().input().scope.clone();
    scope.run_id = id("readout-successor-run");
    Ok((Spec { scope, definition, source_frontier: d("source-frontier"), writer_epoch: 2 }, provider))
}

pub(super) fn changed_readout(fixture: &Fixture) -> issuer::Result<HcsnLeasedModelV1> {
    let old = fixture.definition.native.recurrent_kernel().model();
    let mut weights = vec![0.0; 28 * (old.width() + 7)];
    weights[old.width() + 6] = 1.0;
    Ok(old.with_readout(weights)?)
}

pub(super) fn target_run(fixture: &Fixture, genesis: CellHcsnReadoutGenesisV1<Kernel>, maximum: usize) -> issuer::Result<Run> {
    let witness = FileAnchorWitnessStore::open(fixture.file("successor-witness")?,
        JournalScope { scope_digest: genesis.target().scope.digest(), objective_digest: d("fixture successor owner") },
        Generation::new(/*value*/ 2)?, /*max_records*/ 128)?;
    Ok(Run::open_with_readout_genesis(fixture.file("successor-journal")?, witness, genesis, maximum)?)
}

pub(super) fn operation(
    fixture: &Fixture,
    provider: &HcsnNumeric32ProviderV1,
    spec: &Spec,
    name: &str,
    monotonic: u64,
    values: [i64; 32],
) -> issuer::Result<HcsnNumeric32SourceV1> {
    let profile = provider.projection().input_profile();
    let input = CellStepInputV1 { operation_id: id(name), scope: spec.scope.clone(), source_frontier: spec.source_frontier,
        objective_digest: d("objective"), ndu_snapshot_digest: d("ndu"), monotonic_micros: monotonic,
        deadline_micros: monotonic + 1_000_000, observation: Vec::new(),
        candidates: spec.definition.candidates.iter().map(|c| CellCandidateMaskV1 { candidate_id: c.candidate_id.clone(), allowed: true }).collect() };
    let event = profile.bind_input(input, &NumericSignalV1 { schema: profile.target_schema().clone(), values: values.to_vec() }, d(name))?;
    Ok(HcsnNumeric32SourceV1::bind(event, fixture.source.subject_id().clone(), /*authority_epoch*/ 1, fixture.source.expires_at_unix_ms())?)
}

pub(super) fn source_spec(fixture: &Fixture) -> Spec {
    Spec { scope: fixture.source.event().input().scope.clone(), definition: fixture.definition.clone(), source_frontier: d("source-frontier"), writer_epoch: 1 }
}

pub(super) async fn caller(fixture: &Fixture, prefix: &str, spec: &Spec) -> issuer::Result<(SequenceReaderHostV2, UnixListener)> {
    let socket = fixture.root.path().join("feature.sock");
    if socket.exists() { fs::remove_file(socket)?; }
    let (authorizer, listener) = issuer::endpoint(fixture.root.path()).await?;
    let generation = spec.definition.runtime.generation;
    let metrics = NeuronMetricsGroupCommitWriterV1::open(fixture.file(&format!("{prefix}-metrics"))?, spec.scope.digest(), generation)?;
    Ok((authorizer.into_sequence_reader_host(id("worker"), generation, spec.scope.digest(), metrics)?, listener))
}

pub(super) async fn execute(
    fixture: &Fixture,
    prefix: &str,
    provider: &HcsnNumeric32ProviderV1,
    spec: &Spec,
    run: &mut Run,
    control: &mut DurableInferenceControl,
    source: &HcsnNumeric32SourceV1,
) -> issuer::Result<(CellDecisionReceiptV1, SequenceReaderPlanContextV1)> {
    let input = source.event().input();
    let CellDeferredPreparationV1::Ready(prepared) = run.prepare_deferred_step(provider.projection().input_profile(), input.clone(), input.monotonic_micros + 10)?
        else { return Err("expected fresh event".into()); };
    let request = prepared.feature_request();
    let context = SequenceReaderPlanContextV1 { request_id: request.request_id.clone(), worker_id: id("worker"),
        reservation_id: id(&format!("reservation-{}", input.operation_id)), deadline_unix_ms: source.expires_at_unix_ms(),
        scope_digest: spec.scope.digest(), ndu_snapshot_digest: input.ndu_snapshot_digest };
    let plan = provider.freeze_plan(source, &request, &context)?;
    let now = unix_ms()?;
    let submitted = control.submit(now, InferenceRequest { request_id: context.request_id.to_string(), principal_id: source.subject_id().to_string(),
        model_digest: plan.runtime().model_manifest_digest.to_string(), payload_digest: neuron_feature_request_digest_v1(plan.request())?.to_string(),
        maximum_tokens: 1, deadline_ms: context.deadline_unix_ms, semantic_digest: plan.digest().to_string() })?;
    let reserved = control.reserve(now, context.request_id.as_str(), submitted.revision,
        Reservation { reservation_id: context.reservation_id.to_string(), quota_units: 1, maximum_tokens: 1, authority_epoch: 1, valid_until_ms: context.deadline_unix_ms })?;
    control.assign(context.request_id.as_str(), reserved.revision, Assignment { worker_id: context.worker_id.to_string(),
        worker_generation: spec.definition.runtime.generation.get(), assignment_digest: d("fixture readout assignment").to_string() })?;
    let (mut caller, listener) = caller(fixture, prefix, spec).await?;
    let server = tokio::spawn(issuer::serve_once(listener, |request| {
        let mut response = issuer::response(request)?;
        let NeuronFeatureGrantOutcomeV2::Granted { grant } = &mut response.result else { return Err("fixture grant expected".into()); };
        grant.grant.grant_id = format!("readout-{}", request.validate()?.digest());
        grant.grant.nonce = request.plan_digest;
        grant.signature = SigningKey::from_bytes(&[23; 32]).sign(&grant.grant.signing_bytes()?).to_bytes().to_vec();
        Ok(serde_json::to_value(response)?)
    }));
    let attempt = fixture.file(&format!("{prefix}-attempt-{}", input.operation_id))?;
    attempt.sync_all()?;
    File::open(fixture.root.path())?.sync_all()?;
    let mut clock = input.monotonic_micros + 10;
    let receipt = caller.dispatch_hcsn_numeric32(run, HcsnNumeric32DispatchV1 { provider, source, context: &context,
        control, attempt_file: attempt, resources: NeuronHostResourceSampleV1::default(), prepared: *prepared },
        || { clock += 10; clock }).await?;
    assert_eq!(server.await??.validate()?.digest(), plan.digest());
    assert!(!receipt.authority.grants_any());
    println!("HEPTA_READOUT_REAL event={} generation={} latency_us={} rss={} queue_us={}", input.operation_id,
        spec.definition.runtime.generation.get(), receipt.cost.model_latency_micros, receipt.cost.resident_bytes, receipt.cost.queue_age_micros);
    Ok((receipt, context))
}
