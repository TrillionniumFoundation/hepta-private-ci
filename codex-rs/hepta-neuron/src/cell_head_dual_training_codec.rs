//! Distinct canonical strict-dual input/admission wire; no old-profile fallback.
use super::super::CellHeadTrainingErrorV1 as E;
use super::super::codec::AuthorizationWire;
use super::super::codec::auth_wire;
use super::super::codec::decode_auth;
use super::types::*;
use crate::CellHeadArtifactV1;
use crate::CellHeadDualFeatureBindingV1;
use crate::CellHeadDualFeatureSpecV1;
use crate::CellHeadSourceGrantBindingV1;
use crate::CellHeadSourceGrantRowKindV1;
use crate::CellHeadSourceGrantRowV1;
use crate::cell_head_dual_update::request;
use codex_hepta_types::Digest32;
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
pub(super) fn encode<T: Serialize>(value: &T, maximum: u64) -> Result<Vec<u8>, E> {
    if !(1..=64 * 1_048_576).contains(&maximum) {
        return Err(E::CapacityExceeded);
    }
    crate::cell_head_dual_update::material::encode(value, maximum as usize).map_err(|error| {
        match error {
            crate::CellExecutionError::CapacityExceeded => E::CapacityExceeded,
            other => E::Learner(other),
        }
    })
}
fn id(value: String) -> Result<StableId, E> {
    StableId::new(value).map_err(|_| E::JournalCorrupt)
}
fn text(value: Vec<u8>) -> Result<String, E> {
    String::from_utf8(value).map_err(|_| E::InvalidInput)
}
fn grant_wire(grant: &CellHeadSourceGrantBindingV1) -> GrantWire {
    (
        grant.owner_id.to_string(),
        grant.authorization_id.to_string(),
        grant.frozen_frontier.into_array(),
        grant
            .rows
            .iter()
            .map(|r| {
                (
                    super::grants::kind(r.kind),
                    r.row_id.into_array(),
                    r.context_digest.into_array(),
                )
            })
            .collect(),
    )
}
fn decode_grant(wire: GrantWire) -> Result<CellHeadSourceGrantBindingV1, E> {
    if !(1..=512).contains(&wire.3.len()) {
        return Err(E::CapacityExceeded);
    }
    Ok(CellHeadSourceGrantBindingV1 {
        owner_id: id(wire.0)?,
        authorization_id: id(wire.1)?,
        frozen_frontier: Digest32::from_array(wire.2),
        rows: wire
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
pub(super) fn owners_bytes(owners: &CellHeadDualTrainingOwnerBindingV1) -> Result<Vec<u8>, E> {
    owners.validate()?;
    encode(
        &(
            "hepta.cell-head-training.strict-dual-source.original-owners.v1",
            [
                owners.budget.maximum_material_bytes,
                owners.budget.maximum_frame_payload_bytes,
            ],
            [
                owners.training_owner_id.as_str(),
                owners.attempt_id.as_str(),
                owners.update_owner_id.as_str(),
                owners.update_authorization_id.as_str(),
            ],
            owners.sources.iter().map(grant_wire).collect::<Vec<_>>(),
        ),
        owners.budget.maximum_frame_payload_bytes,
    )
}
fn inputs_wire(inputs: &CellHeadDualTrainingInputsV1) -> Result<InputsWire<&str>, E> {
    inputs.owner_budget.validate()?;
    if inputs.material_observations.len() as u64 > inputs.owner_budget.maximum_material_bytes
        || inputs.material_observations.capacity() as u64
            > inputs.owner_budget.maximum_material_bytes
    {
        return Err(E::CapacityExceeded);
    }
    let spec = &inputs.binding.spec;
    Ok(InputsWire {
        budget: [
            inputs.owner_budget.maximum_material_bytes,
            inputs.owner_budget.maximum_frame_payload_bytes,
        ],
        request: text(request::encode(&inputs.request)?)?,
        parent: text(inputs.parent.to_bytes().map_err(|_| E::InvalidInput)?)?,
        binding: (
            spec.artifact_digest.into_array(),
            spec.source_profile_digest.into_array(),
            spec.feature_input_width,
            spec.candidate_ids.iter().map(ToString::to_string).collect(),
            inputs.binding.binding_digest.into_array(),
        ),
        source_grants: inputs.source_grants.iter().map(grant_wire).collect(),
        material: std::str::from_utf8(&inputs.material_observations)
            .map_err(|_| E::InvalidInput)?,
    })
}
fn decode_inputs(wire: InputsWire<String>) -> Result<CellHeadDualTrainingInputsV1, E> {
    let budget = CellHeadDualTrainingBudgetV1 {
        maximum_material_bytes: wire.budget[0],
        maximum_frame_payload_bytes: wire.budget[1],
    };
    budget.validate()?;
    if wire.material.len() as u64 > budget.maximum_material_bytes
        || !(1..=16).contains(&wire.source_grants.len())
    {
        return Err(E::CapacityExceeded);
    }
    let parent =
        CellHeadArtifactV1::from_bytes(wire.parent.as_bytes()).map_err(|_| E::JournalCorrupt)?;
    let binding = CellHeadDualFeatureBindingV1::for_parent(
        CellHeadDualFeatureSpecV1 {
            artifact_digest: Digest32::from_array(wire.binding.0),
            source_profile_digest: Digest32::from_array(wire.binding.1),
            feature_input_width: wire.binding.2,
            candidate_ids: wire
                .binding
                .3
                .into_iter()
                .map(id)
                .collect::<Result<_, _>>()?,
        },
        &parent,
    )
    .map_err(|_| E::JournalCorrupt)?;
    if binding.binding_digest.into_array() != wire.binding.4 {
        return Err(E::ContextMismatch);
    }
    let mut observations = wire.material.into_bytes();
    observations.shrink_to_fit();
    if observations.capacity() as u64 > budget.maximum_material_bytes {
        return Err(E::CapacityExceeded);
    }
    Ok(CellHeadDualTrainingInputsV1 {
        owner_budget: budget,
        request: request::decode(wire.request.as_bytes())?,
        parent,
        binding,
        source_grants: wire
            .source_grants
            .into_iter()
            .map(decode_grant)
            .collect::<Result<_, _>>()?,
        material_observations: observations,
    })
}
pub(super) fn use_digest(
    owners: &CellHeadDualTrainingOwnerBindingV1,
    inputs: &CellHeadDualTrainingInputsV1,
) -> Result<Digest32, E> {
    if inputs.owner_budget != owners.budget || inputs.source_grants != owners.sources {
        return Err(E::ContextMismatch);
    }
    Ok(Digest32::of_parts(&[
        b"hepta.cell-head-training.strict-dual-source.complete-use.v1",
        &owners_bytes(owners)?,
        &encode(
            &inputs_wire(inputs)?,
            owners.budget.maximum_frame_payload_bytes,
        )?,
    ]))
}
pub(super) fn encode_admission(admission: &CellHeadDualTrainingAdmissionV1) -> Result<Vec<u8>, E> {
    encode(
        &AdmissionWire {
            profile: "hepta.cell-head-training.strict-dual-source.admission.v1".into(),
            inputs: inputs_wire(&admission.inputs)?,
            use_digest: admission.use_digest.into_array(),
            source_uses: admission.source_uses.iter().map(auth_wire).collect(),
            model_update: auth_wire(&admission.model_update),
        },
        admission.inputs.owner_budget.maximum_frame_payload_bytes,
    )
}
pub(super) fn decode_admission(
    bytes: &[u8],
    owners: &CellHeadDualTrainingOwnerBindingV1,
) -> Result<CellHeadDualTrainingAdmissionV1, E> {
    owners.validate()?;
    if bytes.len() as u64 > owners.budget.maximum_frame_payload_bytes {
        return Err(E::CapacityExceeded);
    }
    let wire: AdmissionWire<String> =
        serde_json::from_slice(bytes).map_err(|_| E::JournalCorrupt)?;
    if wire.profile != "hepta.cell-head-training.strict-dual-source.admission.v1"
        || wire.source_uses.len() != owners.sources.len()
    {
        return Err(E::JournalCorrupt);
    }
    let admission = CellHeadDualTrainingAdmissionV1 {
        inputs: decode_inputs(wire.inputs)?,
        use_digest: Digest32::from_array(wire.use_digest),
        source_uses: wire
            .source_uses
            .into_iter()
            .map(decode_auth)
            .collect::<Result<_, _>>()?,
        model_update: decode_auth(wire.model_update)?,
    };
    super::material::validate_inputs(owners, &admission.inputs)?;
    if use_digest(owners, &admission.inputs)? != admission.use_digest {
        return Err(E::ContextMismatch);
    }
    for (source, observed) in owners.sources.iter().zip(&admission.source_uses) {
        super::grants::source(source, admission.use_digest, observed)?;
    }
    super::grants::model(owners, admission.use_digest, &admission.model_update)?;
    if encode_admission(&admission)? != bytes {
        return Err(E::JournalCorrupt);
    }
    Ok(admission)
}
