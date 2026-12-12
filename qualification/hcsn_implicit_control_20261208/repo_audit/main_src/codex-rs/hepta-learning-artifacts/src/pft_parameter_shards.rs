//! Verify complete owner parameter shards before publishing their small manifest.
//!
//! Readers must already be authorized. This module opens no path, stores no
//! shard, and grants no activation authority. Callers retain the exact immutable
//! assets and reverify them on loading. Byte identity is not tensor semantics or
//! a proof of the boundary solver's mathematical claims.

use std::io;
use std::io::Read;

use codex_hepta_types::Digest32;

use crate::LearningArtifactPublishRequestV1;
use crate::PftBoundaryBindingV1;
use crate::PftBoundaryCandidateErrorV1;
use crate::PftBoundaryEvidenceV1;
use crate::PreparedPftBoundaryPublicationV1;
use crate::prepare_pft_boundary_publication_v1;

const MAGIC: &[u8] = b"hepta.pft.parameter-shards.v1\0";
const HEADER_BYTES: usize = 3 * 32 + 3 * 8;
const ENTRY_BYTES: usize = 4 * 8 + 2 * 32;
const MAX_SHARD_BYTES: u64 = 64 * 1024 * 1024;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum PftParameterEncodingV1 {
    Float32LittleEndian,
    Float64LittleEndian,
}

impl PftParameterEncodingV1 {
    const fn tag(self) -> u64 {
        match self {
            Self::Float32LittleEndian => 1,
            Self::Float64LittleEndian => 2,
        }
    }

    const fn width(self) -> u64 {
        match self {
            Self::Float32LittleEndian => 4,
            Self::Float64LittleEndian => 8,
        }
    }
}

/// Expected ownership, tensor order/shapes and encoding retained before dispatch.
/// The layout digest must bind the model-specific named parameter layout.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PftParameterShardSpecV1 {
    pub owner: u32,
    pub parameters: u64,
    pub encoding: PftParameterEncodingV1,
    pub layout_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PftParameterShardV1 {
    pub spec: PftParameterShardSpecV1,
    pub bytes_digest: Digest32,
}

pub struct PftParameterShardReaderV1<'a> {
    pub owner: u32,
    pub reader: &'a mut dyn Read,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum PftParameterShardErrorV1 {
    InvalidManifest,
    BindingMismatch,
    LayoutMismatch,
    ReaderCoverage,
    PayloadMismatch,
    ReadFailed(io::ErrorKind),
    MissingShardLineage,
    Boundary(PftBoundaryCandidateErrorV1),
}

impl std::fmt::Display for PftParameterShardErrorV1 {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(formatter, "PFT parameter shards rejected: {self:?}")
    }
}

impl std::error::Error for PftParameterShardErrorV1 {}

/// All complete byte streams matched their admitted layout and manifest digest.
/// This value attests to the reads performed, not future external availability.
#[derive(Clone, Debug)]
pub struct VerifiedPftParameterShardsV1 {
    binding: PftBoundaryBindingV1,
    manifest_digest: Digest32,
    shards: Vec<PftParameterShardV1>,
}

impl VerifiedPftParameterShardsV1 {
    pub(crate) fn binding(&self) -> &PftBoundaryBindingV1 {
        &self.binding
    }

    pub fn manifest_digest(&self) -> Digest32 {
        self.manifest_digest
    }

    pub fn shards(&self) -> &[PftParameterShardV1] {
        &self.shards
    }
}

pub(crate) fn is_pft_parameter_shards_v1(bytes: &[u8]) -> bool {
    bytes.starts_with(MAGIC)
}

