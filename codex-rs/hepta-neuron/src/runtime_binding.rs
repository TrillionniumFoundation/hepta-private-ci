//! Explicit V2 identity for a new runtime generation.
//!
//! The immutable record is not a trust root by itself. Its full tuple commitment
//! is also the native model identity, so the journal config, checkpoint and
//! independent witness bind it. The V1 head-only profile is never upgraded here.

use std::fs::File;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;

use codex_hepta_types::Digest32;

use crate::JournalError;
use crate::JournalScope;
use crate::NeuronRuntimeConfigV1;
use crate::NeuronRuntimeError;
use crate::SparseConfig;
use crate::journal_lock::LockedFile;

const MAGIC: &[u8; 8] = b"HPTNRB02";
const HEADER: usize = 44;
const MAX_RECORD_BYTES: usize = 8192;

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum NeuronRuntimeBindingErrorV2 {
    Missing,
    UnsupportedVersion,
    Corrupt,
    Mismatch,
    InvalidScope,
    UnverifiablePartialCommit,
    IndeterminateCommit,
    Storage(JournalError),
}

impl std::fmt::Display for NeuronRuntimeBindingErrorV2 {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl std::error::Error for NeuronRuntimeBindingErrorV2 {}

impl From<JournalError> for NeuronRuntimeBindingErrorV2 {
    fn from(error: JournalError) -> Self {
        Self::Storage(error)
    }
}

impl From<std::io::Error> for NeuronRuntimeBindingErrorV2 {
    fn from(error: std::io::Error) -> Self {
        Self::Storage(error.into())
    }
}

/// Prepared identity for a fresh V2 runtime, not authority to use a model.
///
/// The input describes the existing head-only native profile. Preparation
/// replaces its model identity with a commitment to the entire runtime config
/// except `native_config_digest`, then recomputes that outer native digest.
/// This avoids a self-reference while binding every original config field.
/// Existing V1 journals cannot match the resulting native config identity.
#[derive(Clone, Debug)]
pub struct NeuronRuntimeBindingV2 {
    pub(crate) config: NeuronRuntimeConfigV1,
    pub(crate) native: SparseConfig,
    tuple: Vec<u8>,
}

impl NeuronRuntimeBindingV2 {
    pub fn new(
        mut native: SparseConfig,
        mut config: NeuronRuntimeConfigV1,
    ) -> Result<Self, NeuronRuntimeError> {
        config.validate_native(&native)?;
        let tuple = encode_tuple(&config)?;
        native.model_digest = Digest32::of_bytes(&tuple);
        config.native_config_digest = native.digest().map_err(JournalError::Mechanism)?;
        Ok(Self {
            config,
            native,
            tuple,
        })
    }

    pub fn tuple_digest(&self) -> Digest32 {
        self.native.model_digest
    }

    pub fn native_config_digest(&self) -> Digest32 {
        self.config.native_config_digest
    }

    fn record(&self, scope: JournalScope) -> Result<Vec<u8>, NeuronRuntimeBindingErrorV2> {
        if scope.scope_digest.is_zero() || scope.objective_digest.is_zero() {
            return Err(NeuronRuntimeBindingErrorV2::InvalidScope);
        }
        let mut payload = Vec::new();
        payload.extend_from_slice(scope.scope_digest.as_array());
        payload.extend_from_slice(scope.objective_digest.as_array());
        payload.extend_from_slice(&(self.tuple.len() as u32).to_be_bytes());
        payload.extend_from_slice(&self.tuple);
        payload.extend_from_slice(self.config.native_config_digest.as_array());
        if payload.len() > MAX_RECORD_BYTES - HEADER {
            return Err(NeuronRuntimeBindingErrorV2::Corrupt);
        }
        let mut record = MAGIC.to_vec();
        record.extend_from_slice(&(payload.len() as u32).to_be_bytes());
        record.extend_from_slice(record_digest(&payload).as_array());
        record.extend_from_slice(&payload);
        Ok(record)
    }
}

/// Retains the independent record's exclusive advisory lock for the runtime.
/// The owner must durably create its directory entry and use fresh handles on
/// a private, lock-capable local filesystem, as for SparseJournal.
pub(crate) struct RuntimeBindingRecordV2 {
    _file: LockedFile,
    pub(crate) binding: NeuronRuntimeBindingV2,
}

impl RuntimeBindingRecordV2 {
    #[cfg(test)]
    pub(crate) fn snapshot_bytes(&mut self) -> std::io::Result<Vec<u8>> {
        crate::journal_lock::snapshot_bytes(&mut self._file)
    }

    /// Caller must first establish an empty journal and empty witness. This
    /// path may resume a partially written payload only after the entire
    /// expected digest header survived; an unidentifiable prefix is rejected.
    pub(crate) fn bootstrap(
        file: File,
        scope: JournalScope,
        binding: NeuronRuntimeBindingV2,
    ) -> Result<Self, NeuronRuntimeBindingErrorV2> {
        let expected = binding.record(scope)?;
        let mut file = LockedFile::acquire(file)?;
        let existing = read_record(&mut file)?;
        if existing.is_empty() {
            file.write_all(&expected[..HEADER])
                .map_err(|_| NeuronRuntimeBindingErrorV2::IndeterminateCommit)?;
            file.sync_all()
                .map_err(|_| NeuronRuntimeBindingErrorV2::IndeterminateCommit)?;
        } else {
            if existing.len() < HEADER {
                return Err(NeuronRuntimeBindingErrorV2::UnverifiablePartialCommit);
            }
            validate_header(&existing)?;
            if existing[..HEADER] != expected[..HEADER] {
                return Err(NeuronRuntimeBindingErrorV2::Mismatch);
            }
            if !expected.starts_with(&existing) {
                return Err(NeuronRuntimeBindingErrorV2::Corrupt);
            }
        }
        let offset = existing.len().max(HEADER);
        file.seek(SeekFrom::Start(offset as u64))?;
        file.write_all(&expected[offset..])
            .map_err(|_| NeuronRuntimeBindingErrorV2::IndeterminateCommit)?;
        file.sync_all()
            .map_err(|_| NeuronRuntimeBindingErrorV2::IndeterminateCommit)?;
        Ok(Self {
            _file: file,
            binding,
        })
    }

