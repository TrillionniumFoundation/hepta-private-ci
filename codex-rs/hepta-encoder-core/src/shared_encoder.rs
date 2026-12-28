use std::error::Error as StdError;
use std::fmt;
use std::sync::Arc;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

const MAX_SHARED_FEATURE_Q24: i64 = 8 * (1_i64 << 24);

pub const MAX_SHARED_ENCODER_CELLS_V1: usize = 4_096;
pub const MAX_SHARED_ENCODER_FEATURES_V1: usize = 4_096;

/// Exact input presented to one shared Encoder forward.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SharedEncoderRequestV1 {
    pub request_id: StableId,
    pub generation: Generation,
    pub encoder_digest: Digest32,
    pub input_digest: Digest32,
    pub input_features_q24: Vec<i64>,
}

/// Output attested by the concrete Encoder backend.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SharedEncoderOutputV1 {
    pub request_id: StableId,
    pub generation: Generation,
    pub encoder_digest: Digest32,
    pub input_digest: Digest32,
    pub feature_digest: Digest32,
    pub feature_vector_q24: Vec<i64>,
}

/// Immutable feature artifact shared by every Cell in one invocation.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SharedFeatureBatchV1 {
    request_id: StableId,
    encoder_digest: Digest32,
    generation: Generation,
    input_digest: Digest32,
    feature_digest: Digest32,
    feature_vector_q24: Arc<[i64]>,
    cell_ids: Arc<[StableId]>,
    // Positions sorted by id, preserving the public input order in cell_ids.
    // Shared clones retain at most one usize per Cell, plus Arc metadata.
    cell_indices_by_id: Arc<[usize]>,
}

impl SharedFeatureBatchV1 {
    #[must_use]
    pub fn request_id(&self) -> &StableId {
        &self.request_id
    }

    #[must_use]
    pub fn encoder_digest(&self) -> Digest32 {
        self.encoder_digest
    }

    #[must_use]
    pub const fn generation(&self) -> Generation {
        self.generation
    }

    #[must_use]
    pub fn input_digest(&self) -> Digest32 {
        self.input_digest
    }

    #[must_use]
    pub fn feature_digest(&self) -> Digest32 {
        self.feature_digest
    }

    /// The one immutable feature slice returned by the shared Encoder.
    #[must_use]
    pub fn feature_vector_q24(&self) -> &[i64] {
        &self.feature_vector_q24
    }

    /// Retain the real batch's immutable allocation without minting a batch.
    pub fn shared_feature_vector_q24(&self) -> Arc<[i64]> {
        Arc::clone(&self.feature_vector_q24)
    }

    #[must_use]
    pub fn cell_ids(&self) -> &[StableId] {
        &self.cell_ids
    }

