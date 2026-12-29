//! Development file format shared by the example and its fixture producer.
//! Only these two role profiles are supported. The original definitions,
//! principal, request bytes and per-slot pins come from the caller.
//! No new Cell journal format, selection policy or grant is defined here.
use super::api::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde_json::Value;

type Read<T> = Result<T, &'static str>;
type Base = CellDefinitionV1<CellMixedKernelV1>;

trait Field: Sized {
    fn write(&self) -> Value;
    fn read(v: &Value) -> Read<Self>;
}

macro_rules! number {
    ($($ty:ty),+) => {$(
        impl Field for $ty {
            fn write(&self) -> Value { Value::from(*self) }
            fn read(v:&Value)->Read<Self>{serde_json::from_value(v.clone()).map_err(|_|"invalid scalar")}
        }
    )+};
}
number!(u8, u32, u64, usize, i64, bool);

impl Field for Digest32 {
    fn write(&self) -> Value {
        Value::String(self.to_string())
    }
    fn read(v: &Value) -> Read<Self> {
        v.as_str().ok_or("digest")?.parse().map_err(|_| "digest")
    }
}

impl Field for StableId {
    fn write(&self) -> Value {
        Value::from(self.as_str())
    }
    fn read(v: &Value) -> Read<Self> {
        StableId::new(v.as_str().ok_or("id")?).map_err(|_| "id")
    }
}

impl Field for Generation {
    fn write(&self) -> Value {
        self.get().write()
    }
    fn read(v: &Value) -> Read<Self> {
        Generation::new(u64::read(v)?).map_err(|_| "generation")
    }
}

impl<T: Field> Field for Vec<T> {
    fn write(&self) -> Value {
        Value::Array(self.iter().map(T::write).collect())
    }
    fn read(v: &Value) -> Read<Self> {
        v.as_array().ok_or("list")?.iter().map(T::read).collect()
    }
}

macro_rules! fields {
    ($ty:ty, $($field:ident),+ $(,)?) => {
        impl Field for $ty {
            fn write(&self) -> Value {
                Value::Object([$( (stringify!($field).to_owned(),self.$field.write()) ),+].into_iter().collect())
            }
            fn read(v:&Value)->Read<Self>{
                Ok(Self{$($field: Field::read(v.get(stringify!($field)).ok_or(stringify!($field))?)?),+})
            }
        }
    };
}

fields!(CellScopeV1, agent_id, cell_id, run_id, principal_digest);
fields!(CellCandidateMaskV1, candidate_id, allowed);
fields!(CellCandidateV1, candidate_id, activation_index, kind);
fields!(
    CellStepInputV1,
    operation_id,
    scope,
    source_frontier,
    objective_digest,
    ndu_snapshot_digest,
    monotonic_micros,
    deadline_micros,
    observation,
    candidates
);
fields!(
    CellFrontierSlotV1,
    scope,
    definition_digest,
    generation,
    writer_epoch,
    retired_epoch
);
fields!(JournalAnchor, sequence, checkpoint_digest);
fields!(
    NeuronCalibrationProfileV1,
    calibration_artifact_digest,
    ood_artifact_digest,
    generation,
    valid_from_sequence,
    expires_after_sequence,
    zero_confidence_error_q24,
    maximum_in_domain_error_q24,
    minimum_confidence_ppm,
    maximum_ood_ppm,
    minimum_active_ppm,
    maximum_active_ppm,
    maximum_projection_count,
    measured_ece_ppm,
    maximum_ece_ppm,
    measured_false_acceptance_ppm,
    maximum_false_acceptance_ppm
);
fields!(
    NeuronResourceEnvelopeV1,
    p95_latency_micros,
    p99_latency_micros,
    transient_allocation_bytes,
    checkpoint_bytes,
    write_amplification_ppm
);
fields!(
    NeuronRuntimeConfigV1,
    config_id,
    generation,
    model_id,
    model_manifest_digest,
    encoder_digest,
    head_digest,
    weights_digest,
    tokenizer_digest,
    preprocessor_digest,
    quantization_digest,
    runtime_digest,
    device_digest,
    normalization_digest,
    native_config_digest,
    input_feature_dimension,
    state_width,
    modulator_dimension,
    calibration,
    resource_envelope
);
fields!(
    TemporalTraceConfigV2,
    model_digest,
    normalization_digest,
    generation,
    width,
    time_constant_micros
);
fields!(InhibitoryEdge, source, target, weight_q24);
fields!(
    SparseConfig,
    model_digest,
    normalization_digest,
    generation,
    width,
    top_k,
    temporal_decay_q24,
    inhibition_gain_q24,
    inhibition,
    activity_decay_q24,
    target_activity_q24,
    threshold_rate_q24,
    threshold_min_q24,
    threshold_max_q24,
    eligibility_decay_q24
);
fields!(
    Base,
    cell_id,
    bundle_digest,
    state_schema_digest,
    runtime,
    native,
    candidates,
    max_input_bytes,
    max_queue_age_micros,
    max_resident_bytes
);

