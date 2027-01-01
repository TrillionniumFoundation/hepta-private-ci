use super::*;

use codex_hepta_contracts::Sha256Digest;
use pretty_assertions::assert_eq;

use super::super::super::canonical_generation_from_projection;
use super::super::super::canonical_generation_from_projection_reference;
use super::super::ProjectionEdge;
use super::super::ProjectionNode;
use super::super::materialize;
use super::super::semantic_rejection;

fn projection() -> (Vec<ProjectionNode>, Vec<ProjectionEdge>) {
    let first = ProjectionNode {
        node_id: "occ:memo-a".to_string(),
        canonical_entity_id: "entity:memo-a".to_string(),
        entity_type: "memo-kind".to_string(),
        label: "full \0 label 完整".to_string(),
        valid_from: -1,
        valid_to: None,
        memory_id: "memory:memo-a".to_string(),
        memory_revision: 1,
        source_id: "source:memo-a".to_string(),
        source_revision: i64::MIN,
    };
    let mut second = first.clone();
    second.node_id = "occ:memo-b".to_string();
    second.canonical_entity_id = "entity:memo-b".to_string();
    let edge = ProjectionEdge {
        edge_id: "edge:memo".to_string(),
        canonical_relation_id: "relation:memo".to_string(),
        from_node_id: first.node_id.clone(),
        to_node_id: second.node_id.clone(),
        relation: "relation 完整".to_string(),
        valid_from: -1,
        valid_to: None,
        memory_id: "memory:memo-a".to_string(),
        memory_revision: 1,
        source_id: "source:memo-a".to_string(),
        source_revision: i64::MAX,
    };
    (vec![first, second], vec![edge])
}

fn decoded(
    packet: &encode::Packet,
    written: u32,
    nodes: &[ProjectionNode],
    edges: &[ProjectionEdge],
) -> Result<
    (
        Vec<codex_hepta_kg::KnowledgeNodeV2>,
        Vec<codex_hepta_kg::KnowledgeEdgeV2>,
    ),
    String,
> {
    let status = decode::header(&packet.output, written, nodes.len(), edges.len())
        .map_err(|error| format!("{error:?}"))?;
    if status != 0 {
        return Err(format!(
            "{:?}",
            semantic_rejection(&packet.output, status, nodes, edges)
        ));
    }
    materialize(packet, nodes, edges).map_err(|error| format!("{error:?}"))
}

fn compare_carrier(memo: &mut Memo, nodes: &[ProjectionNode], edges: &[ProjectionEdge]) {
    let mut uncached = encode::encode(nodes, edges).expect("complete original frame");
    let written = native(
        &uncached.source,
        &mut uncached.output,
        &mut uncached.workspace,
    )
    .expect("complete stateless HIA reference");
    let expected = decoded(&uncached, written, nodes, edges);
    let mut cached = encode::encode(nodes, edges).expect("complete memo frame");
    let source = cached.source.clone();
    let written = memo.invoke(&mut cached).expect("private HIA memo");
    assert_eq!(cached.source, source);
    assert_eq!(decoded(&cached, written, nodes, edges), expected);
}

fn compare_original(nodes: &[ProjectionNode], edges: &[ProjectionEdge]) {
    let source = Sha256Digest::for_bytes(b"original complete memo differential");
    let vector = codex_hepta_types::Digest32::of_bytes(b"original generation vector");
    let expected = canonical_generation_from_projection_reference(
        /*generation*/ 1, &source, vector, nodes, edges,
    )
    .map_err(|error| format!("{error:?}"));
    for _ in 0..2 {
        let actual = canonical_generation_from_projection(
            /*generation*/ 1, &source, vector, nodes, edges,
        )
        .map_err(|error| format!("{error:?}"));
        assert_eq!(actual, expected);
    }
}

#[test]
fn cold_and_warm_private_state_preserves_complete_results() {
    let mut memo = Memo::allocate(
        /*base*/ 65536, /*max_entries*/ 1024, /*retained_bytes*/ 262144,
    )
    .expect("HIA creation")
    .expect("small carrier allocation");
    let (nodes, edges) = projection();
    compare_carrier(&mut memo, &nodes, &edges);
    let cold = memo.control(/*action*/ 3).expect("HIA observation");
    for _ in 0..5 {
        compare_carrier(&mut memo, &nodes, &edges);
    }
    let warm = memo.control(/*action*/ 3).expect("HIA observation");
    assert_eq!(
        decode::word(&cold, /*offset*/ 24).unwrap(),
        decode::word(&warm, /*offset*/ 24).unwrap()
    );
    assert_eq!(
        decode::word(&cold, /*offset*/ 40).unwrap(),
        decode::word(&warm, /*offset*/ 40).unwrap()
    );
    assert_eq!(
        decode::word(&cold, /*offset*/ 56).unwrap(),
        decode::word(&warm, /*offset*/ 56).unwrap()
    );
    assert!(
        decode::word(&warm, /*offset*/ 32).unwrap() > decode::word(&cold, /*offset*/ 32).unwrap()
    );
    compare_original(&nodes, &edges);
    memo.close().expect("HIA destruction");
}