    /// Every accepted Cell receives this same slice; no per-Cell copy is made.
    #[must_use]
    pub fn features_for_cell(&self, cell_id: &StableId) -> Option<&[i64]> {
        self.cell_indices_by_id
            .binary_search_by(|&index| self.cell_ids[index].as_str().cmp(cell_id.as_str()))
            .is_ok()
            .then_some(self.feature_vector_q24())
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum SharedEncoderDriverError {
    Unavailable,
    Rejected,
    Indeterminate,
}

impl fmt::Display for SharedEncoderDriverError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for SharedEncoderDriverError {}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum SharedEncoderError {
    EmptyDigest(&'static str),
    RequestBindingMismatch,
    InputDigestMismatch,
    EncoderBindingMismatch,
    GenerationMismatch,
    EmptyInput,
    InputLimitExceeded(usize),
    EmptyCells,
    CellLimitExceeded(usize),
    DuplicateCellId(String),
    OutputDigestMismatch,
    EmptyOutput,
    OutputLimitExceeded(usize),
    InputRangeViolation,
    OutputRangeViolation,
    InvalidFeatureWidth(usize),
    OutputWidthMismatch { expected: usize, actual: usize },
    Driver(SharedEncoderDriverError),
}

impl fmt::Display for SharedEncoderError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for SharedEncoderError {}

impl From<SharedEncoderDriverError> for SharedEncoderError {
    fn from(error: SharedEncoderDriverError) -> Self {
        Self::Driver(error)
    }
}

/// A concrete host/model adapter implements one Encoder forward here. The
/// owner calls it once per request, regardless of the number of Cells.
pub trait SharedEncoderDriver {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError>;
}

/// Owner for one immutable Encoder artifact and generation.
pub struct SharedEncoderOwnerV1<D> {
    encoder_digest: Digest32,
    driver_encoder_digest: Digest32,
    feature_width: Option<usize>,
    generation: Generation,
    driver: D,
}

impl<D> SharedEncoderOwnerV1<D>
where
    D: SharedEncoderDriver,
{
    /// Explicit opaque identity: the caller owns its complete feature semantics.
    /// This constructor does not authenticate a runtime context or model driver.
    pub fn new(
        encoder_digest: Digest32,
        generation: Generation,
        driver: D,
    ) -> Result<Self, SharedEncoderError> {
        if encoder_digest.is_zero() {
            return Err(SharedEncoderError::EmptyDigest("encoder"));
        }
        Ok(Self {
            encoder_digest,
            driver_encoder_digest: encoder_digest,
            feature_width: None,
            generation,
            driver,
        })
    }

    /// Bind one shared Encoder owner to the existing runtime configuration.
    ///
    /// Batches and heads use the static feature-space composite returned by
    /// `encoder_digest()`. The concrete driver still receives and returns the
    /// original Encoder artifact identity. Private head/dynamics/calibration
    /// changes do not split an otherwise identical shared feature space.
    pub fn from_runtime_config<C: SharedEncoderRuntimeConfigV1 + ?Sized>(
        config: &C,
        driver: D,
    ) -> Result<Self, SharedEncoderError> {
        let config = config.shared_encoder_feature_space_v1();
        let mut owner = Self::new(
            canonical_shared_encoder_space_digest_v1(&config)?,
            config.generation,
            driver,
        )?;
        owner.driver_encoder_digest = config.encoder_digest;
        owner.feature_width = Some(config.input_feature_dimension);
        Ok(owner)
    }

    #[must_use]
    pub fn encoder_digest(&self) -> Digest32 {
        self.encoder_digest
    }

    #[must_use]
    pub const fn generation(&self) -> Generation {
        self.generation
    }

    /// Performs exactly one physical Encoder call and returns one immutable
    /// feature artifact addressed to all accepted Cell ids.
    pub fn encode_for_cells(
        &mut self,
        request: &SharedEncoderRequestV1,
        cell_ids: &[StableId],
    ) -> Result<SharedFeatureBatchV1, SharedEncoderError> {
        validate_request(self, request)?;
        let cell_indices_by_id = validate_cells(cell_ids)?;

        let output = if self.driver_encoder_digest == self.encoder_digest {
            self.driver.encode(request)?
        } else {
            let mut driver_request = request.clone();
            driver_request.encoder_digest = self.driver_encoder_digest;
            self.driver.encode(&driver_request)?
        };
        validate_output(self, request, &output)?;

        let feature_vector_q24 = Arc::from(output.feature_vector_q24.into_boxed_slice());
        let cell_ids = Arc::from(cell_ids.to_vec().into_boxed_slice());
        Ok(SharedFeatureBatchV1 {
            request_id: request.request_id.clone(),
            encoder_digest: self.encoder_digest,
            generation: self.generation,
            input_digest: request.input_digest,
            feature_digest: output.feature_digest,
            feature_vector_q24,
            cell_ids,
            cell_indices_by_id,
        })
    }

    pub fn into_driver(self) -> D {
        self.driver
    }
}

fn validate_request<D>(
    owner: &SharedEncoderOwnerV1<D>,
    request: &SharedEncoderRequestV1,
) -> Result<(), SharedEncoderError> {
    if request.encoder_digest.is_zero() {
        return Err(SharedEncoderError::EmptyDigest("request encoder"));
    }
    if request.input_digest.is_zero() {
        return Err(SharedEncoderError::EmptyDigest("input"));
    }
    if request.encoder_digest != owner.encoder_digest {
        return Err(SharedEncoderError::EncoderBindingMismatch);
    }
    if request.generation != owner.generation {
        return Err(SharedEncoderError::GenerationMismatch);
    }
    validate_input_features(&request.input_features_q24)?;
    if canonical_shared_encoder_input_digest_v1(&request.input_features_q24) != request.input_digest
    {
        return Err(SharedEncoderError::InputDigestMismatch);
    }
    Ok(())
}

pub fn validate_input_features(values: &[i64]) -> Result<(), SharedEncoderError> {
    if values.is_empty() {
        return Err(SharedEncoderError::EmptyInput);
    }
    if values.len() > MAX_SHARED_ENCODER_FEATURES_V1 {
        return Err(SharedEncoderError::InputLimitExceeded(values.len()));
    }
    if values
        .iter()
        .any(|value| !(-MAX_SHARED_FEATURE_Q24..=MAX_SHARED_FEATURE_Q24).contains(value))
    {
        return Err(SharedEncoderError::InputRangeViolation);
    }
    Ok(())
}

fn validate_cells(cell_ids: &[StableId]) -> Result<Arc<[usize]>, SharedEncoderError> {
    if cell_ids.is_empty() {
        return Err(SharedEncoderError::EmptyCells);
    }
    if cell_ids.len() > MAX_SHARED_ENCODER_CELLS_V1 {
        return Err(SharedEncoderError::CellLimitExceeded(cell_ids.len()));
    }
    let mut indices: Arc<[usize]> = (0..cell_ids.len()).collect();
    // This newly created Arc has no other readers, so make_mut sorts in place.
    Arc::make_mut(&mut indices).sort_unstable_by(|&left, &right| {
        cell_ids[left]
            .as_str()
            .cmp(cell_ids[right].as_str())
            .then(left.cmp(&right))
    });
    // Equal ids are ordered by their original positions. The minimum repeated
    // position preserves the former left-to-right first-duplicate error.
    if let Some(index) = indices
        .windows(/*size*/ 2)
        .filter_map(|pair| (cell_ids[pair[0]] == cell_ids[pair[1]]).then_some(pair[1]))
        .min()
    {
        return Err(SharedEncoderError::DuplicateCellId(
            cell_ids[index].to_string(),
        ));
    }
    Ok(indices)
}

fn validate_output<D>(
    owner: &SharedEncoderOwnerV1<D>,
    request: &SharedEncoderRequestV1,
    output: &SharedEncoderOutputV1,
) -> Result<(), SharedEncoderError> {
    if output.request_id != request.request_id {
        return Err(SharedEncoderError::RequestBindingMismatch);
    }
    if output.generation != request.generation || output.generation != owner.generation {
        return Err(SharedEncoderError::GenerationMismatch);
    }
    if output.encoder_digest != owner.driver_encoder_digest {
        return Err(SharedEncoderError::EncoderBindingMismatch);
    }
    if output.input_digest != request.input_digest {
        return Err(SharedEncoderError::InputDigestMismatch);
    }
    if output.feature_vector_q24.is_empty() {
        return Err(SharedEncoderError::EmptyOutput);
    }
    if output.feature_vector_q24.len() > MAX_SHARED_ENCODER_FEATURES_V1 {
        return Err(SharedEncoderError::OutputLimitExceeded(
            output.feature_vector_q24.len(),
        ));
    }
    if let Some(expected) = owner.feature_width
        && output.feature_vector_q24.len() != expected
    {
        return Err(SharedEncoderError::OutputWidthMismatch {
            expected,
            actual: output.feature_vector_q24.len(),
        });
    }
    if output
        .feature_vector_q24
        .iter()
        .any(|value| !(-MAX_SHARED_FEATURE_Q24..=MAX_SHARED_FEATURE_Q24).contains(value))
    {
        return Err(SharedEncoderError::OutputRangeViolation);
    }
    if output.feature_digest.is_zero()
        || output.feature_digest
            != canonical_shared_encoder_feature_digest_v1(&output.feature_vector_q24)
    {
        return Err(SharedEncoderError::OutputDigestMismatch);
    }
    Ok(())
}

/// Bind the static Q24 coordinate recipe, separate from per-Cell learned state.
/// The host must still authenticate these declarations and actual execution.
pub fn canonical_shared_encoder_space_digest_v1<C: SharedEncoderRuntimeConfigV1 + ?Sized>(
    config: &C,
) -> Result<Digest32, SharedEncoderError> {
    let config = config.shared_encoder_feature_space_v1();
    if !(1..=MAX_SHARED_ENCODER_FEATURES_V1).contains(&config.input_feature_dimension) {
        return Err(SharedEncoderError::InvalidFeatureWidth(
            config.input_feature_dimension,
        ));
    }
    let mut bytes = b"hepta.neuron.shared-encoder.runtime-feature-space.q24.v1".to_vec();
    for (name, digest) in [
        ("encoder", config.encoder_digest),
        ("tokenizer", config.tokenizer_digest),
        ("preprocessor", config.preprocessor_digest),
        ("normalization", config.normalization_digest),
        ("quantization", config.quantization_digest),
    ] {
        if digest.is_zero() {
            return Err(SharedEncoderError::EmptyDigest(name));
        }
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.extend_from_slice(&(config.input_feature_dimension as u64).to_be_bytes());
    Ok(Digest32::of_bytes(&bytes))
}

pub fn canonical_shared_encoder_input_digest_v1(values: &[i64]) -> Digest32 {
    digest_q24_vector(b"hepta.neuron.shared-encoder.input.q24.v1", values)
}

pub fn canonical_shared_encoder_feature_digest_v1(values: &[i64]) -> Digest32 {
    digest_q24_vector(b"hepta.neuron.shared-encoder.feature.q24.v1", values)
}

fn digest_q24_vector(domain: &[u8], values: &[i64]) -> Digest32 {
    let mut bytes = domain.to_vec();
    bytes.extend_from_slice(&(values.len() as u64).to_be_bytes());
    for value in values {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    Digest32::of_bytes(&bytes)
}




/// Data-only projection of the existing static shared feature-space contract.
/// Runtime owners retain their admission, checkpoint, and physical capabilities.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct SharedEncoderFeatureSpaceV1 {
    pub generation: Generation,
    pub encoder_digest: Digest32,
    pub tokenizer_digest: Digest32,
    pub preprocessor_digest: Digest32,
    pub normalization_digest: Digest32,
    pub quantization_digest: Digest32,
    pub input_feature_dimension: usize,
}

/// Projects immutable declarations into the shared encoder's original checks.
/// Implementing this trait grants no runtime or artifact authority.
pub trait SharedEncoderRuntimeConfigV1 {
    fn shared_encoder_feature_space_v1(&self) -> SharedEncoderFeatureSpaceV1;
}

impl SharedEncoderRuntimeConfigV1 for SharedEncoderFeatureSpaceV1 {
    fn shared_encoder_feature_space_v1(&self) -> SharedEncoderFeatureSpaceV1 {
        *self
    }
}
