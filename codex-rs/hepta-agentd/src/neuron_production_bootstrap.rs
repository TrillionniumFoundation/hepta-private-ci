//! One fail-closed construction path for a signed NDU/Final-use Neuron owner,
//! separate durable business-tick intent WAL and persisted Evidence telemetry.
//!
//! This composes already independently provisioned trust and control inputs.
//! It cannot mint signing keys, authorize a model call or mark an untested
//! production route ready solely because source code exists.

use std::io;
#[cfg(any(unix, test))]
use std::path::Component;
use std::path::Path;
#[cfg(unix)]
use std::sync::Arc;

use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_evidence::metrics_group_commit::MetricsJournalErrorV1;
#[cfg(unix)]
use codex_hepta_evidence::metrics_sink::DurablePhaseMetricSinkV1;
use codex_hepta_neuron::AnchorWitnessStore;
#[cfg(unix)]
use codex_hepta_neuron::DurableNeuronEffectIntentV1;
use codex_hepta_neuron::JournalScope;
use codex_hepta_neuron::NeuronInferenceControlPort;
use codex_hepta_neuron::NeuronRuntime;
#[cfg(unix)]
use codex_hepta_types::Digest32;
#[cfg(unix)]
use codex_hepta_types::PhaseMetricEventV1;
#[cfg(unix)]
use codex_hepta_types::PhaseMetricKindV1;
#[cfg(unix)]
use codex_hepta_types::PhaseMetricSinkV1;
use codex_hepta_types::StableId;

use crate::neuron_effect_bootstrap::NeuronEffectBootstrapErrorV1;
#[cfg(unix)]
use crate::neuron_effect_bootstrap::open_owned_neuron_journal_v1;
#[cfg(unix)]
use crate::neuron_effect_bootstrap::verify_neuron_effect_scope_v1;
use crate::neuron_ndu_read::NduReadVerifierV1;
use crate::neuron_runtime::AgentdNeuronOwner;

#[cfg(unix)]
const METRICS_QUEUE_CAPACITY: usize = 4_096;
#[cfg(unix)]
const METRICS_GROUP_SIZE: usize = 128;
#[cfg(unix)]
const METRICS_FLUSH_INTERVAL_MS: u64 = 250;

#[derive(Debug)]
pub enum NeuronProductionBootstrapErrorV1 {
    InvalidPaths,
    UnsupportedPlatform,
    EffectIntent(NeuronEffectBootstrapErrorV1),
    Metrics(MetricsJournalErrorV1),
    Io(io::Error),
    NotReady,
}

impl std::fmt::Display for NeuronProductionBootstrapErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "{self:?}")
    }
}
impl std::error::Error for NeuronProductionBootstrapErrorV1 {}

impl From<NeuronEffectBootstrapErrorV1> for NeuronProductionBootstrapErrorV1 {
    fn from(value: NeuronEffectBootstrapErrorV1) -> Self {
        Self::EffectIntent(value)
    }
}
impl From<MetricsJournalErrorV1> for NeuronProductionBootstrapErrorV1 {
    fn from(value: MetricsJournalErrorV1) -> Self {
        Self::Metrics(value)
    }
}
impl From<io::Error> for NeuronProductionBootstrapErrorV1 {
    fn from(value: io::Error) -> Self {
        Self::Io(value)
    }
}

/// Both journals must be distinct filenames in the same, already provisioned
/// protected directory. Disallow lexical aliases before either journal is
/// created, so a failed composition cannot mutate an arbitrary file.
#[cfg(any(unix, test))]
fn validate_production_paths(
    effect_intent_path: &Path,
    metrics_path: &Path,
) -> Result<(), NeuronProductionBootstrapErrorV1> {
    if !effect_intent_path.is_absolute()
        || !metrics_path.is_absolute()
        || effect_intent_path == metrics_path
        || effect_intent_path.parent().is_none()
        || effect_intent_path.parent() != metrics_path.parent()
        || [effect_intent_path, metrics_path].iter().any(|path| {
            path.file_name().is_none()
                || path
                    .components()
                    .any(|component| matches!(component, Component::CurDir | Component::ParentDir))
        })
    {
        return Err(NeuronProductionBootstrapErrorV1::InvalidPaths);
    }
    Ok(())
}

/// Never treat a lost Evidence journal as an empty new installation when a
/// durable effect-intent WAL already exists. It would erase the observed
/// continuity required for recovery acceptance, even though metrics do not
/// authorize business effects.
#[cfg(unix)]
fn require_existing_effect_metrics_v1(
    effect_intent_path: &Path,
    metrics_path: &Path,
) -> Result<(), NeuronProductionBootstrapErrorV1> {
    let prior_intent = match std::fs::symlink_metadata(effect_intent_path) {
        Ok(metadata) => metadata.len() != 0,
        Err(error) if error.kind() == io::ErrorKind::NotFound => false,
        Err(error) => return Err(NeuronProductionBootstrapErrorV1::Io(error)),
    };
    if prior_intent
        && !matches!(std::fs::symlink_metadata(metrics_path), Ok(metadata) if metadata.len() != 0)
    {
        return Err(NeuronProductionBootstrapErrorV1::NotReady);
    }
    Ok(())
}

