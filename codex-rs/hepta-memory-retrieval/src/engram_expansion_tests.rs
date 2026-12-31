//! Exercise the typed boundary and compare actual owner types with the frozen implementation.
//! Mock replies test admission only; the hia-native lane also invokes the real linked kernel.

use super::*;
use pretty_assertions::assert_eq;
use std::cell::Cell;

#[allow(dead_code)]
mod original {
    use super::EngramSnapshotV1;
    use super::FixedQ32;
    use super::SynapseRelationV1;

    include!(
        "../../../hia/tests/fixtures/memory_engram_expansion/original_indexed_snapshot.rs.txt"
    );

    pub(super) fn apply(
        snapshot: &EngramSnapshotV1,
        endpoints: &[(u16, u16)],
        distance: &mut [u8],
        hops: u8,
    ) {
        IndexedSnapshot {
            snapshot,
            endpoints: endpoints.to_vec(),
            offsets: Vec::new(),
        }
        .expand(distance, hops);
    }
}

const RELATIONS: [SynapseRelationV1; 8] = [
    SynapseRelationV1::Associative,
    SynapseRelationV1::Temporal,
    SynapseRelationV1::Causal,
    SynapseRelationV1::Procedural,
    SynapseRelationV1::Predictive,
    SynapseRelationV1::Supports,
    SynapseRelationV1::Inhibitory,
    SynapseRelationV1::Contradicts,
];

fn id(value: &str) -> StableId {
    StableId::new(value).unwrap_or_else(|error| panic!("valid fixture ID: {error}"))
}

fn snapshot(count: usize, rows: &[(u16, u16, SynapseRelationV1, i64)]) -> EngramSnapshotV1 {
    let generation = Digest32::of_bytes(b"engram-expansion-generation");
    let support = Digest32::of_bytes(b"engram-expansion-support");
    let nodes = (0..count)
        .map(|index| EngramNodeV1 {
            node_id: id(&format!("expansion-node:{index:04}")),
            population: EngramPopulationV1::SemanticConcept,
            support: vec![EngramSupportV1 {
                record_id: id(&format!("expansion-record:{index:04}")),
                record_revision: Revision::new(1).expect("fixture revision"),
            }],
            threshold: FixedQ32::ZERO,
            confidence: ProbabilityQ32::ONE,
            generation_vector_digest: generation,
        })
        .collect::<Vec<_>>();
    let synapses = rows
        .iter()
        .map(|&(source, target, relation, weight)| SynapseV1 {
            source_node_id: nodes[usize::from(source)].node_id.clone(),
            target_node_id: nodes[usize::from(target)].node_id.clone(),
            relation,
            weight: FixedQ32::from_raw(weight),
            support_digest: support,
            generation_vector_digest: generation,
        })
        .collect();
    // The private expand domain includes repeated/self edges and all signed weights.
    // Production snapshot validation still rejects its original invalid public inputs.
    EngramSnapshotV1 {
        generation_vector_digest: generation,
        engram_generation_digest: Digest32::of_bytes(b"engram-expansion"),
        nodes,
        synapses,
        snapshot_digest: Digest32::of_bytes(b"engram-expansion-snapshot"),
        authority: AuthorityPosture::DENY_ALL,
    }
}

fn indexed<'a>(
    snapshot: &'a EngramSnapshotV1,
    rows: &[(u16, u16, SynapseRelationV1, i64)],
) -> IndexedSnapshot<'a> {
    IndexedSnapshot {
        snapshot,
        endpoints: rows
            .iter()
            .map(|&(source, target, _, _)| (source, target))
            .collect(),
        offsets: Vec::new(),
    }
}

fn reply(source: &[u8], distance: &[u8]) -> Vec<u8> {
    let mut body = source[..64].to_vec();
    for &value in distance {
        body.extend_from_slice(&u64::from(value).to_le_bytes());
    }
    body
}

