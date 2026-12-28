//! Cold consistency checks; no fit, owner grant, or private batch reconstruction.
use super::Material;
use crate::CellExecutionError as E;
use crate::CellHeadArtifactV1;
use crate::CellHeadDualFeatureBindingV1;
use crate::CellScopeV1;
use crate::MAX_CELL_HEAD_Q24_V1;
use crate::canonical_shared_encoder_feature_digest_v1;
use crate::canonical_shared_encoder_input_digest_v1;
use crate::cell_head_source_set_observations::Hash;
use crate::cell_head_source_set_observations::decode_source_spec;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use std::collections::BTreeMap;
use std::collections::BTreeSet;

pub(crate) struct Facts {
    pub scope: CellScopeV1,
    pub training_rows: usize,
    pub retention_rows: usize,
    pub coverage: BTreeMap<(u8, Hash), Hash>,
    pub steps: u64,
    pub payload: u64,
}
pub(crate) fn validate(
    material: &Material,
    parent: &CellHeadArtifactV1,
    binding: &CellHeadDualFeatureBindingV1,
) -> Result<Facts, E> {
    binding
        .validate_parent(parent)
        .map_err(|_| E::IncompatibleBundle)?;
    let head = parent.head();
    let [agent, cell, run] = &material.scope.0;
    let id = |s: &String| StableId::new(s.clone()).map_err(|_| E::InvalidInput);
    let scope = CellScopeV1 {
        agent_id: id(agent)?,
        cell_id: id(cell)?,
        run_id: id(run)?,
        principal_digest: Digest32::from_array(material.scope.1),
    };
    let mask = super::super::CellHeadDualActionMaskV1::for_head(head)?;
    let expected = [
        Digest32::of_bytes(&parent.to_bytes().map_err(|_| E::InvalidInput)?).into_array(),
        head.head_digest().into_array(),
        binding.binding_digest.into_array(),
        head.encoder_digest().into_array(),
    ];
    if material.profile != super::CELL_HEAD_DUAL_SOURCE_UPDATE_PROFILE_V1
        || material.objective
            != if material.program.is_some() {
                crate::CELL_HEAD_GATED_MARGIN_PROGRAM_PROFILE_V1
            } else {
                crate::CELL_HEAD_DUAL_ACTION_ONLY_RIDGE_PROFILE_V1
            }
        || material.target != expected
        || scope.cell_id != *head.cell_id()
        || scope.principal_digest.is_zero()
        || material.source_frontier == [0; 32]
        || material.source_receipt == [0; 32]
        || material.credit_profile == [0; 32]
        || material.generations[0] != head.generation().get()
        || material.generations[0].checked_add(1) != Some(material.generations[1])
        || !(1..=16).contains(&material.groups.len())
        || !(2..=512).contains(&material.rows.len())
        || material
            .groups
            .windows(2)
            .any(|p| p[0].context >= p[1].context)
        || material
            .rows
            .windows(2)
            .any(|p| (p[0].kind, p[0].row) >= (p[1].kind, p[1].row))
    {
        return Err(E::InvalidInput);
    }
    if let Some(program) = &material.program {
        program.validate_shape(head)?;
    }
    let ridge = f64::from_bits(material.plan.0);
    if !ridge.is_finite()
        || ridge <= 0.0
        || ridge > 1e6
        || !(0..=2 * MAX_CELL_HEAD_Q24_V1).contains(&material.plan.1)
        || material.plan.2 == 0
        || material.plan.3 == 0
        || material.plan.5 > 2 * MAX_CELL_HEAD_Q24_V1 as u64
    {
        return Err(E::InvalidInput);
    }
    let mut coverage = BTreeMap::new();
    let mut interpretation = None;
    for group in &material.groups {
        let spec = decode_source_spec(&group.supervision)?;
        let common = (
            spec.route_policy_digest,
            spec.action_semantics_digest,
            spec.target_recipe_digest,
        );
        if interpretation.is_some_and(|old| old != common)
            || super::context_for(&spec, binding, &scope, parent, &material.objective)?.into_array()
                != group.context
            || group.training_rows.is_empty()
            || group.retention_rows.is_empty()
            || group.training_rows.len() > 256
            || group.retention_rows.len() > 256
            || group.training_rows.windows(2).any(|p| p[0] >= p[1])
            || group.retention_rows.windows(2).any(|p| p[0] >= p[1])
        {
            return Err(E::InvalidInput);
        }
        interpretation = Some(common);
        for (kind, rows) in [(0, &group.training_rows), (1, &group.retention_rows)] {
            for row in rows {
                if *row == [0; 32] || coverage.insert((kind, *row), group.context).is_some() {
                    return Err(E::InvalidInput);
                }
            }
        }
    }
    let mut row_ids = BTreeSet::new();
    let mut inputs = BTreeSet::new();
    let mut observed = BTreeMap::new();
    let mut training_rows = 0;
    let mut retention_rows = 0;
    for row in &material.rows {
        if row.kind > 1
            || row.row == [0; 32]
            || row.source == [0; 32]
            || row.input == [0; 32]
            || row.encoder != expected[3]
            || row.values_q24.len() != head.input_width()
            || row
                .values_q24
                .iter()
                .any(|x| !(-MAX_CELL_HEAD_Q24_V1..=MAX_CELL_HEAD_Q24_V1).contains(x))
            || canonical_shared_encoder_feature_digest_v1(&row.values_q24).into_array()
                != row.features
            || canonical_shared_encoder_input_digest_v1(&row.values_q24).into_array() != row.input
            || !crate::cell_head_ridge::TargetChannels::ActionOnlyOneHot
                .accepts(head.action_width(), &row.targets_q24)
            || row.generations.as_slice()
                != if row.kind == 0 {
                    &material.generations[..1]
                } else {
                    &material.generations[..]
                }
            || !row_ids.insert(row.row)
            || !inputs.insert(row.input)
            || coverage.get(&(row.kind, row.row)) != Some(&row.context)
            || observed.insert((row.kind, row.row), row.context).is_some()
        {
            return Err(E::InvalidInput);
        }
        if let Some(program) = &material.program {
            let active = program.active(&row.values_q24)?;
            if row.kind == 0
                && active.is_none_or(|g| row.targets_q24[program.gates[g].action_index] != 1 << 24)
            {
                return Err(E::InvalidInput);
            }
        }
        if row.kind == 0 {
            training_rows += 1;
        } else {
            retention_rows += 1;
        }
    }
    if observed != coverage
        || !(1..=256).contains(&training_rows)
        || !(1..=256).contains(&retention_rows)
    {
        return Err(E::InvalidInput);
    }
    for (kind, order, count) in [
        (0, &material.training_order, training_rows),
        (1, &material.retention_order, retention_rows),
    ] {
        let ordered: BTreeSet<_> = order.iter().copied().collect();
        let expected: BTreeSet<_> = coverage
            .keys()
            .filter(|(k, _)| *k == kind)
            .map(|(_, row)| *row)
            .collect();
        if order.len() != count || ordered.len() != count || ordered != expected {
            return Err(E::InvalidInput);
        }
    }
    let (n, p, k, r) = (
        training_rows as u64,
        head.input_width() as u64 + 1,
        head.action_width() as u64,
        retention_rows as u64,
    );
    let (solver_payload, solver_terms) = if material.program.is_some() {
        (
            32 * k + 8 * (k + 2) * p,
            n * (k + 2) * (p - 1) + 4 * n * k + (k + 2) * p,
        )
    } else {
        (
            8 * (2 * n * n + 2 * k * n + 4 * n),
            n * n * p + 2 * k * n * p + (n * n * n - n) / 6 + (n + k) * n * (2 * n - 1),
        )
    };
    if solver_payload > material.plan.2 || solver_terms > material.plan.3 {
        return Err(E::CapacityExceeded);
    }
    let steps = solver_terms + 2 * r * (k + 2) * (p - 1) + 2 * r + material.groups.len() as u64;
    // Up to two dense Q24 heads, two exact-capacity changed-index vectors, four
    // conservative JSON buffers (16 bytes/scalar + 64KiB metadata), request
    // encoding and fixed retention scratch. Borrowed/canonical input is separate.
    let artifact_json_bound = 65_536 + 16 * (k + 2) * p;
    let payload = solver_payload
        + 16 * (k + 2) * p
        + 8 * u64::from(mask.scalar_count())
        + 4 * artifact_json_bound
        + 64 * n
        + 8_192
        + 1_024;
    Ok(Facts {
        scope,
        training_rows,
        retention_rows,
        coverage,
        steps,
        payload,
    })
}
