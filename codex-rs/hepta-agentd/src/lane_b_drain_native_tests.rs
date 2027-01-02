use super::super::AgentRunCoordinator;
use super::super::RunReceipt;
use super::super::RunSnapshot;
use super::super::RuntimeComposition;
use super::super::receipt;
use super::*;
use pretty_assertions::assert_eq;
use std::collections::BTreeMap;

#[allow(dead_code)]
mod original {
    use super::super::super::AgentRunError;
    use super::super::super::CANCEL_ACK_TIMEOUT_MS;
    use super::super::super::CancellationDisposition;
    use super::super::super::DEADLINE_CANCEL_REASON;
    use super::super::super::MAX_CANCEL_REASON_BYTES;
    use super::super::super::MAX_RETAINED_RUNS;
    use super::super::super::RunPhase;
    use super::super::super::RunReceipt;
    use super::super::super::RunRecord;
    use super::super::super::RunSnapshot;
    use std::collections::BTreeMap;
    include!("lane_b_start_cancel_original_owner_compat.rs");
    include!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../hia/tests/fixtures/agent_run_start_cancel/original_drain_methods.rs"
    ));
}

fn owner() -> AgentRunCoordinator {
    AgentRunCoordinator::compose_runtime(RuntimeComposition {
        agent_id: "agent".to_string(),
        supervisor_generation: 1,
        agentd_generation: 1,
        configuration_digest: "1".repeat(64),
        ports_digest: "2".repeat(64),
        max_active_runs: 3,
    })
    .unwrap()
}

fn record() -> RunRecord {
    RunRecord {
        approved_memory_input: None,
        incarnation: 1,
        snapshot: RunSnapshot {
            run_id: "run".to_string(),
            request_digest: "1".repeat(64),
            objective_digest: "2".repeat(64),
            body_digest: "3".repeat(64),
            artifact_set_digest: "4".repeat(64),
            authority_epoch: 1,
            generation: 1,
            fence_digest: "5".repeat(64),
            deadline_ms: u64::MAX,
        },
        revision: 7,
        phase: RunPhase::Admitted,
        context_digest: Some("a".repeat(64)),
        compilation_receipt_digest: Some("b".repeat(64)),
        cancel_reason: None,
        cancel_ack_deadline_ms: None,
    }
}

fn reference(owner: &AgentRunCoordinator) -> original::OriginalCoordinator {
    original::OriginalCoordinator {
        runs: owner.runs.clone(),
        accepting_runs: owner.accepting_runs,
        max_active_runs: owner.max_active_runs,
    }
}

// Preserve the frozen ABI oracle, including its partial overflow reply.
fn legacy_native_drain(
    owner: &mut AgentRunCoordinator,
    now_ms: u64,
    reason: &str,
) -> Result<usize, AgentRunError> {
    super::super::validate_cancel_reason(reason)?;
    owner.accepting_runs = false;
    for record in owner.runs.values_mut() {
        drain(record, now_ms, reason)?;
    }
    Ok(owner.unresolved_run_count())
}

fn state(runs: &BTreeMap<String, RunRecord>) -> Vec<(String, RunSnapshot, RunReceipt)> {
    runs.iter()
        .map(|(key, record)| {
            (
                key.clone(),
                record.snapshot.clone(),
                receipt(record, /*idempotent*/ false),
            )
        })
        .collect()
}

