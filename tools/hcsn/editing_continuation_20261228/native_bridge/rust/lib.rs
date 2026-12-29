//! A non-authorizing bridge from pinned actual event-stem frames to existing
//! native Encoder/Cell APIs. This is a split-body/head consumer, not a Rust body.
#![forbid(unsafe_code)]
pub mod consumer;
pub mod prepared;
pub mod wire;

use codex_hepta_infer_core::pinned_projection_v1::PinnedQ24ProjectionConfigV1;
use codex_hepta_infer_core::pinned_projection_v1::PinnedQ24ProjectionV1;
use codex_hepta_infer_core::pinned_projection_v1::ProjectionSourcePinsV1;
use codex_hepta_infer_core::shared_feature_v2::ImmutableFeatureSnapshotV2;
use codex_hepta_infer_core::shared_feature_v2::SharedFeatureCacheV2;
use codex_hepta_infer_core::shared_feature_v2::SharedFeatureIdentityV2;
use codex_hepta_neuron::SharedEncoderDriver;
use codex_hepta_neuron::SharedEncoderDriverError;
use codex_hepta_neuron::SharedEncoderOutputV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_neuron::canonical_shared_encoder_feature_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_input_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use std::sync::Arc;
use wire::Context;
use wire::Frame;
use wire::Projection;
use wire::Result;
use wire::pin;
use wire::q24;
use wire::require;

/// Independently retained expected bytes/context, supplied by an admitted caller.
/// This value is not a capability, signature or current owner authorization.
pub struct BridgeSource<'a> {
    pub frame_bytes: &'a [u8],
    pub frame_sha256: &'a str,
    pub context: &'a Context,
    pub projection_bytes: &'a [u8],
    pub projection_sha256: &'a str,
    pub row: usize,
}

pub fn source_pins(context: &Context, projection_sha256: &str) -> Result<ProjectionSourcePinsV1> {
    let mut encoder = b"hepta.hcsn.native-body-and-head-source.v1\0".to_vec();
    for value in [
        &context.checkpoint,
        &context.source,
        &context.profile,
        projection_sha256,
    ] {
        encoder.extend_from_slice(pin(value)?.as_array());
    }
    let mut preprocessing = b"hepta.hcsn.exact-f32-numeric32-segment.v1\0".to_vec();
    preprocessing.extend_from_slice(pin(&context.source)?.as_array());
    preprocessing.extend_from_slice(pin(&context.profile)?.as_array());
    Ok(ProjectionSourcePinsV1 {
        encoder_digest: Digest32::of_bytes(&encoder),
        tokenizer_digest: Digest32::of_bytes(b"hepta.hcsn.numeric32.no-tokenizer.v1"),
        preprocessor_digest: Digest32::of_bytes(&preprocessing),
        normalizer_digest: Digest32::of_bytes(
            b"hepta.hcsn.hidden-as-produced.no-extra-normalizer.v1",
        ),
        quantization_digest: Digest32::of_bytes(
            b"hepta.hcsn.f32-to-signed-q24.rne.reject-outside8.v1",
        ),
    })
}

/// The actual existing SharedEncoderDriver consumes a verified producer frame,
/// projects the COMPLETE hidden row using the original pinned Rust kernel, and
/// inserts its output into the original immutable cache. It never runs a body.
pub struct EventStemDriver {
    request: SharedEncoderRequestV1,
    source_identity: SharedFeatureIdentityV2,
    projection: PinnedQ24ProjectionV1,
    projection_binding: Digest32,
    hidden_q24: Vec<i64>,
    cache: SharedFeatureCacheV2,
    now_ms: u64,
    expires_at_ms: u64,
    pub encode_attempts: u64,
    pub projection_attempts: u64,
    last: Option<Arc<ImmutableFeatureSnapshotV2>>,
}

