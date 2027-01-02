use super::*;

use codex_hepta_contracts::Sha256Digest;
use pretty_assertions::assert_eq;

use super::super::canonical_generation_from_projection;
use super::super::canonical_generation_from_projection_reference;

fn projection() -> (Vec<ProjectionNode>, Vec<ProjectionEdge>) {
    let first = ProjectionNode {
        node_id: "occ:a".to_string(),
        canonical_entity_id: "entity:a".to_string(),
        entity_type: "kind".to_string(),
        label: "complete label".to_string(),
        valid_from: -1,
        valid_to: None,
        memory_id: "memory:a".to_string(),
        memory_revision: 1,
        source_id: "source:a".to_string(),
        source_revision: -1,
    };
    let mut second = first.clone();
    second.node_id = "occ:b".to_string();
    second.canonical_entity_id = "entity:b".to_string();
    let edge = ProjectionEdge {
        edge_id: "edge:a".to_string(),
        canonical_relation_id: "relation:a".to_string(),
        from_node_id: first.node_id.clone(),
        to_node_id: second.node_id.clone(),
        relation: "完整 relation".to_string(),
        valid_from: -1,
        valid_to: None,
        memory_id: "memory:a".to_string(),
        memory_revision: 1,
        source_id: "source:a".to_string(),
        source_revision: -1,
    };
    (vec![first, second], vec![edge])
}

fn compare(generation: u64, nodes: &[ProjectionNode], edges: &[ProjectionEdge]) {
    let source = Sha256Digest::for_bytes(b"complete canonical projection differential");
    let vector = Digest32::of_bytes(b"complete source vector");
    let expected =
        canonical_generation_from_projection_reference(generation, &source, vector, nodes, edges)
            .map_err(|error| format!("{error:?}"));
    let actual = canonical_generation_from_projection(generation, &source, vector, nodes, edges)
        .map_err(|error| format!("{error:?}"));
    assert_eq!(
        actual, expected,
        "complete generation or original first error"
    );
}

fn native_packet(nodes: &[ProjectionNode], edges: &[ProjectionEdge]) -> encode::Packet {
    let mut packet = encode::encode(nodes, edges).expect("complete typed source");
    let written = codex_utils_hia_native::memory_projection_canonicalize(
        &packet.source,
        &mut packet.output,
        &mut packet.workspace,
    )
    .expect("real fixed HIA symbol");
    assert_eq!(
        decode::header(&packet.output, written, nodes.len(), edges.len()).expect("reply"),
        0
    );
    packet
}

