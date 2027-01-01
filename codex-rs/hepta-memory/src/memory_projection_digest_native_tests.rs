use codex_utils_hia_native::NativeAbiError;
use codex_utils_hia_native::NativeBuffer;
use pretty_assertions::assert_eq;

use super::Action;
use super::CHUNK_BYTES;
use super::Domain;
use super::HEADER_BYTES;
use super::MAX_SOURCE_BYTES;
use super::REPLY_BYTES;
use super::Session;
use super::WORKSPACE_BYTES;
use super::input_with_chunks;
use super::output_with_chunks;
use crate::CognitiveStoreError;
use crate::cognitive_kg_store::ProjectionEdge;
use crate::cognitive_kg_store::ProjectionHead;
use crate::cognitive_kg_store::ProjectionNode;
use crate::cognitive_kg_store::input_heads_digest as original_input;
use crate::cognitive_kg_store::output_digest as original_output;

fn head(index: i64) -> ProjectionHead {
    ProjectionHead {
        memory_id: format!("memory:{index}:汉\0"),
        revision: index,
        content_sha256: "Aa".repeat(32),
        verification: "verified:🦀".to_string(),
        lifecycle: String::new(),
        fact_set_sha256: "0f".repeat(32),
    }
}

fn node(index: i64) -> ProjectionNode {
    ProjectionNode {
        node_id: format!("node:{index}"),
        canonical_entity_id: format!("entity:{index}"),
        entity_type: "type:汉".to_string(),
        label: "label\0🦀".to_string(),
        valid_from: index,
        valid_to: None,
        memory_id: format!("memory:{index}"),
        memory_revision: index,
        source_id: format!("source:{index}"),
        source_revision: index,
    }
}

fn edge(index: i64) -> ProjectionEdge {
    ProjectionEdge {
        edge_id: format!("edge:{index}"),
        canonical_relation_id: format!("relation:{index}"),
        from_node_id: format!("node:{index}"),
        to_node_id: format!("node:{}", index.wrapping_add(1)),
        relation: "relation\0汉".to_string(),
        valid_from: index,
        valid_to: Some(i64::MIN),
        memory_id: format!("memory:{index}"),
        memory_revision: index,
        source_id: format!("source:{index}"),
        source_revision: index,
    }
}

fn assert_both(
    scope: &str,
    heads: &[ProjectionHead],
    nodes: &[ProjectionNode],
    edges: &[ProjectionEdge],
    chunk_bytes: usize,
) {
    let expected = (
        original_input(scope, heads),
        original_output(scope, nodes, edges),
    );
    let actual = (
        input_with_chunks(scope, heads, chunk_bytes).expect("complete native input digest"),
        output_with_chunks(scope, nodes, edges, chunk_bytes)
            .expect("complete native output digest"),
    );
    assert_eq!(actual, expected);
}

#[test]
fn complete_original_fields_and_full_signed_values_match_rust() {
    for value in [i64::MIN, -1, 0, 1, i64::MAX] {
        assert_both(
            "scope:\0汉🦀",
            &[head(value)],
            &[node(value)],
            &[edge(value)],
            CHUNK_BYTES,
        );
    }
    for count in [0_usize, 1, 2, 7, 31] {
        let heads = (0..count).map(|n| head(n as i64)).collect::<Vec<_>>();
        let nodes = (0..count).map(|n| node(n as i64)).collect::<Vec<_>>();
        let edges = (0..count).map(|n| edge(n as i64)).collect::<Vec<_>>();
        assert_both("", &heads, &nodes, &edges, CHUNK_BYTES);
    }
}

