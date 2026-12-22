use codex_hepta_types::CellRoleV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use crate::RepresentationAdapterV1;
use crate::MemoryReadAdapterV1;
use crate::PredictorAdapterV1;
use crate::ValueAdapterV1;
use crate::EvaluatorAdapterV1;
use crate::DecisionAdapterV1;
use crate::CELL_ROLE_ADAPTER_SCHEMA_V1;
use crate::adapter_context::digest_bytes;

/// Returns the stable role-to-owner mapping used by capability profiles.
pub fn default_owner_module(role: CellRoleV1) -> StableId {
    let owner = match role {
        CellRoleV1::Representation => RepresentationAdapterV1::OWNER_MODULE,
        CellRoleV1::MemoryRead => MemoryReadAdapterV1::OWNER_MODULE,
        CellRoleV1::Predictor => PredictorAdapterV1::OWNER_MODULE,
        CellRoleV1::Value => ValueAdapterV1::OWNER_MODULE,
        CellRoleV1::Evaluator => EvaluatorAdapterV1::OWNER_MODULE,
        CellRoleV1::Decision => DecisionAdapterV1::OWNER_MODULE,
        CellRoleV1::Planner => "hepta-automation::taskflow-circuit",
        CellRoleV1::Router => "hepta-cns::route-owner",
        CellRoleV1::ActionProposal => "hepta-intuition::action-proposal",
        CellRoleV1::Plasticity => "hepta-neuron::plasticity",
        CellRoleV1::Communication => "hepta-cns::message-owner",
    };
    match StableId::new(owner) {
        Ok(id) => id,
        Err(_) => unreachable!("static owner module IDs are valid"),
    }
}

/// Small helper used by capability registration and tests. It is deliberately
/// a type-level description: registration remains owned by the host.
pub fn role_schema_digest(role: CellRoleV1) -> Digest32 {
    digest_bytes(
        b"hepta.cell-role.schema.v1",
        &[CELL_ROLE_ADAPTER_SCHEMA_V1.as_bytes(), &[role.tag()]],
    )
}

