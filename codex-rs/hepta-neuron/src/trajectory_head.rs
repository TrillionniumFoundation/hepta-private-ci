//! Bounded behavioral-cloning observations over the existing action-head contract.
//! Source declarations and digests preserve provenance; they do not authenticate
//! teachers, grant source permission, or authorize candidate adoption.

use std::collections::BTreeMap;
use std::fmt;
use std::io;
use std::sync::Arc;

use codex_hepta_infer_core::durable_control::capture::native_capture_record_digest_v1;
use codex_hepta_infer_core::durable_control::native::NativeBoundaryStatus;
use codex_hepta_infer_core::durable_control::native::NativeReservationState;
use codex_hepta_infer_core::durable_control::native::NativeRunRecord;
use codex_hepta_infer_core::durable_control::native::NativeRunStatus;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Digest32Builder;
use codex_hepta_types::StableId;

use crate::HeadLearningContractV1;
use crate::HeadLearningErrorV1;
use crate::HeadStatisticsV1;
use crate::HeadTrainingRowV1;
use crate::SharedFeatureBatchV1;
use crate::TrajectoryCampaignObservationV1;
use crate::anchored_head_ridge_objective_v1;

pub const MAX_TRAJECTORY_HEAD_SAMPLES_V1: usize = 4_096;
const MAX_NATIVE_RECORD_BYTES: usize = 256 * 1024;
const Q24: i64 = 1 << 24;

/// Capture-owner declarations. A namespace identifies the actual capture owner
/// or endpoint, not a server display name. Versions never establish permission.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TrajectorySourceV1 {
    pub namespace_digest: Digest32,
    pub schema_digest: Digest32,
    pub host_version_digest: Digest32,
    pub teacher_id: StableId,
    pub teacher_provider: StableId,
    pub teacher_model: StableId,
    pub teacher_version_digest: Digest32,
    pub episode_id: StableId,
    pub occurrence_id: StableId,
}

/// Exact observed label -> declared action ID. No fuzzy matching or inferred
/// task success is permitted. At most 64 aliases, each at most 256 bytes.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TrajectoryActionMapV1 {
    pub source_schema_digest: Digest32,
    pub label_to_action: BTreeMap<String, StableId>,
}

/// An explicit feature-projection declaration, not proof of feature truth.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TrajectoryProjectionV1 {
    pub source_record_digest: Digest32,
    pub input_digest: Digest32,
    pub feature_digest: Digest32,
    pub profile_digest: Digest32,
}

pub struct TrajectoryHeadObservationV1<'a> {
    pub source: &'a TrajectorySourceV1,
    pub action_map: &'a TrajectoryActionMapV1,
    pub projection: &'a TrajectoryProjectionV1,
    pub contract: &'a HeadLearningContractV1,
    pub features: &'a SharedFeatureBatchV1,
    pub cell_id: &'a StableId,
}

#[derive(Clone, Copy)]
pub(crate) enum TrajectoryHeadBindingV1<'a, 'b> {
    FixedContract(&'a TrajectoryHeadObservationV1<'b>),
    Campaign(&'a TrajectoryCampaignObservationV1<'b>),
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TrajectoryHeadProvenanceV1 {
    pub source: TrajectorySourceV1,
    pub sample_id: Digest32,
    pub action_id: StableId,
    pub source_record_digest: Digest32,
    pub action_map_digest: Digest32,
    pub projection_digest: Digest32,
    pub encoder_request_id: StableId,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TrajectoryHeadSampleV1 {
    contract_digest: Digest32,
    features_q24: Vec<i64>,
    targets_q24: Vec<i64>,
    provenance: TrajectoryHeadProvenanceV1,
}

#[derive(Clone, Eq, PartialEq)]
pub struct TrajectoryHeadBatchV1 {
    // Exact rows already constructed from the sealed observations, never recovered
    // from moments. Canonical sample order preserves permutation invariance.
    rows: Arc<[HeadTrainingRowV1]>,
    statistics: HeadStatisticsV1,
    provenance: Vec<TrajectoryHeadProvenanceV1>,
    digest: Digest32,
}

impl fmt::Debug for TrajectoryHeadBatchV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        // Retained original rows are not added to the existing Debug surface.
        f.debug_struct("TrajectoryHeadBatchV1")
            .field("statistics", &self.statistics)
            .field("provenance", &self.provenance)
            .field("digest", &self.digest)
            .finish()
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum TrajectoryHeadErrorV1 {
    Capacity,
    InvalidSource,
    InvalidMapping,
    UnknownAction,
    ContractMismatch,
    ProjectionMismatch,
    SourceBindingMismatch,
    MissingObservation,
    IncompleteNative,
    UnsuccessfulNative {
        status: NativeRunStatus,
        boundary: NativeBoundaryStatus,
    },
    InvalidWire,
    RpcError,
    ToolError,
    IncompleteResult,
    Statistics(HeadLearningErrorV1),
}

impl fmt::Display for TrajectoryHeadErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}
impl std::error::Error for TrajectoryHeadErrorV1 {}
impl From<HeadLearningErrorV1> for TrajectoryHeadErrorV1 {
    fn from(value: HeadLearningErrorV1) -> Self {
        Self::Statistics(value)
    }
}

/// Unit-weight one-hot Q24 action choice, under anchored squared-loss ridge.
/// This target is neither a reward nor evidence that the chosen tool succeeded.
pub fn trajectory_head_target_units_v1() -> Digest32 {
    Digest32::of_bytes(b"hepta.trajectory-head.one-hot-action.q24.v1\0")
}

impl TrajectoryHeadSampleV1 {
    pub fn provenance(&self) -> &TrajectoryHeadProvenanceV1 {
        &self.provenance
    }

