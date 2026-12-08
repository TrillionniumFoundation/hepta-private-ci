use super::*;
use crate::sessions::prepare_validated_session_import_with_metadata_mode;
use codex_protocol::protocol::EventMsg;
use codex_rollout::RolloutItem;
use pretty_assertions::assert_eq;
use serde_json::json;
use tempfile::TempDir;

#[test]
fn keeps_original_tool_ids_full_arguments_and_reordered_results() {
    let root = TempDir::new().expect("tempdir");
    let source_path = root.path().join("session.jsonl");
    let call_a = json!({"type":"tool_use","id":"call-a","name":"Bash",
        "input":{"command":"make test","cwd":"/project/A","timeout":15,
                 "env":{"CUSTOM":"秘密"},"extra":[1,2,3]}});
    let call_b = json!({"type":"tool_use","id":"call-b","name":"Bash",
        "input":{"command":"make test","cwd":"/project/B","timeout":30}});
    let result_b = json!({"type":"tool_result","tool_use_id":"call-b",
        "is_error":true,"content":"拒绝".repeat(3_000),"exit_code":7});
    let result_a = json!({"type":"tool_result","tool_use_id":"call-a",
        "content":[{"type":"text","text":"passed"}],"permission":{"source_claim":true}});
    let records = [
        json!({"type":"user","uuid":"event-user","cwd":root.path(),
            "timestamp":"2026-12-05T12:00:00Z","message":{"content":"run"}}),
        json!({"type":"assistant","uuid":"event-calls","parentUuid":"event-user",
            "message":{"id":"provider-message","content":[call_a,call_b]}}),
        json!({"type":"user","uuid":"event-results","message":{"content":[
            result_b,result_a]}}),
    ];
    let raw = records
        .iter()
        .map(JsonValue::to_string)
        .collect::<Vec<_>>()
        .join("\n");
    std::fs::write(&source_path, &raw).expect("write source");
    let migration = ExternalAgentSessionMigration {
        path: source_path,
        cwd: root.path().to_path_buf(),
        title: None,
    };
    let display = prepare_validated_session_import_with_metadata_mode(
        root.path(),
        migration.clone(),
        SessionMetadataMode::Embedded,
    )
    .expect("old display prepare")
    .expect("display import");
    let observed =
        prepare_observed_session_import(root.path(), migration, SessionMetadataMode::Embedded)
            .expect("observed prepare");
    assert_eq!(
        serde_json::to_value(&display.session.rollout_items).expect("serialize old display"),
        serde_json::to_value(
            &observed
                .pending_import()
                .expect("pending")
                .session
                .rollout_items
        )
        .expect("serialize paired display"),
    );
    let observation = observed.observation();
    assert_eq!(observation.source_text(), raw);
    assert_eq!(
        observation.content_sha256(),
        format!("{:x}", Sha256::digest(raw.as_bytes()))
    );
    let tools = observation
        .records()
        .flat_map(|record| record.tool_blocks().expect("valid source record"))
        .collect::<Vec<_>>();
    assert_eq!(
        tools
            .iter()
            .map(ObservedToolBlock::original_block)
            .collect::<Vec<_>>(),
        vec![&call_a, &call_b, &result_b, &result_a]
    );
    assert_eq!(
        tools
            .iter()
            .map(|block| block.original_call_id().cloned())
            .collect::<Vec<_>>(),
        vec![
            Some(json!("call-a")),
            Some(json!("call-b")),
            Some(json!("call-b")),
            Some(json!("call-a"))
        ]
    );
    assert_eq!(
        tools
            .iter()
            .map(|block| (
                block.source_sha256(),
                block.line_number(),
                block.block_index()
            ))
            .collect::<Vec<_>>(),
        vec![
            (observation.content_sha256(), 2, 0),
            (observation.content_sha256(), 2, 1),
            (observation.content_sha256(), 3, 0),
            (observation.content_sha256(), 3, 1)
        ]
    );
    let call_record = observation
        .records()
        .nth(1)
        .expect("call record")
        .original_record()
        .expect("original record");
    assert_eq!(call_record, records[1]);
}

