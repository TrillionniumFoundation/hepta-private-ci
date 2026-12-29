//! Bounded reader for pinned, already-produced CLIP image/text feature captures.
//! Digests bind bytes; this reader does not attest encoder execution or sampling.

use crate::TaskFeatureIdentityV1;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::de::SeqAccess;
use serde::de::Visitor;
use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::error::Error;
use std::fmt;
use std::marker::PhantomData;

pub const TASK_FEATURE_CAPTURE_MAX_BYTES_V1: usize = 512_000;
pub const TASK_FEATURE_CAPTURE_WIDTH_V1: usize = 2049;
const ROWS: usize = 8;
const LAYOUT: &str = "concat-text-image-product-absolute-difference-cosine-v1";
const PROMPTS: [&str; 2] = ["a photo of a cat.", "a photo of a dog."];

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum TaskFeatureCaptureSplitV1 {
    Training,
    Validation,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum TaskFeatureCaptureErrorV1 {
    Bounds,
    Digest,
    Json,
    Contract,
    Identity,
    Source,
    Group,
    Feature,
    Archive,
}
impl fmt::Display for TaskFeatureCaptureErrorV1 {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(out, "{self:?}")
    }
}
impl Error for TaskFeatureCaptureErrorV1 {}

/// No mutable fields or Clone: consumers retain the original capture identity.
#[derive(Debug)]
pub struct TaskFeatureCaptureRowV1 {
    sample_id: String,
    source_digest: Digest32,
    image_group: Digest32,
    source_record_index: u32,
    image_class: u8,
    prompt_index: u8,
    target_class: u16,
    feature_words: Vec<f32>,
}
impl TaskFeatureCaptureRowV1 {
    pub fn sample_id(&self) -> &str {
        &self.sample_id
    }
    pub fn source_digest(&self) -> Digest32 {
        self.source_digest
    }
    pub fn image_group(&self) -> Digest32 {
        self.image_group
    }
    pub fn source_record_index(&self) -> u32 {
        self.source_record_index
    }
    pub fn image_class(&self) -> u8 {
        self.image_class
    }
    pub fn prompt_index(&self) -> u8 {
        self.prompt_index
    }
    pub fn target_class(&self) -> u16 {
        self.target_class
    }
    pub fn feature_words(&self) -> &[f32] {
        &self.feature_words
    }
    pub fn into_feature_words(self) -> Vec<f32> {
        self.feature_words
    }
}