fn check_shards(
    expected: &PftBoundaryBindingV1,
    shards: &[PftParameterShardV1],
) -> Result<(), PftParameterShardErrorV1> {
    if !(2..=16).contains(&expected.logical_owners)
        || shards.len() != expected.logical_owners as usize
        || expected.trainable_parameters == 0
        || [
            expected.base_checkpoint_digest,
            expected.graph_digest,
            expected.variable_layout_digest,
        ]
        .iter()
        .any(|digest| digest.is_zero())
    {
        return Err(PftParameterShardErrorV1::BindingMismatch);
    }
    let mut total = 0_u64;
    for (owner, shard) in shards.iter().enumerate() {
        let bytes = shard
            .spec
            .parameters
            .checked_mul(shard.spec.encoding.width())
            .ok_or(PftParameterShardErrorV1::InvalidManifest)?;
        if shard.spec.owner as usize != owner
            || bytes == 0
            || bytes > MAX_SHARD_BYTES
            || shard.spec.layout_digest.is_zero()
            || shard.bytes_digest.is_zero()
        {
            return Err(PftParameterShardErrorV1::InvalidManifest);
        }
        total = total
            .checked_add(shard.spec.parameters)
            .ok_or(PftParameterShardErrorV1::InvalidManifest)?;
    }
    if total != expected.trainable_parameters {
        return Err(PftParameterShardErrorV1::BindingMismatch);
    }
    Ok(())
}

pub fn encode_pft_parameter_shards_v1(
    expected: &PftBoundaryBindingV1,
    shards: &[PftParameterShardV1],
) -> Result<Vec<u8>, PftParameterShardErrorV1> {
    check_shards(expected, shards)?;
    let mut bytes = MAGIC.to_vec();
    for digest in [
        expected.base_checkpoint_digest,
        expected.graph_digest,
        expected.variable_layout_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    for count in [
        expected.target_generation.get(),
        u64::from(expected.logical_owners),
        expected.trainable_parameters,
    ] {
        bytes.extend_from_slice(&count.to_be_bytes());
    }
    for shard in shards {
        for value in [
            u64::from(shard.spec.owner),
            shard.spec.parameters,
            shard.spec.parameters * shard.spec.encoding.width(),
            shard.spec.encoding.tag(),
        ] {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        bytes.extend_from_slice(shard.spec.layout_digest.as_array());
        bytes.extend_from_slice(shard.bytes_digest.as_array());
    }
    Ok(bytes)
}

struct Decoder<'a> {
    bytes: &'a [u8],
    offset: usize,
}

impl Decoder<'_> {
    fn read<const N: usize>(&mut self) -> Result<[u8; N], PftParameterShardErrorV1> {
        let end = self
            .offset
            .checked_add(N)
            .ok_or(PftParameterShardErrorV1::InvalidManifest)?;
        let bytes = self
            .bytes
            .get(self.offset..end)
            .ok_or(PftParameterShardErrorV1::InvalidManifest)?;
        self.offset = end;
        bytes
            .try_into()
            .map_err(|_| PftParameterShardErrorV1::InvalidManifest)
    }

    fn count(&mut self) -> Result<u64, PftParameterShardErrorV1> {
        self.read().map(u64::from_be_bytes)
    }

    fn digest(&mut self) -> Result<Digest32, PftParameterShardErrorV1> {
        self.read().map(Digest32::from_array)
    }
}

pub fn decode_pft_parameter_shards_v1(
    expected: &PftBoundaryBindingV1,
    admitted_layouts: &[PftParameterShardSpecV1],
    bytes: &[u8],
) -> Result<Vec<PftParameterShardV1>, PftParameterShardErrorV1> {
    if !(2..=16).contains(&expected.logical_owners)
        || bytes.len()
            != MAGIC.len() + HEADER_BYTES + expected.logical_owners as usize * ENTRY_BYTES
        || !bytes.starts_with(MAGIC)
    {
        return Err(PftParameterShardErrorV1::InvalidManifest);
    }
    let mut decoder = Decoder {
        bytes,
        offset: MAGIC.len(),
    };
    for digest in [
        expected.base_checkpoint_digest,
        expected.graph_digest,
        expected.variable_layout_digest,
    ] {
        if decoder.digest()? != digest {
            return Err(PftParameterShardErrorV1::BindingMismatch);
        }
    }
    for count in [
        expected.target_generation.get(),
        u64::from(expected.logical_owners),
        expected.trainable_parameters,
    ] {
        if decoder.count()? != count {
            return Err(PftParameterShardErrorV1::BindingMismatch);
        }
    }
    let mut shards = Vec::with_capacity(expected.logical_owners as usize);
    for _ in 0..expected.logical_owners {
        let owner = u32::try_from(decoder.count()?)
            .map_err(|_| PftParameterShardErrorV1::InvalidManifest)?;
        let parameters = decoder.count()?;
        let encoded_bytes = decoder.count()?;
        let encoding = match decoder.count()? {
            1 => PftParameterEncodingV1::Float32LittleEndian,
            2 => PftParameterEncodingV1::Float64LittleEndian,
            _ => return Err(PftParameterShardErrorV1::InvalidManifest),
        };
        if parameters.checked_mul(encoding.width()) != Some(encoded_bytes) {
            return Err(PftParameterShardErrorV1::InvalidManifest);
        }
        shards.push(PftParameterShardV1 {
            spec: PftParameterShardSpecV1 {
                owner,
                parameters,
                encoding,
                layout_digest: decoder.digest()?,
            },
            bytes_digest: decoder.digest()?,
        });
    }
    check_shards(expected, &shards)?;
    if shards
        .iter()
        .map(|shard| &shard.spec)
        .ne(admitted_layouts.iter())
    {
        return Err(PftParameterShardErrorV1::LayoutMismatch);
    }
    Ok(shards)
}

