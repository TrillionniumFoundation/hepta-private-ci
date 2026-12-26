use super::*;

fn input() -> NativePreparedInputV2 {
    NativePreparedInputV2 {
        schema_version: 2,
        prompt: "Use only the original admitted evidence.".to_string(),
        context_query: Some("original query".to_string()),
        agentd_socket: std::env::temp_dir().join("original-owner.sock"),
        timeout_ms: 5_000,
        intelligence: Some(NativeIntelligenceInputBindingV2 {
            snapshot: NativeRunSnapshotV2 {
                run_id: "original-intelligence-run".to_string(),
                request_digest: "1".repeat(/*n*/ 64),
                objective_digest: "2".repeat(/*n*/ 64),
                body_digest: "3".repeat(/*n*/ 64),
                artifact_set_digest: "4".repeat(/*n*/ 64),
                authority_epoch: 9,
                generation: 5,
                fence_digest: "5".repeat(/*n*/ 64),
                deadline_ms: 10_000,
            },
            expected_revision: 2,
            context_digest: "b".repeat(/*n*/ 64),
            envelope_digest: "c".repeat(/*n*/ 64),
        }),
    }
}

#[test]
fn v2_malformed_input_and_missing_snapshot_fields_are_rejected() {
    for field in [
        "schema",
        "empty",
        "size",
        "relative",
        "timeout",
        "query",
        "revision",
        "epoch",
        "generation",
        "deadline",
        "digest",
    ] {
        let mut changed = input();
        match field {
            "schema" => changed.schema_version = 1,
            "empty" => changed.prompt.clear(),
            "size" => changed.prompt = "x".repeat(/*n*/ 32 * 1024 + 1),
            "relative" => changed.agentd_socket = PathBuf::from("relative.sock"),
            "timeout" => changed.timeout_ms = 3_600_001,
            "query" => changed.context_query = Some(String::new()),
            "revision" => changed.intelligence.as_mut().unwrap().expected_revision = 0,
            "epoch" => {
                changed
                    .intelligence
                    .as_mut()
                    .unwrap()
                    .snapshot
                    .authority_epoch = 0
            }
            "generation" => changed.intelligence.as_mut().unwrap().snapshot.generation = 0,
            "deadline" => changed.intelligence.as_mut().unwrap().snapshot.deadline_ms = 0,
            "digest" => changed
                .intelligence
                .as_mut()
                .unwrap()
                .snapshot
                .request_digest
                .clear(),
            _ => unreachable!(),
        }
        assert!(changed.payload_digest().is_err(), "{field}");
    }
    let value = serde_json::to_value(input()).unwrap();
    for field in [
        "run_id",
        "request_digest",
        "objective_digest",
        "body_digest",
        "artifact_set_digest",
        "authority_epoch",
        "generation",
        "fence_digest",
        "deadline_ms",
    ] {
        let mut missing = value.clone();
        missing["intelligence"]["snapshot"]
            .as_object_mut()
            .unwrap()
            .remove(field);
        assert!(
            serde_json::from_value::<NativePreparedInputV2>(missing).is_err(),
            "{field}"
        );
    }
    let mut unknown = value;
    unknown["intelligence"]["snapshot"]["current_snapshot_fallback"] = true.into();
    assert!(serde_json::from_value::<NativePreparedInputV2>(unknown).is_err());
}

#[test]
fn v1_run_id_only_input_cannot_be_reinterpreted_as_v3() {
    let mut legacy = serde_json::to_value(input()).unwrap();
    legacy["schema_version"] = 1.into();
    legacy["intelligence"]
        .as_object_mut()
        .unwrap()
        .remove("snapshot");
    legacy["intelligence"]["run_id"] = "original-intelligence-run".into();
    assert!(serde_json::from_value::<NativePreparedInputV2>(legacy).is_err());
}
