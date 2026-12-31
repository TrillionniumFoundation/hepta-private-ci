//! Explicit bounded-JSON representation of the supported Sparse Cell family.
//! Serde remote definitions reconstruct the actual repository types; no state
//! checkpoint or eligibility can be supplied by the descriptor.

use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

pub(super) mod digest {
    use super::*;
    pub fn serialize<S: serde::Serializer>(value: &Digest32, out: S) -> Result<S::Ok, S::Error> {
        out.serialize_str(&value.to_string())
    }
    pub fn deserialize<'de, D: serde::Deserializer<'de>>(input: D) -> Result<Digest32, D::Error> {
        let value: Digest32 = String::deserialize(input)?
            .parse()
            .map_err(serde::de::Error::custom)?;
        if value.is_zero() {
            return Err(serde::de::Error::custom("zero Cell source digest"));
        }
        Ok(value)
    }
}

pub(super) mod id {
    use super::*;
    pub fn serialize<S: serde::Serializer>(value: &StableId, out: S) -> Result<S::Ok, S::Error> {
        out.serialize_str(value.as_str())
    }
    pub fn deserialize<'de, D: serde::Deserializer<'de>>(input: D) -> Result<StableId, D::Error> {
        StableId::new(String::deserialize(input)?).map_err(serde::de::Error::custom)
    }
}

pub(super) mod generation {
    use super::*;
    pub fn serialize<S: serde::Serializer>(value: &Generation, out: S) -> Result<S::Ok, S::Error> {
        out.serialize_u64(value.get())
    }
    pub fn deserialize<'de, D: serde::Deserializer<'de>>(input: D) -> Result<Generation, D::Error> {
        Generation::new(u64::deserialize(input)?).map_err(serde::de::Error::custom)
    }
}

#[derive(Serialize, Deserialize)]
#[serde(remote = "JournalAnchor", deny_unknown_fields)]
pub(super) struct Anchor {
    sequence: u64,
    #[serde(with = "digest")]
    checkpoint_digest: Digest32,
}

#[derive(Serialize, Deserialize)]
#[serde(remote = "JournalScope", deny_unknown_fields)]
pub(super) struct WitnessScope {
    #[serde(with = "digest")]
    scope_digest: Digest32,
    #[serde(with = "digest")]
    objective_digest: Digest32,
}

#[derive(Serialize, Deserialize)]
#[serde(remote = "CellScopeV1", deny_unknown_fields)]
struct Scope {
    #[serde(with = "id")]
    agent_id: StableId,
    #[serde(with = "id")]
    cell_id: StableId,
    #[serde(with = "id")]
    run_id: StableId,
    #[serde(with = "digest")]
    principal_digest: Digest32,
}

#[derive(Serialize, Deserialize)]
#[serde(remote = "CellHistoricalCheckpointQueryV1", deny_unknown_fields)]
pub(super) struct Action {
    #[serde(with = "Anchor")]
    commit_frame_anchor: JournalAnchor,
    #[serde(with = "Scope")]
    scope: CellScopeV1,
    #[serde(with = "id")]
    operation_id: StableId,
    #[serde(with = "digest")]
    semantic_request_digest: Digest32,
}

#[derive(Serialize, Deserialize)]
#[serde(remote = "InhibitoryEdge", deny_unknown_fields)]
struct Edge {
    source: usize,
    target: usize,
    weight_q24: i64,
}

