use std::collections::BTreeMap;

use pretty_assertions::assert_eq;

use super::super::AgentRunCoordinator;
use super::super::AgentRunError;
use super::super::ContextAttachment;
use super::super::RunPhase;
use super::super::RunReceipt;
use super::super::RunRecord;
use super::super::RunSnapshot;
use super::super::RuntimeComposition;
use super::super::receipt;

mod original {
    // Frozen original function/helper bytes; this is not the native adapter's
    // status model. Source provenance and the reduced container are recorded
    // in hia/tests/fixtures/agent_run_context/original-reference.json.
    include!("lane_b_context_original.rs.txt");
}

fn record(
    phase: RunPhase,
    revision: u64,
    context_matches: bool,
    receipt_matches: bool,
) -> RunRecord {
    RunRecord {
        approved_memory_input: None,
        incarnation: 1,
        snapshot: RunSnapshot {
            run_id: "run:context".to_string(),
            request_digest: "1".repeat(64),
            objective_digest: "2".repeat(64),
            body_digest: "3".repeat(64),
            artifact_set_digest: "4".repeat(64),
            authority_epoch: 1,
            generation: 1,
            fence_digest: "5".repeat(64),
            deadline_ms: 10,
        },
        revision,
        phase,
        context_digest: context_matches.then(|| "6".repeat(64)),
        compilation_receipt_digest: receipt_matches.then(|| "7".repeat(64)),
        cancel_reason: Some("preserve_reason".to_string()),
        cancel_ack_deadline_ms: Some(99),
    }
}

fn attachment(record: &RunRecord, matches: u64) -> ContextAttachment {
    let mut value = ContextAttachment {
        run_id: record.snapshot.run_id.clone(),
        request_digest: record.snapshot.request_digest.clone(),
        objective_digest: record.snapshot.objective_digest.clone(),
        body_digest: record.snapshot.body_digest.clone(),
        artifact_set_digest: record.snapshot.artifact_set_digest.clone(),
        authority_epoch: record.snapshot.authority_epoch,
        generation: record.snapshot.generation,
        fence_digest: record.snapshot.fence_digest.clone(),
        deadline_ms: record.snapshot.deadline_ms,
        context_digest: "6".repeat(64),
        compilation_receipt_digest: "7".repeat(64),
    };
    for (index, digest) in [
        (0, &mut value.request_digest),
        (1, &mut value.objective_digest),
        (2, &mut value.body_digest),
        (3, &mut value.artifact_set_digest),
        (6, &mut value.fence_digest),
    ] {
        if matches & (1 << index) == 0 {
            *digest = "f".repeat(64);
        }
    }
    if matches & (1 << 4) == 0 {
        value.authority_epoch = 2;
    }
    if matches & (1 << 5) == 0 {
        value.generation = 2;
    }
    if matches & (1 << 7) == 0 {
        value.deadline_ms = 11;
    }
    value
}

fn coordinator(record: RunRecord) -> AgentRunCoordinator {
    AgentRunCoordinator {
        composition: RuntimeComposition {
            agent_id: "agent:context".to_string(),
            supervisor_generation: 1,
            agentd_generation: 1,
            configuration_digest: "8".repeat(64),
            ports_digest: "9".repeat(64),
            max_active_runs: 1,
        },
        runs: BTreeMap::from([(record.snapshot.run_id.clone(), record)]),
        accepting_runs: true,
        max_active_runs: 1,
        next_memory_input_incarnation: 1,
    }
}

fn compare_original(
    initial: RunRecord,
    now_ms: u64,
    expected_revision: u64,
    value: ContextAttachment,
) {
    let mut actual = coordinator(initial.clone());
    let mut expected = original::OriginalCoordinator {
        runs: BTreeMap::from([(initial.snapshot.run_id.clone(), initial)]),
    };
    assert_eq!(
        actual.attach_context(now_ms, expected_revision, value.clone()),
        expected.attach_context(now_ms, expected_revision, value),
    );
    let actual_states: Vec<_> = actual
        .runs
        .values()
        .map(|state| {
            (state.snapshot.clone(), receipt(state, /*idempotent*/ false))
        })
        .collect();
    let expected_states: Vec<_> = expected
        .runs
        .values()
        .map(|state| {
            (state.snapshot.clone(), receipt(state, /*idempotent*/ false))
        })
        .collect();
    assert_eq!(actual_states, expected_states);
}

#[test]
fn context_attachment_matches_frozen_original_branch_order_and_partial_writes() {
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
    for phase in phases {
        for (revision, expected_revision) in [(1, 1), (1, 2), (u64::MAX, u64::MAX), (0, 0)] {
            for now_ms in [0, 9, 10] {
                for matches in [255, 0, 254, 253, 251, 247, 239, 223, 191, 127] {
                    for (context_matches, receipt_matches) in
                        [(false, false), (true, false), (false, true), (true, true)]
                    {
                        let initial = record(phase, revision, context_matches, receipt_matches);
                        let value = attachment(&initial, matches);
                        compare_original(initial, now_ms, expected_revision, value);
                    }
                }
            }
        }
    }
}

#[test]
fn original_attachment_validation_and_missing_run_precede_native_transition() {
    let initial = record(
        RunPhase::Admitted,
        /*revision*/ 1,
        /*context_matches*/ false,
        /*receipt_matches*/ false,
    );
    let mut value = attachment(&initial, /*matches*/ 255);
    value.run_id = "missing:run".to_string();
    compare_original(
        initial.clone(),
        /*now_ms*/ 0,
        /*expected_revision*/ 1,
        value.clone(),
    );
    value.request_digest.clear();
    compare_original(
        initial.clone(),
        /*now_ms*/ 0,
        /*expected_revision*/ 1,
        value.clone(),
    );
    value.run_id.clear();
    compare_original(
        initial, /*now_ms*/ 0, /*expected_revision*/ 1, value,
    );
}

#[test]
fn malformed_native_replies_do_not_change_context_or_run_state() {
    let faults: [(usize, u64); 12] = [
        (0, 0),
        (1, 1),
        (1, 2),
        (1, 3),
        (1, 4),
        (1, 5),
        (1, 6),
        (2, 2),
        (3, 99),
        (4, 0),
        (5, 1),
        (8, 0),
    ];
    for (word, replacement) in faults {
        let mut actual = record(
            RunPhase::Admitted,
            /*revision*/ 1,
            /*context_matches*/ false,
            /*receipt_matches*/ false,
        );
        let before = (
            actual.snapshot.clone(),
            receipt(&actual, /*idempotent*/ false),
        );
        let value = attachment(&actual, /*matches*/ 255);
        let result = super::apply(
            &mut actual,
            /*now_ms*/ 0,
            /*expected_revision*/ 1,
            value,
            |input, output, workspace| {
                assert!(workspace.is_empty());
                for (chunk, value) in output[..64]
                    .chunks_exact_mut(8)
                    .zip([1_u64, 0, 1, 2, 1, 0, 0, 0])
                {
                    chunk.copy_from_slice(&value.to_le_bytes());
                }
                output[64..].copy_from_slice(input);
                output[word * 8..word * 8 + 8].copy_from_slice(&replacement.to_le_bytes());
                Ok(160)
            },
        );
        assert_eq!(result, Err(AgentRunError::NativeBoundary));
        assert_eq!(
            (
                actual.snapshot.clone(),
                receipt(&actual, /*idempotent*/ false)
            ),
            before
        );
    }
}