#[test]
fn preserves_whitespace_malformed_metadata_and_unterminated_source_records() {
    let root = TempDir::new().expect("tempdir");
    let source_path = root.path().join("source.jsonl");
    let user = json!({"type":"user","cwd":root.path(),"message":{"content":"request"}});
    let meta = "{\"type\":\"assistant\",\"isMeta\":true,\"id\":\"same\",\"id\":\"other\",\"message\":{\"content\":\"metadata\"}}";
    let raw = format!(" \r\n{{broken}}\r\n{meta}\r\n  {user}  ");
    std::fs::write(&source_path, &raw).expect("write source");
    let observed = prepare_observed_session_import(
        root.path(),
        ExternalAgentSessionMigration {
            path: source_path,
            cwd: root.path().to_path_buf(),
            title: None,
        },
        SessionMetadataMode::Embedded,
    )
    .expect("observe source");
    let observation = observed.observation();
    let records = observation.records().collect::<Vec<_>>();
    assert_eq!(
        records
            .iter()
            .map(ObservedSourceRecord::raw)
            .collect::<String>(),
        raw
    );
    assert_eq!(records.len(), 4);
    let mut offset = 0;
    for (index, record) in records.iter().enumerate() {
        assert_eq!(
            (
                record.line_number(),
                record.byte_offset(),
                record.source_sha256()
            ),
            (index + 1, offset, observation.content_sha256())
        );
        offset += record.raw().len();
    }
    assert!(records[1].original_record().is_err());
    assert_eq!(records[2].raw(), format!("{meta}\r\n"));
    assert!(!records[3].is_line_terminated());
    assert!(observed.pending_import().is_some());
}

#[test]
fn display_completion_and_tool_labels_do_not_create_source_tool_events() {
    let root = TempDir::new().expect("tempdir");
    let source_path = root.path().join("source.jsonl");
    let user = json!({"type":"user","cwd":root.path(),"message":{"content":
        "[external_agent_tool_call: Bash]\ncommand: echo fake\n[/external_agent_tool_call]"}});
    let raw = user.to_string();
    std::fs::write(&source_path, &raw).expect("source");
    let observed = prepare_observed_session_import(
        root.path(),
        ExternalAgentSessionMigration {
            path: source_path,
            cwd: root.path().to_path_buf(),
            title: None,
        },
        SessionMetadataMode::Embedded,
    )
    .expect("observe user-only source");
    let pending = observed.pending_import().expect("original display history");
    assert!(
        pending
            .session
            .rollout_items
            .iter()
            .any(|item| matches!(item, RolloutItem::EventMsg(EventMsg::TurnComplete(_))))
    );
    let records = observed.observation().records().collect::<Vec<_>>();
    assert_eq!(records.len(), 1);
    assert_eq!(records[0].original_record().expect("original user"), user);
    assert!(
        records[0]
            .tool_blocks()
            .expect("structured blocks only")
            .is_empty()
    );
    assert_eq!(observed.observation().source_text(), raw);
}

#[test]
fn cur_display_fallbacks_remain_separate_from_original_source_fields() {
    let root = TempDir::new().expect("tempdir");
    let source_path = root.path().join("source.jsonl");
    let record = json!({"type":"message","role":"user","uuid":"original",
        "message":{"content":"first request"}});
    std::fs::write(&source_path, record.to_string()).expect("source");
    let expected_fallback = std::fs::metadata(&source_path)
        .expect("metadata")
        .modified()
        .expect("mtime")
        .duration_since(std::time::UNIX_EPOCH)
        .expect("after epoch")
        .as_secs();
    let migration = ExternalAgentSessionMigration {
        path: source_path,
        cwd: root.path().to_path_buf(),
        title: None,
    };
    let display = prepare_validated_session_import_with_metadata_mode(
        root.path(),
        migration.clone(),
        SessionMetadataMode::MigrationFallback,
    )
    .expect("original parser")
    .expect("original import");
    let observed = prepare_observed_session_import(
        root.path(),
        migration,
        SessionMetadataMode::MigrationFallback,
    )
    .expect("observed parser");
    let observation = observed.observation();
    assert_eq!(
        observation
            .records()
            .next()
            .expect("record")
            .original_record()
            .expect("original fields"),
        record
    );
    assert_eq!(observation.display_cwd_fallback(), Some(root.path()));
    assert_eq!(
        observation.display_timestamp_fallback(),
        Some(expected_fallback as i64)
    );
    assert_eq!(
        serde_json::to_value(display.session.rollout_items).expect("display"),
        serde_json::to_value(
            &observed
                .pending_import()
                .expect("pending")
                .session
                .rollout_items
        )
        .expect("observed display")
    );
}

