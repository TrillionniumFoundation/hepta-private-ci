use super::super::AgentRunCoordinator;
use super::super::RunSnapshot;
use super::super::RuntimeComposition;
use super::*;
use pretty_assertions::assert_eq;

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
    include!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../hia/tests/fixtures/agent_run_start_cancel/original_owner.rs"
    ));
    include!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../hia/tests/fixtures/agent_run_start_cancel/original_remove_methods.rs"
    ));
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

fn record(phase: RunPhase, revision: u64) -> RunRecord {
    RunRecord {
        approved_memory_input: None,
        snapshot: RunSnapshot {
            run_id: "run".to_string(),
            request_digest: "1".repeat(64),
            objective_digest: "2".repeat(64),
            body_digest: "3".repeat(64),
            artifact_set_digest: "4".repeat(64),
            authority_epoch: 1,
            generation: 1,
            fence_digest: "5".repeat(64),
            deadline_ms: 0,
        },
        revision,
        phase,
        context_digest: Some("a".repeat(64)),
        compilation_receipt_digest: Some("b".repeat(64)),
        cancel_reason: Some("unchanged reason".to_string()),
        cancel_ack_deadline_ms: Some(u64::MAX),
    }
}

fn reference(owner: &AgentRunCoordinator) -> original::OriginalCoordinator {
    original::OriginalCoordinator {
        runs: owner.runs.clone(),
        accepting_runs: owner.accepting_runs,
        max_active_runs: owner.max_active_runs,
    }
}

fn state(runs: &BTreeMap<String, RunRecord>) -> String {
    // RunRecord has no Eq implementation; Debug includes every retained field.
    format!("{runs:?}")
}

#[test]
fn removal_matches_original_receipts_errors_and_entire_run_map() {
    let mut cases = 0;
    for phase in PHASES {
        for revision in [0, 1, 7, u64::MAX - 1, u64::MAX] {
            for expected_revision in [0, 1, 7, u64::MAX - 1, u64::MAX] {
                for ack in [None, Some(0), Some(u64::MAX)] {
                    for reason in [None, Some(""), Some("old reason"), Some("取消")] {
                        for context in [None, Some("")] {
                            let mut actual = owner();
                            let mut current = record(phase, revision);
                            current.cancel_ack_deadline_ms = ack;
                            current.cancel_reason = reason.map(str::to_string);
                            current.context_digest = context.map(str::to_string);
                            actual.runs.insert("run".to_string(), current.clone());
                            current.snapshot.run_id = "neighbor".to_string();
                            actual.runs.insert("neighbor".to_string(), current);
                            let mut expected = reference(&actual);
                            assert_eq!(
                                actual.remove_closed_run("run", expected_revision),
                                expected.remove_closed_run("run", expected_revision)
                            );
                            assert_eq!(state(&actual.runs), state(&expected.runs));
                            assert_eq!(actual.accepting_runs, expected.accepting_runs);
                            cases += 1;
                        }
                    }
                }
            }
        }
    }
    assert_eq!(cases, 4_800);
    for expected_revision in [0, 1, 7, u64::MAX - 1, u64::MAX] {
        let mut actual = owner();
        let mut expected = reference(&actual);
        assert_eq!(
            actual.remove_closed_run("missing", expected_revision),
            expected.remove_closed_run("missing", expected_revision)
        );
        assert_eq!(state(&actual.runs), state(&expected.runs));
    }
}

#[test]
fn removal_validates_identity_before_lookup_and_revision() {
    let long = "x".repeat(129);
    for identity in ["", "with space", "invalid/segment", "取消", long.as_str()] {
        let mut actual = owner();
        let mut current = record(RunPhase::Succeeded, u64::MAX);
        current.snapshot.run_id = identity.to_string();
        actual.runs.insert(identity.to_string(), current);
        let mut expected = reference(&actual);
        let before = state(&actual.runs);
        assert_eq!(
            actual.remove_closed_run(identity, /*expected_revision*/ 0),
            expected.remove_closed_run(identity, /*expected_revision*/ 0)
        );
        assert_eq!(state(&actual.runs), before);
    }
}

#[test]
fn successful_removal_is_not_replayed_and_does_not_advance_revision() {
    for phase in [RunPhase::Cancelled, RunPhase::Succeeded, RunPhase::Failed] {
        let mut actual = owner();
        let current = record(phase, u64::MAX);
        let expected_receipt = receipt(&current, /*idempotent*/ false);
        actual.runs.insert("run".to_string(), current);
        let mut expected = reference(&actual);
        assert_eq!(
            actual.remove_closed_run("run", u64::MAX),
            Ok(expected_receipt)
        );
        assert_eq!(
            expected
                .remove_closed_run("run", u64::MAX)
                .unwrap()
                .revision,
            u64::MAX
        );
        assert_eq!(
            actual.remove_closed_run("run", u64::MAX),
            expected.remove_closed_run("run", u64::MAX)
        );
        assert_eq!(state(&actual.runs), state(&expected.runs));
    }
}

#[test]
fn every_malformed_removal_reply_byte_preserves_the_entire_map() {
    let mut seeds = 0;
    for selected in PHASES.into_iter().map(Some).chain([None]) {
        for revision in [0, 7, u64::MAX] {
            for expected_revision in [revision, revision ^ 1] {
                let mut seed = owner();
                if let Some(phase) = selected {
                    seed.runs.insert("run".to_string(), record(phase, revision));
                }
                seed.runs.insert(
                    "neighbor".to_string(),
                    record(RunPhase::Dispatched, revision),
                );
                let before = state(&seed.runs);
                let mut baseline = seed.runs.clone();
                let mut canonical = [0_u8; OUTPUT_BYTES];
                let actual = remove_with(
                    &mut baseline,
                    "run",
                    expected_revision,
                    |input, output, workspace| {
                        let written =
                            codex_utils_hia_native::agent_run_transition(input, output, workspace)?;
                        canonical.copy_from_slice(output);
                        Ok(written)
                    },
                );
                let mut expected = reference(&seed);
                assert_eq!(actual, expected.remove_closed_run("run", expected_revision));
                assert_eq!(state(&baseline), state(&expected.runs));
                for offset in 0..OUTPUT_BYTES {
                    let mut runs = seed.runs.clone();
                    assert_eq!(
                        remove_with(&mut runs, "run", expected_revision, |_, output, _| {
                            output.copy_from_slice(&canonical);
                            output[offset] ^= 1;
                            Ok(OUTPUT_BYTES as u32)
                        }),
                        Err(AgentRunError::NativeBoundary),
                        "seed={seeds}, offset={offset}"
                    );
                    assert_eq!(state(&runs), before);
                }
                for written in [
                    0,
                    OUTPUT_BYTES as u32 - 1,
                    OUTPUT_BYTES as u32 + 1,
                    u32::MAX - 1,
                    u32::MAX,
                ] {
                    let mut runs = seed.runs.clone();
                    assert_eq!(
                        remove_with(&mut runs, "run", expected_revision, |_, output, _| {
                            output.copy_from_slice(&canonical);
                            Ok(written)
                        }),
                        Err(AgentRunError::NativeBoundary)
                    );
                    assert_eq!(state(&runs), before);
                }
                let mut runs = seed.runs.clone();
                assert_eq!(
                    remove_with(&mut runs, "run", expected_revision, |_, _, _| {
                        Err(codex_utils_hia_native::NativeAbiError::InvalidRequest)
                    }),
                    Err(AgentRunError::NativeBoundary)
                );
                assert_eq!(state(&runs), before);
                seeds += 1;
            }
        }
    }
    assert_eq!(seeds, 54);
}