impl EventStemDriver {
    pub fn new(
        source: BridgeSource<'_>,
        identity: SharedFeatureIdentityV2,
        now_ms: u64,
        expires_at_ms: u64,
    ) -> Result<Self> {
        let frame = Frame::decode(source.frame_bytes, source.frame_sha256, source.context)?;
        let specification =
            Projection::decode(source.projection_bytes, source.projection_sha256, &frame)?;
        let pins = source_pins(source.context, source.projection_sha256)?;
        identity.digest().map_err(|error| error.to_string())?;
        require(
            identity.generation.get() == frame.context.generation
                && identity.encoder_digest == pins.encoder_digest
                && identity.tokenizer_digest == pins.tokenizer_digest
                && identity.preprocessor_digest == pins.preprocessor_digest
                && identity.normalizer_digest == pins.normalizer_digest
                && identity.quantization_digest == pins.quantization_digest
                && identity.input_digest == frame.input_digest(source.row)?,
            "owner/source identity",
        )?;
        require(expires_at_ms > now_ms, "expired bridge source")?;
        let projection = PinnedQ24ProjectionV1::new(PinnedQ24ProjectionConfigV1 {
            source: pins,
            source_width: specification.width,
            cell_width: specification.outputs,
            weights_q24: Arc::from(
                specification
                    .weights
                    .iter()
                    .map(|v| q24(*v, 8.0))
                    .collect::<Result<Vec<_>>>()?,
            ),
            bias_q24: Arc::from(
                specification
                    .bias
                    .iter()
                    .map(|v| q24(*v, 8.0))
                    .collect::<Result<Vec<_>>>()?,
            ),
        })
        .map_err(|error| error.to_string())?;
        let begin = source.row * frame.context.width;
        let hidden_q24 = frame.hidden[begin..begin + frame.context.width]
            .iter()
            .map(|v| q24(*v, 8.0))
            .collect::<Result<Vec<_>>>()?;
        let input_features_q24 = frame
            .inputs
            .iter()
            .map(|v| q24(*v, 1.0))
            .collect::<Result<Vec<_>>>()?;
        let mut pipeline = b"hepta.hcsn.native-projected-encoder.v1\0".to_vec();
        pipeline.extend_from_slice(pins.encoder_digest.as_array());
        pipeline.extend_from_slice(projection.projection_digest().as_array());
        let mut binding = b"hepta.hcsn.native-projection-binding.v1\0".to_vec();
        binding.extend_from_slice(pin(source.projection_sha256)?.as_array());
        binding.extend_from_slice(projection.projection_digest().as_array());
        let projection_binding = Digest32::of_bytes(&binding);
        let request = SharedEncoderRequestV1 {
            request_id: StableId::new(format!("hcsn-event:{}:{}", source.frame_sha256, source.row))
                .map_err(|error| error.to_string())?,
            generation: Generation::new(frame.context.generation)
                .map_err(|error| error.to_string())?,
            encoder_digest: Digest32::of_bytes(&pipeline),
            input_digest: canonical_shared_encoder_input_digest_v1(&input_features_q24),
            input_features_q24,
        };
        Ok(Self {
            request,
            source_identity: identity,
            projection,
            projection_binding,
            hidden_q24,
            cache: SharedFeatureCacheV2::new(1, 4096).map_err(|error| error.to_string())?,
            now_ms,
            expires_at_ms,
            encode_attempts: 0,
            projection_attempts: 0,
            last: None,
        })
    }

    pub fn request(&self) -> SharedEncoderRequestV1 {
        self.request.clone()
    }
    pub fn snapshot(&self) -> Option<Arc<ImmutableFeatureSnapshotV2>> {
        self.last.clone()
    }
    pub fn projection_digest(&self) -> Digest32 {
        self.projection_binding
    }
    pub fn cached_entries(&self) -> usize {
        self.cache.len()
    }
}

impl SharedEncoderDriver for EventStemDriver {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> std::result::Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        self.encode_attempts += 1;
        if request != &self.request {
            return Err(SharedEncoderDriverError::Rejected);
        }
        self.projection_attempts += 1;
        let snapshot = self
            .projection
            .project_into_cache(
                &mut self.cache,
                self.now_ms,
                self.expires_at_ms,
                &self.source_identity,
                &self.hidden_q24,
            )
            .map_err(|_| SharedEncoderDriverError::Rejected)?;
        let features = snapshot.features_q24.to_vec();
        self.last = Some(snapshot);
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&features),
            feature_vector_q24: features,
        })
    }
}