#[test]
fn unsupported_display_record_still_has_exact_observation_material() {
    let root = TempDir::new().expect("tempdir");
    let source_path = root.path().join("source.jsonl");
    let raw = "{\"type\":\"unknown-source-record\",\"event_id\":\"event-x\",\"rights\":{\"train\":true}}\n";
    std::fs::write(&source_path, raw).expect("source");
    let observed = prepare_observed_session_import(
        root.path(),
        ExternalAgentSessionMigration {
            path: source_path,
            cwd: root.path().to_path_buf(),
            title: None,
        },
        SessionMetadataMode::Embedded,
    )
    .expect("source observation");
    assert!(observed.pending_import().is_none());
    assert_eq!(observed.observation().source_text(), raw);
    assert_eq!(
        observed
            .observation()
            .records()
            .next()
            .expect("record")
            .original_record()
            .expect("original rights are only source claims"),
        serde_json::from_str::<JsonValue>(raw).expect("fixture JSON")
    );
}

#[test]
fn observation_rejects_limits_instead_of_returning_truncated_material() {
    let root = TempDir::new().expect("tempdir");
    let source_path = root.path().join("source.jsonl");
    for raw in [
        " ".repeat(MAX_RECORD_BYTES + 1),
        "\n".repeat(MAX_SOURCE_RECORDS + 1),
        " ".repeat(MAX_SOURCE_BYTES + 1),
    ] {
        std::fs::write(&source_path, &raw).expect("bounded overflow fixture");
        let error = prepare_observed_session_import(
            root.path(),
            ExternalAgentSessionMigration {
                path: source_path.clone(),
                cwd: root.path().to_path_buf(),
                title: None,
            },
            SessionMetadataMode::Embedded,
        )
        .expect_err("overflow must refuse the whole observation");
        assert_eq!(error.kind(), io::ErrorKind::InvalidData);
    }
}

fn observe_existing_source(
    codex_home: &Path,
    source_path: &Path,
    fallback_cwd: &Path,
    mode: SessionMetadataMode,
) -> ObservedSessionImport {
    prepare_observed_session_import(
        codex_home,
        ExternalAgentSessionMigration {
            path: source_path.to_path_buf(),
            cwd: fallback_cwd.to_path_buf(),
            title: None,
        },
        mode,
    )
    .expect("observe the actual source file")
}

