//! Two input contracts for the same integer association backend.
use std::cell::RefCell;
use std::path::Path;
use std::time::Instant;

use codex_hepta_neuron::{CellCapabilityContractV1, CellEncodedInputV1, CellEncodingRequestV1,
    CellExecutionError, CellFunctionalRoleV1, CellInputEncoderV1};
use codex_hepta_types::{Digest32, Generation, StableId};
use serde::Deserialize;
use serde_json::{json, Value};

use super::definition::{BEHAVIOR, INPUT};
use super::storage::{digest, read, Result};

const TERMS: &[u8] = b"hepta.source-identifier-inventory.v1:source_sha256,sorted_unique_identifiers";
const SIGNS: &[u8] = b"hepta.source.perception.v1:64 signed Q24 features in vocabulary order";
const LEARNED_BEHAVIOR: &[u8] = b"hepta.memory.source-content.v1:consume admitted public terms; apply training-only identifier vocabulary; report advisory crate bits; abstain";

#[derive(Deserialize)]
struct Manifest {
    encoder_sha256: String,
    source_set_sha256: String,
    generation: u64,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Vocabulary {
    schema: String,
    vocabulary: Vec<String>,
    input: String,
    bit_order: String,
    training_set_digest: String,
    held_out_inputs_used_for_feature_selection: usize,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct PublicTerms {
    schema: String,
    source_sha256: String,
    identifiers: Vec<String>,
}

struct Learned {
    vocabulary: Vec<String>,
    contract: Digest32,
    artifact: Digest32,
    source: Digest32,
}

pub struct Encoder {
    learned: Option<Learned>,
    trace: RefCell<Option<Value>>,
}

fn identifier(s: &str) -> bool {
    s.len() >= 2 && s.as_bytes().iter().all(u8::is_ascii_lowercase)
}

impl Encoder {
    pub fn load(model: &Path, manifest: &[u8], cut: &[u8]) -> Result<Self> {
        let m: Manifest = serde_json::from_slice(manifest)?;
        let id = m.encoder_sha256.parse::<Digest32>()?;
        let source = Digest32::from_array(cut.try_into()?);
        if m.source_set_sha256.parse::<Digest32>()? != source {
            return Err("model reference differs from its original training cut".into());
        }
        let learned = if id == digest(INPUT) {
            None
        } else {
            let raw = read(&model.join("PERCEPTION.json"), 32_768)?;
            if digest(&raw) != id {
                return Err("perception parameters differ from the selected manifest".into());
            }
            let v: Vocabulary = serde_json::from_slice(&raw)?;
            let unique: std::collections::BTreeSet<_> = v.vocabulary.iter().collect();
            if v.schema != "hepta.research.source-identifier-presence64.v1"
                || v.input != "owner-attested identifier count inventory with source identity"
                || v.bit_order != "MSB first" || v.training_set_digest != m.source_set_sha256
                || v.held_out_inputs_used_for_feature_selection != 0 || unique.len() != 64
                || v.vocabulary.len() != 64 || !v.vocabulary.iter().all(|s| identifier(s)) {
                return Err("invalid fitted perception artifact".into());
            }
            let contract = CellCapabilityContractV1 {
                type_id: StableId::new("research.perception.source-identifiers")?,
                generation: Generation::new(m.generation)?, role: CellFunctionalRoleV1::PerceptionEncoding,
                input_schema_digest: digest(TERMS), output_schema_digest: digest(SIGNS),
                state_schema_digest: id, behavior_contract_digest: digest(LEARNED_BEHAVIOR),
            }.digest()?;
            Some(Learned { vocabulary: v.vocabulary, contract, artifact: id, source })
        };
        Ok(Self {learned, trace: RefCell::new(None)})
    }

    pub fn binding(&self) -> Digest32 {
        self.learned.as_ref().map_or_else(|| digest(INPUT), |v| v.artifact)
    }

    pub fn behavior(&self) -> &[u8] {
        if self.learned.is_some() { LEARNED_BEHAVIOR } else { BEHAVIOR }
    }

    pub fn memory_type(&self) -> &'static str {
        if self.learned.is_some() { "research.memory.source-content" } else { "research.memory.file-association" }
    }

    pub fn max_input_bytes(&self) -> usize {
        if self.learned.is_some() { 32_768 } else { 32 }
    }

    pub fn observation_id(&self, bytes: &[u8]) -> Result<Digest32> {
        if self.learned.is_some() { Ok(digest(bytes)) } else { Ok(Digest32::from_array(bytes.try_into()?)) }
    }

    pub fn take_trace(&self) -> Option<Value> { self.trace.borrow_mut().take() }
}

impl CellInputEncoderV1 for Encoder {
    fn encode(&self, req: &CellEncodingRequestV1<'_>) -> std::result::Result<CellEncodedInputV1, CellExecutionError> {
        if req.encoder_digest != self.binding() || req.observation.len() > self.max_input_bytes() {
            return Err(CellExecutionError::EncodingMismatch);
        }
        let (word, consumed, truncated) = if let Some(v) = &self.learned {
            let started = Instant::now();
            let doc: PublicTerms = serde_json::from_slice(req.observation).map_err(|_| CellExecutionError::EncodingMismatch)?;
            let original = doc.source_sha256.parse::<Digest32>().map_err(|_| CellExecutionError::EncodingMismatch)?;
            if doc.schema != "hepta.source-identifier-inventory.v1" || original.is_zero()
                || !doc.identifiers.iter().all(|s| identifier(s)) || !doc.identifiers.windows(2).all(|w| w[0] < w[1]) {
                return Err(CellExecutionError::EncodingMismatch);
            }
            let mut word = 0_u64;
            let mut comparisons = 0_usize;
            for term in &v.vocabulary {
                let present = doc.identifiers.binary_search_by(|candidate| {
                    comparisons += 1;
                    candidate.cmp(term)
                }).is_ok();
                word = (word << 1) | u64::from(present);
            }
            *self.trace.borrow_mut() = Some(json!({
                "role":"PerceptionEncoding","contract":v.contract.to_string(),"artifact":v.artifact.to_string(),
                "training_cut":v.source.to_string(),"source_bytes_sha256":original.to_string(),
                "input_packet":digest(req.observation).to_string(),"bits_msb":format!("{word:016x}"),
                "vocabulary_size":v.vocabulary.len(),"public_terms":doc.identifiers.len(),
                "membership_comparisons":comparisons,"wall_ns":started.elapsed().as_nanos(),"effects":0
            }));
            (word, req.observation.len(), 0)
        } else {
            if req.observation.len() != 32 { return Err(CellExecutionError::EncodingMismatch); }
            let bytes = req.observation[..8].try_into().map_err(|_| CellExecutionError::EncodingMismatch)?;
            (u64::from_be_bytes(bytes), 8, 24)
        };
        let feature_vector_q24 = (0..64).rev().map(|k| if word & (1_u64 << k) == 0 { -(1 << 24) } else { 1 << 24 }).collect();
        Ok(CellEncodedInputV1 { encoder_digest: req.encoder_digest, feature_vector_q24,
            consumed_bytes: consumed, truncated_bytes: truncated })
    }
}
