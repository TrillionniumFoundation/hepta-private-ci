//! A fixed byte/Q24 adapter plus the EXISTING frozen CPU projection.
//! Numerical execution is real; learned semantic usefulness is not certified.

use super::NativeGenerationStepQueryV1;
use super::Result;
use crate::model_worker::FrozenProjectionProfileV4;
use crate::model_worker::FrozenQ24ProjectionStemV4;
use crate::model_worker::StemSourceSequenceV4;
use crate::model_worker::canonical_stem_source_digest_v4;
use codex_hepta_infer_core::sequence_feature_v3::FeatureCoordinatesV3;
use codex_hepta_infer_core::sequence_feature_v3::FeatureModalityV3;
use codex_hepta_infer_core::sequence_feature_v3::FeatureSequenceIdentityV3;
use codex_hepta_infer_core::sequence_feature_v3::ImmutableFeatureSequenceV3;
use codex_hepta_types::Digest32;
use std::sync::Arc;

/// Fixed public contract, distinct from raw-query SHA and HCSQ0001 encoding.
/// Shape is fixed BEFORE the loop; unused trailing rows have mask 0 and zeros.
/// This preserves the original Cell definition's fixed input dimension.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NativeProjectionContractV1 {
    input_width: usize,
    output_width: usize,
    source_rows: usize,
    encoder_digest: Digest32,
    tokenizer_digest: Digest32,
    normalizer_digest: Digest32,
    quantization_digest: Digest32,
    preprocessing_digest: Digest32,
    adapter_digest: Digest32,
}

impl NativeProjectionContractV1 {
    pub fn encoder_digest(&self) -> Digest32 {
        self.encoder_digest
    }
    pub fn input_width(&self) -> usize {
        self.input_width
    }
    pub fn output_width(&self) -> usize {
        self.output_width
    }
    pub fn source_rows(&self) -> usize {
        self.source_rows
    }

    pub(super) fn require_identity(&self, id: &FeatureSequenceIdentityV3) -> Result<()> {
        if id.modality != FeatureModalityV3::Text
            || id.base.encoder_digest != self.encoder_digest
            || id.base.tokenizer_digest != self.tokenizer_digest
            || id.base.normalizer_digest != self.normalizer_digest
            || id.base.quantization_digest != self.quantization_digest
            || id.preprocessing_digest != self.preprocessing_digest
            || id.adapter_digest != self.adapter_digest
        {
            return Err("native byte projection model/adapter identity differs".into());
        }
        id.digest()?;
        Ok(())
    }

    /// Explicitly fill ONLY model/adapter identity fields; owner, generation,
    /// purpose, scope, preprocessor and authority remain the original host's.
    pub fn bind_template(&self, id: &mut FeatureSequenceIdentityV3) {
        id.modality = FeatureModalityV3::Text;
        id.base.encoder_digest = self.encoder_digest;
        id.base.tokenizer_digest = self.tokenizer_digest;
        id.base.normalizer_digest = self.normalizer_digest;
        id.base.quantization_digest = self.quantization_digest;
        id.preprocessing_digest = self.preprocessing_digest;
        id.adapter_digest = self.adapter_digest;
    }
}

#[derive(Clone, Debug, Default, Eq, PartialEq)]
pub struct NativeProjectionWorkV1 {
    pub conversion_bytes: u64,
    pub encoder_calls_reserved: u64,
    pub encoder_macs_reserved: u64,
    pub encoder_calls_completed: u64,
    pub encoder_macs_completed: u64,
    pub reader_calls_reserved: u64,
    pub reader_dot_macs_reserved: u64,
    pub reader_attention_products_reserved: u64,
    pub reader_calls_completed: u64,
}

/// Its private fields attest only execution by this fixed implementation.
/// They never authorize a Cell write, Native effect or future resource bound.
#[derive(Clone, Debug)]
pub struct NativeEncodedQueryV1 {
    query_bytes: Arc<[u8]>,
    query_digest: Digest32,
    stem_source_digest: Digest32,
    contract: NativeProjectionContractV1,
    sequence: Arc<ImmutableFeatureSequenceV3>,
    identity_digest: Digest32,
    encoder_macs: u64,
}