#[test]
fn drain_matches_original_expiry_noops_and_partial_overflow_state() {
    let long = "同".repeat(170) + "ab";
    for phase in 0..8 {
        for revision in [0, 7, u64::MAX - 1, u64::MAX] {
            for now in [0, 7, u64::MAX - 3_000, u64::MAX - 2_999, u64::MAX] {
                for deadline in [0, now, now.saturating_add(1)] {
                    for ack in [None, Some(now), Some(now.saturating_add(1))] {
                        for (previous, reason) in [
                            (None, "stop"),
                            (Some("different reason"), "stop"),
                            (Some(""), "stop"),
                            (Some("old"), long.as_str()),
                        ] {
                            let mut actual = owner();
                            let mut current = record();
                            current.phase = super::phase(phase).unwrap();
                            current.revision = revision;
                            current.snapshot.deadline_ms = deadline;
                            current.cancel_ack_deadline_ms = ack;
                            current.cancel_reason = previous.map(str::to_string);
                            actual.runs.insert("run".to_string(), current);
                            let mut coordinator = owner();
                            coordinator.runs = actual.runs.clone();
                            let before = state(&coordinator.runs);
                            let mut expected = reference(&actual);
                            let legacy_result = legacy_native_drain(&mut actual, now, reason);
                            assert_eq!(
                                legacy_result,
                                expected.begin_drain(now, reason),
                                "phase={phase}, revision={revision}, now={now}, deadline={deadline}, ack={ack:?}"
                            );
                            assert_eq!(state(&actual.runs), state(&expected.runs));
                            assert_eq!(actual.accepting_runs, expected.accepting_runs);
                            let result = coordinator.begin_drain(now, reason);
                            assert_eq!(result, legacy_result);
                            if result.is_err() {
                                assert_eq!(state(&coordinator.runs), before);
                            } else {
                                assert_eq!(state(&coordinator.runs), state(&expected.runs));
                            }
                            assert_eq!(coordinator.accepting_runs, expected.accepting_runs);
                        }
                    }
                }
            }
        }
    }
}

#[test]
fn drain_retains_ordered_prior_mutations_and_stops_at_first_overflow() {
    for overflow_at in 0..3 {
        let mut actual = owner();
        for (index, name) in ["a", "b", "c"].into_iter().enumerate() {
            let mut current = record();
            current.snapshot.run_id = name.to_string();
            current.revision = if index == overflow_at { u64::MAX } else { 7 };
            actual.runs.insert(name.to_string(), current);
        }
        let mut coordinator = owner();
        coordinator.runs = actual.runs.clone();
        let failed_key = ["a", "b", "c"][overflow_at];
        let failed_record = coordinator.runs[failed_key].clone();
        let mut expected = reference(&actual);
        assert_eq!(
            legacy_native_drain(&mut actual, 1, "shutdown"),
            expected.begin_drain(1, "shutdown")
        );
        assert_eq!(state(&actual.runs), state(&expected.runs));
        assert_eq!(actual.accepting_runs, expected.accepting_runs);
        assert_eq!(
            coordinator.begin_drain(1, "shutdown"),
            Err(AgentRunError::ArithmeticOverflow)
        );
        expected.runs.insert(failed_key.to_string(), failed_record);
        assert_eq!(state(&coordinator.runs), state(&expected.runs));
        assert_eq!(coordinator.accepting_runs, expected.accepting_runs);
    }
}

#[test]
fn drain_validates_reason_before_closing_admissions() {
    for reason in ["", " \t", "a\0b"] {
        let mut actual = owner();
        actual.runs.insert("run".to_string(), record());
        let mut expected = reference(&actual);
        assert_eq!(
            actual.begin_drain(1, reason),
            expected.begin_drain(1, reason)
        );
        assert_eq!(state(&actual.runs), state(&expected.runs));
        assert_eq!(actual.accepting_runs, expected.accepting_runs);
    }
}

#[test]
fn malformed_drain_reply_never_applies_a_partial_patch() {
    for (word, value) in [
        (0, 1_u64),
        (1, 1),
        (1, 2),
        (1, 4),
        (1, 6),
        (2, 7),
        (3, 99),
        (4, 2),
        (5, 1),
        (6, 1),
        (7, 3),
        (8, 0),
    ] {
        let mut actual = record();
        let before = receipt(&actual, /*idempotent*/ false);
        let result = drain_with(&mut actual, 1, "stop", |input, output, workspace| {
            let written = codex_utils_hia_native::agent_run_start_cancel(input, output, workspace)?;
            output[word * 8..word * 8 + 8].copy_from_slice(&value.to_le_bytes());
            Ok(written)
        });
        assert_eq!(result, Err(AgentRunError::NativeBoundary));
        assert_eq!(receipt(&actual, /*idempotent*/ false), before);
    }
    let mut actual = record();
    let before = receipt(&actual, /*idempotent*/ false);
    assert_eq!(
        drain_with(&mut actual, 1, "stop", |_, _, _| {
            Err(codex_utils_hia_native::NativeAbiError::InvalidRequest)
        }),
        Err(AgentRunError::NativeBoundary)
    );
    assert_eq!(receipt(&actual, /*idempotent*/ false), before);
}