impl Field for CellCandidateKindV1 {
    fn write(&self) -> Value {
        Value::from(match self {
            Self::Action => "action",
            Self::Abstain => "abstain",
            Self::SlowPath => "slow",
        })
    }
    fn read(v: &Value) -> Read<Self> {
        match v.as_str() {
            Some("action") => Ok(Self::Action),
            Some("abstain") => Ok(Self::Abstain),
            Some("slow") => Ok(Self::SlowPath),
            _ => Err("candidate kind"),
        }
    }
}

impl Field for CellMixedKernelV1 {
    fn write(&self) -> Value {
        match self {
            Self::Sparse(s) => serde_json::json!({"plasticity":s.write()}),
            Self::TemporalV2(t) => serde_json::json!({"memory_read_v2":t.write()}),
            Self::Temporal(_) => Value::Null,
        }
    }
    fn read(v: &Value) -> Read<Self> {
        if let Some(s) = v.get("plasticity") {
            return Ok(SparseConfig::read(s)?.into());
        }
        Ok(TemporalTraceConfigV2::read(v.get("memory_read_v2").ok_or("kernel")?)?.into())
    }
}

pub struct Slot {
    pub pin: CellFrontierSlotV1,
    pub definition: Base,
    pub lineage: Digest32,
    pub abi: Digest32,
    pub observations: Digest32,
    pub output: Digest32,
    pub input_port: Digest32,
    pub output_port: Digest32,
    pub terminal: Digest32,
    pub owner: StableId,
    pub evidence_owner: StableId,
    pub objective: Digest32,
    pub budget: Digest32,
    pub baseline: Digest32,
    pub acceptance: Digest32,
    pub window: Digest32,
}
fields!(
    Slot,
    pin,
    definition,
    lineage,
    abi,
    observations,
    output,
    input_port,
    output_port,
    terminal,
    owner,
    evidence_owner,
    objective,
    budget,
    baseline,
    acceptance,
    window
);

pub struct Owner {
    pub witness_scope: Digest32,
    pub witness_objective: Digest32,
    pub witness_generation: Generation,
    pub witness_limit: usize,
    pub journal_limit: usize,
    pub slots: Vec<Slot>,
}
fields!(
    Owner,
    witness_scope,
    witness_objective,
    witness_generation,
    witness_limit,
    journal_limit,
    slots
);

pub struct Document {
    pub origin: Owner,
    pub child: Owner,
    pub active: Digest32,
    pub retired: Digest32,
    pub source_step: CellStepInputV1,
    pub source_header: Digest32,
    pub source_head: JournalAnchor,
    pub initial: Vec<CellStepInputV1>,
    pub next: CellStepInputV1,
}
fields!(
    Document,
    origin,
    child,
    active,
    retired,
    source_step,
    source_header,
    source_head,
    initial,
    next
);

impl Document {
    pub fn bytes(&self) -> Read<Vec<u8>> {
        let value = self.write();
        serde_json::to_vec(&value).map_err(|_| "serialization")
    }
    pub fn parse(bytes: &[u8]) -> Read<Self> {
        let value: Value = serde_json::from_slice(bytes).map_err(|_| "JSON")?;
        let doc = Self::read(&value)?;
        if doc.bytes()? != bytes {
            return Err("noncanonical document");
        }
        Ok(doc)
    }
}