fn put(bytes: &mut [u8], offset: usize, value: u64) {
    bytes[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
}

#[test]
fn complete_fields_ordering_and_signed_options_match_original_calculation() {
    for case in 0..28 {
        let (mut nodes, mut edges) = projection();
        match case {
            0 => {}
            1 => nodes.reverse(),
            2 => nodes[0].node_id.push_str(":changed"),
            3 => nodes[0].canonical_entity_id.push_str(":changed"),
            4 => nodes[0].entity_type.push_str("\0类型"),
            5 => nodes[0].label.push_str("\0🙂完整"),
            6 => nodes[0].memory_id.push_str("\0memory"),
            7 => nodes[0].memory_revision = i64::MAX,
            8 => nodes[0].source_id.push_str("\0source"),
            9 => nodes[0].source_revision = i64::MIN,
            10 => nodes[0].valid_from = i64::MIN,
            11 => nodes[0].valid_to = Some(i64::MIN),
            12 => nodes[0].valid_to = Some(i64::MAX),
            13 => edges[0].edge_id.push_str(":changed"),
            14 => edges[0].canonical_relation_id.push_str("\0ignored"),
            15 => edges[0].from_node_id = nodes[1].node_id.clone(),
            16 => edges[0].to_node_id = nodes[0].node_id.clone(),
            17 => edges[0].relation.push_str("\0完整"),
            18 => edges[0].memory_id.push_str("\0memory"),
            19 => edges[0].memory_revision = i64::MAX,
            20 => edges[0].source_id.push_str("\0source"),
            21 => edges[0].source_revision = i64::MIN,
            22 => edges[0].valid_from = i64::MIN,
            23 => edges[0].valid_to = Some(i64::MIN),
            24 => edges[0].valid_to = Some(i64::MAX),
            25 => {
                nodes.clear();
                edges.clear();
            }
            26 => edges.clear(),
            27 => {
                nodes[0].valid_from = 2;
                nodes[0].valid_to = Some(1);
            }
            _ => unreachable!("finite whole-field corpus"),
        }
        compare(/*generation*/ 1, &nodes, &edges);
    }
}

#[test]
fn complete_first_errors_precede_later_generation_and_row_errors() {
    for value in [
        "".to_string(),
        "a".repeat(129),
        "bad\0?".to_string(),
        "bad?".to_string(),
    ] {
        for target in 0..3 {
            let (mut nodes, mut edges) = projection();
            match target {
                0 => {
                    nodes[0].canonical_entity_id.clone_from(&value);
                    nodes[0].node_id.clear();
                }
                1 => {
                    nodes[0].node_id.clone_from(&value);
                    nodes[0].memory_revision = -1;
                }
                2 => {
                    edges[0].edge_id.clone_from(&value);
                    edges[0].memory_revision = -1;
                }
                _ => unreachable!("finite identifier targets"),
            }
            compare(/*generation*/ 0, &nodes, &edges);
        }
    }
    for case in 0..10 {
        let (mut nodes, mut edges) = projection();
        match case {
            0 => nodes[0].memory_revision = -1,
            1 => nodes[0].memory_revision = 0,
            2 => edges[0].memory_revision = -1,
            3 => edges[0].memory_revision = 0,
            4 => {
                edges[0].from_node_id.clear();
                edges[0].to_node_id.clear();
                edges[0].edge_id.clear();
            }
            5 => {
                edges[0].to_node_id.clear();
                edges[0].edge_id.clear();
            }
            6 => {
                nodes[1].canonical_entity_id = nodes[0].canonical_entity_id.clone();
                nodes[1].entity_type.push('!');
            }
            7 => {
                nodes[1].canonical_entity_id = nodes[0].canonical_entity_id.clone();
                nodes[1].label.push('!');
            }
            8 => {
                nodes[0].canonical_entity_id = "z".to_string();
                nodes[0].node_id.clear();
                nodes[1].canonical_entity_id.clear();
            }
            9 => {}
            _ => unreachable!("finite original rejection ordering"),
        }
        compare(/*generation*/ 0, &nodes, &edges);
    }
}

#[test]
fn duplicate_occurrence_last_value_and_duplicate_supports_remain_exact() {
    let (mut nodes, mut edges) = projection();
    let mut last = nodes[0].clone();
    last.canonical_entity_id = "entity:last".to_string();
    nodes.push(last);
    compare(/*generation*/ 1, &nodes, &edges);
    edges.push(edges[0].clone());
    compare(/*generation*/ 1, &nodes, &edges);
    for (index, edge) in edges.iter_mut().enumerate() {
        edge.memory_revision = i64::try_from(index + 1).expect("bounded revision");
    }
    edges.reverse();
    compare(/*generation*/ 1, &nodes, &edges);
}

#[test]
fn complete_payload_beyond_one_mib_is_not_shortened() {
    let (mut nodes, mut edges) = projection();
    nodes[0].label = "a".repeat(1_048_579);
    edges[0].relation = "b".repeat(1_048_581);
    compare(/*generation*/ 1, &nodes, &edges);
    nodes[0].label.push('z');
    edges[0].relation.push('y');
    compare(/*generation*/ 1, &nodes, &edges);
}

#[test]
fn full_ten_thousand_nodes_fifty_thousand_edges_match_complete_original() {
    let (base_nodes, base_edges) = projection();
    let nodes = (0..10_000)
        .map(|index| {
            let mut node = base_nodes[0].clone();
            node.node_id = format!("occ:{index:05}");
            node.canonical_entity_id = format!("entity:{index:05}");
            node
        })
        .collect::<Vec<_>>();
    let edges = (0..50_000)
        .map(|index| {
            let mut edge = base_edges[0].clone();
            edge.edge_id = format!("edge:{index:05}");
            edge.from_node_id = nodes[index % nodes.len()].node_id.clone();
            edge.to_node_id = nodes[(index + 1) % nodes.len()].node_id.clone();
            edge
        })
        .collect::<Vec<_>>();
    compare(/*generation*/ 1, &nodes, &edges);
}

#[test]
fn canonical_count_ceiling_is_not_an_occurrence_ceiling() {
    let (base, _) = projection();
    let nodes = (0..65_537)
        .map(|index| {
            let mut node = base[index % 2].clone();
            node.node_id = format!("occ:{index:05}");
            node
        })
        .collect::<Vec<_>>();
    compare(/*generation*/ 1, &nodes, &[]);
}

#[test]
fn malformed_complete_permutations_and_groups_fail_before_materialization() {
    let (mut nodes, edges) = projection();
    let mut duplicate = nodes[0].clone();
    duplicate.node_id = "occ:c".to_string();
    nodes.push(duplicate);
    let packet = native_packet(&nodes, &edges);
    let arrays = encode::WORK_HEADER + encode::ROW * (nodes.len() + edges.len());
    let changes = [
        (arrays, u64::MAX),
        (
            arrays + 8,
            decode::word(&packet.workspace, arrays).expect("first node"),
        ),
        (arrays + 8 * nodes.len(), 1),
        (arrays + 16 * (nodes.len() + edges.len()), u64::MAX),
        (decode::node_base(0), 1),
        (decode::node_base(0) + 16, u64::MAX),
        (decode::node_base(2) + 8, 1),
        (decode::edge_base(nodes.len(), 0) + 8, 1),
        (decode::edge_base(nodes.len(), 0) + 24, u64::MAX),
    ];
    for (offset, value) in changes {
        let mut corrupt = encode::Packet {
            source: packet.source.clone(),
            output: packet.output,
            workspace: packet.workspace.clone(),
        };
        put(&mut corrupt.workspace, offset, value);
        assert!(matches!(
            materialize(&corrupt, &nodes, &edges),
            Err(CognitiveStoreError::NativeBoundary(_))
        ));
    }
    let mut corrupt = encode::Packet {
        source: packet.source,
        output: packet.output,
        workspace: packet.workspace,
    };
    corrupt.workspace.pop();
    assert!(matches!(
        materialize(&corrupt, &nodes, &edges),
        Err(CognitiveStoreError::NativeBoundary(_))
    ));
}

#[test]
fn invalid_native_requests_have_no_success_fallback_or_partial_write() {
    let (nodes, edges) = projection();
    let mut packet = encode::encode(&nodes, &edges).expect("packet");
    packet.source[0] = 2;
    packet.output.fill(0xa5);
    packet.workspace.fill(0x5a);
    let expected_output = packet.output;
    let expected_work = packet.workspace.clone();
    assert!(
        codex_utils_hia_native::memory_projection_canonicalize(
            &packet.source,
            &mut packet.output,
            &mut packet.workspace
        )
        .is_err()
    );
    assert_eq!(packet.output, expected_output);
    assert_eq!(packet.workspace, expected_work);
}

#[test]
fn concurrent_complete_calls_are_independent() {
    std::thread::scope(|scope| {
        let handles = (0..4)
            .map(|thread| {
                scope.spawn(move || {
                    for sequence in 0..8 {
                        let (mut nodes, mut edges) = projection();
                        nodes[0].label = format!("complete thread {thread} sequence {sequence}");
                        edges[0].source_revision = thread * 8 + sequence - 16;
                        compare(/*generation*/ 1, &nodes, &edges);
                    }
                })
            })
            .collect::<Vec<_>>();
        for handle in handles {
            handle.join().expect("independent full native calls");
        }
    });
}