#[test]
fn every_original_field_and_row_order_reaches_the_native_digest() {
    let original_head = head(-7);
    let original_node = node(-7);
    let original_edge = edge(-7);
    for field in 0..6 {
        let mut value = original_head.clone();
        match field {
            0 => value.memory_id.push('x'),
            1 => value.revision = i64::MAX,
            2 => value.content_sha256.push('x'),
            3 => value.verification.push('x'),
            4 => value.lifecycle.push('x'),
            5 => value.fact_set_sha256.push('x'),
            _ => unreachable!(),
        }
        assert_eq!(
            input_with_chunks("scope", &[value.clone()], CHUNK_BYTES).expect("mutated native head"),
            original_input("scope", &[value]),
        );
    }
    for field in 0..10 {
        let mut value = original_node.clone();
        match field {
            0 => value.node_id.push('x'),
            1 => value.canonical_entity_id.push('x'),
            2 => value.entity_type.push('x'),
            3 => value.label.push('x'),
            4 => value.valid_from = i64::MAX,
            5 => value.valid_to = Some(0),
            6 => value.memory_id.push('x'),
            7 => value.memory_revision = i64::MAX,
            8 => value.source_id.push('x'),
            9 => value.source_revision = i64::MAX,
            _ => unreachable!(),
        }
        assert_eq!(
            output_with_chunks("scope", &[value.clone()], &[], CHUNK_BYTES)
                .expect("mutated native node"),
            original_output("scope", &[value], &[]),
        );
    }
    for field in 0..11 {
        let mut value = original_edge.clone();
        match field {
            0 => value.edge_id.push('x'),
            1 => value.canonical_relation_id.push('x'),
            2 => value.from_node_id.push('x'),
            3 => value.to_node_id.push('x'),
            4 => value.relation.push('x'),
            5 => value.valid_from = i64::MAX,
            6 => value.valid_to = Some(0),
            7 => value.memory_id.push('x'),
            8 => value.memory_revision = i64::MAX,
            9 => value.source_id.push('x'),
            10 => value.source_revision = i64::MAX,
            _ => unreachable!(),
        }
        assert_eq!(
            output_with_chunks("scope", &[], &[value.clone()], CHUNK_BYTES)
                .expect("mutated native edge"),
            original_output("scope", &[], &[value]),
        );
    }
    let mut heads = vec![head(1), head(2), head(1)];
    let mut nodes = vec![node(1), node(2), node(1)];
    let mut edges = vec![edge(1), edge(2), edge(1)];
    assert_both("scope", &heads, &nodes, &edges, CHUNK_BYTES);
    heads.swap(0, 1);
    nodes.swap(0, 1);
    edges.swap(0, 1);
    assert_both("scope", &heads, &nodes, &edges, CHUNK_BYTES);
}

#[test]
fn chunk_boundaries_preserve_scalars_utf8_and_sha_padding() {
    for length in [
        0, 1, 7, 8, 9, 31, 55, 56, 63, 64, 65, 127, 128, 129, 255, 256,
    ] {
        let scope = "x".repeat(length);
        let mut value = node(i64::MIN);
        value.label = format!("{}汉\0🦀", "a".repeat(length));
        for chunk_bytes in [1, 7, 8, 31, 64, 257, CHUNK_BYTES] {
            assert_both(
                &scope,
                &[head(i64::MAX)],
                &[value.clone()],
                &[edge(-1)],
                chunk_bytes,
            );
        }
    }
}

#[test]
fn complete_fields_beyond_the_generic_buffer_limit_are_not_truncated() {
    let length = MAX_SOURCE_BYTES + 257;
    let mut a = head(1);
    let mut b = node(1);
    let mut c = edge(1);
    a.content_sha256 = "a".repeat(length);
    b.label = "b".repeat(length);
    c.relation = "c".repeat(length);
    assert_both(
        "large",
        &[a.clone()],
        &[b.clone()],
        &[c.clone()],
        CHUNK_BYTES,
    );
    for position in [
        CHUNK_BYTES - 1,
        CHUNK_BYTES,
        MAX_SOURCE_BYTES - 1,
        MAX_SOURCE_BYTES,
        length - 1,
    ] {
        let mut changed_head = a.clone();
        let mut changed_node = b.clone();
        let mut changed_edge = c.clone();
        changed_head
            .content_sha256
            .replace_range(position..position + 1, "z");
        changed_node
            .label
            .replace_range(position..position + 1, "z");
        changed_edge
            .relation
            .replace_range(position..position + 1, "z");
        assert_both(
            "large",
            &[changed_head],
            &[changed_node],
            &[changed_edge],
            CHUNK_BYTES,
        );
    }
}

