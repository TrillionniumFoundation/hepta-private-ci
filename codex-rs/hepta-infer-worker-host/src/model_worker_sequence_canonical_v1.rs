//! Explicit artifact encoding of the existing V3 head digest preimage.
//! This format adds no source admission, selection or execution authority.

use super::FeatureModalityV3;
use super::MAX_WIDTH;
use super::SequenceAttentionPolicyV3;
use super::SequenceCellHeadV3;
use super::SequenceHeadBindingV3;
use super::SequenceHeadParametersV3;
use super::SequenceReadErrorV3;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

const DOMAIN: &[u8] = b"hepta.infer.sequence-cell-head.q24.v3\0";
const MAX_ID_BYTES: usize = 128;
const MAX_BYTES: usize = DOMAIN.len() + 4 + MAX_ID_BYTES + 6 * 32 + 2 + 8 + (4 * MAX_WIDTH + 1) * 8;

impl SequenceCellHeadV3 {
    /// Return exactly the bytes hashed by the existing V3 constructor. All
    /// integers are big-endian: u32 ID byte length, ID, six binding digests,
    /// modality/attention bytes, u64 width, query/key/value/local i64 Q24 arrays,
    /// then i64 Q24 bias. Arrays have the declared width and no length prefixes.
    /// The fixed domain includes its NUL; no wrapper, generation or coordinates
    /// are added. Feature identity/row order retain their existing owner.
    pub fn to_canonical_bytes_v1(&self) -> Vec<u8> {
        let mut bytes = DOMAIN.to_vec();
        let id = self.binding.cell_id.as_str().as_bytes();
        // StableId and the original constructor already bound these lengths.
        bytes.extend_from_slice(&(id.len() as u32).to_be_bytes());
        bytes.extend_from_slice(id);
        for digest in [
            self.binding.encoder_digest,
            self.binding.tokenizer_digest,
            self.binding.normalizer_digest,
            self.binding.quantization_digest,
            self.binding.preprocessing_digest,
            self.binding.adapter_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        bytes.push(self.binding.modality as u8);
        bytes.push(match self.binding.attention {
            SequenceAttentionPolicyV3::Causal => 1,
            SequenceAttentionPolicyV3::Bidirectional => 2,
        });
        bytes.extend_from_slice(&(self.width as u64).to_be_bytes());
        for values in [
            &self.parameters.query_q24,
            &self.parameters.key_q24,
            &self.parameters.value_q24,
            &self.parameters.local_q24,
        ] {
            for value in values {
                bytes.extend_from_slice(&value.to_be_bytes());
            }
        }
        bytes.extend_from_slice(&self.parameters.bias_q24.to_be_bytes());
        bytes
    }

    /// Decode only the explicit canonical format, before any numerical use.
    /// Bound total bytes, ID and width before allocating parameter arrays; the
    /// exact remainder excludes truncation and trailing data. Q24 bounds and
    /// binding validity remain those of the original constructor. The digest
    /// check also requires its original preimage contract, not a second model.
    pub fn from_canonical_bytes_v1(bytes: &[u8]) -> Result<Self, SequenceReadErrorV3> {
        if bytes.len() > MAX_BYTES {
            return Err(SequenceReadErrorV3::InvalidHead);
        }
        let mut input = Input {
            remaining: bytes
                .strip_prefix(DOMAIN)
                .ok_or(SequenceReadErrorV3::InvalidHead)?,
        };
        let id_len = u32::from_be_bytes(input.array()?) as usize;
        if !(1..=MAX_ID_BYTES).contains(&id_len) {
            return Err(SequenceReadErrorV3::InvalidHead);
        }
        let id = std::str::from_utf8(input.take(id_len)?)
            .map_err(|_| SequenceReadErrorV3::InvalidHead)?;
        let cell_id = StableId::new(id).map_err(|_| SequenceReadErrorV3::InvalidHead)?;
        let encoder_digest = Digest32::from_array(input.array()?);
        let tokenizer_digest = Digest32::from_array(input.array()?);
        let normalizer_digest = Digest32::from_array(input.array()?);
        let quantization_digest = Digest32::from_array(input.array()?);
        let preprocessing_digest = Digest32::from_array(input.array()?);
        let adapter_digest = Digest32::from_array(input.array()?);
        let modality = match input.array::<1>()? {
            [1] => FeatureModalityV3::Text,
            [2] => FeatureModalityV3::Image,
            [3] => FeatureModalityV3::Audio,
            [4] => FeatureModalityV3::Video,
            [5] => FeatureModalityV3::Multimodal,
            _ => return Err(SequenceReadErrorV3::InvalidHead),
        };
        let attention = match input.array::<1>()? {
            [1] => SequenceAttentionPolicyV3::Causal,
            [2] => SequenceAttentionPolicyV3::Bidirectional,
            _ => return Err(SequenceReadErrorV3::InvalidHead),
        };
        let width = u64::from_be_bytes(input.array()?);
        if !(1..=MAX_WIDTH as u64).contains(&width) {
            return Err(SequenceReadErrorV3::InvalidHead);
        }
        let width = width as usize;
        if input.remaining.len() != (4 * width + 1) * 8 {
            return Err(SequenceReadErrorV3::InvalidHead);
        }
        let head = Self::new(
            SequenceHeadBindingV3 {
                cell_id,
                encoder_digest,
                tokenizer_digest,
                normalizer_digest,
                quantization_digest,
                preprocessing_digest,
                adapter_digest,
                modality,
                attention,
            },
            SequenceHeadParametersV3 {
                query_q24: input.vector(width)?,
                key_q24: input.vector(width)?,
                value_q24: input.vector(width)?,
                local_q24: input.vector(width)?,
                bias_q24: i64::from_be_bytes(input.array()?),
            },
        )?;
        if head.digest() != Digest32::of_bytes(bytes) {
            return Err(SequenceReadErrorV3::InvalidHead);
        }
        Ok(head)
    }
}

struct Input<'a> {
    remaining: &'a [u8],
}

impl<'a> Input<'a> {
    fn take(&mut self, length: usize) -> Result<&'a [u8], SequenceReadErrorV3> {
        let (value, remaining) = self
            .remaining
            .split_at_checked(length)
            .ok_or(SequenceReadErrorV3::InvalidHead)?;
        self.remaining = remaining;
        Ok(value)
    }

    fn array<const N: usize>(&mut self) -> Result<[u8; N], SequenceReadErrorV3> {
        self.take(N)?
            .try_into()
            .map_err(|_| SequenceReadErrorV3::InvalidHead)
    }

    fn vector(&mut self, width: usize) -> Result<Vec<i64>, SequenceReadErrorV3> {
        (0..width)
            .map(|_| self.array().map(i64::from_be_bytes))
            .collect()
    }
}
