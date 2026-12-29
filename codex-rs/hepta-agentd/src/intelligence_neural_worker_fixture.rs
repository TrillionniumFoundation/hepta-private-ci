//! Real installed Reader/Cell/ordinary control owner. Source, lease, signing key
//! and original clock samples are explicit fixtures; computation and journals
//! use the production path. Helpers are adapted from the c128 installed-host
//! and Reader integration suites and add no production fixture constructor.
use super::*;
use codex_hepta_infer_core::durable_control::Assignment;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::InferenceRequest;
use codex_hepta_infer_core::durable_control::Reservation;
use codex_hepta_infer_core::neuron_feature_request_digest_v1;
use codex_hepta_infer_worker_host::CellSequenceCanonicalOwnerV1;
use codex_hepta_infer_worker_host::CellSequenceReadoutV1;
use codex_hepta_infer_worker_host::CellSequenceRunHostV1;
use codex_hepta_infer_worker_host::CellSequenceRunPreparationV1;
use codex_hepta_infer_worker_host::neuron_microbatch::NeuronHostResourceSampleV1;
use codex_hepta_neuron::*;
use std::fs::File;
use std::fs::OpenOptions;
use std::future::Future;
use std::os::unix::fs::OpenOptionsExt;
use std::pin::Pin;
use std::sync::Arc;
use tokio::net::UnixListener;

#[path = "intelligence_neural_issuer_fixture.rs"]
pub(super) mod issuer;
#[path = "intelligence_neural_reader_fixture.rs"]
mod reader;

pub(super) type TestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;
type ActualOwner =
    CellSequenceCanonicalOwnerV1<FileAnchorWitnessStore, Box<dyn FnMut() -> u64 + Send>>;

pub(super) struct ObservedWorkerOwner {
    actual: ActualOwner,
    pub(super) observed: std::sync::Mutex<Option<CellWitnessedCheckpointV1>>,
}

impl AgentdCanonicalNeuralOwnerV1 for ObservedWorkerOwner {
    fn execute<'a>(
        &'a self,
        request: &'a AgentdCanonicalNeuralRequestV1,
    ) -> Pin<
        Box<
            dyn Future<Output = Result<CellPopulationCommittedStepV1, AgentdCanonicalNeuralErrorV1>>
                + Send
                + 'a,
        >,
    > {
        Box::pin(async move {
            // Agentd's test crate and its worker dev-dependency have distinct
            // trait identities. The canonical request and neuron proof are the
            // same sealed core types; this wrapper calls the actual adapter.
            let committed = self
                .actual
                .execute(request)
                .await
                .map_err(|error| AgentdCanonicalNeuralErrorV1::Host(error.to_string()))?;
            *self.observed.lock().expect("observation") = Some(committed.witnessed().clone());
            Ok(committed)
        })
    }
}

pub(super) struct WorkerInstallation {
    pub(super) owner: Arc<ObservedWorkerOwner>,
    pub(super) input: CellStepInputV1,
    pub(super) listener: UnixListener,
    pub(super) plan_digest: Digest32,
}

fn new_file(root: &std::path::Path, name: &str) -> TestResult<File> {
    Ok(OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(root.join(name))?)
}

