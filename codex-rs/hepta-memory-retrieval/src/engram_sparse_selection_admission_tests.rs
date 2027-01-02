use super::*;
use pretty_assertions::assert_eq;

fn nodes_for(populations: &[EngramPopulationV1]) -> Vec<EngramNodeV1> {
    populations
        .iter()
        .enumerate()
        .map(|(index, population)| {
            node(
                &format!("admission:{index:04}"),
                *population,
                vec![support(index as u64 + 1)],
                FixedQ32::ZERO,
            )
        })
        .collect()
}

fn assert_refused(
    nodes: &[EngramNodeV1],
    raw: &[FixedQ32],
    policy: &EngramDynamicsPolicyV1,
    values: &[u64],
) {
    let mut activation = (0..nodes.len())
        .map(|index| FixedQ32::from_raw(index as i64 + 17))
        .collect::<Vec<_>>();
    let before = (
        nodes.to_vec(),
        raw.to_vec(),
        activation.clone(),
        policy.clone(),
    );
    let result = sparse_selection::select_with(
        nodes,
        raw,
        &mut activation,
        policy,
        |source, output, workspace| {
            assert_eq!(source.len(), 40 + 16 * nodes.len());
            assert_eq!(workspace.len(), 56 + 16 * nodes.len());
            assert_eq!(values.len(), nodes.len());
            for (target, value) in output.chunks_exact_mut(8).zip(
                [1, nodes.len() as u64]
                    .into_iter()
                    .chain(values.iter().copied()),
            ) {
                target.copy_from_slice(&value.to_le_bytes());
            }
            Ok(output.len() as u32)
        },
    );
    assert_eq!(
        (
            result,
            nodes.to_vec(),
            raw.to_vec(),
            activation,
            policy.clone()
        ),
        (
            Err(EngramErrorV1::Arithmetic),
            before.0,
            before.1,
            before.2,
            before.3
        ),
    );
}

#[test]
fn native_reply_admission_rejects_global_active_budget() {
    let nodes = nodes_for(&[
        EngramPopulationV1::SensoryTrace,
        EngramPopulationV1::SemanticConcept,
    ]);
    let mut policy = EngramDynamicsPolicyV1::product_default().expect("product policy");
    policy.maximum_active_nodes = 1;
    assert_refused(&nodes, &[FixedQ32::ONE; 2], &policy, &[1_u64 << 32; 2]);
}

#[test]
fn native_reply_admission_rejects_population_active_budget() {
    let nodes = nodes_for(&[EngramPopulationV1::SensoryTrace; 2]);
    let mut policy = EngramDynamicsPolicyV1::product_default().expect("product policy");
    policy.maximum_active_per_population = 1;
    assert_refused(&nodes, &[FixedQ32::ONE; 2], &policy, &[1_u64 << 32; 2]);
}

#[test]
fn native_reply_admission_rejects_activation_above_original_row() {
    let nodes = nodes_for(&[
        EngramPopulationV1::SensoryTrace,
        EngramPopulationV1::EpisodicBinding,
        EngramPopulationV1::SemanticConcept,
        EngramPopulationV1::ProceduralSkill,
    ]);
    let unit = 1_u64 << 32;
    let raw = [i64::MIN, 0, 1, unit as i64 - 1].map(FixedQ32::from_raw);
    let policy = EngramDynamicsPolicyV1::product_default().expect("product policy");
    for values in [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 2, 0], [0, 0, 0, unit]] {
        assert_refused(&nodes, &raw, &policy, &values);
    }
}

#[test]
fn native_reply_admission_preserves_full_signed_raw_domain() {
    let nodes = nodes_for(&EngramPopulationV1::ALL[..6]);
    let unit = 1_i64 << 32;
    let raw = [i64::MIN, -1, 0, 1, unit, i64::MAX].map(FixedQ32::from_raw);
    let mut activation = [FixedQ32::ONE; 6];
    let policy = EngramDynamicsPolicyV1::product_default().expect("product policy");
    sparse_select(&nodes, &raw, &mut activation, &policy).expect("bounded native selection");
    assert_eq!(activation, [0, 0, 0, 1, unit, unit].map(FixedQ32::from_raw));
}