fn assert_case(distance: &[u8], hops: u8, rows: &[(u16, u16, SynapseRelationV1, i64)]) {
    let snapshot = snapshot(distance.len(), rows);
    let snapshot_before = snapshot.clone();
    let graph = indexed(&snapshot, rows);
    let endpoints_before = graph.endpoints.clone();
    let mut expected = distance.to_vec();
    original::apply(&snapshot, &graph.endpoints, &mut expected, hops);

    let mut default = distance.to_vec();
    graph.expand(&mut default, hops);
    assert_eq!(default, expected);

    let mut admitted = distance.to_vec();
    let result =
        expansion::expand_with(&graph, &mut admitted, hops, |source, output, workspace| {
            assert!(workspace.is_empty());
            assert_eq!(source.len(), 64 + 8 * distance.len() + 16 * rows.len());
            assert!(source.len() <= 1_048_576 && output.len() <= 1_048_576);
            assert_eq!(output.len(), 64 + 8 * distance.len());
            let actual_edges = source[64 + 8 * distance.len()..]
                .chunks_exact(16)
                .map(|row| {
                    (
                        u64::from_le_bytes(row[..8].try_into().expect("endpoint word")),
                        i64::from_le_bytes(row[8..].try_into().expect("complete signed weight")),
                    )
                })
                .collect::<Vec<_>>();
            let expected_edges = rows
                .iter()
                .map(|&(source, target, relation, weight)| {
                    (
                        u64::from(source)
                            | (u64::from(target) << 16)
                            | (u64::from(relation_code(relation)) << 32),
                        weight,
                    )
                })
                .collect::<Vec<_>>();
            assert_eq!(actual_edges, expected_edges);
            output.copy_from_slice(&reply(source, &expected));
            Ok::<u32, ()>(u32::try_from(output.len()).expect("bounded reply"))
        });
    assert_eq!(result, Ok(()));
    assert_eq!(admitted, expected);

    #[cfg(feature = "hia-native")]
    {
        let mut actual = distance.to_vec();
        assert_eq!(expansion::expand(&graph, &mut actual, hops), Ok(()));
        assert_eq!(actual, expected);
    }
    assert_eq!(snapshot, snapshot_before);
    assert_eq!(graph.endpoints, endpoints_before);
}

#[test]
fn expansion_preserves_original_direction_weight_and_distance_semantics() {
    let patterns = [
        [0, 255, 255],
        [255, 0, 255],
        [255, 255, 0],
        [0, 1, 255],
        [1, 255, 255],
        [255, 255, 255],
        [0, 0, 255],
        [0, 1, 2],
    ];
    for relation in RELATIONS {
        for weight in [0, 1, -1, 1_i64 << 32, -(1_i64 << 32), i64::MIN, i64::MAX] {
            let rows = [
                (0, 1, relation, weight),
                (1, 2, relation, weight),
                (0, 1, relation, weight),
                (2, 2, relation, weight),
            ];
            for hops in [0, 1, 2, 255] {
                for distance in patterns {
                    assert_case(&distance, hops, &rows);
                }
            }
        }
    }
    assert_case(&[], 255, &[]);
    assert_case(&[0, 255, 1], 2, &[]);
    assert_case(&[0, 1, 255], 255, &[(1, 2, SynapseRelationV1::Causal, 1)]);
}

#[test]
fn expansion_preserves_full_u8_hops_and_original_sentinel() {
    for count in [254_u16, 255, 256, 257] {
        let rows = (0..count - 1)
            .map(|index| (index, index + 1, SynapseRelationV1::Causal, -1))
            .collect::<Vec<_>>();
        let mut distance = vec![u8::MAX; usize::from(count)];
        distance[0] = 0;
        for hops in [0, 1, 2, 254, 255] {
            assert_case(&distance, hops, &rows);
            let reverse = rows.iter().copied().rev().collect::<Vec<_>>();
            assert_case(&distance, hops, &reverse);
        }
    }
}

#[test]
fn expansion_executes_complete_original_node_and_synapse_capacities() {
    let rows = (0..MAX_ENGRAM_SYNAPSES)
        .map(|index| {
            (
                u16::try_from(index % MAX_ENGRAM_NODES).expect("bounded node"),
                u16::try_from((index + 1) % MAX_ENGRAM_NODES).expect("bounded node"),
                RELATIONS[index % RELATIONS.len()],
                if index % 3 == 0 { i64::MAX } else { i64::MIN },
            )
        })
        .collect::<Vec<_>>();
    let mut distance = vec![u8::MAX; MAX_ENGRAM_NODES];
    distance[0] = 0;
    assert_case(&distance, 2, &rows);
    assert_case(&distance, 0, &rows);
    assert_case(&distance, 255, &[]);
}

