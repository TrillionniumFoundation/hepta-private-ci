//! Bounded head artifacts selected by the host, not by a feature request.
//! Content integrity does not establish source provenance or execution authority.

use std::fmt;
use std::fs::File;
use std::io::Read;
use std::io::Seek;
use std::str::FromStr;
use std::sync::Arc;

use codex_hepta_infer_core::sequence_feature_v3::FeatureModalityV3;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

use crate::model_worker::SequenceAttentionPolicyV3;
use crate::model_worker::SequenceCellHeadV3;
use crate::model_worker::SequenceHeadBindingV3;
use crate::model_worker::SequenceHeadParametersV3;
use crate::model_worker::SequenceReadErrorV3;

const MAX_ARTIFACT_BYTES: u64 = 64 * 1024;

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum SequenceArtifactErrorV1 {
    Io(std::io::ErrorKind),
    NotRegular,
    TooLarge,
    ContentMismatch,
    InvalidDocument,
    InvalidIdentity,
    InvalidHead(SequenceReadErrorV3),
}

impl fmt::Display for SequenceArtifactErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl std::error::Error for SequenceArtifactErrorV1 {}
impl From<std::io::Error> for SequenceArtifactErrorV1 {
    fn from(error: std::io::Error) -> Self {
        Self::Io(error.kind())
    }
}

/// Owns one verified byte selection and its actual immutable numerical head.
/// The expected digest must come from independent protected host configuration.
#[derive(Debug)]
pub struct LoadedSequenceHeadV1 {
    artifact_digest: Digest32,
    head: Arc<SequenceCellHeadV3>,
}

impl LoadedSequenceHeadV1 {
    /// Read the host-opened regular file once from offset zero, hash those exact
    /// bounded bytes, then parse those same bytes. No path is retained or reopened.
    pub fn load(
        mut file: File,
        selected_digest: Digest32,
    ) -> Result<Self, SequenceArtifactErrorV1> {
        let metadata = file.metadata()?;
        if !metadata.is_file() {
            return Err(SequenceArtifactErrorV1::NotRegular);
        }
        if metadata.len() > MAX_ARTIFACT_BYTES {
            return Err(SequenceArtifactErrorV1::TooLarge);
        }
        file.rewind()?;
        let mut bytes = Vec::with_capacity(metadata.len() as usize);
        (&mut file)
            .take(MAX_ARTIFACT_BYTES + 1)
            .read_to_end(&mut bytes)?;
        if bytes.len() as u64 > MAX_ARTIFACT_BYTES {
            return Err(SequenceArtifactErrorV1::TooLarge);
        }
        Self::decode(&bytes, selected_digest)
    }

    /// Internal shared decoder: the original file path and owner-loaded path
    /// verify and decode the same held bytes without reopening a path.
    pub(crate) fn decode(
        bytes: &[u8],
        selected_digest: Digest32,
    ) -> Result<Self, SequenceArtifactErrorV1> {
        if bytes.len() as u64 > MAX_ARTIFACT_BYTES {
            return Err(SequenceArtifactErrorV1::TooLarge);
        }
        let artifact_digest = Digest32::of_bytes(bytes);
        if selected_digest.is_zero() || selected_digest != artifact_digest {
            return Err(SequenceArtifactErrorV1::ContentMismatch);
        }
        let document: HeadDocument =
            serde_json::from_slice(bytes).map_err(|_| SequenceArtifactErrorV1::InvalidDocument)?;
        if document.schema != "hepta.sequence-reader.head.v1" {
            return Err(SequenceArtifactErrorV1::InvalidDocument);
        }
        let parse = |value: &str| {
            Digest32::from_str(value).map_err(|_| SequenceArtifactErrorV1::InvalidIdentity)
        };
        let binding = SequenceHeadBindingV3 {
            cell_id: StableId::new(document.cell_id)
                .map_err(|_| SequenceArtifactErrorV1::InvalidIdentity)?,
            encoder_digest: parse(&document.encoder_digest)?,
            tokenizer_digest: parse(&document.tokenizer_digest)?,
            normalizer_digest: parse(&document.normalizer_digest)?,
            quantization_digest: parse(&document.quantization_digest)?,
            preprocessing_digest: parse(&document.preprocessing_digest)?,
            adapter_digest: parse(&document.adapter_digest)?,
            modality: match document.modality {
                Modality::Text => FeatureModalityV3::Text,
                Modality::Image => FeatureModalityV3::Image,
                Modality::Audio => FeatureModalityV3::Audio,
                Modality::Video => FeatureModalityV3::Video,
                Modality::Multimodal => FeatureModalityV3::Multimodal,
            },
            attention: match document.attention {
                Attention::Causal => SequenceAttentionPolicyV3::Causal,
                Attention::Bidirectional => SequenceAttentionPolicyV3::Bidirectional,
            },
        };
        let head = SequenceCellHeadV3::new(
            binding,
            SequenceHeadParametersV3 {
                query_q24: document.query_q24,
                key_q24: document.key_q24,
                value_q24: document.value_q24,
                local_q24: document.local_q24,
                bias_q24: document.bias_q24,
            },
        )
        .map_err(SequenceArtifactErrorV1::InvalidHead)?;
        Ok(Self {
            artifact_digest,
            head: Arc::new(head),
        })
    }

