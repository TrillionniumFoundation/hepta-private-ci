use super::*;
use pretty_assertions::assert_eq;

mod original {
    use super::super::super::AgentRunError;
    use super::super::super::CANCEL_ACK_TIMEOUT_MS;
    use super::super::super::DEADLINE_CANCEL_REASON;
    use super::super::super::RunPhase;
    use super::super::super::RunRecord;
    include!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../hia/tests/fixtures/agent_run_deadline/original_step.rs"
    ));
    pub(super) fn apply(record: &mut RunRecord, now_ms: u64) -> Result<bool, AgentRunError> {
        expire_record(record, now_ms)
    }
}

fn record(phase: RunPhase, revision: u64, deadline_ms: u64, ack: Option<u64>) -> RunRecord {
    RunRecord {
        approved_memory_input: None,
        incarnation: 1,
        snapshot: super::super::RunSnapshot {
            run_id: "run-deadline".to_string(),
            request_digest: "1".repeat(64),
            objective_digest: "2".repeat(64),
            body_digest: "3".repeat(64),
            artifact_set_digest: "4".repeat(64),
            authority_epoch: 1,
            generation: 1,
            fence_digest: "5".repeat(64),
            deadline_ms,
        },
        revision,
        phase,
        context_digest: Some("6".repeat(64)),
        compilation_receipt_digest: Some("7".repeat(64)),
        cancel_reason: Some("existing_reason".to_string()),
        cancel_ack_deadline_ms: ack,
    }
}

#[test]
fn deadline_matches_original_result_and_entire_record() {
    let phases = [
        RunPhase::Admitted,
        RunPhase::ContextAttached,
        RunPhase::Dispatched,
        RunPhase::Cancelling,
        RunPhase::Cancelled,
        RunPhase::Succeeded,
        RunPhase::Failed,
        RunPhase::Indeterminate,
    ];
    let times = [
        0,
        1,
        3000,
        u64::MAX - 3001,
        u64::MAX - 3000,
        u64::MAX - 2999,
        u64::MAX,
    ];
    for phase in phases {
        for revision in [0, 1, 9, u64::MAX - 1, u64::MAX] {
            for deadline in times {
                for now in times {
                    for ack in [None, Some(0), Some(now), Some(u64::MAX)] {
                        for reason in [None, Some("existing_reason"), Some(DEADLINE_CANCEL_REASON)]
                        {
                            let mut actual = record(phase, revision, deadline, ack);
                            actual.cancel_reason = reason.map(str::to_string);
                            let mut expected = actual.clone();
                            let original = original::apply(&mut expected, now);
                            let result = expire(&mut actual, now);
                            assert_eq!(
                                result, original,
                                "{phase:?}/{revision}/{deadline}/{now}/{ack:?}"
                            );
                            assert_eq!(
                                format!("{actual:?}"),
                                format!("{expected:?}"),
                                "{phase:?}/{revision}/{deadline}/{now}/{ack:?}"
                            );
                        }
                    }
                }
            }
        }
    }
}

#[test]
fn malformed_native_reply_never_changes_the_owner_record() {
    for (index, value) in [
        (0, 0),
        (1, 3),
        (2, 8),
        (3, 1),
        (4, 2),
        (5, 3),
        (6, 1),
        (7, 1),
        (8, 0),
    ] {
        let mut state = record(RunPhase::Admitted, 1, 0, None);
        let before = format!("{state:?}");
        let result = expire_with(&mut state, 10, |source, output, workspace| {
            let size = codex_utils_hia_native::agent_run_deadline(source, output, workspace)?;
            output[index * 8..index * 8 + 8].copy_from_slice(&u64::to_le_bytes(value));
            Ok(size)
        });
        assert_eq!(result, Err(AgentRunError::NativeBoundary), "word {index}");
        assert_eq!(format!("{state:?}"), before, "word {index}");
    }
}

#[test]
fn rejected_abi_or_wrong_length_never_changes_the_owner_record() {
    let mut state = record(RunPhase::Dispatched, u64::MAX, 0, Some(99));
    let before = format!("{state:?}");
    let result = expire_with(&mut state, 10, |_, _, _| {
        Err(codex_utils_hia_native::NativeAbiError::InvalidRequest)
    });
    assert_eq!(result, Err(AgentRunError::NativeBoundary));
    assert_eq!(format!("{state:?}"), before);
    let result = expire_with(&mut state, 10, |source, output, workspace| {
        codex_utils_hia_native::agent_run_deadline(source, output, workspace)?;
        Ok(127)
    });
    assert_eq!(result, Err(AgentRunError::NativeBoundary));
    assert_eq!(format!("{state:?}"), before);
}