impl NativeEncodedQueryV1 {
    pub fn sequence(&self) -> &Arc<ImmutableFeatureSequenceV3> {
        &self.sequence
    }
    pub fn query_digest(&self) -> Digest32 {
        self.query_digest
    }
    pub fn stem_source_digest(&self) -> Digest32 {
        self.stem_source_digest
    }
    pub fn contract(&self) -> &NativeProjectionContractV1 {
        &self.contract
    }

    pub(super) fn require_query(
        &self,
        query: &NativeGenerationStepQueryV1,
        now_ms: u64,
    ) -> Result<()> {
        if self.query_bytes.as_ref() != query.encoder_input_bytes()
            || self.query_digest != query.encoder_input_digest()
            || self.sequence.identity().base.input_digest != self.stem_source_digest
            || now_ms >= self.sequence.expires_at_ms()
        {
            return Err(
                "native projection is stale or belongs to a different complete query".into(),
            );
        }
        self.contract.require_identity(self.sequence.identity())
    }

    pub(super) fn evidence(&self) -> serde_json::Value {
        let id = self.sequence.identity();
        let base = &id.base;
        let (rows, width) = self.sequence.shape();
        let owner = serde_json::json!({
            "principal": base.principal_id.as_str(), "purpose": base.purpose_id.as_str(),
            "scope": base.scope_id.as_str(), "generation": base.generation.get().to_string(),
            "authority_epoch": base.authority_epoch.to_string(),
            "source_frontier_digest": base.source_frontier_digest.to_string(),
            "preprocessor_digest": base.preprocessor_digest.to_string(),
        });
        let models = serde_json::json!({
            "encoder_digest": base.encoder_digest.to_string(),
            "tokenizer_digest": base.tokenizer_digest.to_string(),
            "normalizer_digest": base.normalizer_digest.to_string(),
            "quantization_digest": base.quantization_digest.to_string(),
            "preprocessing_digest": id.preprocessing_digest.to_string(),
            "adapter_digest": id.adapter_digest.to_string(),
        });
        serde_json::json!({
            "profile": "native-complete-utf8-bytes-q24.v1",
            "query_digest": self.query_digest.to_string(),
            "canonical_stem_source_digest": self.stem_source_digest.to_string(),
            "identity_digest": self.identity_digest.to_string(),
            "content_digest": self.sequence.content_digest().to_string(),
            "shape": [rows, width], "input_width": self.contract.input_width,
            "source_bytes": self.query_bytes.len(), "encoder_macs": self.encoder_macs.to_string(),
            "active_rows": self.sequence.mask().iter().filter(|m| **m == 1).count(),
            "owner_identity": owner, "model_identity": models,
            "semantic_encoder_validation": serde_json::Value::Null,
        })
    }
}

pub struct NativeProjectionEncoderV1 {
    contract: NativeProjectionContractV1,
    stem: FrozenQ24ProjectionStemV4,
    work: NativeProjectionWorkV1,
}

impl NativeProjectionEncoderV1 {
    pub fn new(
        source_rows: usize,
        input_width: usize,
        output_width: usize,
        weights_q24: Vec<i64>,
        bias_q24: Vec<i64>,
    ) -> Result<Self> {
        if source_rows == 0
            || source_rows > 256
            || source_rows
                .checked_mul(output_width)
                .is_none_or(|n| n > 512)
            || source_rows
                .checked_mul(input_width)
                .is_none_or(|n| n > 65_536)
        {
            return Err("native fixed sequence shape exceeds complete Reader wire bounds".into());
        }
        let tokenizer_digest = Digest32::of_bytes(b"native:utf8-bytes-no-truncation.v1");
        let normalizer_digest = Digest32::of_bytes(b"native:byte-u8-times-2^16-q24.v1");
        let quantization_digest = Digest32::of_bytes(b"native:stem-q24-nearest-ties-even.v1");
        let preprocessing_digest = Digest32::of_bytes(&serde_json::to_vec(&(
            "native:fixed-width-byte-rows-zero-pad-with-full-source-length.v1",
            source_rows,
            input_width,
            output_width,
            65_536,
            256,
            512,
        ))?);
        let adapter_digest =
            Digest32::of_bytes(b"native:immutable-sequence-v3-text-zero-coordinates.v1");
        let profile = FrozenProjectionProfileV4 {
            input_width,
            output_width,
            weights_q24,
            bias_q24,
            modality: FeatureModalityV3::Text,
            tokenizer_digest,
            normalizer_digest,
            quantization_digest,
            preprocessing_digest,
            adapter_digest,
        };
        let stem = FrozenQ24ProjectionStemV4::new(profile)?;
        let contract = NativeProjectionContractV1 {
            input_width,
            output_width,
            source_rows,
            encoder_digest: stem.digest(),
            tokenizer_digest,
            normalizer_digest,
            quantization_digest,
            preprocessing_digest,
            adapter_digest,
        };
        Ok(Self {
            contract,
            stem,
            work: NativeProjectionWorkV1::default(),
        })
    }

