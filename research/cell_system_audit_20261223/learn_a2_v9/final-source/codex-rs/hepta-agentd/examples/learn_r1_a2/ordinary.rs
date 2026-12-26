//! Original durable control, metrics, attempt and single-partition Cell owners.
use super::canonical;
use super::cell::Parameters;
use super::cell::Stage;
use super::cell::{self};
use super::clock::Clock;
use super::contract::Invocation;
use super::contract::SharedProfile;
use super::features;
use super::head::Head;
use super::issuer;
use super::ledger::Ledger;
use super::publication::Published;
use super::scorer::Scorer;
use anyhow::Result;
use anyhow::ensure;
use codex_hepta_agentd::*;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::durable_control::Assignment;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::InferenceRequest;
use codex_hepta_infer_core::durable_control::Reservation;
use codex_hepta_infer_core::neuron_feature_request_digest_v1;
use codex_hepta_infer_core::sequence_feature_v3::ImmutableFeatureSequenceV3;
use codex_hepta_infer_worker_host::final_use_authorizer::UnixFinalUseAuthorizer;
use codex_hepta_infer_worker_host::neuron_microbatch::NeuronHostResourceSampleV1;
use codex_hepta_infer_worker_host::*;
use codex_hepta_intuition::CanonicalRiskRuleV1;
use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use std::fs::File;
use std::fs::OpenOptions;
use std::os::unix::fs::OpenOptionsExt;
use std::path::Path;
use std::sync::Arc;
use std::sync::Mutex;

