use super::*;

use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

fn node(activation: i64, confidence: u64) -> ActiveEngramNodeV1 {
    ActiveEngramNodeV1 {
        node_id: StableId::new("node:confidence").expect("valid stable id"),
        population: super::super::EngramPopulationV1::SensoryTrace,
        activation: FixedQ32::from_raw(activation),
        confidence: ProbabilityQ32::from_raw(confidence).expect("bounded confidence"),
        support: Vec::new(),
    }
}

fn reply(output: &mut [u8], version: u64, tag: u64, value: u64) {
    for (chunk, word) in output.chunks_exact_mut(8).zip([version, tag, value]) {
        chunk.copy_from_slice(&word.to_le_bytes());
    }
}

#[test]
fn confidence_codec_encodes_original_weights_and_floor_result() {
    let half = FixedQ32::ONE.raw() / 2;
    let nodes = [node(half, 1), node(half, 1)];
    let expected: Vec<u8> = [1_u64, 2, 0, 0, 1 << 31, 1, 1 << 31, 1]
        .into_iter()
        .flat_map(u64::to_le_bytes)
        .collect();
    let result = probability_with(&nodes, |source, output, workspace| {
        assert_eq!(source, expected.as_slice());
        assert_eq!(output.len(), 24);
        assert!(workspace.is_empty());
        reply(output, 1, 0, 1);
        Ok(24)
    });
    assert_eq!(result, super::super::active_confidence(&nodes));
    assert_eq!(result.expect("one final floor").raw(), 1);
}

#[test]
fn confidence_reply_rejects_malformed_or_failed_native_frames() {
    let nodes = [node(FixedQ32::ONE.raw(), 1)];
    for (written, version, tag, value) in [
        (23_u32, 1_u64, 0_u64, 1_u64),
        (25, 1, 0, 1),
        (24, 0, 0, 1),
        (24, 2, 0, 1),
        (24, 1, 2, 0),
        (24, 1, 0, (1_u64 << 32) + 1),
        (24, 1, 1, 1),
        (24, 1, 1, 0),
    ] {
        assert_eq!(
            probability_with(&nodes, |_, output, _| {
                reply(output, version, tag, value);
                Ok(written)
            }),
            Err(EngramErrorV1::Arithmetic),
        );
    }
    assert_eq!(
        probability_with(&nodes, |_, _, _| Err(EngramErrorV1::Arithmetic)),
        Err(EngramErrorV1::Arithmetic),
    );
}

#[test]
fn confidence_codec_rejects_out_of_domain_before_invocation() {
    let oversized = vec![node(1, 1); super::super::MAX_ACTIVE_NODES + 1];
    let negative = [node(-1, 1)];
    let over_unit = [node(FixedQ32::ONE.raw() + 1, 1)];
    for nodes in [
        oversized.as_slice(),
        negative.as_slice(),
        over_unit.as_slice(),
    ] {
        assert_eq!(
            probability_with(nodes, |_, _, _| panic!(
                "invalid input reached native execution"
            )),
            Err(EngramErrorV1::Arithmetic),
        );
    }
}

#[test]
fn confidence_feature_route_matches_original_rust_at_boundaries() {
    let scale = FixedQ32::ONE.raw();
    let full = ProbabilityQ32::ONE.raw();
    let mut unequal = vec![(scale, full); super::super::MAX_ACTIVE_NODES - 1];
    unequal.push((scale - 1, 1));
    let cases: Vec<Vec<(i64, u64)>> = vec![
        vec![],
        vec![(0, full)],
        vec![(1, 0), (2, full)],
        vec![(scale / 2, 1), (scale / 2, 1)],
        vec![(1, 1), (1, 2)],
        vec![(scale, full); super::super::MAX_ACTIVE_NODES],
        unequal,
    ];
    for pairs in cases {
        let nodes: Vec<_> = pairs
            .into_iter()
            .map(|(activation, confidence)| node(activation, confidence))
            .collect();
        assert_eq!(probability(&nodes), super::super::active_confidence(&nodes));
    }
}