    /// Read an already-owned native record; never dispatch or mutate a ledger.
    pub fn from_native(
        observed: &TrajectoryHeadObservationV1<'_>,
        record: &NativeRunRecord,
    ) -> Result<Self, TrajectoryHeadErrorV1> {
        let (record_digest, label) = validated_native_label_v1(observed.source, record)?;
        Self::from_label(observed, record_digest, label)
    }

    pub(crate) fn from_label(
        observed: &TrajectoryHeadObservationV1<'_>,
        record_digest: Digest32,
        label: &str,
    ) -> Result<Self, TrajectoryHeadErrorV1> {
        Self::from_bound_label(
            TrajectoryHeadBindingV1::FixedContract(observed),
            record_digest,
            label,
        )
    }

    pub(crate) fn from_bound_label(
        binding: TrajectoryHeadBindingV1<'_, '_>,
        record_digest: Digest32,
        label: &str,
    ) -> Result<Self, TrajectoryHeadErrorV1> {
        let observed = match binding {
            TrajectoryHeadBindingV1::FixedContract(observed) => observed,
            TrajectoryHeadBindingV1::Campaign(bound) => &bound.observation,
        };
        use TrajectoryHeadErrorV1 as E;
        let source = observed.source;
        if [
            source.namespace_digest,
            source.schema_digest,
            source.host_version_digest,
            source.teacher_version_digest,
        ]
        .into_iter()
        .any(Digest32::is_zero)
        {
            return Err(E::InvalidSource);
        }
        let contract = observed.contract;
        let contract_digest = contract.digest()?;
        if contract.target_units_digest != trajectory_head_target_units_v1()
            || contract.objective_digest != anchored_head_ridge_objective_v1()
        {
            return Err(E::ContractMismatch);
        }
        let mapping = observed.action_map;
        if mapping.source_schema_digest != source.schema_digest
            || !(1..=64).contains(&mapping.label_to_action.len())
            || mapping.label_to_action.iter().any(|(key, action)| {
                key.is_empty() || key.len() > 256 || !contract.action_ids.contains(action)
            })
        {
            return Err(E::InvalidMapping);
        }
        let action = mapping.label_to_action.get(label).ok_or(E::UnknownAction)?;
        let feature = observed.features;
        let projection = observed.projection;
        if record_digest.is_zero()
            || projection.profile_digest.is_zero()
            || projection.source_record_digest != record_digest
            || projection.input_digest != feature.input_digest()
            || projection.feature_digest != feature.feature_digest()
            || feature.encoder_digest() != contract.encoder_digest
            || (matches!(binding, TrajectoryHeadBindingV1::FixedContract(_))
                && feature.generation() != contract.generation)
        {
            return Err(E::ProjectionMismatch);
        }
        let values = feature
            .features_for_cell(observed.cell_id)
            .ok_or(E::ProjectionMismatch)?;
        if values.len() != contract.feature_width {
            return Err(E::ProjectionMismatch);
        }
        let mut targets_q24 = vec![0; contract.action_ids.len()];
        let index = contract
            .action_ids
            .iter()
            .position(|value| value == action)
            .ok_or(E::InvalidMapping)?;
        targets_q24[index] = Q24;
        let mut sample = Digest32Builder::default();
        sample.update(b"hepta.trajectory-head.capture-occurrence.v1\0");
        sample.update(source.namespace_digest.as_array());
        framed(&mut sample, source.episode_id.as_str().as_bytes());
        framed(&mut sample, source.occurrence_id.as_str().as_bytes());
        let mut map = Digest32Builder::default();
        map.update(b"hepta.trajectory-head.action-map.v1\0");
        map.update(mapping.source_schema_digest.as_array());
        map.update(&(mapping.label_to_action.len() as u64).to_be_bytes());
        for (key, value) in &mapping.label_to_action {
            framed(&mut map, key.as_bytes());
            framed(&mut map, value.as_str().as_bytes());
        }
        let mut projected = Digest32Builder::default();
        projected.update(b"hepta.trajectory-head.projection.v1\0");
        for pin in [
            projection.source_record_digest,
            projection.input_digest,
            projection.feature_digest,
            projection.profile_digest,
        ] {
            projected.update(pin.as_array());
        }
        let projection_digest = match binding {
            TrajectoryHeadBindingV1::FixedContract(_) => projected.finish(),
            TrajectoryHeadBindingV1::Campaign(bound) => {
                bound.projection_digest(projected.finish(), contract_digest)?
            }
        };
        Ok(Self {
            contract_digest,
            features_q24: values.to_vec(),
            targets_q24,
            provenance: TrajectoryHeadProvenanceV1 {
                source: source.clone(),
                sample_id: sample.finish(),
                action_id: action.clone(),
                source_record_digest: record_digest,
                action_map_digest: map.finish(),
                projection_digest,
                encoder_request_id: feature.request_id().clone(),
            },
        })
    }
}

pub(crate) fn validated_native_label_v1<'a>(
    source: &TrajectorySourceV1,
    record: &'a NativeRunRecord,
) -> Result<(Digest32, &'a str), TrajectoryHeadErrorV1> {
    use TrajectoryHeadErrorV1 as E;
    let output = record.observation.as_ref().ok_or(E::MissingObservation)?;
    if !output.succeeded() {
        return Err(E::UnsuccessfulNative {
            status: output.status,
            boundary: output.boundary_status,
        });
    }
    if record.state != NativeReservationState::Released
        || record.cancel_requested
        || record.pre_dispatch_stop.is_some()
        || record.dispatch_rejection.is_some()
    {
        return Err(E::IncompleteNative);
    }
    let dispatch = record.dispatch.as_ref().ok_or(E::IncompleteNative)?;
    // Count before calling the existing serializer/digest, without allocating
    // an unbounded second copy of caller-owned source strings.
    serde_json::to_writer(BoundedRecordWriter(0), record).map_err(|_| E::Capacity)?;
    if dispatch.protocol_id.as_deref() != Some("codex.app-server.v2")
        || record.request.request_id != source.occurrence_id.as_str()
        || record.request.principal_id != source.teacher_id.as_str()
        || record.request.model != source.teacher_model.as_str()
        || output.model != record.request.model
        || output.model_provider != source.teacher_provider.as_str()
        || output.model_provider != dispatch.model_provider
        || dispatch.thread_id != source.episode_id.as_str()
        || output.thread_id != dispatch.thread_id
        || record.turn_id.as_deref() != Some(output.turn_id.as_str())
        || dispatch.app_server_version.as_ref().is_none_or(|version| {
            version.is_empty()
                || Digest32::of_bytes(version.as_bytes()) != source.host_version_digest
        })
        || !nonzero_digest(dispatch.codex_request_digest.as_deref())
        || !nonzero_digest(output.codex_terminal_correlation_digest.as_deref())
    {
        return Err(E::SourceBindingMismatch);
    }
    let record_digest = native_capture_record_digest_v1(record).map_err(|_| E::InvalidWire)?;
    Ok((record_digest, output.output.as_str()))
}

