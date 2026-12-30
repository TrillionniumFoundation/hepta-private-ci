//! Actual bounded canonical parameter bytes, never a deserialized permission.
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactPublicationReceiptV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use codex_hepta_learning_artifacts::validate_artifact_manifest_v2;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;
use super::NativeQ24EncoderArtifactErrorV1 as E;
use super::{MAX_BYTES, SCHEMA};
use super::{native_cell_request_bytes_profile_v1, native_q24_affine_schema_v1, native_q24_encoder_law_v1};

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum NativeQ24AffineRoleV1 { Base, Adapter }

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Wire {
    schema: String,
    role: NativeQ24AffineRoleV1,
    input_profile: String,
    input_width: usize,
    output_width: usize,
    weights_q24: Vec<i64>,
    bias_q24: Vec<i64>,
}

/// Numerical data only. A selected loader must read these exact bytes from the
/// actual owner; constructing/decoding this value grants no source or model use.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NativeQ24AffineV1 {
    wire: Wire,
    payload: Vec<u8>,
    digest: Digest32,
}

impl NativeQ24AffineV1 {
    pub fn new(role: NativeQ24AffineRoleV1, input_width: usize, output_width: usize,
        weights_q24: Vec<i64>, bias_q24: Vec<i64>) -> Result<Self, E>
    {
        let input_profile = match role {
            NativeQ24AffineRoleV1::Base => native_cell_request_bytes_profile_v1(),
            NativeQ24AffineRoleV1::Adapter => native_q24_encoder_law_v1(),
        };
        let wire = Wire { schema: SCHEMA.into(), role, input_profile: input_profile.to_string(),
            input_width, output_width, weights_q24, bias_q24 };
        Self::from_wire(wire)
    }

    fn from_wire(wire: Wire) -> Result<Self, E> {
        let (maximum_input, expected_profile) = match wire.role {
            NativeQ24AffineRoleV1::Base => (1024, native_cell_request_bytes_profile_v1()),
            NativeQ24AffineRoleV1::Adapter => (64, native_q24_encoder_law_v1()),
        };
        if wire.schema != SCHEMA || wire.input_profile != expected_profile.to_string()
            || !(1..=maximum_input).contains(&wire.input_width)
            || !(1..=64).contains(&wire.output_width)
            || wire.weights_q24.len() != wire.input_width * wire.output_width
            || wire.bias_q24.len() != wire.output_width
            || wire.weights_q24.iter().chain(&wire.bias_q24)
                .any(|value| !(-(8_i64 << 24)..=(8_i64 << 24)).contains(value))
        { return Err(E::Binding("complete bounded affine parameters")); }
        let payload = serde_json::to_vec(&wire)?;
        if payload.len() > MAX_BYTES { return Err(E::Binding("parameter byte bound")); }
        let digest = Digest32::of_bytes(&payload);
        Ok(Self { wire, payload, digest })
    }

    pub(super) fn decode(bytes: &[u8]) -> Result<Self, E> {
        if bytes.is_empty() || bytes.len() > MAX_BYTES { return Err(E::Binding("parameter byte bound")); }
        let result = Self::from_wire(serde_json::from_slice(bytes)?)?;
        if result.payload != bytes { return Err(E::Binding("canonical parameter bytes")); }
        Ok(result)
    }

    pub fn role(&self) -> NativeQ24AffineRoleV1 { self.wire.role }
    pub fn input_width(&self) -> usize { self.wire.input_width }
    pub fn output_width(&self) -> usize { self.wire.output_width }
    pub fn weights_q24(&self) -> &[i64] { &self.wire.weights_q24 }
    pub fn bias_q24(&self) -> &[i64] { &self.wire.bias_q24 }
    pub fn payload(&self) -> &[u8] { &self.payload }
    pub fn payload_digest(&self) -> Digest32 { self.digest }

    pub(super) fn require_manifest(&self, actual: &ValidatedArtifactManifestV2, now: u64) -> Result<(), E> {
        let kind = match self.role() {
            NativeQ24AffineRoleV1::Base => ArtifactKind::Model,
            NativeQ24AffineRoleV1::Adapter => ArtifactKind::Parameters,
        };
        let m = &actual.manifest;
        if validate_artifact_manifest_v2(m.clone(), now)? != *actual
            || m.kind != kind || m.bytes_digest != self.digest
            || m.encoded_size_bytes != self.payload.len() as u64
            || m.compatibility_digest != self.digest
            || m.schema_profile_digest != native_q24_affine_schema_v1()
            || m.normalization_digest != native_q24_encoder_law_v1()
        { return Err(E::Binding("full parameter manifest and actual bytes")); }
        Ok(())
    }

    /// The original owner retains all writer admission, CURRENT and ACK rules.
    /// This helper validates exact material and never supplies a grant or key.
    pub fn publish(&self, owner: &mut LearningArtifactOwnerService,
        mut request: LearningArtifactPublishRequestV1, now: u64) -> Result<ArtifactPublicationReceiptV1, E>
    {
        if request.payload != self.payload { return Err(E::Binding("parameter publication payload")); }
        self.require_manifest(&request.admission.validated_manifest, now)?;
        request.now = now;
        Ok(owner.publish(request)?)
    }
}

/// Numerical pipeline identity: both complete byte payloads and the declared
/// padding/rounding law. Artifact provenance and current permission stay separate.
pub fn native_q24_encoder_digest_v1(base: &NativeQ24AffineV1, adapter: &NativeQ24AffineV1) -> Result<Digest32, E> {
    if base.role() != NativeQ24AffineRoleV1::Base || adapter.role() != NativeQ24AffineRoleV1::Adapter
        || base.output_width() != adapter.input_width()
    { return Err(E::Binding("base and adapter complete shape")); }
    Ok(Digest32::of_parts(&[
        b"hepta.native-q24.base-adapter.encoder.v1\0",
        native_cell_request_bytes_profile_v1().as_array(),
        native_q24_encoder_law_v1().as_array(),
        base.payload_digest().as_array(), adapter.payload_digest().as_array(),
    ]))
}