struct CountedReader<'a> {
    reader: &'a mut dyn Read,
    count: u64,
}

impl Read for CountedReader<'_> {
    fn read(&mut self, buffer: &mut [u8]) -> io::Result<usize> {
        let count = self.reader.read(buffer)?;
        self.count += count as u64;
        Ok(count)
    }
}

pub fn verify_pft_parameter_shards_v1(
    expected: &PftBoundaryBindingV1,
    admitted_layouts: &[PftParameterShardSpecV1],
    manifest_bytes: &[u8],
    readers: &mut [PftParameterShardReaderV1<'_>],
) -> Result<VerifiedPftParameterShardsV1, PftParameterShardErrorV1> {
    let shards = decode_pft_parameter_shards_v1(expected, admitted_layouts, manifest_bytes)?;
    if readers.len() != shards.len()
        || readers
            .iter()
            .enumerate()
            .any(|(owner, reader)| reader.owner as usize != owner)
    {
        return Err(PftParameterShardErrorV1::ReaderCoverage);
    }
    for (shard, source) in shards.iter().zip(readers.iter_mut()) {
        let size = shard.spec.parameters * shard.spec.encoding.width();
        let mut counted = CountedReader {
            reader: &mut *source.reader,
            count: 0,
        };
        let observed = Digest32::of_reader(&mut counted, size)
            .map_err(|error| PftParameterShardErrorV1::ReadFailed(error.kind()))?;
        if counted.count != size || observed != shard.bytes_digest {
            return Err(PftParameterShardErrorV1::PayloadMismatch);
        }
    }
    Ok(VerifiedPftParameterShardsV1 {
        binding: expected.clone(),
        manifest_digest: Digest32::of_bytes(manifest_bytes),
        shards,
    })
}

pub fn prepare_pft_sharded_boundary_publication_v1(
    verified: &VerifiedPftParameterShardsV1,
    handoff: &[u8],
    evidence: PftBoundaryEvidenceV1<'_>,
    request: LearningArtifactPublishRequestV1,
) -> Result<PreparedPftBoundaryPublicationV1, PftParameterShardErrorV1> {
    if Digest32::of_bytes(&request.payload) != verified.manifest_digest {
        return Err(PftParameterShardErrorV1::PayloadMismatch);
    }
    let lineage = &request
        .admission
        .validated_manifest
        .manifest
        .lineage_digests;
    if verified.shards.iter().any(|shard| {
        !lineage.contains(&shard.bytes_digest) || !lineage.contains(&shard.spec.layout_digest)
    }) {
        return Err(PftParameterShardErrorV1::MissingShardLineage);
    }
    prepare_pft_boundary_publication_v1(&verified.binding, handoff, evidence, request)
        .map_err(PftParameterShardErrorV1::Boundary)
}

#[cfg(test)]
#[path = "pft_parameter_shards_tests.rs"]
mod tests;
