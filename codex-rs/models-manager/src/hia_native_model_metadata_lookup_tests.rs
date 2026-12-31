use super::*;
use crate::ModelsManagerConfig;
use crate::manager::construct_model_info_from_candidates;
use pretty_assertions::assert_eq;

fn candidate(slug: &str, display: &str, priority: i32) -> ModelInfo {
    let mut model = crate::bundled_models_response()
        .unwrap_or_else(|error| panic!("bundled catalog: {error}"))
        .models
        .into_iter()
        .next()
        .unwrap_or_else(|| panic!("bundled catalog has a model"));
    model.slug = slug.to_owned();
    model.display_name = display.to_owned();
    model.priority = priority;
    model
}

fn actual_reply(query: &str, candidates: &[ModelInfo]) -> (Vec<u8>, [u8; REPLY_BYTES], u32) {
    let request = encode_request(query, candidates);
    let mut reply = [0xa5_u8; REPLY_BYTES];
    let written = codex_utils_hia_native::model_metadata_lookup(&request, &mut reply, &mut [])
        .unwrap_or_else(|error| panic!("native lookup: {error}"));
    (request, reply, written)
}

#[test]
fn longest_prefix_and_equal_length_candidates_keep_the_first_complete_object() {
    let candidates = [
        candidate("gpt", "short", 10),
        candidate("gpt-5", "first long", 20),
        candidate("gpt-5", "duplicate long", 30),
        candidate("gpt-5-unmatched", "too long", 40),
    ];
    let query = "gpt-5-tail";
    assert_eq!(select_index(query, &candidates), Some(1));
    let config = ModelsManagerConfig::default();
    let mut expected = candidates[1].clone();
    expected.slug = query.to_owned();
    expected.used_fallback_model_metadata = false;
    let expected = crate::model_info::with_config_overrides(expected, &config);
    assert_eq!(
        construct_model_info_from_candidates(query, &candidates, &config),
        expected
    );
}

#[test]
fn empty_slug_and_direct_matches_precede_every_namespace_retry() {
    let empty = candidate("", "first empty", 1);
    let duplicate_empty = candidate("", "second empty", 2);
    let gpt = candidate("gpt-5", "suffix", 3);
    assert_eq!(select_index("", &[]), None);
    assert_eq!(
        select_index("", &[empty.clone(), duplicate_empty.clone()]),
        Some(0)
    );
    assert_eq!(
        select_index("ns/gpt-5", &[empty, duplicate_empty, gpt.clone()]),
        Some(0)
    );
    for direct in ["bad!/", "名/", "ns/part/"] {
        let query = format!("{direct}gpt-5");
        let candidates = [candidate(direct, "direct", 1), gpt.clone()];
        assert_eq!(select_index(&query, &candidates), Some(0));
    }
    assert_eq!(
        select_index("ns/gpt-5", &[candidate("ns/", "direct", 1), gpt]),
        Some(0)
    );
}

#[test]
fn namespace_retry_uses_one_ascii_segment_and_preserves_utf8_bytes() {
    let candidates = [
        candidate("gpt", "short", 1),
        candidate("gpt-5", "long", 2),
        candidate("é\0", "unicode and nul", 3),
    ];
    for namespace in ["a", "Z", "0", "_", "-", "aZ09_-"] {
        assert_eq!(
            select_index(&format!("{namespace}/gpt-5-tail"), &candidates),
            Some(1)
        );
        assert_eq!(
            select_index(&format!("{namespace}/é\0tail"), &candidates),
            Some(2)
        );
    }
    for query in [
        "/gpt-5",
        "a.b/gpt-5",
        "a b/gpt-5",
        "a\0/gpt-5",
        "é/gpt-5",
        "ns/part/gpt-5",
        "ns//gpt-5",
        "ns/",
        "",
    ] {
        assert_eq!(select_index(query, &candidates), None, "{query:?}");
    }
    assert_eq!(select_index("é\0tail", &candidates), Some(2));
}

#[test]
fn original_construction_overrides_and_unknown_metadata_remain_complete() {
    let candidates = [candidate("gpt", "short", 3), candidate("gpt-5", "long", 4)];
    let config = ModelsManagerConfig {
        model_context_window: Some(4096),
        model_auto_compact_token_limit: Some(2048),
        tool_output_token_limit: Some(512),
        base_instructions: Some("literal {{ personality }} override".to_owned()),
        ..Default::default()
    };
    let query = "provider/gpt-5-custom";
    let mut expected = candidates[1].clone();
    expected.slug = query.to_owned();
    expected.used_fallback_model_metadata = false;
    let expected = crate::model_info::with_config_overrides(expected, &config);
    assert_eq!(
        construct_model_info_from_candidates(query, &candidates, &config),
        expected
    );
    let unknown = "unknown/模型";
    let expected = crate::model_info::with_config_overrides(
        crate::model_info::model_info_from_slug(unknown),
        &config,
    );
    assert_eq!(
        construct_model_info_from_candidates(unknown, &candidates, &config),
        expected
    );
}

