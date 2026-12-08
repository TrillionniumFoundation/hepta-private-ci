//! Complete descriptive rows, never a decoder for private Encoder batches.
use super::CELL_HEAD_DUAL_SOURCE_UPDATE_PROFILE_V1;
use super::CellHeadDualSourceGroupV1;
use crate::CellExecutionError as E;
use crate::CellHeadArtifactV1;
use crate::CellHeadDualFeatureBindingV1;
use crate::CellHeadUpdateDatasetV1;
use crate::CellHeadUpdatePlanV1;
use crate::CellScopeV1;
use crate::cell_head_source_set_observations::Hash;
use crate::cell_head_source_set_observations::SourceSpec;
use crate::cell_head_source_set_observations::source_spec;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

#[path = "cell_head_dual_update_material_validate.rs"]
mod validate;
pub(crate) use validate::Facts;
pub(crate) use validate::validate;

pub(crate) const MAX_MATERIAL: usize = 1_048_576;
pub(crate) type Scope = ([String; 3], Hash);
pub(crate) type Plan = (u64, i64, u64, u64, u128, u64);

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct Row {
    pub kind: u8,
    pub context: Hash,
    pub row: Hash,
    pub source: Hash,
    pub encoder: Hash,
    pub generations: Vec<u64>,
    pub input: Hash,
    pub features: Hash,
    pub values_q24: Vec<i64>,
    pub targets_q24: Vec<i64>,
}
#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct Group {
    pub context: Hash,
    pub supervision: SourceSpec,
    pub training_rows: Vec<Hash>,
    pub retention_rows: Vec<Hash>,
}
#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct Material {
    pub profile: String,
    pub objective: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub program: Option<crate::CellHeadGatedMarginProgramV1>,
    pub scope: Scope,
    // Parent artifact, head, action binding and encoder.
    pub target: [Hash; 4],
    pub generations: [u64; 2],
    pub source_frontier: Hash,
    pub source_receipt: Hash,
    pub credit_profile: Hash,
    pub plan: Plan,
    pub groups: Vec<Group>,
    pub training_order: Vec<Hash>,
    pub retention_order: Vec<Hash>,
    pub rows: Vec<Row>,
}
pub(crate) fn encode<T: Serialize>(value: &T, maximum: usize) -> Result<Vec<u8>, E> {
    crate::cell_head_update::observations::encode_json(value, maximum)
}
pub(crate) fn context(
    spec: &crate::CellActionHeadTrainingSpecV1,
    binding: &CellHeadDualFeatureBindingV1,
    scope: &CellScopeV1,
    parent: &CellHeadArtifactV1,
) -> Result<Digest32, E> {
    context_for(
        spec,
        binding,
        scope,
        parent,
        crate::CELL_HEAD_DUAL_ACTION_ONLY_RIDGE_PROFILE_V1,
    )
}
pub(crate) fn context_for(
    spec: &crate::CellActionHeadTrainingSpecV1,
    binding: &CellHeadDualFeatureBindingV1,
    scope: &CellScopeV1,
    parent: &CellHeadArtifactV1,
    objective: &str,
) -> Result<Digest32, E> {
    binding.validate_parent(parent)?;
    if scope.cell_id != binding.head_cell_id
        || scope.principal_digest.is_zero()
        || spec.source_scope.principal_digest.is_zero()
        || [
            spec.route_policy_digest,
            spec.action_semantics_digest,
            spec.target_recipe_digest,
        ]
        .into_iter()
        .any(Digest32::is_zero)
    {
        return Err(E::InvalidInput);
    }
    Ok(Digest32::of_bytes(&encode(
        &(
            "hepta.cell.dual-action-only.source-context.v1",
            objective,
            super::CELL_HEAD_DUAL_FEATURE_BINDING_PROFILE_V1,
            binding.binding_digest.into_array(),
            scope.digest().into_array(),
            source_spec(spec),
        ),
        MAX_MATERIAL,
    )?))
}
pub(crate) fn scope_wire(scope: &CellScopeV1) -> Scope {
    (
        [
            scope.agent_id.to_string(),
            scope.cell_id.to_string(),
            scope.run_id.to_string(),
        ],
        scope.principal_digest.into_array(),
    )
}
pub(crate) fn build(
    parent: &CellHeadArtifactV1,
    binding: &CellHeadDualFeatureBindingV1,
    data: &CellHeadUpdateDatasetV1,
    plan: &CellHeadUpdatePlanV1,
    sources: &[CellHeadDualSourceGroupV1],
    program: Option<&crate::CellHeadGatedMarginProgramV1>,
) -> Result<Material, E> {
    let objective = if program.is_some() {
        crate::CELL_HEAD_GATED_MARGIN_PROGRAM_PROFILE_V1
    } else {
        crate::CELL_HEAD_DUAL_ACTION_ONLY_RIDGE_PROFILE_V1
    };
    let head = parent.head();
    let next = head.generation().next().map_err(|_| E::InvalidInput)?;
    let mut groups = Vec::with_capacity(sources.len());
    for source in sources {
        let mut training_rows: Vec<_> = source
            .training_rows
            .iter()
            .map(|r| r.into_array())
            .collect();
        let mut retention_rows: Vec<_> = source
            .retention_rows
            .iter()
            .map(|r| r.into_array())
            .collect();
        training_rows.sort();
        retention_rows.sort();
        groups.push(Group {
            context: context_for(&source.supervision, binding, &data.scope, parent, objective)?
                .into_array(),
            supervision: source_spec(&source.supervision),
            training_rows,
            retention_rows,
        });
    }
    groups.sort_by_key(|g| g.context);
    let assignment = |kind: u8, id: Digest32| -> Result<Hash, E> {
        let mut found = groups.iter().filter(|g| {
            let rows = if kind == 0 {
                &g.training_rows
            } else {
                &g.retention_rows
            };
            rows.binary_search(&id.into_array()).is_ok()
        });
        let context = found.next().ok_or(E::InvalidInput)?.context;
        if found.next().is_some() {
            return Err(E::InvalidInput);
        }
        Ok(context)
    };
    let mut rows = Vec::with_capacity(data.training.len() + data.retention.len());
    for row in &data.training {
        rows.push(Row {
            kind: 0,
            context: assignment(0, row.row_id)?,
            row: row.row_id.into_array(),
            source: row.source_digest.into_array(),
            encoder: row.features.encoder_digest().into_array(),
            generations: vec![head.generation().get()],
            input: row.features.input_digest().into_array(),
            features: row.features.feature_digest().into_array(),
            values_q24: row.features.feature_vector_q24().to_vec(),
            targets_q24: row.targets_q24.clone(),
        });
    }
    for row in &data.retention {
        rows.push(Row {
            kind: 1,
            context: assignment(1, row.row_id)?,
            row: row.row_id.into_array(),
            source: row.source_digest.into_array(),
            encoder: row.parent_features.encoder_digest().into_array(),
            generations: vec![head.generation().get(), next.get()],
            input: row.parent_features.input_digest().into_array(),
            features: row.parent_features.feature_digest().into_array(),
            values_q24: row.parent_features.feature_vector_q24().to_vec(),
            targets_q24: row.targets_q24.clone(),
        });
    }
    rows.sort_by_key(|r| (r.kind, r.row));
    Ok(Material {
        profile: CELL_HEAD_DUAL_SOURCE_UPDATE_PROFILE_V1.into(),
        objective: objective.into(),
        program: program.cloned(),
        scope: scope_wire(&data.scope),
        target: [
            Digest32::of_bytes(&parent.to_bytes().map_err(|_| E::InvalidInput)?).into_array(),
            head.head_digest().into_array(),
            binding.binding_digest.into_array(),
            head.encoder_digest().into_array(),
        ],
        generations: [head.generation().get(), next.get()],
        source_frontier: data.source_frontier.into_array(),
        source_receipt: data.source_receipt_digest.into_array(),
        credit_profile: data.credit_profile_digest.into_array(),
        plan: (
            plan.ridge.ridge.to_bits(),
            plan.ridge.maximum_parameter_delta_q24,
            plan.ridge.maximum_solver_payload_bytes,
            plan.ridge.maximum_solver_multiply_adds,
            plan.maximum_retention_error_increase_q48,
            plan.maximum_retention_output_delta_q24,
        ),
        groups,
        training_order: data
            .training
            .iter()
            .map(|r| r.row_id.into_array())
            .collect(),
        retention_order: data
            .retention
            .iter()
            .map(|r| r.row_id.into_array())
            .collect(),
        rows,
    })
}
pub(crate) fn base_digest(material: &Material) -> Result<Digest32, E> {
    Ok(Digest32::of_bytes(&encode(
        &(
            "hepta.cell.dual-action-only.source-retention-binding.v1",
            &material.objective,
            &material.scope,
            material.target,
            material.generations,
            &material.groups,
        ),
        MAX_MATERIAL,
    )?))
}
