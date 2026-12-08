//! Deterministic full-byte payload for the existing immutable Artifact owner.

use codex_hepta_types::Digest32;

use crate::CellCapsuleArtifactErrorV1 as E;
use crate::CellCapsuleCheckpointV1;
use crate::CellCapsuleFilePinsV1;
use crate::CellCapsuleFilesV1;
use crate::CellRawArrayBundleV1;
use crate::MAX_CELL_RAW_ARRAY_BYTES_V1;

const MAGIC: &[u8; 8] = b"HPCAPS01";
const HEADER: usize = 8 + 6 * 8;
const LIMITS: [usize; 6] = [
    512 * 1024,
    MAX_CELL_RAW_ARRAY_BYTES_V1,
    4096,
    16 * 1024,
    512 * 1024,
    MAX_CELL_RAW_ARRAY_BYTES_V1,
];

impl CellCapsuleCheckpointV1 {
    /// Preserve the six complete original byte strings in a fixed, framed order.
    /// Signing/publishing this payload remains the existing Artifact owner's job.
    pub fn to_bytes(&self) -> Result<Vec<u8>, E> {
        let files = self.files();
        let (index, arrays) = self.arrays().encoded_parts();
        let parts: [&[u8]; 6] = [
            &files.contract,
            &files.arrays_npz,
            &files.manifest,
            &files.anchor,
            index,
            arrays,
        ];
        let total = parts
            .iter()
            .try_fold(HEADER, |size, part| size.checked_add(part.len()))
            .ok_or(E::ByteLimit)?;
        let mut output = Vec::with_capacity(total);
        output.extend_from_slice(MAGIC);
        for part in parts {
            let size = u64::try_from(part.len()).map_err(|_| E::ByteLimit)?;
            output.extend_from_slice(&size.to_be_bytes());
        }
        for part in parts {
            output.extend_from_slice(part);
        }
        Ok(output)
    }

    /// A verified owner can supply its independently read payload digest here.
    /// This parser checks integrity only; a caller-generated digest grants no use.
    pub fn from_bytes(bytes: &[u8], expected_digest: Digest32) -> Result<Self, E> {
        if bytes.len() < HEADER || &bytes[..8] != MAGIC {
            return Err(E::Encoding);
        }
        let mut lengths = [0_usize; 6];
        let mut total = HEADER;
        for (index, limit) in LIMITS.iter().enumerate() {
            let start = 8 + 8 * index;
            let raw = u64::from_be_bytes(
                bytes[start..start + 8]
                    .try_into()
                    .map_err(|_| E::Encoding)?,
            );
            let length = usize::try_from(raw).map_err(|_| E::ByteLimit)?;
            if length > *limit {
                return Err(E::ByteLimit);
            }
            total = total.checked_add(length).ok_or(E::ByteLimit)?;
            lengths[index] = length;
        }
        if total != bytes.len() {
            return Err(E::Encoding);
        }
        if expected_digest.is_zero() || Digest32::of_bytes(bytes) != expected_digest {
            return Err(E::Identity);
        }
        let mut cursor = HEADER;
        let mut parts = Vec::with_capacity(6);
        for length in lengths {
            parts.push(&bytes[cursor..cursor + length]);
            cursor += length;
        }
        let arrays = CellRawArrayBundleV1::from_parts(parts[4].to_vec(), parts[5].to_vec())
            .map_err(|_| E::IncompleteState)?;
        let pins = CellCapsuleFilePinsV1 {
            manifest: Digest32::of_bytes(parts[2]),
            anchor: Digest32::of_bytes(parts[3]),
        };
        Self::from_complete_files(
            CellCapsuleFilesV1 {
                contract: parts[0].to_vec(),
                arrays_npz: parts[1].to_vec(),
                manifest: parts[2].to_vec(),
                anchor: parts[3].to_vec(),
            },
            arrays,
            pins,
        )
    }
}