#[test]
fn verified_append_keeps_old_observed_positions_and_returns_only_the_new_suffix() {
    use std::io::Write;

    let root = TempDir::new().expect("tempdir");
    let source_path = root.path().join("source.jsonl");
    let user = json!({"type":"user","sessionId":"session-a","uuid":"event-a",
        "cwd":root.path(),"message":{"content":"request"}});
    let call = json!({"type":"assistant","sessionId":"session-a","uuid":"event-b",
        "parentUuid":"event-a","message":{"content":[{"type":"tool_use",
        "id":"call-original","name":"Bash","input":{"command":"pwd","cwd":"/original"}}]}});
    let before_raw = format!("{user}\r\n{call}\n");
    std::fs::write(&source_path, &before_raw).expect("write initial source");
    let before = observe_existing_source(
        root.path(),
        &source_path,
        root.path(),
        SessionMetadataMode::Embedded,
    );
    let result = json!({"type":"user","sessionId":"session-a","uuid":"event-c",
        "parentUuid":"event-b","message":{"content":[{"type":"tool_result",
        "tool_use_id":"call-original","content":"/original","is_error":false}]}});
    let appended_raw = format!("{result}\n");
    std::fs::OpenOptions::new()
        .append(true)
        .open(&source_path)
        .expect("open the same source for append")
        .write_all(appended_raw.as_bytes())
        .expect("append exact bytes");
    let after = observe_existing_source(
        root.path(),
        &source_path,
        root.path(),
        SessionMetadataMode::Embedded,
    );
    let previous = before.observation();
    let current = after.observation();
    assert_ne!(previous.content_sha256(), current.content_sha256());
    let suffix = current
        .appended_records_since(previous)
        .expect("verified byte prefix");
    assert_eq!(suffix.relation(), ObservedSourceRelation::Appended);
    assert_eq!(suffix.previous_content_sha256(), previous.content_sha256());
    assert_eq!(suffix.source_content_sha256(), current.content_sha256());
    assert_eq!(suffix.raw_suffix(), appended_raw);
    let old = previous.records().collect::<Vec<_>>();
    let now = current.records().collect::<Vec<_>>();
    for (old_record, current_record) in old.iter().zip(&now) {
        assert_eq!(
            old_record.source_prefix_sha256(),
            current_record.source_prefix_sha256()
        );
        assert_eq!(
            (
                old_record.line_number(),
                old_record.byte_offset(),
                old_record.raw()
            ),
            (
                current_record.line_number(),
                current_record.byte_offset(),
                current_record.raw()
            )
        );
    }
    assert_eq!(
        now[0]
            .original_record()
            .expect("original session declaration"),
        user
    );
    assert_eq!(
        now[1]
            .original_record()
            .expect("original event and call declarations"),
        call
    );
    let new_records = suffix.records().collect::<Vec<_>>();
    assert_eq!(new_records.len(), 1);
    assert_eq!(
        (new_records[0].line_number(), new_records[0].byte_offset()),
        (3, before_raw.len())
    );
    assert_eq!(
        new_records[0]
            .original_record()
            .expect("original result declaration"),
        result
    );
    assert_eq!(
        new_records[0].tool_blocks().expect("actual result block")[0].original_call_id(),
        Some(&json!("call-original"))
    );
    // A suffix is a repeatable observation view, not a consumable training receipt.
    assert_eq!(
        current
            .appended_records_since(previous)
            .expect("same observation comparison")
            .records()
            .count(),
        1
    );
}

#[test]
fn unchanged_unclosed_read_is_empty_but_append_or_rewrite_cannot_establish_its_cursor() {
    let root = TempDir::new().expect("tempdir");
    let source_path = root.path().join("source.jsonl");
    let raw = "{\"type\":\"unknown\",\"event_id\":\"open-final-line\"}";
    std::fs::write(&source_path, raw).expect("write unclosed record");
    let before = observe_existing_source(
        root.path(),
        &source_path,
        root.path(),
        SessionMetadataMode::Embedded,
    );
    let unchanged = observe_existing_source(
        root.path(),
        &source_path,
        root.path(),
        SessionMetadataMode::Embedded,
    );
    let suffix = unchanged
        .observation()
        .appended_records_since(before.observation())
        .expect("an exact unchanged read does not require a cursor at a new line");
    assert_eq!(suffix.relation(), ObservedSourceRelation::SameObservation);
    assert_eq!(suffix.raw_suffix(), "");
    assert_eq!(suffix.records().count(), 0);
    std::fs::write(
        &source_path,
        format!("{raw}\n{{\"type\":\"unknown\",\"event_id\":\"next\"}}\n"),
    )
    .expect("extend the formerly unclosed record");
    let extended = observe_existing_source(
        root.path(),
        &source_path,
        root.path(),
        SessionMetadataMode::Embedded,
    );
    assert_eq!(
        extended
            .observation()
            .appended_records_since(before.observation())
            .expect_err("a new terminator cannot certify the old unclosed cursor")
            .kind(),
        io::ErrorKind::InvalidData
    );
    std::fs::write(
        &source_path,
        raw.replace("open-final-line", "rewritten-line"),
    )
    .expect("rewrite old bytes");
    let rewritten = observe_existing_source(
        root.path(),
        &source_path,
        root.path(),
        SessionMetadataMode::Embedded,
    );
    assert_eq!(
        rewritten
            .observation()
            .appended_records_since(before.observation())
            .expect_err("rewritten source is not a byte prefix")
            .kind(),
        io::ErrorKind::InvalidData
    );
    std::fs::write(&source_path, "").expect("empty source");
    let empty = observe_existing_source(
        root.path(),
        &source_path,
        root.path(),
        SessionMetadataMode::Embedded,
    );
    std::fs::write(&source_path, format!("{raw}\n")).expect("first complete record");
    let first = observe_existing_source(
        root.path(),
        &source_path,
        root.path(),
        SessionMetadataMode::Embedded,
    );
    let suffix = first
        .observation()
        .appended_records_since(empty.observation())
        .expect("empty source has no partial record");
    assert_eq!(suffix.relation(), ObservedSourceRelation::Appended);
    assert_eq!(suffix.records().count(), 1);
}