#[test]
fn complete_original_scope_populations_are_preserved() {
    let heads = (0..10_000).map(head).collect::<Vec<_>>();
    let nodes = (0..10_000).map(node).collect::<Vec<_>>();
    let edges = (0..50_000).map(edge).collect::<Vec<_>>();
    assert_both("full-original-scope", &heads, &nodes, &edges, CHUNK_BYTES);
}

#[test]
fn none_and_minimum_timestamp_keep_the_original_same_bytes() {
    let none_node = node(0);
    let mut minimum_node = none_node.clone();
    minimum_node.valid_to = Some(i64::MIN);
    let minimum_edge = edge(0);
    let mut none_edge = minimum_edge.clone();
    none_edge.valid_to = None;
    let original_none = original_output("scope", &[none_node.clone()], &[none_edge.clone()]);
    let original_minimum =
        original_output("scope", &[minimum_node.clone()], &[minimum_edge.clone()]);
    assert_eq!(original_none, original_minimum);
    assert_eq!(
        output_with_chunks("scope", &[none_node], &[none_edge], CHUNK_BYTES)
            .expect("native None encoding"),
        original_none,
    );
    assert_eq!(
        output_with_chunks("scope", &[minimum_node], &[minimum_edge], CHUNK_BYTES)
            .expect("native Some(MIN) encoding"),
        original_minimum,
    );
}

fn packet(session: &Session, action: Action, payload: &[u8]) -> Vec<u8> {
    let mut result = Vec::with_capacity(HEADER_BYTES + payload.len());
    for word in [
        1,
        action as u64,
        session.domain as u64,
        session.sequence,
        session.first,
        session.second,
        payload.len() as u64,
        session.typed_bytes,
    ] {
        result.extend_from_slice(&word.to_le_bytes());
    }
    result.extend_from_slice(payload);
    result
}

fn rejected_without_mutation(session: &mut Session, source: &[u8], expected: NativeAbiError) {
    let before = (session.reply, session.workspace, source.to_vec());
    let result = codex_utils_hia_native::memory_projection_digest(
        source,
        &mut session.reply,
        &mut session.workspace,
    );
    assert_eq!(result, Err(expected));
    assert_eq!((session.reply, session.workspace, source.to_vec()), before);
}

#[test]
fn invalid_chunks_and_incomplete_finish_preserve_the_complete_private_state() {
    let mut session = Session::start(
        Domain::Heads,
        /*first_count*/ 0,
        /*second_count*/ 0,
        CHUNK_BYTES,
    )
    .expect("native begin");
    let finish = packet(&session, Action::Finish, &[]);
    rejected_without_mutation(&mut session, &finish, NativeAbiError::InvalidRequest);
    let mut extra = 0_u64.to_le_bytes().to_vec();
    extra.push(7);
    let invalid = packet(&session, Action::Chunk, &extra);
    rejected_without_mutation(&mut session, &invalid, NativeAbiError::InvalidRequest);
    let too_large_text = packet(&session, Action::Chunk, &u64::MAX.to_le_bytes());
    rejected_without_mutation(
        &mut session,
        &too_large_text,
        NativeAbiError::InvalidRequest,
    );

    session.feed(&[0, 0, 0]).expect("partial original length");
    session
        .exchange(Action::Chunk)
        .expect("accept partial scalar");
    let finish = packet(&session, Action::Finish, &[]);
    rejected_without_mutation(&mut session, &finish, NativeAbiError::InvalidRequest);
    session.feed(&[0; 5]).expect("remaining length bytes");
    let replay = packet(&session, Action::Chunk, &[0; 5]);
    session
        .exchange(Action::Chunk)
        .expect("complete original empty scope");
    rejected_without_mutation(&mut session, &replay, NativeAbiError::InvalidRequest);
    let finish = packet(&session, Action::Finish, &[]);
    session
        .exchange(Action::Finish)
        .expect("complete original empty projection");
    rejected_without_mutation(&mut session, &finish, NativeAbiError::InvalidRequest);
}