    /// Read and verify an existing record; never create, extend or repair it.
    pub(crate) fn recover(
        file: File,
        scope: JournalScope,
        binding: NeuronRuntimeBindingV2,
    ) -> Result<Self, NeuronRuntimeBindingErrorV2> {
        let expected = binding.record(scope)?;
        let mut file = LockedFile::acquire(file)?;
        let existing = read_record(&mut file)?;
        if existing.is_empty() {
            return Err(NeuronRuntimeBindingErrorV2::Missing);
        }
        let payload_length = validate_header(&existing)?;
        if existing.len() != HEADER + payload_length
            || record_digest(&existing[HEADER..]).as_array() != &existing[12..HEADER]
        {
            return Err(NeuronRuntimeBindingErrorV2::Corrupt);
        }
        if existing != expected {
            return Err(NeuronRuntimeBindingErrorV2::Mismatch);
        }
        Ok(Self {
            _file: file,
            binding,
        })
    }
}

fn read_record(file: &mut LockedFile) -> Result<Vec<u8>, NeuronRuntimeBindingErrorV2> {
    let length = file.metadata()?.len();
    if length > MAX_RECORD_BYTES as u64 {
        return Err(NeuronRuntimeBindingErrorV2::Corrupt);
    }
    file.seek(SeekFrom::Start(0))?;
    let mut bytes = vec![0; length as usize];
    file.read_exact(&mut bytes)?;
    Ok(bytes)
}

fn validate_header(bytes: &[u8]) -> Result<usize, NeuronRuntimeBindingErrorV2> {
    if bytes.len() < HEADER {
        return Err(NeuronRuntimeBindingErrorV2::Corrupt);
    }
    if &bytes[..8] != MAGIC {
        return Err(NeuronRuntimeBindingErrorV2::UnsupportedVersion);
    }
    let length = u32::from_be_bytes(
        bytes[8..12]
            .try_into()
            .map_err(|_| NeuronRuntimeBindingErrorV2::Corrupt)?,
    ) as usize;
    if length == 0 || length > MAX_RECORD_BYTES - HEADER {
        return Err(NeuronRuntimeBindingErrorV2::Corrupt);
    }
    Ok(length)
}

fn record_digest(payload: &[u8]) -> Digest32 {
    let mut bytes = b"hepta.neuron.runtime-binding-record.v2".to_vec();
    bytes.extend_from_slice(payload);
    Digest32::of_bytes(&bytes)
}

fn encode_tuple(config: &NeuronRuntimeConfigV1) -> Result<Vec<u8>, NeuronRuntimeError> {
    let mut bytes = b"hepta.neuron.runtime-tuple.v2".to_vec();
    for id in [&config.config_id, &config.model_id] {
        let id = id.as_str().as_bytes();
        let length = u32::try_from(id.len()).map_err(|_| NeuronRuntimeError::Arithmetic)?;
        bytes.extend_from_slice(&length.to_be_bytes());
        bytes.extend_from_slice(id);
    }
    bytes.extend_from_slice(&config.generation.get().to_be_bytes());
    for digest in [
        config.model_manifest_digest,
        config.encoder_digest,
        config.head_digest,
        config.weights_digest,
        config.tokenizer_digest,
        config.preprocessor_digest,
        config.quantization_digest,
        config.runtime_digest,
        config.device_digest,
        config.normalization_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    for dimension in [
        config.input_feature_dimension,
        config.state_width,
        config.modulator_dimension,
    ] {
        let value = u64::try_from(dimension).map_err(|_| NeuronRuntimeError::Arithmetic)?;
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    let calibration = &config.calibration;
    bytes.extend_from_slice(calibration.calibration_artifact_digest.as_array());
    bytes.extend_from_slice(calibration.ood_artifact_digest.as_array());
    for value in [
        calibration.generation.get(),
        calibration.valid_from_sequence,
        calibration.expires_after_sequence,
    ] {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    for value in [
        calibration.zero_confidence_error_q24,
        calibration.maximum_in_domain_error_q24,
    ] {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    for value in [
        calibration.minimum_confidence_ppm,
        calibration.maximum_ood_ppm,
        calibration.minimum_active_ppm,
        calibration.maximum_active_ppm,
        calibration.maximum_projection_count,
        calibration.measured_ece_ppm,
        calibration.maximum_ece_ppm,
        calibration.measured_false_acceptance_ppm,
        calibration.maximum_false_acceptance_ppm,
    ] {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    let envelope = &config.resource_envelope;
    for value in [
        envelope.p95_latency_micros,
        envelope.p99_latency_micros,
        envelope.transient_allocation_bytes,
        envelope.checkpoint_bytes,
    ] {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    bytes.extend_from_slice(&envelope.write_amplification_ppm.to_be_bytes());
    Ok(bytes)
}
