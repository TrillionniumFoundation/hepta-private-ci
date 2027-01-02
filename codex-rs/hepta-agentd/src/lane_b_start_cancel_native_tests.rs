use super::super::RuntimeComposition;
use super::super::receipt;
use super::*;
use pretty_assertions::assert_eq;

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
}

fn owner() -> AgentRunCoordinator {
    AgentRunCoordinator::compose_runtime(RuntimeComposition {
        agent_id: "agent".to_string(),
        supervisor_generation: 1,
        agentd_generation: 1,
        configuration_digest: "1".repeat(64),
        ports_digest: "2".repeat(64),
        max_active_runs: 1,
    })
    .unwrap()
}

fn snapshot() -> RunSnapshot {
    RunSnapshot {
        run_id: "run".to_string(),
        request_digest: "1".repeat(64),
        objective_digest: "2".repeat(64),
        body_digest: "3".repeat(64),
        artifact_set_digest: "4".repeat(64),
        authority_epoch: 1,
        generation: 1,
        fence_digest: "5".repeat(64),
        deadline_ms: u64::MAX,
    }
}

fn reference(owner: &AgentRunCoordinator) -> original::OriginalCoordinator {
    original::OriginalCoordinator {
        runs: owner.runs.clone(),
        accepting_runs: owner.accepting_runs,
        max_active_runs: owner.max_active_runs,
    }
}