    /// Encode a numerical candidate from these exact selected parent bytes.
    /// Only the bias value changes; JSON formatting may change. This neither
    /// publishes an artifact nor authorizes adoption of the returned bytes.
    pub(crate) fn with_bias_bytes(
        &self,
        parent_bytes: &[u8],
        bias_q24: i64,
    ) -> Result<Vec<u8>, SequenceArtifactErrorV1> {
        Self::decode(parent_bytes, self.artifact_digest)?;
        let mut document: HeadDocument = serde_json::from_slice(parent_bytes)
            .map_err(|_| SequenceArtifactErrorV1::InvalidDocument)?;
        document.bias_q24 = bias_q24;
        let mut output = BoundedArtifactWriter::default();
        if serde_json::to_writer(&mut output, &document).is_err() {
            return Err(if output.limit_hit {
                SequenceArtifactErrorV1::TooLarge
            } else {
                SequenceArtifactErrorV1::InvalidDocument
            });
        }
        Self::decode(&output.bytes, Digest32::of_bytes(&output.bytes))?;
        Ok(output.bytes)
    }

    pub fn artifact_digest(&self) -> Digest32 {
        self.artifact_digest
    }
    pub fn head(&self) -> &Arc<SequenceCellHeadV3> {
        &self.head
    }
}

#[derive(Default)]
struct BoundedArtifactWriter {
    bytes: Vec<u8>,
    limit_hit: bool,
}

impl std::io::Write for BoundedArtifactWriter {
    fn write(&mut self, bytes: &[u8]) -> std::io::Result<usize> {
        if bytes.len() > (MAX_ARTIFACT_BYTES as usize).saturating_sub(self.bytes.len()) {
            self.limit_hit = true;
            return Err(std::io::Error::new(
                std::io::ErrorKind::InvalidData,
                "candidate head exceeds its artifact limit",
            ));
        }
        self.bytes.extend_from_slice(bytes);
        Ok(bytes.len())
    }

    fn flush(&mut self) -> std::io::Result<()> {
        Ok(())
    }
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct HeadDocument {
    schema: String,
    cell_id: String,
    encoder_digest: String,
    tokenizer_digest: String,
    normalizer_digest: String,
    quantization_digest: String,
    preprocessing_digest: String,
    adapter_digest: String,
    modality: Modality,
    attention: Attention,
    query_q24: Vec<i64>,
    key_q24: Vec<i64>,
    value_q24: Vec<i64>,
    local_q24: Vec<i64>,
    bias_q24: i64,
}

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
enum Modality {
    Text,
    Image,
    Audio,
    Video,
    Multimodal,
}

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
enum Attention {
    Causal,
    Bidirectional,
}

#[cfg(test)]
#[path = "sequence_reader_artifact_v1_tests.rs"]
mod tests;
