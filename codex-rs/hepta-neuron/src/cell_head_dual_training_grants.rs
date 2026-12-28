//! Canonical complete row cover and independent original-owner observations.
use super::super::CellHeadTrainingAuthorizationReadbackV1 as Observation;
use super::super::CellHeadTrainingErrorV1 as E;
use super::types::*;
use crate::CellHeadSourceGrantBindingV1;
use crate::CellHeadSourceGrantRowKindV1;
use crate::cell_head_dual_update::material::Facts;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use std::collections::BTreeSet;

impl CellHeadDualTrainingBudgetV1 {
    pub(super) fn validate(&self) -> Result<(), E> {
        if !(1..=1_048_576).contains(&self.maximum_material_bytes)
            || !(1..=64 * 1_048_576).contains(&self.maximum_frame_payload_bytes)
        {
            return Err(E::CapacityExceeded);
        }
        Ok(())
    }
}
impl CellHeadDualTrainingOwnerBindingV1 {
    pub(super) fn canonicalize(mut self) -> Result<Self, E> {
        self.sizes()?;
        for source in &mut self.sources {
            source.rows.sort();
        }
        self.sources.sort_by(|a, b| {
            (&a.owner_id, &a.authorization_id).cmp(&(&b.owner_id, &b.authorization_id))
        });
        self.validate()?;
        Ok(self)
    }
    fn sizes(&self) -> Result<(), E> {
        self.budget.validate()?;
        if !(1..=16).contains(&self.sources.len())
            || self
                .sources
                .iter()
                .any(|s| s.rows.is_empty() || s.rows.len() > 512)
        {
            return Err(E::CapacityExceeded);
        }
        Ok(())
    }
    pub(super) fn validate(&self) -> Result<(), E> {
        self.sizes()?;
        if self.sources.windows(2).any(|p| {
            (&p[0].owner_id, &p[0].authorization_id) >= (&p[1].owner_id, &p[1].authorization_id)
        }) {
            return Err(E::ContextMismatch);
        }
        for source in &self.sources {
            if source.frozen_frontier.is_zero()
                || source
                    .rows
                    .iter()
                    .any(|r| r.row_id.is_zero() || r.context_digest.is_zero())
                || source
                    .rows
                    .windows(2)
                    .any(|p| p[0] >= p[1] || (p[0].kind == p[1].kind && p[0].row_id == p[1].row_id))
            {
                return Err(E::ContextMismatch);
            }
        }
        Ok(())
    }
}
pub(super) fn kind(kind: CellHeadSourceGrantRowKindV1) -> u8 {
    match kind {
        CellHeadSourceGrantRowKindV1::Training => 0,
        CellHeadSourceGrantRowKindV1::Retention => 1,
    }
}
pub(super) fn coverage(
    owners: &CellHeadDualTrainingOwnerBindingV1,
    facts: &Facts,
) -> Result<(), E> {
    owners.validate()?;
    let mut covered = BTreeSet::new();
    for source in &owners.sources {
        for row in &source.rows {
            let key = (kind(row.kind), row.row_id.into_array());
            if facts.coverage.get(&key) != Some(&row.context_digest.into_array()) {
                return Err(E::ContextMismatch);
            }
            covered.insert(key);
        }
    }
    if covered.len() != facts.coverage.len() {
        return Err(E::ContextMismatch);
    }
    Ok(())
}
fn observation(
    owner: &StableId,
    grant: &StableId,
    digest: Digest32,
    value: &Observation,
) -> Result<(), E> {
    if value.owner_id != *owner
        || value.authorization_id != *grant
        || value.revision == 0
        || value.current_frontier.is_zero()
        || value.authorization_digest.is_zero()
        || value.use_digest != digest
    {
        return Err(E::AuthorizationChanged);
    }
    Ok(())
}
pub(super) fn source(
    source: &CellHeadSourceGrantBindingV1,
    digest: Digest32,
    value: &Observation,
) -> Result<(), E> {
    observation(&source.owner_id, &source.authorization_id, digest, value)?;
    if source.frozen_frontier != value.current_frontier {
        return Err(E::AuthorizationChanged);
    }
    Ok(())
}
pub(super) fn model(
    owners: &CellHeadDualTrainingOwnerBindingV1,
    digest: Digest32,
    value: &Observation,
) -> Result<(), E> {
    observation(
        &owners.update_owner_id,
        &owners.update_authorization_id,
        digest,
        value,
    )
}
pub(super) fn current_shape(
    owners: &CellHeadDualTrainingOwnerBindingV1,
    digest: Digest32,
    current: &CellHeadDualTrainingCurrentObservationsV1,
) -> Result<(), E> {
    if current.sources.len() != owners.sources.len() {
        return Err(E::ContextMismatch);
    }
    for (grant, observed) in owners.sources.iter().zip(&current.sources) {
        source(grant, digest, observed.as_ref().map_err(Clone::clone)?)?;
    }
    model(
        owners,
        digest,
        current.model_update.as_ref().map_err(Clone::clone)?,
    )
}
pub(super) fn equal_to_admission(
    owners: &CellHeadDualTrainingOwnerBindingV1,
    admission: &CellHeadDualTrainingAdmissionV1,
    current: &CellHeadDualTrainingCurrentObservationsV1,
) -> Result<(), E> {
    current_shape(owners, admission.use_digest, current)?;
    if current
        .sources
        .iter()
        .zip(&admission.source_uses)
        .any(|(a, b)| a.as_ref() != Ok(b))
        || current.model_update.as_ref() != Ok(&admission.model_update)
    {
        return Err(E::AuthorizationChanged);
    }
    Ok(())
}
