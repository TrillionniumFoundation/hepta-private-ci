//! Separate canonical strict-source-set envelope; no raw format fallback.

use super::super::codec::AuthorizationWire;
use super::super::codec::auth_wire;
use super::super::codec::decode_auth;
use super::*;
use crate::CellActionHeadBindingV1;
use crate::CellActionHeadSpecV1;
use crate::CellHeadArtifactV1;
use crate::cell_head_update::request;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

type Hash = [u8; 32];
type GrantWire = (String, String, Hash, Vec<(u8, Hash, Hash)>);
type BindingWire = (Hash, Hash, usize, Vec<String>, Hash);

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct InputsWire<S> {
    budget: [u64; 2],
    request: String,
    parent: String,
    binding: BindingWire,
    source_grants: Vec<GrantWire>,
    material: S,
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct AdmissionWire<S> {
    profile: String,
    inputs: InputsWire<S>,
    use_digest: Hash,
    source_uses: Vec<AuthorizationWire>,
    model_update: AuthorizationWire,
}

fn id(value: String) -> Result<StableId, E> {
    StableId::new(value).map_err(|_| E::JournalCorrupt)
}
fn text(value: Vec<u8>) -> Result<String, E> {
    String::from_utf8(value).map_err(|_| E::InvalidInput)
}
fn grant_wire(g: &CellHeadSourceGrantBindingV1) -> GrantWire {
    (
        g.owner_id.as_str().to_owned(),
        g.authorization_id.as_str().to_owned(),
        g.frozen_frontier.into_array(),
        g.rows
            .iter()
            .map(|r| {
                (
                    match r.kind {
                        CellHeadSourceGrantRowKindV1::Training => 0,
                        CellHeadSourceGrantRowKindV1::Retention => 1,
                    },
                    r.row_id.into_array(),
                    r.context_digest.into_array(),
                )
            })
            .collect(),
    )
}
fn decode_grant(w: GrantWire) -> Result<CellHeadSourceGrantBindingV1, E> {
    if !(1..=512).contains(&w.3.len()) {
        return Err(E::CapacityExceeded);
    }
    Ok(CellHeadSourceGrantBindingV1 {
        owner_id: id(w.0)?,
        authorization_id: id(w.1)?,
        frozen_frontier: Digest32::from_array(w.2),
        rows: w
            .3
            .into_iter()
            .map(|(kind, row, context)| {
                Ok(CellHeadSourceGrantRowV1 {
                    kind: match kind {
                        0 => CellHeadSourceGrantRowKindV1::Training,
                        1 => CellHeadSourceGrantRowKindV1::Retention,
                        _ => return Err(E::JournalCorrupt),
                    },
                    row_id: Digest32::from_array(row),
                    context_digest: Digest32::from_array(context),
                })
            })
            .collect::<Result<_, E>>()?,
    })
}

pub(super) fn owners_bytes(b: &CellHeadSourceSetTrainingOwnerBindingV1) -> Result<Vec<u8>, E> {
    b.validate_canonical()?;
    encode(
        &(
            "hepta.cell-head-training.strict-source-set.original-owners.v1",
            [
                b.budget.maximum_material_bytes,
                b.budget.maximum_frame_payload_bytes,
            ],
            [
                b.training_owner_id.as_str(),
                b.attempt_id.as_str(),
                b.update_owner_id.as_str(),
                b.update_authorization_id.as_str(),
            ],
            b.sources.iter().map(grant_wire).collect::<Vec<_>>(),
        ),
        b.budget.maximum_frame_payload_bytes,
    )
}

/// Decode only the existing descriptive owner wire; no grant is issued.
pub(super) fn decode_owners(bytes: &[u8]) -> Result<CellHeadSourceSetTrainingOwnerBindingV1, E> {
    if bytes.len() > 4 * 1_048_576 {
        return Err(E::CapacityExceeded);
    }
    type Wire = (String, [u64; 2], [String; 4], Vec<GrantWire>);
    let (domain, budget, ids, sources): Wire =
        serde_json::from_slice(bytes).map_err(|_| E::JournalCorrupt)?;
    if domain != "hepta.cell-head-training.strict-source-set.original-owners.v1"
        || !(1..=16).contains(&sources.len())
    {
        return Err(E::JournalCorrupt);
    }
    let [training, attempt, update, authorization] = ids;
    let owners = CellHeadSourceSetTrainingOwnerBindingV1 {
        budget: CellHeadSourceSetTrainingBudgetV1 {
            maximum_material_bytes: budget[0],
            maximum_frame_payload_bytes: budget[1],
        },
        training_owner_id: id(training)?,
        attempt_id: id(attempt)?,
        update_owner_id: id(update)?,
        update_authorization_id: id(authorization)?,
        sources: sources
            .into_iter()
            .map(decode_grant)
            .collect::<Result<_, _>>()?,
    };
    if owners_bytes(&owners)? != bytes {
        return Err(E::JournalCorrupt);
    }
    Ok(owners)
}

fn input_wire(i: &CellHeadSourceSetTrainingInputsV1) -> Result<InputsWire<&str>, E> {
    i.owner_budget.validate()?;
    if i.material_observations.len() as u64 > i.owner_budget.maximum_material_bytes
        || i.material_observations.capacity() as u64 > i.owner_budget.maximum_material_bytes
    {
        return Err(E::CapacityExceeded);
    }
    let spec = &i.binding.spec;
    Ok(InputsWire {
        budget: [
            i.owner_budget.maximum_material_bytes,
            i.owner_budget.maximum_frame_payload_bytes,
        ],
        request: text(request::encode(&i.request)?)?,
        parent: text(i.parent.to_bytes().map_err(|_| E::InvalidInput)?)?,
        binding: (
            spec.artifact_digest.into_array(),
            spec.source_profile_digest.into_array(),
            spec.source_input_width,
            spec.candidate_ids
                .iter()
                .map(|id| id.as_str().to_owned())
                .collect(),
            i.binding.binding_digest.into_array(),
        ),
        source_grants: i.source_grants.iter().map(grant_wire).collect(),
        material: std::str::from_utf8(&i.material_observations).map_err(|_| E::InvalidInput)?,
    })
}

fn decode_inputs(w: InputsWire<String>) -> Result<CellHeadSourceSetTrainingInputsV1, E> {
    let budget = CellHeadSourceSetTrainingBudgetV1 {
        maximum_material_bytes: w.budget[0],
        maximum_frame_payload_bytes: w.budget[1],
    };
    budget.validate()?;
    if w.material.len() as u64 > budget.maximum_material_bytes
        || !(1..=16).contains(&w.source_grants.len())
    {
        return Err(E::CapacityExceeded);
    }
    let parent =
        CellHeadArtifactV1::from_bytes(w.parent.as_bytes()).map_err(|_| E::JournalCorrupt)?;
    let binding = CellActionHeadBindingV1::for_head(
        CellActionHeadSpecV1 {
            artifact_digest: Digest32::from_array(w.binding.0),
            source_profile_digest: Digest32::from_array(w.binding.1),
            source_input_width: w.binding.2,
            candidate_ids: w.binding.3.into_iter().map(id).collect::<Result<_, _>>()?,
        },
        parent.head(),
        parent.head().generation(),
    )
    .map_err(|_| E::JournalCorrupt)?;
    if binding.binding_digest.into_array() != w.binding.4 {
        return Err(E::ContextMismatch);
    }
    let mut material = w.material.into_bytes();
    material.shrink_to_fit();
    if material.capacity() as u64 > budget.maximum_material_bytes {
        return Err(E::CapacityExceeded);
    }
    Ok(CellHeadSourceSetTrainingInputsV1 {
        owner_budget: budget,
        request: request::decode(w.request.as_bytes())?,
        parent,
        binding,
        source_grants: w
            .source_grants
            .into_iter()
            .map(decode_grant)
            .collect::<Result<_, _>>()?,
        material_observations: material,
    })
}

pub(super) fn validate_inputs(
    b: &CellHeadSourceSetTrainingOwnerBindingV1,
    i: &CellHeadSourceSetTrainingInputsV1,
) -> Result<material::Facts, E> {
    b.validate_canonical()?;
    if i.owner_budget != b.budget || i.source_grants != b.sources {
        return Err(E::ContextMismatch);
    }
    i.binding
        .validate_parent(&i.parent)
        .map_err(|_| E::ContextMismatch)?;
    let r = &i.request;
    let head = i.parent.head();
    if r.proposal_id != b.attempt_id
        || r.from_generation != head.generation()
        || r.from_generation.get().checked_add(1) != Some(r.candidate_generation.get())
        || r.scope.cell_id != *head.cell_id()
        || r.scope.principal_digest.is_zero()
        || r.source_frontier.is_zero()
        || r.credit_profile_digest.is_zero()
        || r.budget.maximum_elapsed_micros == 0
        || r.budget.maximum_steps == 0
        || r.budget.maximum_working_bytes == 0
    {
        return Err(E::ContextMismatch);
    }
    let facts = material::validate(i)?;
    grants::coverage(b, &facts)?;
    let mut expected = Vec::new();
    for row in 0..head.action_width() {
        for column in 0..head.input_width() {
            expected.push(id(format!("head:row:{row}:weight:{column}"))?);
        }
        expected.push(id(format!("head:row:{row}:bias"))?);
    }
    let mut mask = b"hepta.cell.trainable-mask.v1".to_vec();
    for parameter in &expected {
        mask.extend_from_slice(&(parameter.as_str().len() as u32).to_be_bytes());
        mask.extend_from_slice(parameter.as_str().as_bytes());
    }
    if expected.len() > 1024
        || expected != r.trainable_parameters
        || Digest32::of_bytes(&mask) != r.trainable_mask_digest
    {
        return Err(E::ContextMismatch);
    }
    Ok(facts)
}

pub(super) fn use_digest(
    b: &CellHeadSourceSetTrainingOwnerBindingV1,
    i: &CellHeadSourceSetTrainingInputsV1,
) -> Result<Digest32, E> {
    if i.owner_budget != b.budget || i.source_grants != b.sources {
        return Err(E::ContextMismatch);
    }
    Ok(Digest32::of_parts(&[
        b"hepta.cell-head-training.strict-source-set.complete-use.v1",
        &owners_bytes(b)?,
        &encode(&input_wire(i)?, b.budget.maximum_frame_payload_bytes)?,
    ]))
}

pub(super) fn encode_admission(a: &CellHeadSourceSetTrainingAdmissionV1) -> Result<Vec<u8>, E> {
    encode(
        &AdmissionWire {
            profile: "hepta.cell-head-training.strict-source-set.admission.v1".to_owned(),
            inputs: input_wire(&a.inputs)?,
            use_digest: a.use_digest.into_array(),
            source_uses: a.source_uses.iter().map(auth_wire).collect(),
            model_update: auth_wire(&a.model_update),
        },
        a.inputs.owner_budget.maximum_frame_payload_bytes,
    )
}

pub(super) fn decode_admission(
    bytes: &[u8],
    owners: &CellHeadSourceSetTrainingOwnerBindingV1,
) -> Result<CellHeadSourceSetTrainingAdmissionV1, E> {
    owners.validate_canonical()?;
    if bytes.len() as u64 > owners.budget.maximum_frame_payload_bytes {
        return Err(E::CapacityExceeded);
    }
    let wire: AdmissionWire<String> =
        serde_json::from_slice(bytes).map_err(|_| E::JournalCorrupt)?;
    if wire.profile != "hepta.cell-head-training.strict-source-set.admission.v1"
        || wire.source_uses.len() != owners.sources.len()
    {
        return Err(E::JournalCorrupt);
    }
    let admission = CellHeadSourceSetTrainingAdmissionV1 {
        inputs: decode_inputs(wire.inputs)?,
        use_digest: Digest32::from_array(wire.use_digest),
        source_uses: wire
            .source_uses
            .into_iter()
            .map(decode_auth)
            .collect::<Result<_, _>>()?,
        model_update: decode_auth(wire.model_update)?,
    };
    validate_inputs(owners, &admission.inputs)?;
    if use_digest(owners, &admission.inputs)? != admission.use_digest {
        return Err(E::ContextMismatch);
    }
    for (grant, observed) in owners.sources.iter().zip(&admission.source_uses) {
        grants::source_observation(grant, admission.use_digest, observed)?;
    }
    grants::model_observation(owners, admission.use_digest, &admission.model_update)?;
    if encode_admission(&admission)? != bytes {
        return Err(E::JournalCorrupt);
    }
    Ok(admission)
}
