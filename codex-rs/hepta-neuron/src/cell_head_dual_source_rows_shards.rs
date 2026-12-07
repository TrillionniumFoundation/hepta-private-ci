//! Bounded descriptive transport. Only an external live owner supplies authority.

use super::*;

const SHARD_PROFILE: &str = "hepta.cell.dual-action-only.source-rows.memory-shard.v1";
const MAX_DOCUMENT: usize = 64 * 1024;
const MAX_PARTS: usize = 16;

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Shard<S> {
    profile: String,
    payload_digest: Hash,
    payload_bytes: usize,
    part_index: usize,
    part_count: usize,
    fragment: S,
}

/// Canonically reconstructed row descriptions, never a live source or batch.
/// The caller must retain every original grant and compare against actual rows.
pub struct DecodedCellHeadDualSourceRowsV1 {
    payload: Payload,
    digest: Digest32,
}

impl CellHeadDualSourceRowsViewV1 {
    /// Partition a complete independent payload before Memory/grant creation.
    /// Every final JSON document, including headers and escapes, is <=64 KiB.
    /// The greedy encoder refuses payloads needing more than 16 documents.
    pub fn to_memory_shards(&self, maximum_payload_bytes: usize) -> Result<Vec<String>, E> {
        let bytes = self.to_payload_bytes(maximum_payload_bytes)?;
        let digest = Digest32::of_bytes(&bytes);
        let text = std::str::from_utf8(&bytes).map_err(|_| E::InvalidInput)?;
        let mut fragments = Vec::new();
        let mut offset = 0;
        while offset < text.len() {
            if fragments.len() == MAX_PARTS {
                return Err(E::CapacityExceeded);
            }
            let mut low = offset + 1;
            let mut high = (offset + MAX_DOCUMENT).min(text.len());
            let mut accepted = offset;
            while low <= high {
                let midpoint = low + (high - low) / 2;
                let mut end = midpoint;
                while end > offset && !text.is_char_boundary(end) {
                    end -= 1;
                }
                let shard = Shard {
                    profile: SHARD_PROFILE.into(),
                    payload_digest: digest.into_array(),
                    payload_bytes: bytes.len(),
                    part_index: fragments.len(),
                    part_count: MAX_PARTS,
                    fragment: &text[offset..end],
                };
                match super::encode(&shard, MAX_DOCUMENT) {
                    Ok(_) => {
                        accepted = accepted.max(end);
                        low = midpoint + 1;
                    }
                    Err(E::CapacityExceeded) => {
                        high = midpoint - 1;
                    }
                    Err(error) => return Err(error),
                }
            }
            if accepted == offset {
                return Err(E::CapacityExceeded);
            }
            fragments.push(&text[offset..accepted]);
            offset = accepted;
        }
        fragments
            .iter()
            .enumerate()
            .map(|(index, fragment)| {
                let shard = Shard {
                    profile: SHARD_PROFILE.into(),
                    payload_digest: digest.into_array(),
                    payload_bytes: bytes.len(),
                    part_index: index,
                    part_count: fragments.len(),
                    fragment,
                };
                let document = super::encode(&shard, MAX_DOCUMENT)?;
                String::from_utf8(document).map_err(|_| E::InvalidInput)
            })
            .collect()
    }
}

impl DecodedCellHeadDualSourceRowsV1 {
    /// Decode one owner/payload group. Callers must source these exact strings
    /// from a current locked Memory entry and keep all their grants conjunctive.
    /// This parser alone neither authenticates that owner nor interprets rights.
    pub fn from_memory_shards(documents: &[&str], maximum_payload_bytes: usize) -> Result<Self, E> {
        if documents.is_empty()
            || documents.len() > MAX_PARTS
            || maximum_payload_bytes == 0
            || maximum_payload_bytes > MAX_PAYLOAD
        {
            return Err(E::CapacityExceeded);
        }
        let mut parts = BTreeMap::new();
        let mut binding = None;
        let mut bytes = 0_usize;
        for document in documents {
            if document.is_empty() || document.len() > MAX_DOCUMENT {
                return Err(E::CapacityExceeded);
            }
            let part: Shard<String> =
                serde_json::from_str(document).map_err(|_| E::JournalCorrupt)?;
            if part.profile != SHARD_PROFILE
                || part.payload_digest == [0; 32]
                || part.part_count != documents.len()
                || part.part_index >= part.part_count
                || part.payload_bytes == 0
                || part.payload_bytes > maximum_payload_bytes
                || part.fragment.is_empty()
                || super::encode(&part, MAX_DOCUMENT)?.as_slice() != document.as_bytes()
            {
                return Err(E::ContextMismatch);
            }
            let current = (part.payload_digest, part.payload_bytes);
            if binding.is_some_and(|expected| current != expected) {
                return Err(E::ContextMismatch);
            }
            binding = Some(current);
            bytes = bytes
                .checked_add(part.fragment.len())
                .ok_or(E::CapacityExceeded)?;
            if bytes > maximum_payload_bytes
                || parts.insert(part.part_index, part.fragment).is_some()
            {
                return Err(E::ContextMismatch);
            }
        }
        let (digest, length) = binding.ok_or(E::InvalidInput)?;
        if bytes != length {
            return Err(E::ContextMismatch);
        }
        let mut complete = Vec::with_capacity(length);
        for (expected, (index, fragment)) in parts.into_iter().enumerate() {
            if expected != index {
                return Err(E::ContextMismatch);
            }
            complete.extend_from_slice(fragment.as_bytes());
        }
        if Digest32::of_bytes(&complete).into_array() != digest {
            return Err(E::ContextMismatch);
        }
        let payload: Payload = serde_json::from_slice(&complete).map_err(|_| E::JournalCorrupt)?;
        payload.shape()?;
        if super::encode(&payload, maximum_payload_bytes)? != complete {
            return Err(E::ContextMismatch);
        }
        Ok(Self {
            payload,
            digest: Digest32::from_array(digest),
        })
    }

    pub fn payload_digest(&self) -> Digest32 {
        self.digest
    }
    pub fn rows(&self) -> &[CellHeadDualSourceRowObservationV1] {
        &self.payload.rows
    }

    /// Require every typed field to equal the selected actual strict row view.
    /// No matching hash or source-context declaration substitutes for this check.
    pub fn require_actual_rows(
        &self,
        actual: &CellHeadDualSourceRowsViewV1,
        rows: &[CellHeadSourceGrantRowV1],
    ) -> Result<(), E> {
        if self.payload != actual.select(rows)?.payload {
            return Err(E::ContextMismatch);
        }
        Ok(())
    }
}