pub const RECORD_CAP: usize = 192;
fn id(s: &str) -> StableId {
    StableId::new(s).expect("fixed research ID")
}
fn original(root: &Path, name: &str) -> Result<File> {
    Ok(OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .mode(0o600)
        .open(root.join(name))?)
}
pub fn provider(
    head: &Head,
    sequence: Arc<ImmutableFeatureSequenceV3>,
    runtime: &SequenceReaderRuntimeV1,
    ledger: &mut Ledger,
) -> Result<SequenceReaderProviderV1> {
    ledger.begin_head_decode()?;
    let loaded = LoadedSequenceHeadV1::load(
        File::open(ledger.root().join("SELECTED_HEAD.bytes"))?,
        head.identity.json_sha256.parse()?,
    )?;
    ledger.account_read(head.bytes.len() as u64, 1)?;
    Ok(SequenceReaderProviderV1::bind(
        loaded,
        sequence,
        runtime.clone(),
        cell::config(),
    )?)
}
/// One pre-dispatch child window under the unchanged original chunk/run cutoff.
/// Millisecond rounding only shortens the original neural-stage allowance.
#[derive(Clone, Debug, serde::Serialize)]
pub struct WindowDeadline {
    pub prepared_at: super::clock::Sample,
    pub original_neural_budget_micros: u64,
    pub parent_deadline_micros: u64,
    pub parent_expires_unix_ms: u64,
    pub span_millis: u64,
    pub deadline_micros: u64,
    pub deadline_unix_ms: u64,
}
impl WindowDeadline {
    fn bind(clock: &Clock, budget: u64) -> Result<Self> {
        ensure!(
            budget == 10_000_000,
            "original canonical fixture neural budget"
        );
        let prepared_at = clock.sample()?;
        let now_micros = prepared_at.monotonic_ns / 1000;
        let parent_deadline_micros = clock.deadline_micros();
        let parent_expires_unix_ms = clock.expiry_ms();
        let mono_remaining = parent_deadline_micros
            .checked_sub(now_micros)
            .ok_or_else(|| anyhow::anyhow!("original parent monotonic deadline"))?;
        let wall_remaining = parent_expires_unix_ms
            .checked_sub(prepared_at.unix_ms)
            .ok_or_else(|| anyhow::anyhow!("original parent wall deadline"))?;
        let span_millis = (budget / 1000)
            .min(mono_remaining / 1000)
            .min(wall_remaining);
        ensure!(
            span_millis > 0,
            "original parent has no whole millisecond child budget"
        );
        let deadline_micros = now_micros
            .checked_add(
                span_millis
                    .checked_mul(1000)
                    .ok_or_else(|| anyhow::anyhow!("child span"))?,
            )
            .ok_or_else(|| anyhow::anyhow!("child deadline"))?;
        let deadline_unix_ms = prepared_at
            .unix_ms
            .checked_add(span_millis)
            .ok_or_else(|| anyhow::anyhow!("child wall deadline"))?;
        Ok(Self {
            prepared_at,
            original_neural_budget_micros: budget,
            parent_deadline_micros,
            parent_expires_unix_ms,
            span_millis,
            deadline_micros,
            deadline_unix_ms,
        })
    }
    pub fn require_current(&self, clock: &Clock) -> Result<()> {
        let now = clock.sample()?;
        ensure!(
            now.monotonic_ns / 1000 < self.deadline_micros && now.unix_ms < self.deadline_unix_ms,
            "original per-window deadline expired; no replacement window"
        );
        Ok(())
    }
}
pub struct Prepared {
    pub stage: Stage,
    pub request: NeuronFeatureRequestV1,
    pub context: SequenceReaderPlanContextV1,
    pub plan_digest: Digest32,
    pub captured: Arc<Mutex<Vec<CellWitnessedCheckpointV1>>>,
    pub window_deadline: WindowDeadline,
}
pub fn prepare(
    input: &Invocation,
    profile: &SharedProfile,
    value: &canonical::Fixture,
    index: usize,
    head: &Head,
    sequence: Arc<ImmutableFeatureSequenceV3>,
    provider: SequenceReaderProviderV1,
    runtime: &SequenceReaderRuntimeV1,
    published: &Published,
    parameters: &Parameters,
    socket: &Path,
    clock: &Clock,
    ledger: &mut Ledger,
) -> Result<Prepared> {
    let root = ledger.root().join("cell-owner");
    if index == 0 {
        std::fs::create_dir(&root)?;
        use std::os::unix::fs::PermissionsExt;
        std::fs::set_permissions(&root, std::fs::Permissions::from_mode(0o700))?;
    }
    let readout = CellSequenceReadoutV1::new(5, 0)?;
    let reader = CellSequenceReaderV1::bind(
        &provider,
        readout,
        features::source_frontier(input, profile)?,
    )?;
    let window_deadline = WindowDeadline::bind(clock, value.request.budget.neural_micros)?;
    let now = &window_deadline.prepared_at;
    let step = CellStepInputV1 {
        operation_id: canonical_agentd_cell_operation_id_v1(
            &canonical::neural_input(value, window_deadline.original_neural_budget_micros)?,
            &parameters.scope,
            features::source_frontier(input, profile)?,
        )?,
        scope: parameters.scope.clone(),
        source_frontier: features::source_frontier(input, profile)?,
        objective_digest: value.request.snapshot.objective_digest(),
        ndu_snapshot_digest: value.inputs.neural_tick.ndu_digest,
        monotonic_micros: now.monotonic_ns / 1000,
        deadline_micros: window_deadline.deadline_micros,
        observation: reader.observation_bytes(),
        candidates: parameters
            .definition
            .candidates
            .iter()
            .map(|r| CellCandidateMaskV1 {
                candidate_id: r.candidate_id.clone(),
                allowed: true,
            })
            .collect(),
    };
    let witness = FileAnchorWitnessStore::open(
        original(&root, "witness")?,
        JournalScope {
            scope_digest: parameters.scope.digest(),
            objective_digest: step.objective_digest,
        },
        Generation::new(1)?,
        RECORD_CAP,
    )?;
    let run = CellPopulationRunV1::open(
        original(&root, "journal")?,
        witness,
        vec![CellJournalPartitionV1 {
            scope: parameters.scope.clone(),
            definition: parameters.definition.clone(),
            source_frontier: step.source_frontier,
            writer_epoch: 1,
        }],
        RECORD_CAP,
    )?;
    let pending =
        run.prepare_deferred_step(&reader, step.clone(), clock.sample()?.monotonic_ns / 1000)?;
    let CellDeferredPreparationV1::Ready(prepared) = pending else {
        anyhow::bail!("preplanned new window unexpectedly replayed; no replacement operation");
    };
    let request = prepared.feature_request();
    let context = SequenceReaderPlanContextV1 {
        request_id: request.request_id.clone(),
        worker_id: id("research.har.worker"),
        reservation_id: StableId::new(format!("reservation.{index:03}"))?,
        deadline_unix_ms: window_deadline.deadline_unix_ms,
        scope_digest: parameters.scope.digest(),
        ndu_snapshot_digest: step.ndu_snapshot_digest,
    };
    let plan = reader.freeze_cell_plan(&request, &context)?;
    let plan_digest = plan.digest();
    let mut control = DurableInferenceControl::open(root.join("control"), 64)?;
    let submitted = control.submit(
        clock.sample()?.unix_ms,
        InferenceRequest {
            request_id: context.request_id.to_string(),
            principal_id: "research.har.subject".into(),
            model_digest: plan.runtime().model_manifest_digest.to_string(),
            payload_digest: neuron_feature_request_digest_v1(plan.request())?.to_string(),
            maximum_tokens: 1,
            deadline_ms: window_deadline.deadline_unix_ms,
            semantic_digest: plan_digest.to_string(),
        },
    )?;
    let reserved = control.reserve(
        clock.sample()?.unix_ms,
        context.request_id.as_str(),
        submitted.revision,
        Reservation {
            reservation_id: context.reservation_id.to_string(),
            quota_units: 1,
            maximum_tokens: 1,
            authority_epoch: 1,
            valid_until_ms: window_deadline.deadline_unix_ms,
        },
    )?;
    control.assign(
        context.request_id.as_str(),
        reserved.revision,
        Assignment {
            worker_id: context.worker_id.to_string(),
            worker_generation: 1,
            assignment_digest: Digest32::of_parts(&[
                b"hepta.research.har.assignment.v1\0",
                plan_digest.as_array(),
            ])
            .to_string(),
        },
    )?;
    let metrics = NeuronMetricsGroupCommitWriterV1::open(
        original(&root, "metrics")?,
        parameters.scope.digest(),
        Generation::new(1)?,
    )?;
    ensure!(
        metrics.completed_execution_count() == index,
        "original previous executions, no reset"
    );
    let authorizer =
        UnixFinalUseAuthorizer::from_config(issuer::config(&root, socket.to_path_buf()))
            .map_err(anyhow::Error::from_boxed)?;
    let host = authorizer.into_sequence_reader_host(
        context.worker_id.clone(),
        Generation::new(1)?,
        parameters.scope.digest(),
        metrics,
    )?;
    let attempt_file = OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(root.join(format!("attempt-{index:03}")))?;
    attempt_file.sync_all()?;
    File::open(&root)?.sync_all()?;
    let mut loaded = AgentdCellParameterReaderV1::load(
        AgentdCellParameterOwnersV1 {
            parameters: Arc::clone(&parameters.owner),
            artifacts: Arc::clone(&published.artifacts),
        },
        parameters.selection(),
        published.inputs()?,
        clock.millisecond_reader(),
    )?;
    ledger.account_read(published.payload_bytes(), 0)?;
    ensure!(
        loaded.head_bytes() == head.bytes.as_slice(),
        "exact original three-component owner payload"
    );
    loaded.require_current()?;
    ledger.begin_head_decode()?;
    let prepared = PreparedSequenceParameterCellV1::bind(
        loaded,
        sequence,
        runtime.clone(),
        cell::config(),
        0,
    )?;
    ledger.account_read(0, 1)?;
    let captured = Arc::new(Mutex::new(Vec::new()));
    let sample = clock.sample()?;
    let stage = prepared.into_stage(AgentdSequenceParameterStageOwnersV1 {
        run,
        host,
        control,
        context: context.clone(),
        attempt_file,
        resources: NeuronHostResourceSampleV1 {
            process_cpu_micros: None,
            resident_bytes: Some(sample.resident_bytes),
            lock_wait_micros: None,
        },
        step,
        clock_micros: clock.microsecond_reader(),
        scorer: Scorer(Arc::clone(&captured), CanonicalRiskRuleV1::HighOnlySlowPath),
    })?;
    window_deadline.require_current(clock)?;
    Ok(Prepared {
        stage,
        request,
        context,
        plan_digest,
        captured,
        window_deadline,
    })
}
pub fn readback(
    root: &Path,
    context: &SequenceReaderPlanContextV1,
    request: &NeuronFeatureRequestV1,
    index: usize,
) -> Result<codex_hepta_infer_core::NeuronFeatureReceiptV1> {
    let root = root.join("cell-owner");
    let control = DurableInferenceControl::open(root.join("control"), 64)?;
    let record = control
        .neuron_feature_record(request)?
        .ok_or_else(|| anyhow::anyhow!("original feature intent absent"))?;
    let receipt = record
        .receipt
        .clone()
        .ok_or_else(|| anyhow::anyhow!("original feature observation remains unresolved"))?;
    let metrics = NeuronMetricsGroupCommitWriterV1::open(
        original(&root, "metrics")?,
        context.scope_digest,
        Generation::new(1)?,
    )?;
    ensure!(
        metrics.completed_execution_count() == index + 1,
        "exact original cumulative completed model count"
    );
    Ok(receipt)
}
