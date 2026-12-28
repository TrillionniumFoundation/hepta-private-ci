//! Cold original input consistency. A valid description creates no owner entry.
use super::super::CellHeadTrainingErrorV1 as E;
use super::types::*;
use crate::CellHeadDualActionMaskV1;
use crate::cell_head_dual_update::material;
use crate::cell_head_dual_update::request;
use codex_hepta_types::Digest32;
pub(super) fn validate_inputs(
    owners: &CellHeadDualTrainingOwnerBindingV1,
    inputs: &CellHeadDualTrainingInputsV1,
) -> Result<material::Facts, E> {
    owners.validate()?;
    let bytes = &inputs.material_observations;
    if inputs.owner_budget != owners.budget || inputs.source_grants != owners.sources {
        return Err(E::ContextMismatch);
    }
    if bytes.is_empty()
        || bytes.len() as u64 > owners.budget.maximum_material_bytes
        || bytes.capacity() as u64 > owners.budget.maximum_material_bytes
    {
        return Err(E::CapacityExceeded);
    }
    let m: material::Material = serde_json::from_slice(bytes).map_err(|_| E::JournalCorrupt)?;
    if material::encode(&m, material::MAX_MATERIAL)? != *bytes {
        return Err(E::JournalCorrupt);
    }
    let facts = material::validate(&m, &inputs.parent, &inputs.binding)?;
    super::grants::coverage(owners, &facts)?;
    let r = &inputs.request;
    request::encode(r)?;
    if r.proposal_id != owners.attempt_id
        || r.objective_profile != m.objective
        || r.scope != facts.scope
        || r.dataset_bytes != bytes.len() as u64
        || r.dataset_digest != Digest32::of_bytes(bytes)
        || r.base_binding_digest != material::base_digest(&m)?
        || r.source_frontier.into_array() != m.source_frontier
        || r.credit_profile_digest.into_array() != m.credit_profile
        || r.from_generation.get() != m.generations[0]
        || r.candidate_generation.get() != m.generations[1]
        || r.action_mask != CellHeadDualActionMaskV1::for_head(inputs.parent.head())?
        || r.budget.maximum_steps < facts.steps
        || r.budget.maximum_working_bytes < facts.payload
    {
        return Err(E::ContextMismatch);
    }
    Ok(facts)
}