#[test]
fn equal_bytes_do_not_bridge_different_paths_parsers_or_fallback_directories() {
    let root = TempDir::new().expect("tempdir");
    let source_path = root.path().join("source.jsonl");
    let other_path = root.path().join("other-session.jsonl");
    let other_cwd = root.path().join("other-project");
    std::fs::create_dir(&other_cwd).expect("second fallback directory");
    let raw = "{\"type\":\"unknown\",\"sessionId\":\"same-unverified-claim\"}\n";
    std::fs::write(&source_path, raw).expect("first source");
    std::fs::write(&other_path, raw).expect("identical bytes in another source");
    let embedded = observe_existing_source(
        root.path(),
        &source_path,
        root.path(),
        SessionMetadataMode::Embedded,
    );
    let other = observe_existing_source(
        root.path(),
        &other_path,
        root.path(),
        SessionMetadataMode::Embedded,
    );
    assert_eq!(
        embedded.observation().content_sha256(),
        other.observation().content_sha256()
    );
    assert_eq!(
        other
            .observation()
            .appended_records_since(embedded.observation())
            .expect_err("the digest does not identify a stream")
            .kind(),
        io::ErrorKind::InvalidData
    );
    let fallback = observe_existing_source(
        root.path(),
        &source_path,
        root.path(),
        SessionMetadataMode::MigrationFallback,
    );
    assert_eq!(
        fallback
            .observation()
            .appended_records_since(embedded.observation())
            .expect_err("a different parser is different observation context")
            .kind(),
        io::ErrorKind::InvalidData
    );
    let other_fallback = observe_existing_source(
        root.path(),
        &source_path,
        &other_cwd,
        SessionMetadataMode::MigrationFallback,
    );
    assert_eq!(
        other_fallback
            .observation()
            .appended_records_since(fallback.observation())
            .expect_err("a different fallback directory is not the same context")
            .kind(),
        io::ErrorKind::InvalidData
    );
}

