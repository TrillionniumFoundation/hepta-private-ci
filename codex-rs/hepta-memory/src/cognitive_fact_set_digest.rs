use codex_hepta_contracts::Sha256Digest;
use sha2::Digest;
use sha2::Sha256;

use super::CanonicalEntityFact;
use super::CanonicalRelationFact;
use super::finish_digest;
use crate::framing::frame_part;

/// Borrows one fact's fields in the existing digest wire order. Implementations
/// must preserve every field and its position; ownership is not part of the wire.
pub(super) trait DigestFields<const N: usize> {
    fn digest_fields(&self) -> [&str; N];
}

impl DigestFields<4> for CanonicalEntityFact {
    fn digest_fields(&self) -> [&str; 4] {
        [
            self.key.as_str(),
            self.canonical_entity_id.as_str(),
            self.entity_type.as_str(),
            self.label.as_str(),
        ]
    }
}

impl DigestFields<7> for CanonicalRelationFact {
    fn digest_fields(&self) -> [&str; 7] {
        [
            self.key.as_str(),
            self.canonical_relation_id.as_str(),
            self.from_entity_key.as_str(),
            self.from_canonical_entity_id.as_str(),
            self.to_entity_key.as_str(),
            self.to_canonical_entity_id.as_str(),
            self.relation.as_str(),
        ]
    }
}

impl<const N: usize> DigestFields<N> for [&str; N] {
    fn digest_fields(&self) -> [&str; N] {
        *self
    }
}

pub(super) struct FactSetDigestParts<'a, E, R> {
    pub(super) memory_id: &'a str,
    pub(super) memory_revision: u64,
    pub(super) content_sha256: &'a str,
    pub(super) source_id: &'a str,
    pub(super) source_revision: u64,
    pub(super) extractor_contract: &'a str,
    pub(super) entities: &'a [E],
    pub(super) relations: &'a [R],
}

pub(super) fn fact_set_digest_from_parts<E, R>(parts: FactSetDigestParts<'_, E, R>) -> Sha256Digest
where
    E: DigestFields<4>,
    R: DigestFields<7>,
{
    let FactSetDigestParts {
        memory_id,
        memory_revision,
        content_sha256,
        source_id,
        source_revision,
        extractor_contract,
        entities,
        relations,
    } = parts;
    let mut hasher = Sha256::new();
    frame_part(&mut hasher, b"hepta:cognitive:kg-fact-set:v1");
    frame_part(&mut hasher, memory_id.as_bytes());
    frame_part(&mut hasher, &memory_revision.to_be_bytes());
    frame_part(&mut hasher, content_sha256.as_bytes());
    frame_part(&mut hasher, extractor_contract.as_bytes());
    frame_part(&mut hasher, source_id.as_bytes());
    frame_part(&mut hasher, &source_revision.to_be_bytes());
    frame_part(
        &mut hasher,
        &u64::try_from(entities.len())
            .unwrap_or(u64::MAX)
            .to_be_bytes(),
    );
    for entity in entities {
        for field in entity.digest_fields() {
            frame_part(&mut hasher, field.as_bytes());
        }
    }
    frame_part(
        &mut hasher,
        &u64::try_from(relations.len())
            .unwrap_or(u64::MAX)
            .to_be_bytes(),
    );
    for relation in relations {
        for field in relation.digest_fields() {
            frame_part(&mut hasher, field.as_bytes());
        }
    }
    finish_digest(hasher)
}
