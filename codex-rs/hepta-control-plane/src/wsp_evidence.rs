//! Bounded WSP evidence admission through an immutable host-owned read port.
//! Hashes bind bytes; they do not authenticate an arbitrary caller or prove a
//! scientific claim. Only the selected host may implement the source port.

use std::error::Error;
use std::fmt;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::wsp_fixed::WeightF64Interval;
use crate::wsp_fixed::WeightNumericError;
use crate::wsp_measure::WeightMeasureAggregation;
use crate::wsp_measure::WeightMeasureBinding;
use crate::wsp_measure::decode_weight_measure;
use crate::wsp_measure::encode_weight_measure;

pub const MAX_WEIGHT_EVIDENCE_BYTES: usize = 4096;
pub const WEIGHT_EVIDENCE_PIN_COUNT: usize = 20;
const MAGIC: &[u8; 8] = b"HWPSEV02";

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(usize)]
pub enum WeightEvidencePin {
    SemanticProfile,
    Implementation,
    Source,
    Executable,
    HostFloatingPoint,
    BaseModel,
    BaseContainer,
    CandidateArtifact,
    RestorationArtifact,
    CompletedResult,
    TransitionLaw,
    NormalizationLaw,
    CohortOrderedMembers,
    LegalMaskContract,
    StateKeyContract,
    InputLineage,
    BaselineActions,
    CandidateActions,
    ExperimentContract,
    CandidateSet,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum WeightCandidateKind {
    ParameterEdit,
    AppendedContainer,
    StructuralProgram,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct WeightEvidenceBinding {
    pub measure: WeightMeasureBinding,
    pub kind: WeightCandidateKind,
    pub pins: [Digest32; WEIGHT_EVIDENCE_PIN_COUNT],
    pub world_count: u16,
    pub state_count: u32,
    pub original_parameter_words_changed: u32,
    pub all_state_gross_noninferiority: bool,
}

impl WeightEvidenceBinding {
    pub fn pin(&self, pin: WeightEvidencePin) -> Digest32 {
        self.pins[pin as usize]
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct WeightObservationScope {
    pub owner_id: StableId,
    pub objective_digest: Digest32,
    pub generation: Generation,
    pub observed_at_micros: u64,
    pub expires_at_micros: u64,
    pub source_frontier_digest: Digest32,
}

/// Canonical export DTO. Constructing or decoding it confers no observation
/// authority. Absolute bands are optional; missing absolute utility must never
/// be replaced by an invented zero.
#[derive(Clone, Debug, PartialEq)]
pub struct WeightEvidenceRecord {
    pub binding: WeightEvidenceBinding,
    pub gross_delta: WeightF64Interval,
    pub absolute_quality: Option<[WeightF64Interval; 2]>,
    pub declared_edit_cost: f64,
    pub already_subtracted_accounting_ids: Vec<Digest32>,
}

/// Host-selected immutable capability. It is not a wire-callable file reader.
/// Implementations bound reads before allocation, authenticate the source
/// scope, and admit only complete, source/binary-bound qualified guard results.
/// A caller-provided implementation is outside the authenticated host boundary.
pub trait ImmutableResearchEvidenceSource {
    fn scope(&self) -> Result<WeightObservationScope, WeightEvidenceError>;
    fn qualified_profile(&self, semantic_profile: Digest32) -> bool;
    fn read_record(
        &self,
        record_id: Digest32,
        destination: &mut [u8],
    ) -> Result<usize, WeightEvidenceError>;
}

#[derive(Clone, Debug)]
pub struct VerifiedWspEvidence {
    record: WeightEvidenceRecord,
    scope: WeightObservationScope,
    record_digest: Digest32,
}

impl VerifiedWspEvidence {
    pub fn binding(&self) -> &WeightEvidenceBinding {
        &self.record.binding
    }

    pub fn scope(&self) -> &WeightObservationScope {
        &self.scope
    }

    pub fn record_digest(&self) -> Digest32 {
        self.record_digest
    }

    pub fn gross_delta(&self) -> WeightF64Interval {
        self.record.gross_delta
    }

    pub fn absolute_quality(&self) -> Option<[WeightF64Interval; 2]> {
        self.record.absolute_quality
    }

    pub fn declared_edit_cost(&self) -> f64 {
        self.record.declared_edit_cost
    }

    pub fn already_subtracted_accounting_ids(&self) -> &[Digest32] {
        &self.record.already_subtracted_accounting_ids
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum WeightEvidenceError {
    SourceUnavailable,
    LimitExceeded,
    InvalidEncoding,
    UnsupportedProfile,
    BindingMismatch,
    InvalidScope,
    Expired,
    InvalidAccounting,
    InconsistentAbsoluteQuality,
    Numeric(WeightNumericError),
}

impl fmt::Display for WeightEvidenceError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl Error for WeightEvidenceError {}

impl From<WeightNumericError> for WeightEvidenceError {
    fn from(error: WeightNumericError) -> Self {
        Self::Numeric(error)
    }
}

pub fn verify_weight_evidence(
    source: &dyn ImmutableResearchEvidenceSource,
    record_id: Digest32,
    expected: &WeightEvidenceBinding,
    expected_scope: &WeightObservationScope,
    now_micros: u64,
) -> Result<VerifiedWspEvidence, WeightEvidenceError> {
    if record_id.is_zero() {
        return Err(WeightEvidenceError::BindingMismatch);
    }
    let scope = source.scope()?;
    if &scope != expected_scope
        || scope.objective_digest.is_zero()
        || scope.source_frontier_digest.is_zero()
        || scope.observed_at_micros > now_micros
        || scope.observed_at_micros >= scope.expires_at_micros
    {
        return Err(WeightEvidenceError::InvalidScope);
    }
    if now_micros >= scope.expires_at_micros {
        return Err(WeightEvidenceError::Expired);
    }
    if !source.qualified_profile(expected.pin(WeightEvidencePin::SemanticProfile)) {
        return Err(WeightEvidenceError::UnsupportedProfile);
    }
    let mut buffer = [0_u8; MAX_WEIGHT_EVIDENCE_BYTES + 1];
    let count = source.read_record(record_id, &mut buffer)?;
    if count == 0 || count > MAX_WEIGHT_EVIDENCE_BYTES {
        return Err(WeightEvidenceError::LimitExceeded);
    }
    let bytes = &buffer[..count];
    if Digest32::of_bytes(bytes) != record_id {
        return Err(WeightEvidenceError::BindingMismatch);
    }
    let record = decode_weight_evidence(bytes)?;
    if &record.binding != expected {
        return Err(WeightEvidenceError::BindingMismatch);
    }
    Ok(VerifiedWspEvidence {
        record,
        scope,
        record_digest: record_id,
    })
}

/// Export exact f64 words and all bindings. This is not a semantic verifier.
pub fn encode_weight_evidence(
    record: &WeightEvidenceRecord,
) -> Result<Vec<u8>, WeightEvidenceError> {
    validate_record(record)?;
    let mut bytes = MAGIC.to_vec();
    bytes.push(match record.binding.kind {
        WeightCandidateKind::ParameterEdit => 0,
        WeightCandidateKind::AppendedContainer => 1,
        WeightCandidateKind::StructuralProgram => 2,
    });
    bytes.push(u8::from(record.binding.all_state_gross_noninferiority));
    bytes.extend_from_slice(&record.binding.world_count.to_be_bytes());
    bytes.extend_from_slice(&record.binding.state_count.to_be_bytes());
    bytes.extend_from_slice(
        &record
            .binding
            .original_parameter_words_changed
            .to_be_bytes(),
    );
    for pin in record.binding.pins {
        bytes.extend_from_slice(pin.as_array());
    }
    let measure = encode_weight_measure(&record.binding.measure)
        .map_err(|_| WeightEvidenceError::BindingMismatch)?;
    bytes.extend_from_slice(&(measure.len() as u16).to_be_bytes());
    bytes.extend_from_slice(&measure);
    push_band(&mut bytes, record.gross_delta);
    match record.absolute_quality {
        Some(bands) => {
            bytes.push(1);
            for band in bands {
                push_band(&mut bytes, band);
            }
        }
        None => bytes.push(0),
    }
    bytes.extend_from_slice(&record.declared_edit_cost.to_bits().to_be_bytes());
    bytes.push(record.already_subtracted_accounting_ids.len() as u8);
    for id in &record.already_subtracted_accounting_ids {
        bytes.extend_from_slice(id.as_array());
    }
    if bytes.len() > MAX_WEIGHT_EVIDENCE_BYTES {
        return Err(WeightEvidenceError::LimitExceeded);
    }
    Ok(bytes)
}

fn push_band(bytes: &mut Vec<u8>, band: WeightF64Interval) {
    for word in band.words() {
        bytes.extend_from_slice(&word.to_be_bytes());
    }
}

fn validate_record(record: &WeightEvidenceRecord) -> Result<(), WeightEvidenceError> {
    let binding = &record.binding;
    encode_weight_measure(&binding.measure).map_err(|_| WeightEvidenceError::BindingMismatch)?;
    let population_matches = match binding.measure.aggregation {
        WeightMeasureAggregation::UniformCohortRootMean { world_count } => {
            world_count == binding.world_count
        }
        WeightMeasureAggregation::AllDecisionStates { state_count } => {
            state_count == binding.state_count
        }
    };
    if !population_matches
        || binding.measure.semantic_profile != binding.pin(WeightEvidencePin::SemanticProfile)
        || binding.world_count == 0
        || binding.world_count > 128
        || binding.state_count == 0
        || binding.state_count > 100_000
        || binding.pins.iter().copied().any(Digest32::is_zero)
        || !binding.all_state_gross_noninferiority
        || record.gross_delta.lower() < 0.0
        || (binding.kind == WeightCandidateKind::StructuralProgram
            && binding.original_parameter_words_changed != 0)
    {
        return Err(WeightEvidenceError::BindingMismatch);
    }
    if let Some([baseline, candidate]) = record.absolute_quality {
        // Necessary consistency only. Paired deltas may be substantially tighter
        // than independently enclosed absolute values; require overlap, not containment.
        let independent = candidate
            .directed_q32()?
            .checked_sub(baseline.directed_q32()?)?;
        let paired = record.gross_delta.directed_q32()?;
        if independent.upper() < paired.lower() || paired.upper() < independent.lower() {
            return Err(WeightEvidenceError::InconsistentAbsoluteQuality);
        }
    }
    if !record.declared_edit_cost.is_finite() || record.declared_edit_cost < 0.0 {
        return Err(WeightEvidenceError::InvalidAccounting);
    }
    let ids = &record.already_subtracted_accounting_ids;
    if ids.len() > 32
        || ids.iter().copied().any(Digest32::is_zero)
        || ids.windows(2).any(|pair| pair[0] >= pair[1])
    {
        return Err(WeightEvidenceError::InvalidAccounting);
    }
    Ok(())
}

fn decode_weight_evidence(bytes: &[u8]) -> Result<WeightEvidenceRecord, WeightEvidenceError> {
    let mut reader = Reader { bytes, offset: 0 };
    if reader.take::<8>()? != *MAGIC {
        return Err(WeightEvidenceError::InvalidEncoding);
    }
    let kind = match reader.byte()? {
        0 => WeightCandidateKind::ParameterEdit,
        1 => WeightCandidateKind::AppendedContainer,
        2 => WeightCandidateKind::StructuralProgram,
        _ => return Err(WeightEvidenceError::InvalidEncoding),
    };
    let all_state_gross_noninferiority = match reader.byte()? {
        0 => false,
        1 => true,
        _ => return Err(WeightEvidenceError::InvalidEncoding),
    };
    let world_count = u16::from_be_bytes(reader.take()?);
    let state_count = u32::from_be_bytes(reader.take()?);
    let original_parameter_words_changed = u32::from_be_bytes(reader.take()?);
    let mut pins = [Digest32::ZERO; WEIGHT_EVIDENCE_PIN_COUNT];
    for pin in &mut pins {
        *pin = Digest32::from_array(reader.take()?);
    }
    let measure_len = usize::from(u16::from_be_bytes(reader.take()?));
    let end = reader
        .offset
        .checked_add(measure_len)
        .ok_or(WeightEvidenceError::InvalidEncoding)?;
    let measure = decode_weight_measure(
        reader
            .bytes
            .get(reader.offset..end)
            .ok_or(WeightEvidenceError::InvalidEncoding)?,
    )
    .map_err(|_| WeightEvidenceError::InvalidEncoding)?;
    reader.offset = end;
    let gross_delta = reader.band()?;
    let absolute_quality = match reader.byte()? {
        0 => None,
        1 => Some([reader.band()?, reader.band()?]),
        _ => return Err(WeightEvidenceError::InvalidEncoding),
    };
    let declared_edit_cost = f64::from_bits(u64::from_be_bytes(reader.take()?));
    let count = usize::from(reader.byte()?);
    if count > 32 {
        return Err(WeightEvidenceError::LimitExceeded);
    }
    let mut ids = Vec::with_capacity(count);
    for _ in 0..count {
        ids.push(Digest32::from_array(reader.take()?));
    }
    if reader.offset != bytes.len() {
        return Err(WeightEvidenceError::InvalidEncoding);
    }
    let record = WeightEvidenceRecord {
        binding: WeightEvidenceBinding {
            measure,
            kind,
            pins,
            world_count,
            state_count,
            original_parameter_words_changed,
            all_state_gross_noninferiority,
        },
        gross_delta,
        absolute_quality,
        declared_edit_cost,
        already_subtracted_accounting_ids: ids,
    };
    validate_record(&record)?;
    Ok(record)
}

struct Reader<'a> {
    bytes: &'a [u8],
    offset: usize,
}

impl Reader<'_> {
    fn take<const N: usize>(&mut self) -> Result<[u8; N], WeightEvidenceError> {
        let end = self
            .offset
            .checked_add(N)
            .ok_or(WeightEvidenceError::InvalidEncoding)?;
        let value = self
            .bytes
            .get(self.offset..end)
            .ok_or(WeightEvidenceError::InvalidEncoding)?
            .try_into()
            .map_err(|_| WeightEvidenceError::InvalidEncoding)?;
        self.offset = end;
        Ok(value)
    }

    fn byte(&mut self) -> Result<u8, WeightEvidenceError> {
        Ok(self.take::<1>()?[0])
    }

    fn band(&mut self) -> Result<WeightF64Interval, WeightEvidenceError> {
        Ok(WeightF64Interval::from_words([
            u64::from_be_bytes(self.take()?),
            u64::from_be_bytes(self.take()?),
        ])?)
    }
}

#[cfg(test)]
#[path = "wsp_evidence_tests.rs"]
mod tests;