mod edges {
    use super::*;
    #[derive(Serialize, Deserialize)]
    #[serde(transparent)]
    struct Item(#[serde(with = "Edge")] InhibitoryEdge);
    pub fn serialize<S: serde::Serializer>(
        values: &[InhibitoryEdge],
        out: S,
    ) -> Result<S::Ok, S::Error> {
        values
            .iter()
            .cloned()
            .map(Item)
            .collect::<Vec<_>>()
            .serialize(out)
    }
    pub fn deserialize<'de, D: serde::Deserializer<'de>>(
        input: D,
    ) -> Result<Vec<InhibitoryEdge>, D::Error> {
        Ok(Vec::<Item>::deserialize(input)?
            .into_iter()
            .map(|item| item.0)
            .collect())
    }
}

#[derive(Serialize, Deserialize)]
#[serde(remote = "SparseConfig", deny_unknown_fields)]
struct Native {
    #[serde(with = "digest")]
    model_digest: Digest32,
    #[serde(with = "digest")]
    normalization_digest: Digest32,
    #[serde(with = "generation")]
    generation: Generation,
    width: usize,
    top_k: usize,
    temporal_decay_q24: i64,
    inhibition_gain_q24: i64,
    #[serde(with = "edges")]
    inhibition: Vec<InhibitoryEdge>,
    activity_decay_q24: i64,
    target_activity_q24: i64,
    threshold_rate_q24: i64,
    threshold_min_q24: i64,
    threshold_max_q24: i64,
    eligibility_decay_q24: i64,
}

#[derive(Serialize, Deserialize)]
#[serde(remote = "NeuronCalibrationProfileV1", deny_unknown_fields)]
struct Calibration {
    #[serde(with = "digest")]
    calibration_artifact_digest: Digest32,
    #[serde(with = "digest")]
    ood_artifact_digest: Digest32,
    #[serde(with = "generation")]
    generation: Generation,
    valid_from_sequence: u64,
    expires_after_sequence: u64,
    zero_confidence_error_q24: i64,
    maximum_in_domain_error_q24: i64,
    minimum_confidence_ppm: u32,
    maximum_ood_ppm: u32,
    minimum_active_ppm: u32,
    maximum_active_ppm: u32,
    maximum_projection_count: u32,
    measured_ece_ppm: u32,
    maximum_ece_ppm: u32,
    measured_false_acceptance_ppm: u32,
    maximum_false_acceptance_ppm: u32,
}

#[derive(Serialize, Deserialize)]
#[serde(remote = "NeuronResourceEnvelopeV1", deny_unknown_fields)]
struct Resources {
    p95_latency_micros: u64,
    p99_latency_micros: u64,
    transient_allocation_bytes: u64,
    checkpoint_bytes: u64,
    write_amplification_ppm: u32,
}

#[derive(Serialize, Deserialize)]
#[serde(remote = "NeuronRuntimeConfigV1", deny_unknown_fields)]
struct Runtime {
    #[serde(with = "id")]
    config_id: StableId,
    #[serde(with = "generation")]
    generation: Generation,
    #[serde(with = "id")]
    model_id: StableId,
    #[serde(with = "digest")]
    model_manifest_digest: Digest32,
    #[serde(with = "digest")]
    encoder_digest: Digest32,
    #[serde(with = "digest")]
    head_digest: Digest32,
    #[serde(with = "digest")]
    weights_digest: Digest32,
    #[serde(with = "digest")]
    tokenizer_digest: Digest32,
    #[serde(with = "digest")]
    preprocessor_digest: Digest32,
    #[serde(with = "digest")]
    quantization_digest: Digest32,
    #[serde(with = "digest")]
    runtime_digest: Digest32,
    #[serde(with = "digest")]
    device_digest: Digest32,
    #[serde(with = "digest")]
    normalization_digest: Digest32,
    #[serde(with = "digest")]
    native_config_digest: Digest32,
    input_feature_dimension: usize,
    state_width: usize,
    modulator_dimension: usize,
    #[serde(with = "Calibration")]
    calibration: NeuronCalibrationProfileV1,
    #[serde(with = "Resources")]
    resource_envelope: NeuronResourceEnvelopeV1,
}

#[derive(Serialize, Deserialize)]
#[serde(remote = "CellCandidateKindV1", rename_all = "snake_case")]
enum CandidateKind {
    Action,
    Abstain,
    SlowPath,
}

#[derive(Serialize, Deserialize)]
#[serde(remote = "CellCandidateV1", deny_unknown_fields)]
struct Candidate {
    #[serde(with = "id")]
    candidate_id: StableId,
    activation_index: usize,
    #[serde(with = "CandidateKind")]
    kind: CellCandidateKindV1,
}

mod candidates {
    use super::*;
    #[derive(Serialize, Deserialize)]
    #[serde(transparent)]
    struct Item(#[serde(with = "Candidate")] CellCandidateV1);
    pub fn serialize<S: serde::Serializer>(
        values: &[CellCandidateV1],
        out: S,
    ) -> Result<S::Ok, S::Error> {
        values
            .iter()
            .cloned()
            .map(Item)
            .collect::<Vec<_>>()
            .serialize(out)
    }
    pub fn deserialize<'de, D: serde::Deserializer<'de>>(
        input: D,
    ) -> Result<Vec<CellCandidateV1>, D::Error> {
        Ok(Vec::<Item>::deserialize(input)?
            .into_iter()
            .map(|item| item.0)
            .collect())
    }
}

#[derive(Serialize, Deserialize)]
#[serde(remote = "CellDefinitionV1", deny_unknown_fields)]
struct Definition {
    #[serde(with = "id")]
    cell_id: StableId,
    #[serde(with = "digest")]
    bundle_digest: Digest32,
    #[serde(with = "digest")]
    state_schema_digest: Digest32,
    #[serde(with = "Runtime")]
    runtime: NeuronRuntimeConfigV1,
    #[serde(with = "Native")]
    native: SparseConfig,
    #[serde(with = "candidates")]
    candidates: Vec<CellCandidateV1>,
    max_input_bytes: usize,
    max_queue_age_micros: u64,
    max_resident_bytes: u64,
}

#[derive(Serialize, Deserialize)]
#[serde(remote = "CellJournalPartitionV1", deny_unknown_fields)]
struct PartitionRecord {
    #[serde(with = "Scope")]
    scope: CellScopeV1,
    #[serde(with = "Definition")]
    definition: CellDefinitionV1,
    #[serde(with = "digest")]
    source_frontier: Digest32,
    writer_epoch: u64,
}

#[derive(Debug, Serialize, Deserialize)]
#[serde(transparent)]
pub(super) struct Partition(#[serde(with = "PartitionRecord")] pub(super) CellJournalPartitionV1);