/// Immutable parser output; whole JSON identity also binds labels and ordering.
#[derive(Debug)]
pub struct TaskFeatureCaptureV1 {
    split: TaskFeatureCaptureSplitV1,
    json_digest: Digest32,
    archive_digest: Digest32,
    recipe_digest: Digest32,
    batch_digest: Digest32,
    source_archive_digest: Digest32,
    identity: TaskFeatureIdentityV1,
    rows: Vec<TaskFeatureCaptureRowV1>,
}
impl TaskFeatureCaptureV1 {
    /// Caller prepays parsing/copies before entry. There is no forward here.
    pub fn from_json(bytes: &[u8], expected: Digest32) -> Result<Self, TaskFeatureCaptureErrorV1> {
        use TaskFeatureCaptureErrorV1 as Failure;
        if bytes.is_empty() || bytes.len() > TASK_FEATURE_CAPTURE_MAX_BYTES_V1 {
            return Err(Failure::Bounds);
        }
        if expected.is_zero() || Digest32::of_bytes(bytes) != expected {
            return Err(Failure::Digest);
        }
        let input: CaptureWire = serde_json::from_slice(bytes).map_err(|_| Failure::Json)?;
        let split = match input.split.as_str() {
            "training" if input.source_batch_name == "data_batch_1" => {
                TaskFeatureCaptureSplitV1::Training
            }
            "validation" if input.source_batch_name == "data_batch_2" => {
                TaskFeatureCaptureSplitV1::Validation
            }
            _ => return Err(Failure::Contract),
        };
        if input.schema != "hepta.native-task-loss.features.v1"
            || input.task_id != "cat-dog-image-text-match-v1"
            || input.feature_layout != LAYOUT
            || input.encoder_dimension != 512
            || input.feature_width != TASK_FEATURE_CAPTURE_WIDTH_V1
            || input.task_count != 2
            || input.prompts.0.len() != 2
            || input.prompts.0.iter().map(String::as_str).ne(PROMPTS)
            || input.rows.0.len() != ROWS
        {
            return Err(Failure::Contract);
        }
        validate_identity(&input.feature_identity)?;
        let archive = parse_digest(&input.feature_archive_digest)?;
        let recipe_digest = parse_digest(&input.producer_recipe_sha256)?;
        let batch_digest = parse_digest(&input.source_batch_sha256)?;
        let source_archive_digest = parse_digest(&input.source_archive_sha256)?;
        let mut packed = Vec::with_capacity(ROWS * TASK_FEATURE_CAPTURE_WIDTH_V1 * 4);
        let mut samples = BTreeSet::new();
        let mut sources = BTreeSet::new();
        let mut groups = BTreeMap::<Digest32, (u32, u8, u8)>::new();
        let mut previous = None;
        let mut rows = Vec::with_capacity(ROWS);
        for row in input.rows.0 {
            if !valid_name(&row.sample_id) || !samples.insert(row.sample_id.clone()) {
                return Err(Failure::Source);
            }
            let source = parse_digest(&row.source_digest)?;
            let group = parse_digest(&row.image_group_sha256)?;
            if !sources.insert(source) || parse_digest(&row.feature_archive_digest)? != archive {
                return Err(Failure::Source);
            }
            if !matches!(row.image_class, 3 | 5)
                || row.prompt_index > 1
                || row.present_mask != 3
                || row.target_class
                    != u16::from(row.image_class == [3, 5][usize::from(row.prompt_index)])
            {
                return Err(Failure::Contract);
            }
            let order = (row.source_record_index, row.prompt_index);
            if previous.is_some_and(|prior| prior >= order) {
                return Err(Failure::Group);
            }
            previous = Some(order);
            let entry =
                groups
                    .entry(group)
                    .or_insert((row.source_record_index, row.image_class, 0));
            if entry.0 != row.source_record_index
                || entry.1 != row.image_class
                || entry.2 & (1 << row.prompt_index) != 0
            {
                return Err(Failure::Group);
            }
            entry.2 |= 1 << row.prompt_index;
            if row.feature_words_bits.0.len() != TASK_FEATURE_CAPTURE_WIDTH_V1 {
                return Err(Failure::Feature);
            }
            let mut words = Vec::with_capacity(TASK_FEATURE_CAPTURE_WIDTH_V1);
            for bits in row.feature_words_bits.0 {
                let word = f32::from_bits(bits);
                if !word.is_finite() {
                    return Err(Failure::Feature);
                }
                packed.extend_from_slice(&bits.to_le_bytes());
                words.push(word);
            }
            rows.push(TaskFeatureCaptureRowV1 {
                sample_id: row.sample_id,
                source_digest: source,
                image_group: group,
                source_record_index: row.source_record_index,
                image_class: row.image_class,
                prompt_index: row.prompt_index,
                target_class: row.target_class,
                feature_words: words,
            });
        }
        if groups.len() != 4
            || groups.values().any(|value| value.2 != 3)
            || groups.values().filter(|value| value.1 == 3).count() != 2
            || groups.values().filter(|value| value.1 == 5).count() != 2
        {
            return Err(Failure::Group);
        }
        if Digest32::of_bytes(&packed) != archive {
            return Err(Failure::Archive);
        }
        Ok(Self {
            split,
            json_digest: expected,
            archive_digest: archive,
            recipe_digest,
            batch_digest,
            source_archive_digest,
            identity: input.feature_identity,
            rows,
        })
    }
    pub fn split(&self) -> TaskFeatureCaptureSplitV1 {
        self.split
    }
    pub fn json_digest(&self) -> Digest32 {
        self.json_digest
    }
    pub fn archive_digest(&self) -> Digest32 {
        self.archive_digest
    }
    pub fn recipe_digest(&self) -> Digest32 {
        self.recipe_digest
    }
    pub fn batch_digest(&self) -> Digest32 {
        self.batch_digest
    }
    pub fn source_archive_digest(&self) -> Digest32 {
        self.source_archive_digest
    }
    pub fn feature_identity(&self) -> &TaskFeatureIdentityV1 {
        &self.identity
    }
    pub fn rows(&self) -> &[TaskFeatureCaptureRowV1] {
        &self.rows
    }
    pub fn into_rows(self) -> Vec<TaskFeatureCaptureRowV1> {
        self.rows
    }
}