#[test]
fn every_original_field_and_first_error_is_rechecked_after_warm_hits() {
    for case in 0..30 {
        let (mut nodes, mut edges) = projection();
        compare_original(&nodes, &edges);
        match case {
            0 => nodes[0].node_id.push_str(":changed"),
            1 => nodes[0].canonical_entity_id.push_str(":changed"),
            2 => nodes[0].entity_type.push_str("\0类型"),
            3 => nodes[0].label.push_str("\0🙂"),
            4 => nodes[0].memory_id.push_str("\0changed"),
            5 => nodes[0].memory_revision = i64::MAX,
            6 => nodes[0].source_id.push_str("\0changed"),
            7 => nodes[0].source_revision = i64::MAX,
            8 => nodes[0].valid_from = i64::MIN,
            9 => nodes[0].valid_to = Some(i64::MIN),
            10 => nodes[0].valid_to = Some(i64::MAX),
            11 => edges[0].edge_id.push_str(":changed"),
            12 => edges[0].canonical_relation_id.push_str("\0ignored"),
            13 => edges[0].from_node_id.clone_from(&nodes[1].node_id),
            14 => edges[0].to_node_id.clone_from(&nodes[0].node_id),
            15 => edges[0].relation.push_str("\0关系"),
            16 => edges[0].memory_id.push_str("\0changed"),
            17 => edges[0].memory_revision = i64::MAX,
            18 => edges[0].source_id.push_str("\0changed"),
            19 => edges[0].source_revision = i64::MIN,
            20 => edges[0].valid_from = i64::MIN,
            21 => edges[0].valid_to = Some(i64::MIN),
            22 => edges[0].valid_to = Some(i64::MAX),
            23 => nodes[0].canonical_entity_id.clear(),
            24 => nodes[0].node_id.clear(),
            25 => nodes[0].memory_revision = -1,
            26 => edges[0].from_node_id.clear(),
            27 => edges[0].to_node_id.clear(),
            28 => edges[0].memory_revision = -1,
            29 => edges.push(edges[0].clone()),
            _ => unreachable!("whole-field corpus"),
        }
        compare_original(&nodes, &edges);
    }
}

#[test]
fn full_entry_and_retained_byte_budgets_keep_complete_native_misses() {
    for (entries, bytes) in [(2, 512), (128, 1), (0, 0), (128, 2048)] {
        let mut memo = Memo::allocate(/*base*/ 65536, entries, bytes)
            .expect("HIA creation")
            .expect("bounded carrier");
        for index in 0..8 {
            let (mut nodes, edges) = projection();
            nodes[0].label = format!("complete field {index}");
            compare_carrier(&mut memo, &nodes, &edges);
        }
        let observed = memo.control(/*action*/ 3).expect("HIA observation");
        assert!(decode::word(&observed, /*offset*/ 24).unwrap() <= entries as u64);
        assert!(decode::word(&observed, /*offset*/ 56).unwrap() <= bytes as u64);
        memo.close().expect("HIA destruction");
    }
}

#[test]
fn oversized_full_keys_and_payload_tails_are_computed_without_truncation() {
    let mut memo = Memo::allocate(
        /*base*/ 65536, /*max_entries*/ 256, /*retained_bytes*/ 262144,
    )
    .expect("HIA creation")
    .expect("bounded carrier");
    for size in [16320, 16384, 16385, 1_048_576 + 17] {
        for tail in ["尾一", "尾二"] {
            let (mut nodes, edges) = projection();
            nodes[0].label = "x".repeat(size) + tail;
            compare_carrier(&mut memo, &nodes, &edges);
            compare_original(&nodes, &edges);
        }
    }
    assert!(decode::word(&memo.control(/*action*/ 3).unwrap(), /*offset*/ 48).unwrap() > 0);
    memo.close().expect("HIA destruction");
}