#[test]
fn bad_option_and_cursor_rejections_do_not_commit_a_valid_chunk_prefix() {
    let mut session = Session::start(
        Domain::Output,
        /*first_count*/ 1,
        /*second_count*/ 0,
        CHUNK_BYTES,
    )
    .expect("native begin");
    let mut body = Vec::new();
    // Empty scope and the first four complete text fields of the original node.
    for _ in 0..5 {
        body.extend_from_slice(&0_u64.to_le_bytes());
    }
    body.extend_from_slice(&i64::MIN.to_le_bytes());
    body.push(2);
    let malformed = packet(&session, Action::Chunk, &body);
    rejected_without_mutation(&mut session, &malformed, NativeAbiError::InvalidRequest);

    let original_workspace = session.workspace;
    for (offset, value) in [
        (0, 2_u64),
        (8, 2),
        (24, 64),
        (32, 3),
        (40, 0),
        (48, u64::MAX),
        (56, 1),
        (128, 5),
        (136, 1),
        (144, 1),
        (152, 3),
        (160, 1),
        (168, 1),
        (176, 8),
        (184, 2),
        (192, 1),
        (200, 1),
        (312, 1),
    ] {
        session.workspace = original_workspace;
        session.workspace[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
        let source = packet(&session, Action::Chunk, &[0]);
        rejected_without_mutation(&mut session, &source, NativeAbiError::InvalidRequest);
    }
}

#[test]
fn every_changed_reply_byte_is_rejected_without_a_rust_digest_fallback() {
    let mut session = Session::start(
        Domain::Heads,
        /*first_count*/ 0,
        /*second_count*/ 0,
        CHUNK_BYTES,
    )
    .expect("native begin");
    let original = session.reply;
    for offset in 0..REPLY_BYTES {
        session.reply = original;
        session.reply[offset] ^= 1;
        assert!(matches!(
            session.admit(
                Action::Begin,
                REPLY_BYTES as u32,
                /*expected_sequence*/ 1,
                /*expected_typed*/ 0
            ),
            Err(CognitiveStoreError::NativeBoundary(_)),
        ));
    }
    session.reply = original;
    session.workspace[0..8].copy_from_slice(&2_u64.to_le_bytes());
    session.text("").expect("queue original empty scope");
    assert!(matches!(
        session.finish(),
        Err(CognitiveStoreError::NativeBoundary(_))
    ));
}

#[test]
fn short_and_over_capacity_calls_leave_all_buffers_unchanged() {
    let mut request = vec![0; HEADER_BYTES];
    for (slot, value) in request
        .chunks_exact_mut(8)
        .zip([1_u64, 1, 1, 0, 0, 0, 0, 0])
    {
        slot.copy_from_slice(&value.to_le_bytes());
    }
    let mut output = [0x5a; REPLY_BYTES - 1];
    let mut workspace = [0; WORKSPACE_BYTES];
    let before = (output, workspace);
    assert_eq!(
        codex_utils_hia_native::memory_projection_digest(&request, &mut output, &mut workspace),
        Err(NativeAbiError::InsufficientBuffer),
    );
    assert_eq!((output, workspace), before);

    let source = vec![0; MAX_SOURCE_BYTES + 1];
    assert_eq!(
        codex_utils_hia_native::memory_projection_digest(&source, &mut output, &mut workspace),
        Err(NativeAbiError::BufferTooLarge {
            buffer: NativeBuffer::Source,
            actual: MAX_SOURCE_BYTES + 1,
        }),
    );
    assert_eq!((output, workspace), before);
}
