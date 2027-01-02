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
        "/../../hia/tests/fixtures/agent_run_start_cancel/original_indeterminate_methods.rs"
    ));
}

fn owner() -> AgentRunCoordinator {
    AgentRunCoordinator::compose_runtime(RuntimeComposition {
        agent_id: "agent".to_string(),
        supervisor_generation: 1,
        agentd_generation: 1,
        configuration_digest: "1".repeat(64),
        ports_digest: "2".repeat(64),
        max_active_runs: 8,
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
fn legacy_native_indeterminate(
    owner: &mut AgentRunCoordinator,
    reason: &str,
) -> Result<usize, AgentRunError> {
    super::super::validate_cancel_reason(reason)?;
    let mut changed = 0usize;
    for record in owner.runs.values_mut() {
        if mark_indeterminate(record, reason)? {
            changed = changed
                .checked_add(1)
                .ok_or(AgentRunError::ArithmeticOverflow)?;
        }
    }
    Ok(changed)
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
fn indeterminate_matches_original_changes_noops_and_partial_overflow() {
    let long = "同".repeat(170) + "ab";
    let ascii = "r".repeat(512);
    let mut cases = 0;
    for phase in 0..8 {
        for revision in [0, 7, u64::MAX - 1, u64::MAX] {
            for deadline in [0, 7, u64::MAX] {
                for ack in [None, Some(0), Some(u64::MAX)] {
                    for previous in [
                        None,
                        Some(""),
                        Some("different reason"),
                        Some(long.as_str()),
                    ] {
                        for reason in ["stop", " stop ", long.as_str(), ascii.as_str()] {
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
                            let legacy_result = legacy_native_indeterminate(&mut actual, reason);
                            assert_eq!(
                                legacy_result,
                                expected.mark_unresolved_indeterminate(reason),
                                "phase={phase}, revision={revision}, deadline={deadline}, ack={ack:?}"
                            );
                            assert_eq!(state(&actual.runs), state(&expected.runs));
                            assert_eq!(actual.accepting_runs, expected.accepting_runs);
                            let result = coordinator.mark_unresolved_indeterminate(reason);
                            assert_eq!(result, legacy_result);
                            if result.is_err() {
                                assert_eq!(state(&coordinator.runs), before);
                            } else {
                                assert_eq!(state(&coordinator.runs), state(&expected.runs));
                            }
                            assert_eq!(coordinator.accepting_runs, expected.accepting_runs);
                            cases += 1;
                        }
                    }
                }
            }
        }
    }
    assert_eq!(cases, 4_608);
}

#[test]
fn indeterminate_retains_ordered_mutations_and_stops_at_first_overflow() {
    for phase in [RunPhase::Dispatched, RunPhase::Cancelling] {
        for overflow_at in 0..3 {
            let mut actual = owner();
            for (index, name) in ["a", "b", "c"].into_iter().enumerate() {
                let mut current = record();
                current.snapshot.run_id = name.to_string();
                current.phase = phase;
                current.revision = if index == overflow_at { u64::MAX } else { 7 };
                current.cancel_ack_deadline_ms = Some(0);
                current.cancel_reason = (index == 1).then(String::new);
                actual.runs.insert(name.to_string(), current);
            }
            let mut coordinator = owner();
            coordinator.runs = actual.runs.clone();
            let failed_key = ["a", "b", "c"][overflow_at];
            let failed_record = coordinator.runs[failed_key].clone();
            let mut expected = reference(&actual);
            assert_eq!(
                legacy_native_indeterminate(&mut actual, "shutdown"),
                expected.mark_unresolved_indeterminate("shutdown")
            );
            assert_eq!(state(&actual.runs), state(&expected.runs));
            assert_eq!(actual.accepting_runs, expected.accepting_runs);
            assert_eq!(
                coordinator.mark_unresolved_indeterminate("shutdown"),
                Err(AgentRunError::ArithmeticOverflow)
            );
            expected.runs.insert(failed_key.to_string(), failed_record);
            assert_eq!(state(&coordinator.runs), state(&expected.runs));
            assert_eq!(coordinator.accepting_runs, expected.accepting_runs);
        }
    }
}

#[test]
fn indeterminate_counts_only_new_changes_and_repeat_is_a_noop() {
    let mut actual = owner();
    for phase in 0..8 {
        let mut current = record();
        let name = format!("run-{phase}");
        current.snapshot.run_id = name.clone();
        current.phase = super::phase(phase).unwrap();
        current.revision = if matches!(phase, 2 | 3) { 7 } else { u64::MAX };
        current.cancel_reason = Some(format!("prior-{phase}"));
        current.cancel_ack_deadline_ms = Some(0);
        actual.runs.insert(name, current);
    }
    let mut expected = reference(&actual);
    assert_eq!(actual.mark_unresolved_indeterminate("shutdown"), Ok(2));
    assert_eq!(expected.mark_unresolved_indeterminate("shutdown"), Ok(2));
    assert_eq!(state(&actual.runs), state(&expected.runs));
    let once = state(&actual.runs);
    assert_eq!(
        actual.mark_unresolved_indeterminate("different reason"),
        Ok(0)
    );
    assert_eq!(
        expected.mark_unresolved_indeterminate("different reason"),
        Ok(0)
    );
    assert_eq!(state(&actual.runs), once);
    assert_eq!(state(&actual.runs), state(&expected.runs));
    assert_eq!(actual.accepting_runs, expected.accepting_runs);
}

#[test]
fn indeterminate_validates_reason_before_touching_any_record() {
    let long = "x".repeat(513);
    for reason in ["", " \t", "a\0b", long.as_str()] {
        let mut actual = owner();
        let mut current = record();
        current.phase = RunPhase::Dispatched;
        actual.runs.insert("run".to_string(), current);
        let mut expected = reference(&actual);
        let before = state(&actual.runs);
        assert_eq!(
            actual.mark_unresolved_indeterminate(reason),
            expected.mark_unresolved_indeterminate(reason)
        );
        assert_eq!(state(&actual.runs), before);
        assert_eq!(state(&actual.runs), state(&expected.runs));
        assert_eq!(actual.accepting_runs, expected.accepting_runs);
    }
}

#[test]
fn every_malformed_indeterminate_reply_byte_is_atomic() {
    let mut seeds = 0;
    for phase in 0..8 {
        for revision in [7, u64::MAX - 1, u64::MAX] {
            for previous in [None, Some("")] {
                let mut seed = record();
                seed.phase = super::phase(phase).unwrap();
                seed.revision = revision;
                seed.cancel_reason = previous.map(str::to_string);
                seed.cancel_ack_deadline_ms = Some(0);
                let before = receipt(&seed, /*idempotent*/ false);
                let before_snapshot = seed.snapshot.clone();
                let mut canonical = [0_u8; OUTPUT_BYTES];
                let mut baseline = seed.clone();
                let baseline_result =
                    mark_indeterminate_with(&mut baseline, "stop", |input, output, workspace| {
                        let written = codex_utils_hia_native::agent_run_start_cancel(
                            input, output, workspace,
                        )?;
                        canonical.copy_from_slice(output);
                        Ok(written)
                    });
                let mut expected = original::OriginalCoordinator {
                    runs: BTreeMap::from([("run".to_string(), seed.clone())]),
                    accepting_runs: true,
                    max_active_runs: 1,
                };
                assert_eq!(
                    baseline_result,
                    expected
                        .mark_unresolved_indeterminate("stop")
                        .map(|count| count == 1)
                );
                assert_eq!(
                    receipt(&baseline, /*idempotent*/ false),
                    receipt(&expected.runs["run"], /*idempotent*/ false)
                );
                for offset in 0..OUTPUT_BYTES {
                    let mut actual = seed.clone();
                    let result = mark_indeterminate_with(&mut actual, "stop", |_, output, _| {
                        output.copy_from_slice(&canonical);
                        output[offset] ^= 1;
                        Ok(OUTPUT_BYTES as u32)
                    });
                    assert_eq!(
                        result,
                        Err(AgentRunError::NativeBoundary),
                        "phase={phase}, revision={revision}, previous={previous:?}, offset={offset}"
                    );
                    assert_eq!(receipt(&actual, /*idempotent*/ false), before);
                    assert_eq!(actual.snapshot, before_snapshot);
                }
                for written in [
                    0,
                    OUTPUT_BYTES as u32 - 1,
                    OUTPUT_BYTES as u32 + 1,
                    u32::MAX - 1,
                    u32::MAX,
                ] {
                    let mut actual = seed.clone();
                    assert_eq!(
                        mark_indeterminate_with(&mut actual, "stop", |_, output, _| {
                            output.copy_from_slice(&canonical);
                            Ok(written)
                        }),
                        Err(AgentRunError::NativeBoundary)
                    );
                    assert_eq!(receipt(&actual, /*idempotent*/ false), before);
                    assert_eq!(actual.snapshot, before_snapshot);
                }
                let mut actual = seed.clone();
                assert_eq!(
                    mark_indeterminate_with(&mut actual, "stop", |_, _, _| {
                        Err(codex_utils_hia_native::NativeAbiError::InvalidRequest)
                    }),
                    Err(AgentRunError::NativeBoundary)
                );
                assert_eq!(receipt(&actual, /*idempotent*/ false), before);
                assert_eq!(actual.snapshot, before_snapshot);
                seeds += 1;
            }
        }
    }
    assert_eq!(seeds, 48);
}