fn state(
    runs: &std::collections::BTreeMap<String, RunRecord>,
) -> Vec<(String, RunSnapshot, super::super::RunReceipt)> {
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
fn start_preserves_complete_snapshot_and_error_priority() {
    for field in 0..10 {
        let mut actual = owner();
        let incoming = snapshot();
        actual.start_run(0, incoming.clone()).unwrap();
        actual.close_admissions();
        let stored = &mut actual.runs.get_mut("run").unwrap().snapshot;
        match field {
            0 => stored.run_id.push('x'),
            1 => stored.request_digest.replace_range(63.., "a"),
            2 => stored.objective_digest.replace_range(63.., "a"),
            3 => stored.body_digest.replace_range(63.., "a"),
            4 => stored.artifact_set_digest.replace_range(63.., "a"),
            5 => stored.authority_epoch += 1,
            6 => stored.generation += 1,
            7 => stored.fence_digest.replace_range(63.., "a"),
            8 => stored.deadline_ms -= 1,
            9 => {}
            _ => unreachable!(),
        }
        let mut expected = reference(&actual);
        assert_eq!(
            actual.start_run(0, incoming.clone()),
            expected.start_run(0, incoming)
        );
        assert_eq!(state(&actual.runs), state(&expected.runs));
    }
    let mut actual = owner();
    let mut invalid = snapshot();
    invalid.request_digest = "x".repeat(64);
    actual.close_admissions();
    let mut expected = reference(&actual);
    assert_eq!(
        actual.start_run(0, invalid.clone()),
        expected.start_run(0, invalid)
    );
    assert_eq!(state(&actual.runs), state(&expected.runs));
}

#[test]
fn start_preserves_both_capacity_limits() {
    for retained in [1, 1_024] {
        for accepting in [false, true] {
            let mut actual = owner();
            actual.start_run(0, snapshot()).unwrap();
            let mut record = actual.runs["run"].clone();
            if retained == 1_024 {
                record.phase = RunPhase::Succeeded;
                actual.runs.clear();
                for index in 0..retained {
                    record.snapshot.run_id = format!("old-{index}");
                    actual
                        .runs
                        .insert(record.snapshot.run_id.clone(), record.clone());
                }
            }
            actual.accepting_runs = accepting;
            let mut incoming = snapshot();
            incoming.run_id = "new".to_string();
            let mut expected = reference(&actual);
            assert_eq!(
                actual.start_run(0, incoming.clone()),
                expected.start_run(0, incoming)
            );
            assert_eq!(state(&actual.runs), state(&expected.runs));
        }
    }
}

#[test]
fn cancel_matches_original_results_and_partial_error_state() {
    let mut seed = owner();
    seed.start_run(0, snapshot()).unwrap();
    let prototype = seed.runs["run"].clone();
    let long = "同".repeat(170) + "aa";
    let different = "同".repeat(170) + "ab";
    for phase in 0..8 {
        for revision in [0, 1, u64::MAX - 1, u64::MAX] {
            for now in [0, 7, u64::MAX - 3_000, u64::MAX - 2_999, u64::MAX] {
                for deadline in [0, now, now.saturating_add(1)] {
                    for ack in [None, Some(now), Some(now.saturating_add(1))] {
                        for (old_reason, reason) in [
                            (None, "stop"),
                            (Some("stop"), "stop"),
                            (Some("stop "), "stop"),
                            (Some(long.as_str()), different.as_str()),
                        ] {
                            for expected_revision in [revision, revision ^ 1] {
                                let mut actual = owner();
                                let mut record = prototype.clone();
                                record.phase = super::phase(phase).unwrap();
                                record.revision = revision;
                                record.snapshot.deadline_ms = deadline;
                                record.cancel_ack_deadline_ms = ack;
                                record.cancel_reason = old_reason.map(str::to_string);
                                record.context_digest = Some("a".repeat(64));
                                record.compilation_receipt_digest = Some("b".repeat(64));
                                actual.runs.insert("run".to_string(), record);
                                let mut legacy = owner();
                                legacy.runs = actual.runs.clone();
                                let before = state(&actual.runs);
                                let mut expected = reference(&actual);
                                let expected_result =
                                    expected.cancel_run(now, "run", expected_revision, reason);
                                let record = legacy.runs.get_mut("run").unwrap();
                                let legacy_result = cancel(record, now, expected_revision, reason)
                                    .map(|(disposition, idempotent)| {
                                        (disposition, receipt(record, idempotent))
                                    });
                                assert_eq!(legacy_result, expected_result);
                                assert_eq!(state(&legacy.runs), state(&expected.runs));
                                let actual_result =
                                    actual.cancel_run(now, "run", expected_revision, reason);
                                assert_eq!(
                                    actual_result, expected_result,
                                    "phase={phase}, revision={revision}, now={now}, deadline={deadline}, ack={ack:?}"
                                );
                                if actual_result.is_err() {
                                    assert_eq!(state(&actual.runs), before);
                                } else {
                                    assert_eq!(state(&actual.runs), state(&expected.runs));
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

#[test]
fn cancel_validates_identity_and_reason_before_lookup_or_revision() {
    for (identity, reason) in [
        ("bad id", ""),
        ("missing", " \t"),
        ("missing", "a\0b"),
        ("missing", "stop"),
    ] {
        let mut actual = owner();
        let mut expected = reference(&actual);
        assert_eq!(
            actual.cancel_run(u64::MAX, identity, 0, reason),
            expected.cancel_run(u64::MAX, identity, 0, reason)
        );
        assert_eq!(state(&actual.runs), state(&expected.runs));
    }
}

#[test]
fn malformed_cancel_reply_never_mutates_owner() {
    let mut owner = owner();
    owner.start_run(0, snapshot()).unwrap();
    let original = owner.runs["run"].clone();
    for (word, value) in [
        (0, 0_u64),
        (1, 2),
        (1, 3),
        (1, 5),
        (1, 7),
        (2, 8),
        (3, 99),
        (4, 3),
        (5, 3),
        (6, 1),
        (7, 3),
        (8, 0),
    ] {
        let mut record = original.clone();
        let before = receipt(&record, /*idempotent*/ false);
        let result = cancel_with(
            &mut record,
            1,
            1,
            "stop",
            |input: &[u8], output: &mut [u8], workspace: &mut [u8]| {
                let written =
                    codex_utils_hia_native::agent_run_start_cancel(input, output, workspace)?;
                output[word * 8..word * 8 + 8].copy_from_slice(&value.to_le_bytes());
                Ok(written)
            },
        );
        assert_eq!(result, Err(AgentRunError::NativeBoundary));
        assert_eq!(receipt(&record, /*idempotent*/ false), before);
        assert_eq!(record.snapshot, original.snapshot);
    }
}

#[test]
fn start_rejects_wrong_echo_unknown_status_and_truncated_reply() {
    let owner = owner();
    for fault in 0..4 {
        let result = start_with(
            &owner,
            &snapshot(),
            |input: &[u8], output: &mut [u8], workspace: &mut [u8]| {
                let written =
                    codex_utils_hia_native::agent_run_start_cancel(input, output, workspace)?;
                match fault {
                    0 => output[64] ^= 1,
                    1 => output[8..16].copy_from_slice(&5_u64.to_le_bytes()),
                    2 => output[16] = 1,
                    3 => return Ok(written - 1),
                    _ => unreachable!(),
                }
                Ok(written)
            },
        );
        assert_eq!(result, Err(AgentRunError::NativeBoundary));
        assert!(owner.runs.is_empty());
    }
}