impl TrajectoryHeadBatchV1 {
    pub fn from_samples(
        contract: &HeadLearningContractV1,
        samples: &[TrajectoryHeadSampleV1],
    ) -> Result<Self, TrajectoryHeadErrorV1> {
        if samples.is_empty() || samples.len() > MAX_TRAJECTORY_HEAD_SAMPLES_V1 {
            return Err(TrajectoryHeadErrorV1::Capacity);
        }
        let contract_digest = contract.digest()?;
        if samples
            .iter()
            .any(|sample| sample.contract_digest != contract_digest)
        {
            return Err(TrajectoryHeadErrorV1::ContractMismatch);
        }
        let mut rows = samples
            .iter()
            .map(|sample| HeadTrainingRowV1 {
                sample_id: sample.provenance.sample_id,
                features_q24: sample.features_q24.clone(),
                targets_q24: sample.targets_q24.clone(),
            })
            .collect::<Vec<_>>();
        rows.sort_by_key(|row| row.sample_id);
        // Existing statistics enforce the exact sample identities and ranges;
        // no shadow merge or alternate numerical contract is introduced.
        let statistics = HeadStatisticsV1::from_rows(contract.clone(), &rows)?;
        let mut provenance = samples
            .iter()
            .map(|sample| sample.provenance.clone())
            .collect::<Vec<_>>();
        provenance.sort_by_key(|value| value.sample_id);
        let mut digest = Digest32Builder::default();
        digest.update(b"hepta.trajectory-head.batch.v1\0");
        digest.update(statistics.digest()?.as_array());
        digest.update(&(provenance.len() as u64).to_be_bytes());
        for value in &provenance {
            provenance_digest(&mut digest, value);
        }
        Ok(Self {
            rows: Arc::from(rows.into_boxed_slice()),
            statistics,
            provenance,
            digest: digest.finish(),
        })
    }

