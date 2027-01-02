use super::*;
use pretty_assertions::assert_eq;

fn original_input() -> NativePreparedInputV2 {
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

fn input() -> NativePreparedInputV3 {
    NativePreparedInputV3 {
        schema_version: 3,
        original_input: original_input(),
        history_policy: NativePersistentHistoryPolicyV1::ISOLATED,
    }
}

fn prepared_request() -> NativeRequest {
    NativeRequest {
        payload_digest: input().payload_digest().unwrap(),
        ..request("r1")
    }
}

fn journal_bytes(control: &mut DurableInferenceControl) -> Vec<u8> {
    control
        .qualification_file_bytes(/*max_bytes*/ 1024 * 1024)
        .unwrap()
}

#[test]
fn persistent_history_digest_keeps_the_existing_opt_in_domain_and_full_policy() {
    let expected = codex_hepta_types::Digest32::of_bytes(
        &serde_json::to_vec(&(
            "hepta.native-persistent-thread-history.v1",
            original_input().payload_digest().unwrap(),
            [
                ("features.memories", false),
                ("memories.generate_memories", false),
            ],
        ))
        .unwrap(),
    )
    .to_string();
    assert_eq!(input().payload_digest().unwrap(), expected);
    assert_ne!(
        input().payload_digest().unwrap(),
        original_input().payload_digest().unwrap()
    );
    let value = serde_json::to_value(input()).unwrap();
    for field in [
        "schema_version",
        "ephemeral",
        "features_memories",
        "memories_generate_memories",
    ] {
        let mut missing = value.clone();
        missing["history_policy"]
            .as_object_mut()
            .unwrap()
            .remove(field);
        assert!(
            serde_json::from_value::<NativePreparedInputV3>(missing).is_err(),
            "{field}"
        );
    }
    let mut unknown = value.clone();
    unknown["history_policy"]["ambient_history_fallback"] = true.into();
    assert!(serde_json::from_value::<NativePreparedInputV3>(unknown).is_err());
    for field in ["schema_version", "original_input", "history_policy"] {
        let mut missing = value.clone();
        missing.as_object_mut().unwrap().remove(field);
        assert!(
            serde_json::from_value::<NativePreparedInputV3>(missing).is_err(),
            "{field}"
        );
    }
}

#[test]
fn persistent_policy_and_original_input_mutations_refuse_before_journal_change() {
    let path = path("prepared-v3-policy-mismatch");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    let before = journal_bytes(&mut control);
    for field in [
        "version",
        "policy_version",
        "ephemeral",
        "memory_feature",
        "memory_generation",
        "prompt",
        "query",
        "socket",
        "timeout",
        "snapshot",
    ] {
        let mut changed = input();
        let expected = match field {
            "version" => {
                changed.schema_version = 2;
                Error::InvalidIdentity("native prepared input v3")
            }
            "policy_version" | "ephemeral" | "memory_feature" | "memory_generation" => {
                match field {
                    "policy_version" => changed.history_policy.schema_version = 2,
                    "ephemeral" => changed.history_policy.ephemeral = true,
                    "memory_feature" => changed.history_policy.features_memories = true,
                    "memory_generation" => changed.history_policy.memories_generate_memories = true,
                    _ => unreachable!(),
                }
                Error::InvalidIdentity("native persistent history policy v1")
            }
            _ => {
                match field {
                    "prompt" => changed.original_input.prompt.push('!'),
                    "query" => {
                        changed.original_input.context_query = Some("different query".into())
                    }
                    "socket" => {
                        changed.original_input.agentd_socket =
                            std::env::temp_dir().join("different-owner.sock")
                    }
                    "timeout" => changed.original_input.timeout_ms += 1,
                    "snapshot" => {
                        changed
                            .original_input
                            .intelligence
                            .as_mut()
                            .unwrap()
                            .snapshot
                            .authority_epoch += 1
                    }
                    _ => unreachable!(),
                }
                Error::Conflict
            }
        };
        assert_eq!(
            control.reserve_native_prepared_v3(
                prepared_request(),
                /*maximum_in_flight*/ 1,
                changed
            ),
            Err(expected),
            "{field}"
        );
        assert_eq!(journal_bytes(&mut control), before, "{field}");
        assert!(control.native_record("r1").is_none(), "{field}");
    }
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn persistent_input_reopens_retries_and_compacts_with_exact_reserved_state() {
    let path = path("prepared-v3-reopen");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    let expected = control
        .reserve_native_prepared_v3(prepared_request(), /*maximum_in_flight*/ 1, input())
        .unwrap();
    assert_eq!(expected.prepared_input_v3, Some(input()));
    assert!(expected.prepared_input_v2.is_none());
    let before = journal_bytes(&mut control);
    assert_eq!(
        control
            .reserve_native_prepared_v3(prepared_request(), /*maximum_in_flight*/ 1, input())
            .unwrap(),
        expected
    );
    assert_eq!(journal_bytes(&mut control), before);
    let (_, abort) = control
        .dispatch_native_with_pre_effect_abort("r1", dispatch())
        .unwrap();
    drop(abort);
    let dispatching = control.native_record("r1").unwrap().clone();
    control.compact_journal().unwrap();
    drop(control);
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&dispatching));
    assert_eq!(
        control.dispatch_native("r1", dispatch()),
        Err(Error::InvalidTransition)
    );
    assert_eq!(
        control.reserve_native(request("new"), /*maximum_in_flight*/ 1),
        Err(Error::CapacityExceeded)
    );
    control.native_started("r1", "turn-1".into()).unwrap();
    control.cancel_native("r1").unwrap();
    let terminal = control
        .settle_native("r1", output(NativeRunStatus::Interrupted, /*tokens*/ None))
        .unwrap();
    assert_eq!(terminal.prepared_input_v3, Some(input()));
    assert!(terminal.cancel_requested);
    assert_eq!(terminal.state, NativeReservationState::Released);
    control.compact_journal().unwrap();
    drop(control);
    let control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&terminal));
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn persistent_input_never_backfills_digest_only_history() {
    let path = path("prepared-v3-digest-only");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    let original = control
        .reserve_native(prepared_request(), /*maximum_in_flight*/ 1)
        .unwrap();
    let before = journal_bytes(&mut control);
    assert_eq!(
        control
            .reserve_native_prepared_v3(prepared_request(), /*maximum_in_flight*/ 1, input())
            .unwrap(),
        original
    );
    assert_eq!(journal_bytes(&mut control), before);
    assert!(original.prepared_input_v2.is_none());
    assert!(original.prepared_input_v3.is_none());
    drop(control);
    let control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&original));
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn persistent_checkpoint_refuses_policy_changes_mixed_inputs_and_legacy_prefix() {
    let path = path("prepared-v3-checkpoint-corruption");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    let expected = control
        .reserve_native_prepared_v3(prepared_request(), /*maximum_in_flight*/ 1, input())
        .unwrap();
    control.compact_journal().unwrap();
    drop(control);
    let original = std::fs::read_to_string(&path).unwrap();
    let checkpoint_line = original
        .lines()
        .find(|line| line.starts_with(CHECKPOINT_PREFIX))
        .unwrap();
    let value: serde_json::Value =
        serde_json::from_str(checkpoint_line.strip_prefix(CHECKPOINT_PREFIX).unwrap()).unwrap();
    for mutation in ["policy", "input", "both_versions", "old_checkpoint"] {
        let mut value = value.clone();
        let prefix = match mutation {
            "policy" => {
                value["record"]["prepared_input_v3"]["history_policy"]["features_memories"] =
                    true.into();
                CHECKPOINT_PREFIX
            }
            "input" => {
                value["record"]["prepared_input_v3"]["original_input"]["prompt"] =
                    "replacement".into();
                CHECKPOINT_PREFIX
            }
            "both_versions" => {
                value["record"]["prepared_input_v2"] =
                    serde_json::to_value(original_input()).unwrap();
                CHECKPOINT_PREFIX
            }
            "old_checkpoint" => LEGACY_CHECKPOINT_PREFIX,
            _ => unreachable!(),
        };
        let damaged_line = format!("{prefix}{}", serde_json::to_string(&value).unwrap());
        let damaged = original.replace(checkpoint_line, &damaged_line);
        assert_ne!(damaged, original, "{mutation}");
        std::fs::write(&path, &damaged).unwrap();
        assert!(
            DurableInferenceControl::open(&path, /*capacity*/ 8).is_err(),
            "{mutation}"
        );
        assert_eq!(
            std::fs::read_to_string(&path).unwrap(),
            damaged,
            "{mutation}"
        );
    }
    std::fs::write(&path, &original).unwrap();
    let control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&expected));
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn legacy_v2_event_encoding_stays_exact_and_does_not_acquire_history_policy() {
    let path = path("prepared-v2-encoding-after-v3");
    let original_input = original_input();
    let request = NativeRequest {
        payload_digest: original_input.payload_digest().unwrap(),
        ..request("r1")
    };
    let expected_event = format!(
        "{{\"ReservePreparedV2\":{{\"request\":{},\"maximum_in_flight\":1,\"input\":{}}}}}",
        serde_json::to_string(&request).unwrap(),
        serde_json::to_string(&original_input).unwrap(),
    );
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    let expected = control
        .reserve_native_prepared_v2(
            request,
            /*maximum_in_flight*/ 1,
            original_input.clone(),
        )
        .unwrap();
    let image = String::from_utf8(journal_bytes(&mut control)).unwrap();
    let line = image
        .lines()
        .find_map(|line| line.strip_prefix(JOURNAL_PREFIX))
        .unwrap();
    assert_eq!(line, expected_event);
    assert!(!image.contains("prepared_input_v3"));
    assert!(!image.contains("history_policy"));
    assert_eq!(expected.prepared_input_v2, Some(original_input));
    assert!(expected.prepared_input_v3.is_none());
    control.compact_journal().unwrap();
    let checkpoint = String::from_utf8(journal_bytes(&mut control)).unwrap();
    assert!(!checkpoint.contains("prepared_input_v3"));
    assert!(!checkpoint.contains("history_policy"));
    drop(control);
    let control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&expected));
    drop(control);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn persistent_prepared_input_crash_child() {
    let Some(path) = std::env::var_os("HEPTA_NATIVE_PREPARED_V3_CHILD") else {
        return;
    };
    let mut control = DurableInferenceControl::open(PathBuf::from(path), /*capacity*/ 8).unwrap();
    control
        .reserve_native_prepared_v3(prepared_request(), /*maximum_in_flight*/ 1, input())
        .unwrap();
    control.dispatch_native("r1", dispatch()).unwrap();
    std::process::exit(/*code*/ 0);
}

#[test]
fn process_loss_preserves_exact_persistent_input_and_the_uncertain_slot() {
    let path = path("prepared-v3-process-loss");
    let status = std::process::Command::new(std::env::current_exe().unwrap())
        .args(["--exact", "durable_control::native::tests::prepared_input_v3::persistent_prepared_input_crash_child"])
        .env("HEPTA_NATIVE_PREPARED_V3_CHILD", &path)
        .status().unwrap();
    assert!(status.success());
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    let retained = control.native_record("r1").unwrap();
    assert_eq!(retained.prepared_input_v3, Some(input()));
    assert!(retained.prepared_input_v2.is_none());
    assert_eq!(retained.state, NativeReservationState::Dispatching);
    assert_eq!(
        control.reserve_native(request("new"), /*maximum_in_flight*/ 1),
        Err(Error::CapacityExceeded)
    );
    assert_eq!(
        control.dispatch_native("r1", dispatch()),
        Err(Error::InvalidTransition)
    );
    drop(control);
    std::fs::remove_file(path).unwrap();
}
