//! Canonical grant declarations and exhaustive actual row-content coverage.

use super::*;
use std::collections::BTreeSet;

impl CellHeadSourceSetTrainingBudgetV1 {
    pub(super) fn validate(&self) -> Result<(), E> {
        if !(1..=16 * 1_048_576).contains(&self.maximum_material_bytes)
            || !(1..=64 * 1_048_576).contains(&self.maximum_frame_payload_bytes)
        {
            return Err(E::CapacityExceeded);
        }
        Ok(())
    }
}

impl CellHeadSourceSetTrainingOwnerBindingV1 {
    pub(super) fn canonicalize(mut self) -> Result<Self, E> {
        self.validate_sizes()?;
        for grant in &mut self.sources {
            grant.rows.sort();
        }
        self.sources.sort_by(|a, b| {
            (&a.owner_id, &a.authorization_id).cmp(&(&b.owner_id, &b.authorization_id))
        });
        self.validate_canonical()?;
        Ok(self)
    }
    fn validate_sizes(&self) -> Result<(), E> {
        self.budget.validate()?;
        if !(1..=16).contains(&self.sources.len())
            || self
                .sources
                .iter()
                .any(|grant| grant.rows.is_empty() || grant.rows.len() > 512)
        {
            return Err(E::CapacityExceeded);
        }
        Ok(())
    }
    pub(super) fn validate_canonical(&self) -> Result<(), E> {
        self.validate_sizes()?;
        if self.sources.windows(2).any(|pair| {
            (&pair[0].owner_id, &pair[0].authorization_id)
                >= (&pair[1].owner_id, &pair[1].authorization_id)
        }) {
            return Err(E::ContextMismatch);
        }
        for grant in &self.sources {
            if grant.frozen_frontier.is_zero()
                || grant
                    .rows
                    .iter()
                    .any(|row| row.row_id.is_zero() || row.context_digest.is_zero())
                || grant.rows.windows(2).any(|pair| {
                    pair[0] >= pair[1]
                        || (pair[0].kind == pair[1].kind && pair[0].row_id == pair[1].row_id)
                })
            {
                return Err(E::ContextMismatch);
            }
        }
        Ok(())
    }
}

pub(super) fn coverage(
    b: &CellHeadSourceSetTrainingOwnerBindingV1,
    facts: &material::Facts,
) -> Result<(), E> {
    b.validate_canonical()?;
    let mut covered = BTreeSet::new();
    for grant in &b.sources {
        for row in &grant.rows {
            let key = (row.kind, row.row_id.into_array());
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

pub(super) fn source_observation(
    grant: &CellHeadSourceGrantBindingV1,
    digest: Digest32,
    observed: &CellHeadTrainingAuthorizationReadbackV1,
) -> Result<(), E> {
    observation(&grant.owner_id, &grant.authorization_id, digest, observed)?;
    if observed.current_frontier != grant.frozen_frontier {
        return Err(E::AuthorizationChanged);
    }
    Ok(())
}

pub(super) fn model_observation(
    b: &CellHeadSourceSetTrainingOwnerBindingV1,
    digest: Digest32,
    observed: &CellHeadTrainingAuthorizationReadbackV1,
) -> Result<(), E> {
    observation(
        &b.update_owner_id,
        &b.update_authorization_id,
        digest,
        observed,
    )
}

fn observation(
    owner: &codex_hepta_types::StableId,
    grant: &codex_hepta_types::StableId,
    digest: Digest32,
    observed: &CellHeadTrainingAuthorizationReadbackV1,
) -> Result<(), E> {
    if &observed.owner_id != owner
        || &observed.authorization_id != grant
        || observed.revision == 0
        || observed.current_frontier.is_zero()
        || observed.authorization_digest.is_zero()
        || observed.use_digest != digest
    {
        return Err(E::AuthorizationChanged);
    }
    Ok(())
}