#[test]
fn expansion_admits_every_reply_before_publishing_any_distance() {
    let rows = [
        (0, 1, SynapseRelationV1::Causal, -1),
        (1, 3, SynapseRelationV1::Associative, 1),
    ];
    let snapshot = snapshot(4, &rows);
    let graph = indexed(&snapshot, &rows);
    let before = [0, 255, 7, 255];
    let mut expected = before.to_vec();
    original::apply(&snapshot, &graph.endpoints, &mut expected, 2);
    assert_eq!(expected, [0, 1, 7, 2]);
    // A valid earlier row followed by a malformed final row must never publish a prefix.
    for (word, corrupt) in [
        (0, 2_u64),
        (1, 3),
        (2, 3),
        (3, 1),
        (4, 1),
        (8, 1),
        (9, 0),
        (9, 3),
        (10, 8),
        (11, 256),
        (11, u64::MAX),
    ] {
        let mut actual = before;
        let result = expansion::expand_with(&graph, &mut actual, 2, |source, output, _| {
            output.copy_from_slice(&reply(source, &expected));
            output[word * 8..word * 8 + 8].copy_from_slice(&corrupt.to_le_bytes());
            Ok::<u32, ()>(u32::try_from(output.len()).expect("bounded reply"))
        });
        assert_eq!(result, Err(EngramErrorV1::Arithmetic));
        assert_eq!(actual, before);
    }
    for written in [0_u32, 95, 97, u32::MAX - 1, u32::MAX] {
        let mut actual = before;
        let result = expansion::expand_with(&graph, &mut actual, 2, |source, output, _| {
            output.copy_from_slice(&reply(source, &expected));
            Ok::<u32, ()>(written)
        });
        assert_eq!(result, Err(EngramErrorV1::Arithmetic));
        assert_eq!(actual, before);
    }
    let mut actual = before;
    let result = expansion::expand_with(&graph, &mut actual, 2, |_, output, _| {
        output.fill(0xA5);
        Err::<u32, ()>(())
    });
    assert_eq!(result, Err(EngramErrorV1::Arithmetic));
    assert_eq!(actual, before);
}

#[test]
fn expansion_rejects_created_reachability_without_hops_edges_or_seeds() {
    for (hops, distance, rows) in [
        (0, [0, 255], vec![(0, 1, SynapseRelationV1::Associative, 1)]),
        (2, [0, 255], vec![]),
        (2, [0, 255], vec![(0, 1, SynapseRelationV1::Associative, 0)]),
        (2, [1, 255], vec![(0, 1, SynapseRelationV1::Associative, 1)]),
    ] {
        let snapshot = snapshot(2, &rows);
        let graph = indexed(&snapshot, &rows);
        let mut actual = distance;
        let result = expansion::expand_with(&graph, &mut actual, hops, |source, output, _| {
            output.copy_from_slice(&reply(source, &[distance[0], 1]));
            Ok::<u32, ()>(u32::try_from(output.len()).expect("bounded reply"))
        });
        assert_eq!(result, Err(EngramErrorV1::Arithmetic));
        assert_eq!(actual, distance);
    }
}

#[test]
fn expansion_rejects_inconsistent_graph_before_native_invocation() {
    let rows = [(0, 1, SynapseRelationV1::Causal, 1)];
    let graph_snapshot = snapshot(2, &rows);
    for (endpoints, before) in [
        (vec![], vec![0, 255]),
        (vec![(0, 2)], vec![0, 255]),
        (vec![(2, 1)], vec![0, 255]),
        (vec![(0, 1)], vec![0]),
    ] {
        let graph = IndexedSnapshot {
            snapshot: &graph_snapshot,
            endpoints,
            offsets: Vec::new(),
        };
        let mut actual = before.clone();
        let called = Cell::new(false);
        let result = expansion::expand_with(&graph, &mut actual, 2, |_, _, _| {
            called.set(true);
            Ok::<u32, ()>(0)
        });
        assert_eq!(result, Err(EngramErrorV1::Arithmetic));
        assert_eq!(actual, before);
        assert!(!called.get());
    }
    let oversized_nodes = snapshot(MAX_ENGRAM_NODES + 1, &[]);
    let oversized_rows = vec![rows[0]; MAX_ENGRAM_SYNAPSES + 1];
    let oversized_edges = snapshot(2, &oversized_rows);
    for graph in [
        indexed(&oversized_nodes, &[]),
        indexed(&oversized_edges, &oversized_rows),
    ] {
        let mut distance = vec![u8::MAX; graph.snapshot.nodes.len()];
        let before = distance.clone();
        let called = Cell::new(false);
        let result = expansion::expand_with(&graph, &mut distance, 2, |_, _, _| {
            called.set(true);
            Ok::<u32, ()>(0)
        });
        assert_eq!(result, Err(EngramErrorV1::Arithmetic));
        assert_eq!(distance, before);
        assert!(!called.get());
    }
}