#[test]
fn duplicate_missing_null_and_unmatched_call_ids_remain_original_uncertain_claims() {
    let root = TempDir::new().expect("tempdir");
    let source_path = root.path().join("source.jsonl");
    let calls = [
        json!({"type":"tool_use","id":"duplicate","name":"Bash","input":{"command":"first"}}),
        json!({"type":"tool_use","id":"duplicate","name":"Bash","input":{"command":"different"}}),
        json!({"type":"tool_use","name":"Bash","input":{"command":"missing-id"}}),
        json!({"type":"tool_use","id":null,"name":"Bash","input":{"command":"null-id"}}),
    ];
    let results = [
        json!({"type":"tool_result","tool_use_id":"duplicate","content":"unassigned-one"}),
        json!({"type":"tool_result","tool_use_id":"duplicate","content":"unassigned-two"}),
        json!({"type":"tool_result","tool_use_id":"no-such-call","content":"unmatched"}),
        json!({"type":"tool_result","content":"missing-reference"}),
    ];
    let source_records = [
        json!({"type":"assistant","uuid":"repeated-event-id","sessionId":"source-claim",
            "message":{"content":calls}}),
        json!({"type":"user","uuid":"repeated-event-id","sessionId":"source-claim",
            "message":{"content":results}}),
    ];
    let raw = format!("{}\n{}\n", source_records[0], source_records[1]);
    std::fs::write(&source_path, &raw).expect("source with uncertain identifiers");
    let observed = observe_existing_source(
        root.path(),
        &source_path,
        root.path(),
        SessionMetadataMode::Embedded,
    );
    assert_eq!(observed.observation().source_text(), raw);
    let tools = observed
        .observation()
        .records()
        .flat_map(|record| {
            record
                .tool_blocks()
                .expect("structured original declarations")
        })
        .collect::<Vec<_>>();
    assert_eq!(tools.len(), 8);
    assert_eq!(
        tools
            .iter()
            .map(|block| block.original_call_id().cloned())
            .collect::<Vec<_>>(),
        vec![
            Some(json!("duplicate")),
            Some(json!("duplicate")),
            None,
            Some(JsonValue::Null),
            Some(json!("duplicate")),
            Some(json!("duplicate")),
            Some(json!("no-such-call")),
            None
        ]
    );
    assert_eq!(
        tools
            .iter()
            .map(ObservedToolBlock::original_block)
            .collect::<Vec<_>>(),
        calls.iter().chain(results.iter()).collect::<Vec<_>>()
    );
    assert_eq!(
        observed
            .observation()
            .records()
            .map(|record| record
                .original_record()
                .expect("original repeated event identifiers"))
            .collect::<Vec<_>>(),
        source_records
    );
}

#[test]
fn unchanged_raw_bytes_report_a_changed_actual_display_timestamp_fallback() {
    let root = TempDir::new().expect("tempdir");
    let source_path = root.path().join("source.jsonl");
    let raw = json!({"type":"message","role":"user","sessionId":"source-session",
        "uuid":"source-event","message":{"content":"no source timestamp"}})
    .to_string();
    std::fs::write(&source_path, &raw).expect("source without a declared timestamp");
    let file = std::fs::OpenOptions::new()
        .write(true)
        .open(&source_path)
        .expect("source metadata handle");
    let first_time = std::time::UNIX_EPOCH + std::time::Duration::from_secs(1_800_000_000);
    file.set_times(std::fs::FileTimes::new().set_modified(first_time))
        .expect("first actual file mtime");
    let before = observe_existing_source(
        root.path(),
        &source_path,
        root.path(),
        SessionMetadataMode::MigrationFallback,
    );
    let later_time = first_time + std::time::Duration::from_secs(120);
    file.set_times(std::fs::FileTimes::new().set_modified(later_time))
        .expect("changed actual file mtime");
    let after = observe_existing_source(
        root.path(),
        &source_path,
        root.path(),
        SessionMetadataMode::MigrationFallback,
    );
    assert_eq!(
        before.observation().source_text(),
        after.observation().source_text()
    );
    assert_eq!(
        before.observation().content_sha256(),
        after.observation().content_sha256()
    );
    assert_eq!(
        before.observation().display_timestamp_fallback(),
        Some(1_800_000_000)
    );
    assert_eq!(
        after.observation().display_timestamp_fallback(),
        Some(1_800_000_120)
    );
    let suffix = after
        .observation()
        .appended_records_since(before.observation())
        .expect("raw equality with an explicit context difference");
    assert_eq!(
        suffix.relation(),
        ObservedSourceRelation::UnchangedBytesWithDifferentDisplayContext
    );
    assert!(suffix.display_timestamp_fallback_changed());
    assert_eq!(suffix.raw_suffix(), "");
    assert_eq!(suffix.records().count(), 0);
    assert_ne!(
        serde_json::to_value(
            &before
                .pending_import()
                .expect("first display")
                .session
                .rollout_items
        )
        .expect("serialize first display"),
        serde_json::to_value(
            &after
                .pending_import()
                .expect("changed display")
                .session
                .rollout_items
        )
        .expect("serialize changed display")
    );
}
