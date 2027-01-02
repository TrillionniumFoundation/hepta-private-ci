use super::*;
use pretty_assertions::assert_eq;

mod original {
    use super::super::super::AgentRunError;
    use super::super::super::RunPhase;
    use super::super::super::RunReceipt;
    use super::super::super::RunRecord;

    include!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../hia/tests/fixtures/agent_run_transition/original_owner.rs"
    ));

    pub(super) fn step(
        record: RunRecord,
        now: u64,
        expected_revision: u64,
        terminal: Option<(RunPhase, bool)>,
    ) -> (Result<RunReceipt, AgentRunError>, RunRecord) {
        let mut owner = AgentRunCoordinator {
            runs: std::collections::BTreeMap::from([("run-transition".to_string(), record)]),
        };
        let result = if let Some((target, observed)) = terminal {
            owner.observe_terminal("run-transition", expected_revision, target, observed)
        } else {
            owner.mark_dispatched(now, "run-transition", expected_revision)
        };
        (result, owner.runs.remove("run-transition").unwrap())
    }
}

const PHASES: [RunPhase; 8] = [
    RunPhase::Admitted,
    RunPhase::ContextAttached,
    RunPhase::Dispatched,
    RunPhase::Cancelling,
    RunPhase::Cancelled,
    RunPhase::Succeeded,
    RunPhase::Failed,
    RunPhase::Indeterminate,
];

fn record(phase: RunPhase, revision: u64, deadline: u64, ack: Option<u64>) -> RunRecord {
    RunRecord {
        approved_memory_input: None,
        incarnation: 1,
        snapshot: super::super::RunSnapshot {
            run_id: "run-transition".to_string(),
            request_digest: "1".repeat(64),
            objective_digest: "2".repeat(64),
            body_digest: "3".repeat(64),
            artifact_set_digest: "4".repeat(64),
            authority_epoch: 3,
            generation: 7,
            fence_digest: "5".repeat(64),
            deadline_ms: deadline,
        },
        revision,
        phase,
        context_digest: Some("6".repeat(64)),
        compilation_receipt_digest: Some("7".repeat(64)),
        cancel_reason: Some("existing_reason".to_string()),
        cancel_ack_deadline_ms: ack,
    }
}

fn compare_original(
    state: RunRecord,
    now: u64,
    expected_revision: u64,
    terminal: Option<(RunPhase, bool)>,
) {
    let (expected_result, expected_record) =
        original::step(state.clone(), now, expected_revision, terminal);
    let mut actual = state;
    let result = if let Some((target, observed)) = terminal {
        observe_terminal(&mut actual, expected_revision, target, observed)
    } else {
        mark_dispatched(&mut actual, now, expected_revision)
    };
    let result = result.map(|idempotent| super::super::receipt(&actual, idempotent));
    assert_eq!(result, expected_result);
    assert_eq!(format!("{actual:?}"), format!("{expected_record:?}"));
}

#[test]
fn dispatch_matches_original_receipt_and_entire_owner_record() {
    let times = [0, 1, 2, 3000, u64::MAX - 1, u64::MAX];
    for phase in PHASES {
        for revision in [0, 1, 9, u64::MAX - 1, u64::MAX] {
            for expected in [0, 1, 9, u64::MAX - 1, u64::MAX] {
                for deadline in times {
                    for now in times {
                        for ack in [None, Some(0), Some(now), Some(u64::MAX)] {
                            compare_original(
                                record(phase, revision, deadline, ack),
                                now,
                                expected,
                                None,
                            );
                        }
                    }
                }
            }
        }
    }
}

#[test]
fn terminal_matches_original_receipt_and_entire_owner_record() {
    for phase in PHASES {
        for revision in [0, 1, 9, u64::MAX - 1, u64::MAX] {
            for expected in [0, 1, 9, u64::MAX - 1, u64::MAX] {
                for target in PHASES {
                    for observed in [false, true] {
                        for ack in [None, Some(0), Some(17), Some(u64::MAX)] {
                            compare_original(
                                record(phase, revision, 5, ack),
                                u64::MAX,
                                expected,
                                Some((target, observed)),
                            );
                        }
                    }
                }
            }
        }
    }
}

#[test]
fn malformed_transition_reply_preserves_entire_owner_record() {
    for (index, value) in [
        (0, 0),
        (1, 8),
        (2, 8),
        (3, 9),
        (4, 1),
        (5, 1),
        (6, 1),
        (7, 1),
        (8, 0),
    ] {
        let mut state = record(RunPhase::ContextAttached, 9, 10, Some(17));
        let before = format!("{state:?}");
        let request = [1, 0, 1, 9, 9, 10, 1, 0, 0, 0, 0, 0];
        let result = apply(&mut state, request, |source, output, workspace| {
            let size = codex_utils_hia_native::agent_run_transition(source, output, workspace)?;
            output[index * 8..index * 8 + 8].copy_from_slice(&u64::to_le_bytes(value));
            Ok(size)
        });
        assert_eq!(result, Err(AgentRunError::NativeBoundary), "word {index}");
        assert_eq!(format!("{state:?}"), before, "word {index}");
    }
}

#[test]
fn rejected_transition_abi_or_wrong_length_preserves_entire_owner_record() {
    let mut state = record(RunPhase::Cancelling, u64::MAX, 10, Some(17));
    let before = format!("{state:?}");
    let request = [1, 1, 3, u64::MAX, u64::MAX, 0, 0, 5, 1, 0, 0, 0];
    let result = apply(&mut state, request, |_, _, _| {
        Err(codex_utils_hia_native::NativeAbiError::InvalidRequest)
    });
    assert_eq!(result, Err(AgentRunError::NativeBoundary));
    assert_eq!(format!("{state:?}"), before);
    let result = apply(&mut state, request, |source, output, workspace| {
        codex_utils_hia_native::agent_run_transition(source, output, workspace)?;
        Ok(159)
    });
    assert_eq!(result, Err(AgentRunError::NativeBoundary));
    assert_eq!(format!("{state:?}"), before);
}