/// Returns a Neuron owner only after independently recovering the exact
/// scope/generation effect-intent WAL and durable Evidence telemetry sink.
/// Callers must still independently initialize and verify both signed
/// authorities, the NDU live frontier and the actual inference backend.
#[cfg(unix)]
#[allow(clippy::too_many_arguments)]
pub fn bootstrap_neuron_production_owner_v1<W, P>(
    runtime: NeuronRuntime<W>,
    inference_control: P,
    neuron_owner_id: StableId,
    final_use: FinalUseAuthority,
    ndu_read_verifier: NduReadVerifierV1,
    effect_intent_path: &Path,
    metrics_path: &Path,
    scope: JournalScope,
    max_records: usize,
) -> Result<AgentdNeuronOwner<W, P>, NeuronProductionBootstrapErrorV1>
where
    W: AnchorWitnessStore,
    P: NeuronInferenceControlPort,
{
    let startup = std::time::Instant::now();
    validate_production_paths(effect_intent_path, metrics_path)?;
    // The signed runtime's actual journal is the source of scope/generation
    // identity; refuse a caller-provided mismatch before creating files.
    verify_neuron_effect_scope_v1(runtime.journal_scope(), scope)?;
    // Check before either owner creates a new file; a recovered effect history
    // cannot silently replace a deleted/zero-byte Evidence journal.
    require_existing_effect_metrics_v1(effect_intent_path, metrics_path)?;
    // Open both names safely before either journal writes a nonempty header.
    // A rejected metrics path leaves a new effect-intent file empty.
    let (effect_file, effect_directory) =
        open_owned_neuron_journal_v1(effect_intent_path, /*append*/ false)?;
    let (metrics_file, metrics_directory) =
        open_owned_neuron_journal_v1(metrics_path, /*append*/ true)?;
    metrics_file.sync_all()?;
    let metric_owner_file = metrics_file.try_clone()?;
    let metric_owner_directory = metrics_directory.try_clone()?;
    let sink = Arc::new(DurablePhaseMetricSinkV1::open_file(
        metrics_file,
        /* capacity */ METRICS_QUEUE_CAPACITY,
        /* group_size */ METRICS_GROUP_SIZE,
        /* flush_interval_ms */ METRICS_FLUSH_INTERVAL_MS,
    )?);
    let generation = runtime.generation();
    let mut intent = DurableNeuronEffectIntentV1::open(effect_file, scope, generation, max_records)
        .map_err(NeuronEffectBootstrapErrorV1::from)?;
    intent
        .bind_owner_path(effect_intent_path)
        .map_err(NeuronEffectBootstrapErrorV1::from)?;
    // Fsync the exact opened directories rather than reopening their names.
    effect_directory.sync_all()?;
    metrics_directory.sync_all()?;
    intent
        .verify_bound_owner_path()
        .map_err(NeuronEffectBootstrapErrorV1::from)?;
    let owner = AgentdNeuronOwner::new_authorized_durable(
        runtime,
        inference_control,
        neuron_owner_id,
        final_use,
        ndu_read_verifier,
        intent,
    );
    // Persist a real bootstrap observation before advertising readiness.
    // Successful initialization therefore also has a nonempty Evidence journal.
    let mut operation = b"hepta.neuron.production-bootstrap.v1".to_vec();
    operation.extend_from_slice(scope.scope_digest.as_array());
    operation.extend_from_slice(scope.objective_digest.as_array());
    sink.record(PhaseMetricEventV1 {
        scope_digest: scope.scope_digest,
        operation_digest: Digest32::of_bytes(&operation),
        phase: PhaseMetricKindV1::Admission,
        latency_micros: u64::try_from(startup.elapsed().as_micros()).unwrap_or(u64::MAX),
        succeeded: true,
    })
    .map_err(|_| NeuronProductionBootstrapErrorV1::NotReady)?;
    sink.flush()
        .map_err(|_| NeuronProductionBootstrapErrorV1::NotReady)?;
    let owner = owner.with_bound_metric_sink(
        sink,
        metrics_path.to_path_buf(),
        metric_owner_file,
        metric_owner_directory,
    );
    if !owner.production_metrics_ready() {
        return Err(NeuronProductionBootstrapErrorV1::NotReady);
    }
    Ok(owner)
}

/// No audited owner-only ACL and directory-fsync contract for these journals
/// exists on unsupported platforms. Do not pretend Windows is production-ready.
#[cfg(not(unix))]
#[allow(clippy::too_many_arguments)]
pub fn bootstrap_neuron_production_owner_v1<W, P>(
    _runtime: NeuronRuntime<W>,
    _inference_control: P,
    _neuron_owner_id: StableId,
    _final_use: FinalUseAuthority,
    _ndu_read_verifier: NduReadVerifierV1,
    _effect_intent_path: &Path,
    _metrics_path: &Path,
    _scope: JournalScope,
    _max_records: usize,
) -> Result<AgentdNeuronOwner<W, P>, NeuronProductionBootstrapErrorV1>
where
    W: AnchorWitnessStore,
    P: NeuronInferenceControlPort,
{
    Err(NeuronProductionBootstrapErrorV1::UnsupportedPlatform)
}

#[cfg(test)]
#[path = "neuron_production_bootstrap_tests.rs"]
mod tests;