pub(super) fn install(root: &std::path::Path, fixture: &Fixture) -> TestResult<WorkerInstallation> {
    std::fs::create_dir(root)?;
    let expiry = wall_clock_ms()? + 60_000;
    let (source, definition, observation) = reader::source(expiry);
    let scope = CellScopeV1 {
        agent_id: id("agent.product"),
        cell_id: definition.cell_id.clone(),
        run_id: fixture.request.run_id.clone(),
        principal_digest: digest("fixture admitted subject"),
    };
    let input = CellStepInputV1 {
        operation_id: id("canonical.reader.operation"),
        scope: scope.clone(),
        source_frontier: digest("source-frontier"),
        objective_digest: fixture.request.snapshot.objective_digest(),
        ndu_snapshot_digest: fixture.inputs.neural_tick.ndu_digest,
        monotonic_micros: 10,
        deadline_micros: 1_000_000,
        observation,
        candidates: definition
            .candidates
            .iter()
            .map(|candidate| CellCandidateMaskV1 {
                candidate_id: candidate.candidate_id.clone(),
                allowed: true,
            })
            .collect(),
    };
    let witness = FileAnchorWitnessStore::open(
        new_file(root, "cell.witness")?,
        JournalScope {
            scope_digest: scope.digest(),
            objective_digest: input.objective_digest,
        },
        generation(1),
        /*max_records*/ 128,
    )?;
    let run = CellPopulationRunV1::open(
        new_file(root, "cell.journal")?,
        witness,
        vec![CellJournalPartitionV1 {
            scope: scope.clone(),
            definition,
            source_frontier: input.source_frontier,
            writer_epoch: 1,
        }],
        /*max_records*/ 128,
    )?;
    let (authorizer, listener) = issuer::endpoint(root)?;
    let metrics = NeuronMetricsGroupCommitWriterV1::open(
        new_file(root, "metrics")?,
        scope.digest(),
        generation(1),
    )?;
    let worker = authorizer.into_sequence_reader_host(
        id("worker"),
        generation(1),
        scope.digest(),
        metrics,
    )?;
    let control = DurableInferenceControl::open(root.join("control"), /*capacity*/ 8)?;
    let mut sample = 10;
    let clock: Box<dyn FnMut() -> u64 + Send> = Box::new(move || {
        sample += 10;
        sample
    });
    let mut host = CellSequenceRunHostV1::install(
        run,
        worker,
        control,
        source,
        scope,
        CellSequenceReadoutV1::new(/*width*/ 5, /*drive_index*/ 0)?,
        clock,
    )?;
    let prepared = match host.prepare(input.clone(), id("reservation"), expiry)? {
        CellSequenceRunPreparationV1::Ready(prepared) => *prepared,
        CellSequenceRunPreparationV1::Replayed(_) => return Err("fresh fixture operation".into()),
    };
    let context = prepared.context();
    let plan = prepared.plan();
    let plan_digest = plan.digest();
    let now = wall_clock_ms()?;
    let submitted = host.submit_inference(
        now,
        InferenceRequest {
            request_id: context.request_id.to_string(),
            principal_id: "subject".into(),
            model_digest: plan.runtime().model_manifest_digest.to_string(),
            payload_digest: neuron_feature_request_digest_v1(plan.request())?.to_string(),
            maximum_tokens: 1,
            deadline_ms: context.deadline_unix_ms,
            semantic_digest: plan.digest().to_string(),
        },
    )?;
    let reserved = host.reserve_inference(
        now,
        context.request_id.as_str(),
        submitted.revision,
        Reservation {
            reservation_id: context.reservation_id.to_string(),
            quota_units: 1,
            maximum_tokens: 1,
            authority_epoch: 1,
            valid_until_ms: context.deadline_unix_ms,
        },
    )?;
    host.assign_inference(
        context.request_id.as_str(),
        reserved.revision,
        Assignment {
            worker_id: context.worker_id.to_string(),
            worker_generation: 1,
            assignment_digest: digest("fixture assignment").to_string(),
        },
    )?;
    let attempt = new_file(root, "attempt")?;
    attempt.sync_all()?;
    File::open(root)?.sync_all()?;
    let actual = CellSequenceCanonicalOwnerV1::from_assigned(
        host,
        prepared,
        attempt,
        NeuronHostResourceSampleV1::default(),
    )?;
    Ok(WorkerInstallation {
        owner: Arc::new(ObservedWorkerOwner {
            actual,
            observed: std::sync::Mutex::new(None),
        }),
        input,
        listener,
        plan_digest,
    })
}

pub(super) fn owner_bytes(root: &std::path::Path) -> TestResult<[Vec<u8>; 5]> {
    let read = |name| std::fs::read(root.join(name));
    Ok([
        read("control")?,
        read("metrics")?,
        read("cell.journal")?,
        read("cell.witness")?,
        read("attempt")?,
    ])
}

/// Call only after dropping the runner and installed owner.
pub(super) fn completed_computations(root: &std::path::Path, scope: Digest32) -> TestResult<usize> {
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .open(root.join("metrics"))?;
    Ok(
        NeuronMetricsGroupCommitWriterV1::open(file, scope, generation(1))?
            .completed_execution_count(),
    )
}