#[test]
fn complete_actual_request_above_one_mebibyte_uses_the_dedicated_bridge() {
    let long_slug = "x".repeat(1_048_577);
    let query = format!("{long_slug}tail");
    let candidates = [
        candidate("x", "short", 1),
        candidate(&long_slug, "long", 2),
        candidate(&long_slug, "duplicate long", 3),
    ];
    let (request, reply, written) = actual_reply(&query, &candidates);
    assert!(request.len() > 1_048_576);
    assert_eq!(
        admit(&query, &candidates, request.len(), &reply, written),
        Ok(Some(1))
    );
    assert_eq!(select_index(&query, &candidates), Some(1));
}

#[test]
fn malformed_frames_are_rejected_before_short_output_without_mutation() {
    use codex_utils_hia_native::ModelMetadataLookupAbiError;

    let candidates = [candidate("gpt", "gpt", 1)];
    let valid = encode_request("ns/gpt", &candidates);
    let mut invalid_frames = Vec::new();
    for (at, value) in [(0, 0_u64), (8, u64::MAX), (16, u64::MAX), (24, 1_u64)] {
        let mut frame = valid.clone();
        frame[at..at + 8].copy_from_slice(&value.to_le_bytes());
        invalid_frames.push(frame);
    }
    let mut trailing = valid.clone();
    trailing.push(0);
    invalid_frames.push(trailing);
    for end in [0, 7, 31, 32, valid.len() - 1] {
        invalid_frames.push(valid[..end].to_vec());
    }
    let mut invalid_query = valid.clone();
    invalid_query[HEADER_BYTES] = 0xff;
    invalid_frames.push(invalid_query);
    let mut invalid_slug = valid.clone();
    let slug_at = HEADER_BYTES + "ns/gpt".len() + 8;
    invalid_slug[slug_at] = 0xff;
    invalid_frames.push(invalid_slug);

    for frame in invalid_frames {
        let before = frame.clone();
        for output_length in [0, 63, 64, 79] {
            let mut output = [0x5a_u8; 79];
            assert_eq!(
                codex_utils_hia_native::model_metadata_lookup(
                    &frame,
                    &mut output[..output_length],
                    &mut [],
                ),
                Err(ModelMetadataLookupAbiError::InvalidRequest)
            );
            assert_eq!(output, [0x5a_u8; 79]);
            assert_eq!(frame, before);
        }
    }
    let mut output = [0x5a_u8; 64];
    assert_eq!(
        codex_utils_hia_native::model_metadata_lookup(&valid, &mut output[..63], &mut []),
        Err(ModelMetadataLookupAbiError::InsufficientBuffer)
    );
    assert_eq!(output, [0x5a_u8; 64]);
    let mut work = [0x6b_u8; 1];
    assert_eq!(
        codex_utils_hia_native::model_metadata_lookup(&valid, &mut [], &mut work),
        Err(ModelMetadataLookupAbiError::InvalidRequest)
    );
    assert_eq!(work, [0x6b_u8; 1]);
}

#[test]
fn actual_reply_extent_request_echo_index_and_offset_are_admitted_strictly() {
    let candidates = [candidate("gpt", "gpt", 1)];
    let query = "ns/gpt-tail";
    let (request, reply, written) = actual_reply(query, &candidates);
    assert_eq!(
        admit(query, &candidates, request.len(), &reply, written),
        Ok(Some(0))
    );
    assert_eq!(
        admit(query, &candidates, request.len(), &reply, written - 1),
        Err(ReplyError::Extent)
    );
    assert_eq!(
        admit(query, &candidates, request.len(), &reply[..63], written),
        Err(ReplyError::Extent)
    );
    for (at, value) in [
        (0, 2_u64),
        (8, 3),
        (16, 1),
        (24, 4),
        (32, 0),
        (40, 0),
        (48, 0),
        (56, 0),
        (56, u64::MAX),
    ] {
        let mut changed = reply;
        changed[at..at + 8].copy_from_slice(&value.to_le_bytes());
        assert!(admit(query, &candidates, request.len(), &changed, written).is_err());
    }
    let (empty_request, empty_reply, empty_written) = actual_reply("unknown", &[]);
    assert_eq!(
        admit(
            "unknown",
            &[],
            empty_request.len(),
            &empty_reply,
            empty_written
        ),
        Ok(None)
    );
    for (at, value) in [(16, 0_u64), (24, 1), (56, 1)] {
        let mut changed = empty_reply;
        changed[at..at + 8].copy_from_slice(&value.to_le_bytes());
        assert!(admit("unknown", &[], empty_request.len(), &changed, empty_written).is_err());
    }
}