    pub(crate) fn rows(&self) -> &[HeadTrainingRowV1] { &self.rows }

    /// Retained row slice/one Arc handle and feature/target vector capacities.
    /// Excludes allocator/Arc-control overhead, statistics, provenance and
    /// construction peak. Cloned batches share rows; this is not permission/RSS.
    pub fn retained_rows_bytes(&self) -> u64 {
        let buffers = self.rows.iter().map(|row| {
            (row.features_q24.capacity() + row.targets_q24.capacity()) as u64 * 8
        }).sum::<u64>();
        buffers + std::mem::size_of_val(&self.rows) as u64
            + std::mem::size_of_val(self.rows.as_ref()) as u64
    }

    pub fn statistics(&self) -> &HeadStatisticsV1 {
        &self.statistics
    }
    pub fn provenance(&self) -> &[TrajectoryHeadProvenanceV1] {
        &self.provenance
    }
    pub fn digest(&self) -> Digest32 {
        self.digest
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

fn framed(digest: &mut Digest32Builder, bytes: &[u8]) {
    digest.update(&(bytes.len() as u64).to_be_bytes());
    digest.update(bytes);
}

fn provenance_digest(digest: &mut Digest32Builder, value: &TrajectoryHeadProvenanceV1) {
    let source = &value.source;
    for pin in [
        value.sample_id,
        value.source_record_digest,
        value.action_map_digest,
        value.projection_digest,
        source.namespace_digest,
        source.schema_digest,
        source.host_version_digest,
        source.teacher_version_digest,
    ] {
        digest.update(pin.as_array());
    }
    for id in [
        &source.teacher_id,
        &source.teacher_provider,
        &source.teacher_model,
        &source.episode_id,
        &source.occurrence_id,
        &value.action_id,
        &value.encoder_request_id,
    ] {
        framed(digest, id.as_str().as_bytes());
    }
}

fn nonzero_digest(value: Option<&str>) -> bool {
    value
        .and_then(|text| text.parse::<Digest32>().ok())
        .is_some_and(|digest| !digest.is_zero())
}

struct BoundedRecordWriter(usize);
impl io::Write for BoundedRecordWriter {
    fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
        self.0 = self
            .0
            .checked_add(bytes.len())
            .ok_or_else(|| io::Error::other("record size"))?;
        if self.0 > MAX_NATIVE_RECORD_BYTES {
            return Err(io::Error::other("record size"));
        }
        Ok(bytes.len())
    }
    fn flush(&mut self) -> io::Result<()> {
        Ok(())
    }
}

#[cfg(test)]
#[path = "trajectory_head_tests.rs"]
pub(crate) mod tests;
