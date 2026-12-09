use std::path::Path;
use codex_hepta_neuron::*;
use codex_hepta_types::{Digest32,Generation,StableId};
use serde::Deserialize;
use super::storage::{Result,digest,read};

pub const INPUT: &[u8]=b"hepta.memory.association.content-sha256-prefix64-msb.v1";
pub const STATE: &[u8]=b"hepta.memory.association.state.v1:CellOwnerJournalV1;SparseCheckpoint;drive_q24,prediction_q24";
const OUTPUT:&[u8]=b"hepta.memory.association.advisory.v1:clamped signed drive bits 0,1;zero prediction;abstain";
pub const BEHAVIOR:&[u8]=b"hepta.memory.association.behavior.v1:read enrolled content SHA;recall source crate bit tuple;hold uncalibrated policy;zero external effects";

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Manifest {
    schema:String, model_id:String, generation:u64, weights_sha256:String,encoder_sha256:String,preprocessor_sha256:String,
    source_set_sha256:String, input_dimension:usize, hidden_width:usize, output_bits:usize,
}

pub struct Selected {
    pub contract:CellCapabilityContractV1,pub definition:CellDefinitionV1,pub backend:MemoryCellModelPortV1,
    pub source:Digest32,pub boot:String,
}

pub fn select(model:&[u8],manifest_bytes:&[u8],source:&[u8],input_encoder:&super::source_perception::Encoder)->Result<Selected>{
    let artifact=MemoryCellArtifactV1::from_bytes(model)?;
    let manifest:Manifest=serde_json::from_slice(manifest_bytes)?;
    let data_source=Digest32::from_array(source.try_into()?);
    if manifest.schema!="hepta.memory.native-model.v1" || manifest.input_dimension!=64 || manifest.output_bits!=2
        || manifest.hidden_width!=artifact.hidden_width() || manifest.weights_sha256!=artifact.digest().to_string()
        || manifest.source_set_sha256!=data_source.to_string() || manifest.encoder_sha256!=input_encoder.binding().to_string()
        || manifest.preprocessor_sha256!=digest(b"hepta.memory.association.sign-q12.v1").to_string() {
        return Err("research association model manifest mismatch".into());
    }
    let generation=Generation::new(manifest.generation)?;
    let contract=CellCapabilityContractV1{type_id:StableId::new(input_encoder.memory_type())?,generation,role:CellFunctionalRoleV1::MemoryAssociation,
        input_schema_digest:input_encoder.binding(),state_schema_digest:digest(STATE),output_schema_digest:digest(OUTPUT),behavior_contract_digest:digest(input_encoder.behavior())};
    let encoder=contract.input_schema_digest;
    let preprocessing=manifest.preprocessor_sha256.parse::<Digest32>()?;
    let runtime_digest=digest(&read(&std::env::current_exe()?.canonicalize()?,256<<20)?);
    let boot=std::fs::read_to_string("/proc/sys/kernel/random/boot_id")?.trim().to_owned();
    let device_digest=digest(format!("linux:{}:boot={boot}",std::env::consts::ARCH).as_bytes());
    const Q24:i64=1<<24;
    let native = SparseConfig {
        model_digest: artifact.head_digest(),
        normalization_digest: preprocessing,
        generation,
        width: artifact.output_width(),
        top_k: 1,
        temporal_decay_q24: Q24 / 2,
        inhibition_gain_q24: 0,
        inhibition: vec![],
        activity_decay_q24: 0,
        target_activity_q24: 0,
        threshold_rate_q24: 0,
        threshold_min_q24: 0,
        threshold_max_q24: Q24,
        eligibility_decay_q24: Q24 / 2,
    };
    let inactive_calibration =
        Digest32::of_bytes(b"qualification.inactive-calibration.no-serving-admission");
    let config = NeuronRuntimeConfigV1 {
        config_id: StableId::new("memory.stem.research.config")?,
        generation,
        model_id: StableId::new(manifest.model_id)?,
        model_manifest_digest: Digest32::of_bytes(manifest_bytes),
        encoder_digest: encoder,
        head_digest: artifact.head_digest(),
        weights_digest: artifact.digest(),
        tokenizer_digest: Digest32::of_bytes(b"memory.numeric.no-tokenizer.v1"),
        preprocessor_digest: preprocessing,
        quantization_digest: Digest32::of_bytes(MEMORY_CELL_Q12_PROFILE_V1),
        runtime_digest,
        device_digest,
        normalization_digest: preprocessing,
        native_config_digest: native.digest()?,
        input_feature_dimension: artifact.input_dimension(),
        state_width: native.width,
        modulator_dimension: 1,
        calibration: NeuronCalibrationProfileV1 {
            calibration_artifact_digest: inactive_calibration,
            ood_artifact_digest: inactive_calibration,
            generation,
            valid_from_sequence: 1_025,
            expires_after_sequence: 1_026,
            zero_confidence_error_q24: 16 * Q24,
            maximum_in_domain_error_q24: 16 * Q24,
            minimum_confidence_ppm: 1_000_000,
            maximum_ood_ppm: 0,
            minimum_active_ppm: 0,
            maximum_active_ppm: 1_000_000,
            maximum_projection_count: 256,
            measured_ece_ppm: 0,
            maximum_ece_ppm: 0,
            measured_false_acceptance_ppm: 0,
            maximum_false_acceptance_ppm: 0,
        },
        resource_envelope: NeuronResourceEnvelopeV1 {
            p95_latency_micros: 10_000_000,
            p99_latency_micros: 60_000_000,
            transient_allocation_bytes: 16 << 20,
            checkpoint_bytes: 16 << 20,
            write_amplification_ppm: 4_000_000,
        },
    };
    let backend=MemoryCellModelPortV1::from_bytes(model,manifest_bytes,&config)?;
    let bundle=Digest32::of_parts(&[b"hepta.research.memory.stem.enrolled.v1",contract.digest()?.as_array(),
        config.model_manifest_digest.as_array(),data_source.as_array(),runtime_digest.as_array(),device_digest.as_array()]);
    let definition=CellDefinitionV1{cell_id:contract.type_id.clone(),bundle_digest:bundle,state_schema_digest:contract.state_schema_digest,
        runtime:config,native,candidates:vec![CellCandidateV1{candidate_id:StableId::new("read-bit-zero")?,kind:CellCandidateKindV1::Action,activation_index:0},
            CellCandidateV1{candidate_id:StableId::new("abstain")?,kind:CellCandidateKindV1::Abstain,activation_index:artifact.output_width()-1}],
        max_input_bytes:input_encoder.max_input_bytes(),max_queue_age_micros:30_000_000,max_resident_bytes:16<<20};
    definition.semantic_digest()?;
    Ok(Selected{contract,definition,backend,source:data_source,boot})
}

pub fn monotonic_us()->Result<u64>{
    let s=std::fs::read_to_string(Path::new("/proc/uptime"))?;
    let (a,b)=s.split_ascii_whitespace().next().ok_or("boot clock missing")?.split_once('.').ok_or("boot clock precision")?;
    if b.len()!=2 {return Err("unexpected kernel uptime precision".into());}
    a.parse::<u64>()?.checked_mul(1_000_000).and_then(|x|x.checked_add(b.parse::<u64>().ok()?.checked_mul(10_000)?)).ok_or_else(||"boot clock overflow".into())
}
