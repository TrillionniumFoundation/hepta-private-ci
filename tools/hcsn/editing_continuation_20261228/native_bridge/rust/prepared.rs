//! Immutable, caller-admitted V1 member for the offline bridge experiment.
//! Every row still has its own checked request, projection call, lease and cache.
//! A prepared member carries no grant and must not be reused across admissions.
use super::Arc;
use super::Context;
use super::Digest32;
use super::EventStemDriver;
use super::Frame;
use super::Generation;
use super::PinnedQ24ProjectionConfigV1;
use super::PinnedQ24ProjectionV1;
use super::Projection;
use super::ProjectionSourcePinsV1;
use super::Result;
use super::SharedEncoderRequestV1;
use super::SharedFeatureCacheV2;
use super::SharedFeatureIdentityV2;
use super::StableId;
use super::canonical_shared_encoder_input_digest_v1;
use super::pin;
use super::q24;
use super::require;
use super::source_pins;

pub struct PreparedMember<'a> {
    frame_pin: &'a str,
    frame: Frame,
    pins: ProjectionSourcePinsV1,
    projection: PinnedQ24ProjectionV1,
    binding: Digest32,
    encoder: Digest32,
    bias_words: Vec<u32>,
    weights: Arc<[i64]>,
    bias: Arc<[i64]>,
    hidden: Vec<i64>,
    inputs: Vec<i64>,
}

fn converted(values: &[u32], bound: f64) -> Result<Vec<i64>> {
    values.iter().map(|&v| q24(v, bound)).collect()
}

impl<'a> PreparedMember<'a> {
    /// Verify each complete artifact and its supplied identity before retaining anything.
    pub fn decode(
        raw: &[u8],
        frame_pin: &'a str,
        context: &Context,
        projection_bytes: &[u8],
        projection_pin: &str,
    ) -> Result<Self> {
        let frame = Frame::decode(raw, frame_pin, context)?;
        let spec = Projection::decode(projection_bytes, projection_pin, &frame)?;
        let pins = source_pins(context, projection_pin)?;
        let weights: Arc<[i64]> = converted(&spec.weights, 8.0)?.into();
        let bias: Arc<[i64]> = converted(&spec.bias, 8.0)?.into();
        let projection = PinnedQ24ProjectionV1::new(PinnedQ24ProjectionConfigV1 {
            source: pins,
            source_width: spec.width,
            cell_width: spec.outputs,
            weights_q24: Arc::clone(&weights),
            bias_q24: Arc::clone(&bias),
        })
        .map_err(|e| e.to_string())?;
        let hidden = converted(&frame.hidden, 8.0)?;
        let inputs = converted(&frame.inputs, 1.0)?;
        let mut pipeline = b"hepta.hcsn.native-projected-encoder.v1\0".to_vec();
        pipeline.extend_from_slice(pins.encoder_digest.as_array());
        pipeline.extend_from_slice(projection.projection_digest().as_array());
        let mut binding = b"hepta.hcsn.native-projection-binding.v1\0".to_vec();
        binding.extend_from_slice(pin(projection_pin)?.as_array());
        binding.extend_from_slice(projection.projection_digest().as_array());
        Ok(Self {
            frame_pin,
            frame,
            pins,
            projection,
            binding: Digest32::of_bytes(&binding),
            encoder: Digest32::of_bytes(&pipeline),
            bias_words: spec.bias,
            weights,
            bias,
            hidden,
            inputs,
        })
    }

    pub fn frame(&self) -> &Frame {
        &self.frame
    }

    pub fn bias_words(&self) -> &[u32] {
        &self.bias_words
    }

    pub fn weights_q24(&self) -> &[i64] {
        &self.weights
    }

    pub fn bias_q24(&self) -> &[i64] {
        &self.bias
    }

    pub fn hidden_q24(&self, row: usize) -> Result<&[i64]> {
        require(row < self.frame.context.steps, "row index")?;
        let width = self.frame.context.width;
        Ok(&self.hidden[row * width..(row + 1) * width])
    }

    /// Create a fresh original driver. Only immutable point-in-time arithmetic is shared.
    pub fn driver(
        &self,
        row: usize,
        identity: SharedFeatureIdentityV2,
        now_ms: u64,
        expires_at_ms: u64,
    ) -> Result<EventStemDriver> {
        identity.digest().map_err(|e| e.to_string())?;
        let generation = self.frame.context.generation;
        let pins = self.pins;
        require(
            identity.generation.get() == generation
                && identity.encoder_digest == pins.encoder_digest
                && identity.tokenizer_digest == pins.tokenizer_digest
                && identity.preprocessor_digest == pins.preprocessor_digest
                && identity.normalizer_digest == pins.normalizer_digest
                && identity.quantization_digest == pins.quantization_digest
                && identity.input_digest == self.frame.input_digest(row)?,
            "owner/source identity",
        )?;
        require(expires_at_ms > now_ms, "expired bridge source")?;
        let request = SharedEncoderRequestV1 {
            request_id: StableId::new(format!("hcsn-event:{}:{row}", self.frame_pin))
                .map_err(|e| e.to_string())?,
            generation: Generation::new(generation).map_err(|e| e.to_string())?,
            encoder_digest: self.encoder,
            input_digest: canonical_shared_encoder_input_digest_v1(&self.inputs),
            input_features_q24: self.inputs.clone(),
        };
        Ok(EventStemDriver {
            request,
            source_identity: identity,
            projection: self.projection.clone(),
            projection_binding: self.binding,
            hidden_q24: self.hidden_q24(row)?.to_vec(),
            cache: SharedFeatureCacheV2::new(1, 4096).map_err(|e| e.to_string())?,
            now_ms,
            expires_at_ms,
            encode_attempts: 0,
            projection_attempts: 0,
            last: None,
        })
    }
}