fn valid_name(text: &str) -> bool {
    !text.is_empty()
        && text.len() <= 128
        && text
            .bytes()
            .all(|value| value.is_ascii_alphanumeric() || b"_.:-".contains(&value))
}
fn parse_digest(text: &str) -> Result<Digest32, TaskFeatureCaptureErrorV1> {
    let value: Digest32 = text
        .parse()
        .map_err(|_| TaskFeatureCaptureErrorV1::Identity)?;
    if text.len() != 64
        || text
            .bytes()
            .any(|b| !b.is_ascii_digit() && !(b'a'..=b'f').contains(&b))
        || value.is_zero()
    {
        return Err(TaskFeatureCaptureErrorV1::Identity);
    }
    Ok(value)
}
fn validate_identity(value: &TaskFeatureIdentityV1) -> Result<(), TaskFeatureCaptureErrorV1> {
    parse_digest(&value.encoder_sha256)?;
    parse_digest(&value.preprocess_sha256)?;
    if value.checkpoint_revision.len() != 40
        || value
            .checkpoint_revision
            .bytes()
            .any(|b| !b.is_ascii_digit() && !(b'a'..=b'f').contains(&b))
        || value.generation == 0
        || value.generation > 9_007_199_254_740_991
        || value.revocation_epoch > 9_007_199_254_740_991
        || !valid_name(&value.scope_id)
        || !valid_name(&value.purpose)
    {
        return Err(TaskFeatureCaptureErrorV1::Identity);
    }
    Ok(())
}

struct LimitedVec<T, const N: usize>(Vec<T>);
impl<'de, T: Deserialize<'de>, const N: usize> Deserialize<'de> for LimitedVec<T, N> {
    fn deserialize<D: serde::Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        struct LimitVisitor<T, const N: usize>(PhantomData<T>);
        impl<'de, T: Deserialize<'de>, const N: usize> Visitor<'de> for LimitVisitor<T, N> {
            type Value = LimitedVec<T, N>;
            fn expecting(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
                write!(out, "an array with at most {N} elements")
            }
            fn visit_seq<A: SeqAccess<'de>>(
                self,
                mut sequence: A,
            ) -> Result<Self::Value, A::Error> {
                let mut values = Vec::with_capacity(N);
                while let Some(value) = sequence.next_element()? {
                    if values.len() == N {
                        return Err(serde::de::Error::custom("bounded capture array exceeded"));
                    }
                    values.push(value);
                }
                Ok(LimitedVec(values))
            }
        }
        deserializer.deserialize_seq(LimitVisitor::<T, N>(PhantomData))
    }
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct CaptureWire {
    schema: String,
    split: String,
    task_id: String,
    feature_identity: TaskFeatureIdentityV1,
    feature_layout: String,
    encoder_dimension: usize,
    feature_width: usize,
    task_count: usize,
    source_batch_name: String,
    source_batch_sha256: String,
    source_archive_sha256: String,
    producer_recipe_sha256: String,
    feature_archive_digest: String,
    prompts: LimitedVec<String, 2>,
    rows: LimitedVec<RowWire, ROWS>,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct RowWire {
    sample_id: String,
    source_digest: String,
    image_group_sha256: String,
    feature_archive_digest: String,
    source_record_index: u32,
    image_class: u8,
    prompt_index: u8,
    target_class: u16,
    present_mask: u8,
    feature_words_bits: LimitedVec<u32, TASK_FEATURE_CAPTURE_WIDTH_V1>,
}

#[cfg(test)]
#[path = "task_feature_capture_tests.rs"]
mod tests;
