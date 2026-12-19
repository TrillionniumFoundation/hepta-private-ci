//! A concrete numeric-input path into the existing Cell owner and control port.
//!
//! No producer is authenticated here. The host still admits the exact definition,
//! source frontier, model bundle and control port. Raw words and declared identities
//! are retained as facts; the caller supplies real frozen projectors and a head
//! trained for this distinct layout. Execution uses the supplied control port.

use std::collections::BTreeSet;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Digest32Builder;
use codex_hepta_types::StableId;

use crate::CellDecisionReceiptV1;
use crate::CellDefinitionV1;
use crate::CellEncodedInputV1;
use crate::CellEncodingRequestV1;
use crate::CellExecutionError;
use crate::CellInferenceReadbackPortV1;
use crate::CellInputEncoderV1;
use crate::CellStateOwnerV1;
use crate::CellStepEntryV1;
use crate::CellStepInputV1;
use crate::F32WordStemOutputV1;
use crate::F32WordStemProfileV1;
use crate::InferredCellStepV1;
use crate::NeuronInferenceControlPort;

const Q: i64 = 1 << 24;
const LAYOUT: &[u8] = b"hepta.neuron.f32-word-cell.layout.v1;stem20;u64be24x3;mask;optional-bytes24";

/// Values are supplied by the host's observation owner, not certified by this type.
/// remaining_micros must equal this request's deadline minus its monotonic timestamp.
/// None, Some(empty), and Some(zero bytes) remain distinct model inputs.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct F32WordCellStateV1 {
    pub remaining_micros: u64,
    pub decoder: Option<Vec<u8>>,
    pub context: Option<Vec<u8>>,
    pub generated_prefix: Option<Vec<u8>>,
}

/// Frozen ordered candidate ids and byte capacities: decoder, context, prefix.
/// No default weights, calibration or interpretation of the caller's bytes exists.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct F32WordCellProfileV1 {
    stem: F32WordStemProfileV1,
    byte_limits: [usize; 3],
    candidates: Vec<StableId>,
    width: usize,
    digest: Digest32,
}

impl F32WordCellProfileV1 {
    pub fn new(
        stem: F32WordStemProfileV1,
        byte_limits: [usize; 3],
        candidates: Vec<StableId>,
    ) -> Result<Self, CellExecutionError> {
        if candidates.is_empty()
            || candidates.len() > 256
            || candidates.iter().map(StableId::as_str).collect::<BTreeSet<_>>().len()
                != candidates.len()
            || byte_limits.iter().any(|limit| *limit > 1536)
        {
            return Err(CellExecutionError::InvalidDefinition);
        }
        // 20 stem outputs, three exact u64 fields, one bit per candidate, then
        // presence + byte length + zero-padded three-byte limbs for each field.
        let width = 20 + 9 + candidates.len()
            + byte_limits.iter().map(|limit| 2 + limit.div_ceil(3)).sum::<usize>();
        if width > 512 {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let mut digest = Digest32Builder::default();
        digest.update(LAYOUT);
        digest.update(stem.digest().as_array());
        for limit in byte_limits {
            digest.update(&(limit as u32).to_be_bytes());
        }
        digest.update(&(candidates.len() as u32).to_be_bytes());
        for id in &candidates {
            digest.update(&(id.as_str().len() as u32).to_be_bytes());
            digest.update(id.as_str().as_bytes());
        }
        Ok(Self { stem, byte_limits, candidates, width, digest: digest.finish() })
    }

    pub fn encoder_digest(&self) -> Digest32 {
        self.digest
    }

    pub fn state_schema_digest(&self) -> Digest32 {
        Digest32::of_parts(&[b"hepta.neuron.f32-word-cell.state.v1", self.digest.as_array()])
    }

    pub fn feature_width(&self) -> usize {
        self.width
    }

    /// The template's observation must be empty: no preexisting input is dropped.
    /// This builds the single canonical CellStepInput used by prepare and recovery.
    /// Borrowing leaves all originals available on every error.
    pub fn bind(
        &self,
        stem: &F32WordStemOutputV1,
        template: &CellStepInputV1,
        state: &F32WordCellStateV1,
    ) -> Result<F32WordCellInputV1, CellExecutionError> {
        if stem.profile() != &self.stem || !template.observation.is_empty() {
            return Err(CellExecutionError::EncodingMismatch);
        }
        let remaining = template.deadline_micros.checked_sub(template.monotonic_micros)
            .filter(|value| *value > 0)
            .ok_or(CellExecutionError::DeadlineExceeded)?;
        if template.monotonic_micros == 0 || state.remaining_micros != remaining {
            return Err(CellExecutionError::InvalidInput);
        }
        if template.candidates.len() != self.candidates.len()
            || template.candidates.iter().zip(&self.candidates)
                .any(|(mask, id)| &mask.candidate_id != id)
        {
            return Err(CellExecutionError::IncompleteCandidates);
        }
        let fields = [&state.decoder, &state.context, &state.generated_prefix];
        if fields.iter().zip(self.byte_limits)
            .any(|(field, limit)| field.as_ref().is_some_and(|bytes| bytes.len() > limit))
        {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let mut features = stem.stem_output().feature_vector_q24().to_vec();
        let mut observation = b"hepta.neuron.f32-word-cell.observation.v1".to_vec();
        for digest in [self.digest, stem.word_input_digest(), stem.result_digest()] {
            observation.extend_from_slice(digest.as_array());
        }
        for value in [template.monotonic_micros, template.deadline_micros, remaining] {
            observation.extend_from_slice(&value.to_be_bytes());
            append_u64(&mut features, value);
        }
        observation.extend_from_slice(&(template.candidates.len() as u32).to_be_bytes());
        for mask in &template.candidates {
            observation.push(u8::from(mask.allowed));
            features.push(if mask.allowed { Q } else { 0 });
        }
        for (field, limit) in fields.into_iter().zip(self.byte_limits) {
            let present = field.is_some();
            let bytes = field.as_deref().unwrap_or_default();
            observation.push(u8::from(present));
            observation.extend_from_slice(&(bytes.len() as u32).to_be_bytes());
            observation.extend_from_slice(bytes);
            features.push(if present { Q } else { 0 });
            features.push(bytes.len() as i64);
            for limb in 0..limit.div_ceil(3) {
                let mut value = 0_u32;
                for offset in 0..3 {
                    value = (value << 8)
                        | u32::from(bytes.get(3 * limb + offset).copied().unwrap_or(0));
                }
                features.push(i64::from(value));
            }
        }
        if features.len() != self.width {
            return Err(CellExecutionError::EncodingMismatch);
        }
        let mut input = template.clone();
        input.observation = observation;
        Ok(F32WordCellInputV1 {
            profile: self.clone(),
            stem: stem.clone(),
            state: state.clone(),
            input,
            features,
        })
    }
}

/// Private, immutable pairing of original words, numeric profile and actual Cell input.
/// This contains no authority or producer receipt. Durable admission retains the
/// exact feature request and digest; the fact owner must retain this original input
/// for recovery. It is not a new durable raw-media or failure-cost store.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct F32WordCellInputV1 {
    profile: F32WordCellProfileV1,
    stem: F32WordStemOutputV1,
    state: F32WordCellStateV1,
    input: CellStepInputV1,
    features: Vec<i64>,
}

impl F32WordCellInputV1 {
    pub fn stem(&self) -> &F32WordStemOutputV1 {
        &self.stem
    }

