//! Strict, bounded decoding of the existing compatibility-bundle digest preimage.

use std::error::Error;
use std::fmt;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::CellBundleComponentsV1;
use crate::CellBundleError;
use crate::CellCompatibilityBundleV1;
use crate::CellTrainingLineageV1;
use crate::cell_bundle::CELL_COMPATIBILITY_BUNDLE_DOMAIN_V1;

const MAX_ID_BYTES: usize = 128;
const REQUIRED_COMPONENTS: usize = 11;
const MAX_BYTES: usize = CELL_COMPATIBILITY_BUNDLE_DOMAIN_V1.len()
    + 4
    + MAX_ID_BYTES
    + 8
    + REQUIRED_COMPONENTS * 32
    + 3 * 33
    + 4 * 32;

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellBundleDecodeErrorV1 {
    SizeLimit,
    DigestMismatch,
    UnsupportedVersion,
    Truncated,
    InvalidIdentity,
    InvalidGeneration,
    InvalidOptionTag,
    NonCanonical,
    Bundle(CellBundleError),
}

impl fmt::Display for CellBundleDecodeErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl Error for CellBundleDecodeErrorV1 {}

/// Decode exact V1 bytes pinned by their caller-held content digest.
///
/// The extent and every field are bounded before allocating the StableId.
/// Original component/lineage checks and exact re-encoding reject alternate
/// representations. Publication, source currentness and selection remain with
/// their original owners; this parser authenticates none of those facts.
pub fn decode_cell_compatibility_bundle_canonical_v1(
    bytes: &[u8],
    expected_digest: Digest32,
) -> Result<CellCompatibilityBundleV1, CellBundleDecodeErrorV1> {
    use CellBundleDecodeErrorV1 as E;
    if bytes.len() > MAX_BYTES {
        return Err(E::SizeLimit);
    }
    if expected_digest.is_zero() || Digest32::of_bytes(bytes) != expected_digest {
        return Err(E::DigestMismatch);
    }
    let mut reader = Reader(bytes);
    if reader.take(CELL_COMPATIBILITY_BUNDLE_DOMAIN_V1.len())?
        != CELL_COMPATIBILITY_BUNDLE_DOMAIN_V1
    {
        return Err(E::UnsupportedVersion);
    }
    let length = u32::from_be_bytes(
        reader
            .take(/*count*/ 4)?
            .try_into()
            .map_err(|_| E::Truncated)?,
    );
    let length = usize::try_from(length).map_err(|_| E::InvalidIdentity)?;
    if !(1..=MAX_ID_BYTES).contains(&length) {
        return Err(E::InvalidIdentity);
    }
    let identity = reader.take(length)?;
    let generation = Generation::new(u64::from_be_bytes(
        reader
            .take(/*count*/ 8)?
            .try_into()
            .map_err(|_| E::Truncated)?,
    ))
    .map_err(|_| E::InvalidGeneration)?;
    let mut required = [Digest32::ZERO; REQUIRED_COMPONENTS];
    for value in &mut required {
        *value = reader.digest()?;
    }
    let organ_adapter = reader.optional_digest()?;
    let cell_adapter = reader.optional_digest()?;
    let rollback_predecessor = reader.optional_digest()?;
    let training_lineage = match rollback_predecessor {
        Some(_) => Some(CellTrainingLineageV1 {
            source_bundle: reader.digest()?,
            dataset: reader.digest()?,
            update_rule: reader.digest()?,
            evaluation_profile: reader.digest()?,
        }),
        None => None,
    };
    if !reader.0.is_empty() {
        return Err(E::NonCanonical);
    }
    let artifact_id = StableId::new(std::str::from_utf8(identity).map_err(|_| E::InvalidIdentity)?)
        .map_err(|_| E::InvalidIdentity)?;
    let bundle = CellCompatibilityBundleV1 {
        artifact_id,
        generation,
        components: CellBundleComponentsV1 {
            base: required[0],
            heads: required[1],
            composition: required[2],
            encoder: required[3],
            tokenizer: required[4],
            normalizer: required[5],
            calibration: required[6],
            numeric_profile: required[7],
            output_schema: required[8],
            state_schema: required[9],
            state_semantics: required[10],
            organ_adapter,
            cell_adapter,
        },
        training_lineage,
        rollback_predecessor,
    };
    if bundle.canonical_bytes().map_err(E::Bundle)? != bytes {
        return Err(E::NonCanonical);
    }
    Ok(bundle)
}

struct Reader<'a>(&'a [u8]);

impl<'a> Reader<'a> {
    fn take(&mut self, count: usize) -> Result<&'a [u8], CellBundleDecodeErrorV1> {
        if count > self.0.len() {
            return Err(CellBundleDecodeErrorV1::Truncated);
        }
        let (head, rest) = self.0.split_at(count);
        self.0 = rest;
        Ok(head)
    }

    fn digest(&mut self) -> Result<Digest32, CellBundleDecodeErrorV1> {
        Ok(Digest32::from_array(
            self.take(/*count*/ 32)?
                .try_into()
                .map_err(|_| CellBundleDecodeErrorV1::Truncated)?,
        ))
    }

    fn optional_digest(&mut self) -> Result<Option<Digest32>, CellBundleDecodeErrorV1> {
        match self.take(/*count*/ 1)?[0] {
            0 => Ok(None),
            1 => Ok(Some(self.digest()?)),
            2..=u8::MAX => Err(CellBundleDecodeErrorV1::InvalidOptionTag),
        }
    }
}

#[cfg(test)]
#[path = "cell_bundle_codec_tests.rs"]
mod tests;
