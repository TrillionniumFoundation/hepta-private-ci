//! Relation persistence under the existing authenticated registry owner.

use std::collections::BTreeMap;
use std::collections::BTreeSet;

use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

use super::DurablePromptRegistry;
use super::DurableRegistryError;
use super::parse_id;
use crate::FactorSource;
use crate::PromptFactorRelation;
use crate::PromptFactorRelationKind;
use crate::PromptRegistry;
use crate::RegistryReceipt;
use crate::admission::map_final_use_error;
use crate::final_use_register_relation_binding;

impl DurablePromptRegistry {
    /// Persist one relation only after the independent authority signs its exact binding.
    pub fn register_factor_relation_final_use(
        &mut self,
        authority: &FinalUseAuthority,
        signed: &SignedFinalUseGrant,
        actor_id: &StableId,
        scope_digest: Digest32,
        relation: PromptFactorRelation,
    ) -> Result<RegistryReceipt, DurableRegistryError> {
        self.ensure_available()?;
        let expected = final_use_register_relation_binding(&relation, actor_id, scope_digest)
            .map_err(DurableRegistryError::Admission)?;
        let token = authority
            .claim(signed, &expected)
            .map_err(map_final_use_error)
            .map_err(DurableRegistryError::Admission)?;
        authority
            .with_verified_use(token, &expected, || {
                self.commit(|registry| registry.register_factor_relation(relation))
            })
            .map_err(map_final_use_error)
            .map_err(DurableRegistryError::Admission)?
    }
}

pub(super) fn deserialize_present<'de, D, T>(deserializer: D) -> Result<Option<T>, D::Error>
where
    D: serde::Deserializer<'de>,
    T: Deserialize<'de>,
{
    T::deserialize(deserializer).map(Some)
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct StoredRelation {
    relation_id: String,
    left_factor_id: String,
    right_factor_id: String,
    kind: u8,
    evidence_digest: [u8; 32],
}

pub(super) fn stored_relations(registry: &PromptRegistry) -> Option<Vec<StoredRelation>> {
    (!registry.relations.is_empty()).then(|| {
        registry
            .relations
            .values()
            .map(|relation| StoredRelation {
                relation_id: relation.relation_id.to_string(),
                left_factor_id: relation.left_factor_id.to_string(),
                right_factor_id: relation.right_factor_id.to_string(),
                kind: match relation.kind {
                    PromptFactorRelationKind::Complements => 0,
                    PromptFactorRelationKind::Substitutes => 1,
                    PromptFactorRelationKind::Conflicts => 2,
                },
                evidence_digest: relation.evidence_digest.into_array(),
            })
            .collect()
    })
}

pub(super) fn restore_relations(
    stored: Option<Vec<StoredRelation>>,
) -> Result<BTreeMap<StableId, PromptFactorRelation>, DurableRegistryError> {
    let mut relations = BTreeMap::new();
    for stored_relation in stored.unwrap_or_default() {
        let relation = decode_relation(stored_relation)?;
        if relations
            .insert(relation.relation_id.clone(), relation)
            .is_some()
        {
            return Err(DurableRegistryError::Corrupt);
        }
    }
    Ok(relations)
}

// Relations remain in authenticated history after retirement or revocation;
// only the live graph drops them. Admission of both endpoints must be replayed.
pub(super) fn validate_relations(
    registry: &PromptRegistry,
    ever_admitted: &BTreeSet<&StableId>,
) -> Result<(), DurableRegistryError> {
    let mut relation_semantics = BTreeSet::new();
    for relation in registry.relations.values() {
        let endpoints = [&relation.left_factor_id, &relation.right_factor_id];
        if relation.evidence_digest.is_zero()
            || relation.left_factor_id >= relation.right_factor_id
            || !endpoints.into_iter().all(|id| {
                ever_admitted.contains(id)
                    && registry
                        .factors
                        .get(id)
                        .is_some_and(|factor| factor.source == FactorSource::GovernedInternal)
            })
            || !relation_semantics.insert((
                &relation.left_factor_id,
                &relation.right_factor_id,
                relation.kind,
            ))
        {
            return Err(DurableRegistryError::Corrupt);
        }
    }
    Ok(())
}

fn decode_relation(stored: StoredRelation) -> Result<PromptFactorRelation, DurableRegistryError> {
    let kind = match stored.kind {
        0 => PromptFactorRelationKind::Complements,
        1 => PromptFactorRelationKind::Substitutes,
        2 => PromptFactorRelationKind::Conflicts,
        _ => return Err(DurableRegistryError::Corrupt),
    };
    Ok(PromptFactorRelation {
        relation_id: parse_id(stored.relation_id)?,
        left_factor_id: parse_id(stored.left_factor_id)?,
        right_factor_id: parse_id(stored.right_factor_id)?,
        kind,
        evidence_digest: Digest32::from_array(stored.evidence_digest),
    })
}
