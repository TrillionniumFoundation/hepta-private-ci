//! Canonical observation records. Decoding never constructs Encoder batches.

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

use super::CellHeadTrainingErrorV1 as E;
use super::*;
use crate::CellActionHeadBindingV1;
use crate::CellActionHeadSpecV1;
use crate::CellActionHeadTrainingSpecV1;
use crate::CellHeadArtifactV1;
use crate::CellScopeV1;
use crate::cell_head_ridge::TargetChannels;
use crate::cell_head_update::request;

#[derive(Clone, Copy, Eq, PartialEq)]
pub(super) enum AuthorizationRole {
    SourceUse,
    ModelUpdate,
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct InputsWire<S> {
    owner_budget: [u64; 2],
    request: String,
    parent: String,
    binding: BindingWire,
    supervision: SupervisionWire,
    dataset_observations: S,
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct BindingWire {
    artifact_digest: [u8; 32],
    source_profile_digest: [u8; 32],
    source_input_width: usize,
    candidate_ids: Vec<String>,
    binding_digest: [u8; 32],
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct SupervisionWire {
    scope: [String; 3],
    principal: [u8; 32],
    route: [u8; 32],
    action_semantics: [u8; 32],
    target_recipe: [u8; 32],
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct AuthorizationWire {
    owner: String,
    authorization: String,
    revision: u64,
    frontier: [u8; 32],
    authorization_digest: [u8; 32],
    use_digest: [u8; 32],
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct AdmissionWire<S> {
    profile: String,
    inputs: InputsWire<S>,
    use_digest: [u8; 32],
    source_use: AuthorizationWire,
    model_update: AuthorizationWire,
}

pub(super) fn owners_bytes(b: &CellHeadTrainingOwnerBindingV1) -> Result<Vec<u8>, E> {
    b.budget.validate()?;
    serde_json::to_vec(&(
        "hepta.cell-head-training.budgeted-raw.original-owners.v1",
        [
            b.budget.maximum_observation_bytes,
            b.budget.maximum_frame_payload_bytes,
        ],
        [
            b.training_owner_id.as_str(),
            b.attempt_id.as_str(),
            b.source_owner_id.as_str(),
            b.source_authorization_id.as_str(),
            b.update_owner_id.as_str(),
            b.update_authorization_id.as_str(),
        ],
    ))
    .map_err(|_| E::InvalidInput)
}

fn text(bytes: Vec<u8>) -> Result<String, E> {
    String::from_utf8(bytes).map_err(|_| E::InvalidInput)
}

fn input_wire(i: &CellHeadTrainingInputsV1) -> Result<InputsWire<&str>, E> {
    i.owner_budget.validate()?;
    if i.dataset_observations.len() as u64 > i.owner_budget.maximum_observation_bytes
        || i.dataset_observations.capacity() as u64 > i.owner_budget.maximum_observation_bytes
    {
        return Err(E::CapacityExceeded);
    }
    let s = &i.supervision;
    let spec = &i.binding.spec;
    Ok(InputsWire {
        owner_budget: [
            i.owner_budget.maximum_observation_bytes,
            i.owner_budget.maximum_frame_payload_bytes,
        ],
        request: text(request::encode(&i.request)?)?,
        parent: text(i.parent.to_bytes().map_err(|_| E::InvalidInput)?)?,
        binding: BindingWire {
            artifact_digest: spec.artifact_digest.into_array(),
            source_profile_digest: spec.source_profile_digest.into_array(),
            source_input_width: spec.source_input_width,
            candidate_ids: spec
                .candidate_ids
                .iter()
                .map(|id| id.as_str().to_owned())
                .collect(),
            binding_digest: i.binding.binding_digest.into_array(),
        },
        supervision: SupervisionWire {
            scope: [
                s.source_scope.agent_id.as_str().to_owned(),
                s.source_scope.cell_id.as_str().to_owned(),
                s.source_scope.run_id.as_str().to_owned(),
            ],
            principal: s.source_scope.principal_digest.into_array(),
            route: s.route_policy_digest.into_array(),
            action_semantics: s.action_semantics_digest.into_array(),
            target_recipe: s.target_recipe_digest.into_array(),
        },
        dataset_observations: std::str::from_utf8(&i.dataset_observations)
            .map_err(|_| E::InvalidInput)?,
    })
}

fn id(s: String) -> Result<StableId, E> {
    StableId::new(s).map_err(|_| E::JournalCorrupt)
}

fn decode_inputs(w: InputsWire<String>) -> Result<CellHeadTrainingInputsV1, E> {
    let request = request::decode(w.request.as_bytes())?;
    let parent =
        CellHeadArtifactV1::from_bytes(w.parent.as_bytes()).map_err(|_| E::JournalCorrupt)?;
    let binding = CellActionHeadBindingV1::for_head(
        CellActionHeadSpecV1 {
            artifact_digest: Digest32::from_array(w.binding.artifact_digest),
            source_profile_digest: Digest32::from_array(w.binding.source_profile_digest),
            source_input_width: w.binding.source_input_width,
            candidate_ids: w
                .binding
                .candidate_ids
                .into_iter()
                .map(id)
                .collect::<Result<_, _>>()?,
        },
        parent.head(),
        parent.head().generation(),
    )
    .map_err(|_| E::JournalCorrupt)?;
    if binding.binding_digest.as_array() != &w.binding.binding_digest {
        return Err(E::JournalCorrupt);
    }
    let [agent, cell, run] = w.supervision.scope;
    let supervision = CellActionHeadTrainingSpecV1 {
        source_scope: CellScopeV1 {
            agent_id: id(agent)?,
            cell_id: id(cell)?,
            run_id: id(run)?,
            principal_digest: Digest32::from_array(w.supervision.principal),
        },
        route_policy_digest: Digest32::from_array(w.supervision.route),
        action_semantics_digest: Digest32::from_array(w.supervision.action_semantics),
        target_recipe_digest: Digest32::from_array(w.supervision.target_recipe),
    };
    let owner_budget = CellHeadTrainingOwnerBudgetV1 {
        maximum_observation_bytes: w.owner_budget[0],
        maximum_frame_payload_bytes: w.owner_budget[1],
    };
    owner_budget.validate()?;
    let mut observations = w.dataset_observations.into_bytes();
    if observations.len() as u64 > owner_budget.maximum_observation_bytes {
        return Err(E::CapacityExceeded);
    }
    observations.shrink_to_fit();
    if observations.capacity() as u64 > owner_budget.maximum_observation_bytes {
        return Err(E::CapacityExceeded);
    }
    Ok(CellHeadTrainingInputsV1 {
        owner_budget,
        request,
        parent,
        binding,
        supervision,
        dataset_observations: observations,
    })
}

pub(super) fn use_digest(
    b: &CellHeadTrainingOwnerBindingV1,
    i: &CellHeadTrainingInputsV1,
) -> Result<Digest32, E> {
    b.budget.validate()?;
    if i.owner_budget != b.budget {
        return Err(E::ContextMismatch);
    }
    let input = super::budget::encode(&input_wire(i)?, b.budget.maximum_frame_payload_bytes)?;
    Ok(Digest32::of_parts(&[
        b"hepta.cell-head-training.budgeted-raw.complete-use.v1",
        &owners_bytes(b)?,
        &input,
    ]))
}

pub(super) fn validate_inputs(
    b: &CellHeadTrainingOwnerBindingV1,
    i: &CellHeadTrainingInputsV1,
) -> Result<(), E> {
    b.budget.validate()?;
    if i.owner_budget != b.budget {
        return Err(E::ContextMismatch);
    }
    if i.dataset_observations.len() as u64 > b.budget.maximum_observation_bytes
        || i.dataset_observations.capacity() as u64 > b.budget.maximum_observation_bytes
    {
        return Err(E::CapacityExceeded);
    }
    let r = &i.request;
    let head = i.parent.head();
    let context = i.supervision.context_digest(
        &i.binding,
        &r.scope,
        &i.parent,
        TargetChannels::ActionOnlyOneHot,
    )?;
    if r.proposal_id != b.attempt_id
        || r.base_bundle_digest != context
        || r.from_generation != head.generation()
        || r.from_generation.get().checked_add(1) != Some(r.candidate_generation.get())
        || r.scope.principal_digest.is_zero()
        || r.source_frontier.is_zero()
        || r.dataset_bytes != i.dataset_observations.len() as u64
        || r.dataset_bytes > r.budget.maximum_dataset_bytes
        || r.dataset_digest != Digest32::of_bytes(&i.dataset_observations)
        || r.budget.maximum_elapsed_micros == 0
        || r.budget.maximum_steps == 0
        || r.budget.maximum_working_bytes == 0
    {
        return Err(E::ContextMismatch);
    }
    super::material::validate(i)?;
    let mut mask = b"hepta.cell.trainable-mask.v1".to_vec();
    let mut expected = Vec::new();
    for row in 0..head.action_width() {
        for column in 0..head.input_width() {
            expected.push(id(format!("head:row:{row}:weight:{column}"))?);
        }
        expected.push(id(format!("head:row:{row}:bias"))?);
    }
    for p in &expected {
        mask.extend_from_slice(&(p.as_str().len() as u32).to_be_bytes());
        mask.extend_from_slice(p.as_str().as_bytes());
    }
    if expected.len() > 1024
        || r.trainable_parameters != expected
        || r.trainable_mask_digest != Digest32::of_bytes(&mask)
    {
        return Err(E::ContextMismatch);
    }
    Ok(())
}

pub(super) fn auth_wire(a: &CellHeadTrainingAuthorizationReadbackV1) -> AuthorizationWire {
    AuthorizationWire {
        owner: a.owner_id.as_str().to_owned(),
        authorization: a.authorization_id.as_str().to_owned(),
        revision: a.revision,
        frontier: a.current_frontier.into_array(),
        authorization_digest: a.authorization_digest.into_array(),
        use_digest: a.use_digest.into_array(),
    }
}

pub(super) fn decode_auth(
    w: AuthorizationWire,
) -> Result<CellHeadTrainingAuthorizationReadbackV1, E> {
    Ok(CellHeadTrainingAuthorizationReadbackV1 {
        owner_id: id(w.owner)?,
        authorization_id: id(w.authorization)?,
        revision: w.revision,
        current_frontier: Digest32::from_array(w.frontier),
        authorization_digest: Digest32::from_array(w.authorization_digest),
        use_digest: Digest32::from_array(w.use_digest),
    })
}

pub(super) fn validate_auth(
    owners: &CellHeadTrainingOwnerBindingV1,
    inputs: &CellHeadTrainingInputsV1,
    digest: Digest32,
    a: &CellHeadTrainingAuthorizationReadbackV1,
    role: AuthorizationRole,
) -> Result<(), E> {
    let source = role == AuthorizationRole::SourceUse;
    let (owner, authorization) = if source {
        (&owners.source_owner_id, &owners.source_authorization_id)
    } else {
        (&owners.update_owner_id, &owners.update_authorization_id)
    };
    if &a.owner_id != owner
        || &a.authorization_id != authorization
        || a.revision == 0
        || a.authorization_digest.is_zero()
        || a.current_frontier.is_zero()
        || a.use_digest != digest
        || (source && a.current_frontier != inputs.request.source_frontier)
    {
        return Err(E::AuthorizationChanged);
    }
    Ok(())
}

pub(super) fn encode_admission(a: &CellHeadTrainingAdmissionV1) -> Result<Vec<u8>, E> {
    super::budget::encode(
        &AdmissionWire {
            profile: "hepta.cell-head-training.budgeted-raw.admission.v1".to_owned(),
            inputs: input_wire(&a.inputs)?,
            use_digest: a.use_digest.into_array(),
            source_use: auth_wire(&a.source_use),
            model_update: auth_wire(&a.model_update),
        },
        a.inputs.owner_budget.maximum_frame_payload_bytes,
    )
}

pub(super) fn decode_admission(
    bytes: &[u8],
    owners: &CellHeadTrainingOwnerBindingV1,
) -> Result<CellHeadTrainingAdmissionV1, E> {
    owners.budget.validate()?;
    if bytes.len() as u64 > owners.budget.maximum_frame_payload_bytes {
        return Err(E::CapacityExceeded);
    }
    let w: AdmissionWire<String> = serde_json::from_slice(bytes).map_err(|_| E::JournalCorrupt)?;
    if w.profile != "hepta.cell-head-training.budgeted-raw.admission.v1" {
        return Err(E::JournalCorrupt);
    }
    let a = CellHeadTrainingAdmissionV1 {
        inputs: decode_inputs(w.inputs)?,
        use_digest: Digest32::from_array(w.use_digest),
        source_use: decode_auth(w.source_use)?,
        model_update: decode_auth(w.model_update)?,
    };
    validate_inputs(owners, &a.inputs)?;
    if use_digest(owners, &a.inputs)? != a.use_digest {
        return Err(E::JournalCorrupt);
    }
    validate_auth(
        owners,
        &a.inputs,
        a.use_digest,
        &a.source_use,
        AuthorizationRole::SourceUse,
    )?;
    validate_auth(
        owners,
        &a.inputs,
        a.use_digest,
        &a.model_update,
        AuthorizationRole::ModelUpdate,
    )?;
    if encode_admission(&a)? != bytes {
        return Err(E::JournalCorrupt);
    }
    Ok(a)
}