    pub fn contract(&self) -> &NativeProjectionContractV1 {
        &self.contract
    }
    pub fn work(&self) -> &NativeProjectionWorkV1 {
        &self.work
    }
    pub(super) fn work_mut(&mut self) -> &mut NativeProjectionWorkV1 {
        &mut self.work
    }

    pub fn encode(
        &mut self,
        query: &NativeGenerationStepQueryV1,
        template: &FeatureSequenceIdentityV3,
        source_frontier: Digest32,
        expires_at_ms: u64,
        now_ms: u64,
    ) -> Result<NativeEncodedQueryV1> {
        self.contract.require_identity(template)?;
        let bytes = query.encoder_input_bytes();
        let width = self.contract.input_width;
        let active_rows = bytes.len().div_ceil(width);
        let rows = self.contract.source_rows;
        if bytes.is_empty()
            || bytes.len() > 65_536
            || active_rows > rows
            || source_frontier.is_zero()
            || now_ms >= expires_at_ms
        {
            return Err("native complete byte input exceeds the fixed projection profile".into());
        }
        let macs = (active_rows as u64)
            .checked_mul(width as u64)
            .and_then(|n| n.checked_mul(self.contract.output_width as u64))
            .filter(|n| *n <= 2_000_000)
            .ok_or("native projection MAC cap")?;
        self.work.conversion_bytes = self
            .work
            .conversion_bytes
            .checked_add(bytes.len() as u64)
            .ok_or("native conversion count overflow")?;
        let mut values = vec![0_i64; rows * width];
        for (value, byte) in values.iter_mut().zip(bytes) {
            *value = i64::from(*byte) << 16;
        }
        let mut identity = template.clone();
        identity.base.source_frontier_digest = source_frontier;
        let mut source = StemSourceSequenceV4 {
            identity,
            source_bytes: bytes.to_vec(),
            input_width: width,
            values_q24: values,
            mask: (0..rows).map(|row| u8::from(row < active_rows)).collect(),
            coordinates: vec![FeatureCoordinatesV3::default(); rows],
            expires_at_ms,
        };
        let source_digest = canonical_stem_source_digest_v4(&source)?;
        source.identity.base.input_digest = source_digest;
        // Reservation is retained even if the actual original kernel fails.
        let calls = self
            .work
            .encoder_calls_reserved
            .checked_add(1)
            .ok_or("encoder call overflow")?;
        let reserved = self
            .work
            .encoder_macs_reserved
            .checked_add(macs)
            .ok_or("encoder MAC overflow")?;
        self.work.encoder_calls_reserved = calls;
        self.work.encoder_macs_reserved = reserved;
        let (sequence, returned_source, returned_macs) = self.stem.encode(&source, now_ms)?;
        if returned_source != source_digest || returned_macs != macs {
            return Err("original projection returned inconsistent source/work".into());
        }
        self.work.encoder_calls_completed = self.stem.completed_forwards();
        self.work.encoder_macs_completed = self.stem.completed_macs();
        let identity_digest = sequence.identity().digest()?;
        Ok(NativeEncodedQueryV1 {
            query_bytes: Arc::from(bytes),
            query_digest: query.encoder_input_digest(),
            stem_source_digest: source_digest,
            contract: self.contract.clone(),
            sequence,
            identity_digest,
            encoder_macs: macs,
        })
    }
}
