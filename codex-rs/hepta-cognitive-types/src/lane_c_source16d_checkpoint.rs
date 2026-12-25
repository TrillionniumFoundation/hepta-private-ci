//! Exact original Source16d checkpoint fields and validation; no Current conversion.

use super::*;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CompactCheckpointV1 {
    pub checkpoint_id: StableId,
    pub generation: Generation,
    pub source_snapshot: CognitiveSnapshotKeyV1,
    pub source_memory_snapshot_digest: Digest32,
    pub support_manifest_digest: Digest32,
    pub algorithm_digest: Digest32,
    pub payload_digest: Digest32,
    pub omitted_information_digest: Digest32,
    pub tombstone_cutoff: u64,
    pub predecessor_digest: Option<Digest32>,
    pub compatibility_digest: Digest32,
    pub checkpoint_digest: Digest32,
    pub authority: AuthorityPosture,
}

impl CompactCheckpointV1 {
    pub fn validate(&self) -> Result<(), LaneCContractError> {
        self.source_snapshot.validate()?;
        for (name, digest) in [
            (
                "compact_source_memory_snapshot",
                self.source_memory_snapshot_digest,
            ),
            ("compact_support_manifest", self.support_manifest_digest),
            ("compact_algorithm", self.algorithm_digest),
            ("compact_payload", self.payload_digest),
            (
                "compact_omitted_information",
                self.omitted_information_digest,
            ),
            ("compact_compatibility", self.compatibility_digest),
        ] {
            ensure_digest(name, digest)?;
        }
        match (self.generation.get(), self.predecessor_digest) {
            (1, None) => {}
            (1, Some(_)) | (_, None) => {
                return Err(LaneCContractError::InvalidState(
                    "compact_predecessor_generation",
                ));
            }
            (_, Some(digest)) => ensure_digest("compact_predecessor", digest)?,
        }
        if self.checkpoint_digest != self.compute_checkpoint_digest() {
            return Err(LaneCContractError::DigestMismatch("compact_checkpoint"));
        }
        ensure_deny_all(self.authority)
    }

    #[must_use]
    pub fn compute_checkpoint_digest(&self) -> Digest32 {
        let mut bytes = Vec::new();
        bytes.extend_from_slice(COMPACT_CHECKPOINT_DOMAIN);
        push_id(&mut bytes, &self.checkpoint_id);
        push_generation(&mut bytes, self.generation);
        push_digest(&mut bytes, self.source_snapshot.vector_digest);
        push_digest(&mut bytes, self.source_memory_snapshot_digest);
        push_digest(&mut bytes, self.support_manifest_digest);
        push_digest(&mut bytes, self.algorithm_digest);
        push_digest(&mut bytes, self.payload_digest);
        push_digest(&mut bytes, self.omitted_information_digest);
        push_u64(&mut bytes, self.tombstone_cutoff);
        match self.predecessor_digest {
            Some(value) => {
                bytes.push(1);
                push_digest(&mut bytes, value);
            }
            None => bytes.push(0),
        }
        push_digest(&mut bytes, self.compatibility_digest);
        Digest32::of_bytes(&bytes)
    }
}

#[cfg(test)]
#[path = "lane_c_source16d_checkpoint_tests.rs"]
mod tests;