#[test]
fn contention_and_poison_use_the_same_stateless_native_calculation() {
    let memo = Memo::allocate(
        /*base*/ 65536, /*max_entries*/ 128, /*retained_bytes*/ 32768,
    )
    .expect("HIA creation")
    .expect("bounded carrier");
    let carrier = Mutex::new(Some(memo));
    let (nodes, edges) = projection();
    let mut original = encode::encode(&nodes, &edges).unwrap();
    let written = native(
        &original.source,
        &mut original.output,
        &mut original.workspace,
    )
    .expect("stateless native reference");
    let expected = decoded(&original, written, &nodes, &edges);
    let guard = carrier.lock().expect("held carrier");
    let mut packet = encode::encode(&nodes, &edges).unwrap();
    let written = invoke_with(&carrier, &mut packet).expect("contention native miss");
    assert_eq!(decoded(&packet, written, &nodes, &edges), expected);
    drop(guard);
    let panic = std::panic::catch_unwind(|| {
        let _guard = carrier.lock().expect("local poison guard");
        panic!("test-only local carrier poison");
    });
    assert!(panic.is_err());
    let mut packet = encode::encode(&nodes, &edges).unwrap();
    let written = invoke_with(&carrier, &mut packet).expect("poison native miss");
    assert_eq!(decoded(&packet, written, &nodes, &edges), expected);
    let mut guard = match carrier.lock() {
        Ok(_) => panic!("local carrier must retain its poison"),
        Err(error) => error.into_inner(),
    };
    let memo = guard.as_mut().unwrap();
    let stats = memo.control(/*action*/ 3).expect("unchanged private state");
    assert_eq!(decode::word(&stats, /*offset*/ 24).unwrap(), 0);
    memo.close().expect("HIA destruction");
}

#[test]
fn invalid_native_state_is_an_error_without_successful_fallback() {
    let mut memo = Memo::allocate(
        /*base*/ 65536, /*max_entries*/ 128, /*retained_bytes*/ 32768,
    )
    .expect("HIA creation")
    .expect("bounded carrier");
    let (nodes, edges) = projection();
    let base = memo.base;
    put(&mut memo.workspace, base + 64, /*value*/ 1);
    let mut packet = encode::encode(&nodes, &edges).unwrap();
    let original_source = packet.source.clone();
    assert!(matches!(
        memo.invoke(&mut packet),
        Err(CognitiveStoreError::NativeBoundary(_))
    ));
    assert_eq!(packet.source, original_source);
    assert_eq!(packet.output, [0; 64]);
    put(&mut memo.workspace, base + 64, /*value*/ 0);
    compare_carrier(&mut memo, &nodes, &edges);
    memo.close().expect("HIA destruction");
}

#[test]
fn native_destruction_clears_the_complete_private_state_and_rejects_reuse() {
    let mut memo = Memo::allocate(
        /*base*/ 65536, /*max_entries*/ 128, /*retained_bytes*/ 32768,
    )
    .expect("HIA creation")
    .expect("bounded carrier");
    let (nodes, edges) = projection();
    compare_carrier(&mut memo, &nodes, &edges);
    memo.control(/*action*/ 2).expect("HIA destruction");
    assert!(memo.workspace[memo.base..].iter().all(|byte| *byte == 0));
    assert!(memo.control(/*action*/ 3).is_err());
    let mut packet = encode::encode(&nodes, &edges).unwrap();
    assert!(memo.invoke(&mut packet).is_err());
    memo.workspace.clear();
}

#[test]
fn concurrent_callers_keep_complete_inputs_and_native_mutex_lifetimes() {
    let memo = Memo::allocate(
        /*base*/ 65536, /*max_entries*/ 4096, /*retained_bytes*/ 1048576,
    )
    .expect("HIA creation")
    .expect("bounded carrier");
    let carrier = std::sync::Arc::new(Mutex::new(Some(memo)));
    std::thread::scope(|scope| {
        for worker in 0..4 {
            let carrier = std::sync::Arc::clone(&carrier);
            scope.spawn(move || {
                for iteration in 0..8 {
                    let (mut nodes, edges) = projection();
                    nodes[0].label = format!("complete worker {worker} iteration {iteration}");
                    let mut expected = encode::encode(&nodes, &edges).unwrap();
                    let original = native(
                        &expected.source,
                        &mut expected.output,
                        &mut expected.workspace,
                    )
                    .expect("stateless complete native calculation");
                    let expected = decoded(&expected, original, &nodes, &edges);
                    let mut packet = encode::encode(&nodes, &edges).unwrap();
                    let written =
                        invoke_with(&carrier, &mut packet).expect("native concurrent call");
                    assert_eq!(decoded(&packet, written, &nodes, &edges), expected);
                }
            });
        }
    });
    let mut guard = carrier.lock().expect("all callers joined");
    guard.as_mut().unwrap().close().expect("HIA destruction");
}