    pub fn state(&self) -> &F32WordCellStateV1 {
        &self.state
    }

    pub fn step_input(&self) -> &CellStepInputV1 {
        &self.input
    }

    pub fn feature_vector_q24(&self) -> &[i64] {
        &self.features
    }

    pub const fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }

    pub fn enter(
        &self,
        definition: &CellDefinitionV1,
        owner: &impl CellStateOwnerV1,
        now_micros: u64,
    ) -> Result<CellStepEntryV1, CellExecutionError> {
        self.check_definition(definition)?;
        crate::enter_cell_step(definition, owner, &BoundEncoder(self), self.input.clone(), now_micros)
    }

    /// Execute the existing owner path, including measured admission wait and
    /// final owner commit. The existing Cell pipeline error is returned unchanged;
    /// a queue-write error may supersede the native error. Pending work is not retried.
    pub fn execute(
        &self,
        definition: &CellDefinitionV1,
        owner: &mut impl CellStateOwnerV1,
        control: &mut impl NeuronInferenceControlPort,
        mut clock_micros: impl FnMut() -> u64,
    ) -> Result<CellDecisionReceiptV1, CellExecutionError> {
        let prepared = match self.enter(definition, owner, clock_micros())? {
            CellStepEntryV1::Replayed(receipt) => return Ok(*receipt),
            CellStepEntryV1::Ready(prepared) => *prepared,
        };
        let inferred = crate::infer_cell_with_clock(prepared, owner, control, &mut clock_micros)?;
        let proposal = crate::decide_cell(inferred, clock_micros())?;
        crate::commit_cell_step(owner, proposal, clock_micros())
    }

    /// Read only the original inference request. The host decides and commits
    /// the returned private step through the existing owner APIs.
    pub fn recover(
        &self,
        definition: &CellDefinitionV1,
        owner: &impl CellStateOwnerV1,
        readback: &mut impl CellInferenceReadbackPortV1,
        now_micros: u64,
    ) -> Result<InferredCellStepV1, CellExecutionError> {
        self.check_definition(definition)?;
        crate::recover_cell_inference(
            definition, owner, &BoundEncoder(self), self.input.clone(), readback, now_micros,
        )
    }

    fn check_definition(&self, definition: &CellDefinitionV1) -> Result<(), CellExecutionError> {
        if definition.runtime.encoder_digest != self.profile.encoder_digest()
            || definition.state_schema_digest != self.profile.state_schema_digest()
            || definition.runtime.input_feature_dimension != self.profile.feature_width()
            || definition.runtime.generation != self.profile.stem.projection().generation()
            || definition.candidates.len() != self.profile.candidates.len()
            || definition.candidates.iter().zip(&self.profile.candidates)
                .any(|(candidate, id)| &candidate.candidate_id != id)
        {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        Ok(())
    }
}

struct BoundEncoder<'a>(&'a F32WordCellInputV1);

impl CellInputEncoderV1 for BoundEncoder<'_> {
    fn encode(&self, request: &CellEncodingRequestV1<'_>) -> Result<CellEncodedInputV1, CellExecutionError> {
        let bound = self.0;
        if request.scope != &bound.input.scope
            || request.source_frontier != bound.input.source_frontier
            || request.encoder_digest != bound.profile.encoder_digest()
            || request.observation != bound.input.observation.as_slice()
        {
            return Err(CellExecutionError::EncodingMismatch);
        }
        // The checkpoint remains owned and consumed by the existing sparse
        // transition; this layout does not claim a sufficient neural belief state.
        Ok(CellEncodedInputV1 {
            encoder_digest: bound.profile.encoder_digest(),
            feature_vector_q24: bound.features.clone(),
            consumed_bytes: request.observation.len(),
            truncated_bytes: 0,
        })
    }
}

fn append_u64(features: &mut Vec<i64>, value: u64) {
    for shift in [48, 24, 0] {
        features.push(((value >> shift) & 0xff_ffff) as i64);
    }
}

#[cfg(test)]
#[path = "f32_word_cell_tests.rs"]
mod tests;
