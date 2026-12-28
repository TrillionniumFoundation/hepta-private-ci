//! Original-input, time, result-store and current-state refusals.
use pretty_assertions::assert_eq;

use super::*;
use std::fs::OpenOptions;
use std::io::Write;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

#[path = "intelligence_mem_execution_tests.rs"]
mod execution_lifetime;
#[path = "intelligence_mem_physical_tests.rs"]
mod physical;

fn boxed_stage<R, K>(
    path: &Path,
    retained: &Retained,
    operation: crate::AgentdMemOperationV1,
    results: R,
    clock: K,
    scorer: MemScorer,
) -> Box<dyn crate::AgentdMemCellStageV1>
where
    R: crate::AgentdMemResultReadbackPortV1 + 'static,
    K: FnMut() -> crate::AgentdMemClockSampleV1 + Send + 'static,
{
    Box::new(
        crate::AgentdMemReadbackStageV1::new(
            open_owner(path, retained),
            operation,
            results,
            clock,
            scorer,
        )
        .expect("original stage"),
    )
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn changed_mem_context_template_action_and_original_window_reject_before_commit() {
    for change in [
        "snapshot",
        "ndu",
        "candidates",
        "run",
        "objective",
        "template",
        "action",
        "sequence",
        "epoch",
        "deadline",
        "budget",
    ] {
        let path = authority_test_directory().expect("directory");
        let value = two_actions();
        let mut native = LiteralMemPort::default();
        let retained = retain(path.path(), &value, [0, MEM_Q24 / 2], &mut native);
        let mut input = canonical_input(&value);
        let mut template = value.inputs.intuition_request;
        let mut operation = retained.operation.clone();
        match change {
            "snapshot" => input.snapshot_digest = digest("different-snapshot"),
            "ndu" => input.predecessor_digest = digest("different-ndu"),
            "candidates" => input.candidate_set_digest = digest("different-candidates"),
            "run" => input.run_id = id("different-run"),
            "objective" => input.objective_digest = digest("different-objective"),
            "template" => template.sequence += 1,
            "action" => operation.action = CellMemActionV1::Write(7),
            "sequence" => operation.macro_sequence += 1,
            "epoch" => operation.clock_epoch = digest("replacement-clock"),
            "deadline" => operation.deadline_micros += 1,
            "budget" => input.budget_micros = 1_000_000,
            _ => unreachable!(),
        }
        let capture = Arc::new(Mutex::new(Vec::new()));
        let before = owner_bytes(path.path());
        let stage = boxed_stage(
            path.path(),
            &retained,
            operation,
            original_file(path.path()),
            fixed_clock,
            MemScorer {
                capture: Arc::clone(&capture),
                mode: ScoreMode::Exact,
            },
        );
        assert!(complete(stage, input, template).await.is_err(), "{change}");
        assert_eq!(owner_bytes(path.path()), before, "{change}");
        let journal = open_owner(path.path(), &retained);
        assert_eq!(
            journal
                .pending_mem(&retained.operation.scope)
                .expect("pending"),
            Some(retained.input.clone())
        );
        assert_eq!(
            journal
                .mem_snapshot(&retained.operation.scope)
                .expect("unchanged state"),
            retained.input.snapshot
        );
        assert!(capture.lock().expect("capture").is_empty());
        assert_eq!(native.calls, 9);
    }
}

#[test]
fn mem_stage_cannot_substitute_scope_definition_or_source_owner() {
    for change in ["scope", "definition", "source"] {
        let path = authority_test_directory().expect("directory");
        let value = two_actions();
        let retained = retain(
            path.path(),
            &value,
            [0, MEM_Q24 / 2],
            &mut LiteralMemPort::default(),
        );
        let mut operation = retained.operation.clone();
        match change {
            "scope" => operation.scope.principal_digest = digest("other-principal"),
            "definition" => operation.definition_digest = digest("other-definition"),
            "source" => operation.source_frontier = digest("other-source"),
            _ => unreachable!(),
        }
        let before = owner_bytes(path.path());
        let journal = open_owner(path.path(), &retained);
        assert!(
            crate::AgentdMemReadbackStageV1::new(
                journal,
                operation,
                original_file(path.path()),
                fixed_clock,
                MemScorer {
                    capture: Arc::new(Mutex::new(Vec::new())),
                    mode: ScoreMode::Exact
                }
            )
            .is_err()
        );
        assert_eq!(owner_bytes(path.path()), before);
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn absent_damaged_and_oversize_mem_results_preserve_pending_without_score_or_dispatch() {
    for kind in ["empty", "damaged", "oversize"] {
        let path = authority_test_directory().expect("directory");
        let value = two_actions();
        let mut native = LiteralMemPort::default();
        let retained = retain(path.path(), &value, [0, MEM_Q24 / 2], &mut native);
        let bytes = match kind {
            "empty" => Vec::new(),
            "damaged" => {
                let mut bytes = std::fs::read(path.path().join("mem.result")).expect("material");
                bytes[48] ^= 1;
                bytes
            }
            "oversize" => vec![0; MAX_CELL_MEM_RESULT_BYTES_V1 + 1],
            _ => unreachable!(),
        };
        let mut slot = OpenOptions::new()
            .write(true)
            .truncate(true)
            .open(path.path().join("mem.result"))
            .expect("slot");
        slot.write_all(&bytes).expect("fault bytes");
        slot.sync_all().expect("fault sync");
        let capture = Arc::new(Mutex::new(Vec::new()));
        let before = owner_bytes(path.path());
        let stage = boxed_stage(
            path.path(),
            &retained,
            retained.operation.clone(),
            original_file(path.path()),
            fixed_clock,
            MemScorer {
                capture: Arc::clone(&capture),
                mode: ScoreMode::Exact,
            },
        );
        assert!(
            complete(
                stage,
                canonical_input(&value),
                value.inputs.intuition_request
            )
            .await
            .is_err(),
            "{kind}"
        );
        assert_eq!(owner_bytes(path.path()), before);
        assert_eq!(
            open_owner(path.path(), &retained)
                .pending_mem(&retained.operation.scope)
                .expect("pending"),
            Some(retained.input)
        );
        assert!(capture.lock().expect("capture").is_empty());
        assert_eq!(native.calls, 9);
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn old_mem_material_under_new_pending_is_not_a_current_policy_feature() {
    let path = authority_test_directory().expect("directory");
    let value = two_actions();
    let mut native = LiteralMemPort::default();
    let retained = retain(path.path(), &value, [0, MEM_Q24 / 2], &mut native);
    let material = CellMemResultMaterialV1::decode(
        &std::fs::read(path.path().join("mem.result")).expect("material"),
    )
    .expect("decode");
    let mut journal = open_owner(path.path(), &retained);
    journal
        .commit_mem_readback(&material)
        .expect("original committed");
    let next = CellMemStepInputV1 {
        operation_id: id("next-pending"),
        snapshot: journal
            .mem_snapshot(&retained.operation.scope)
            .expect("next snapshot"),
        macro_sequence: 3,
        action: CellMemActionV1::Hold,
    };
    let _admitted = admit(&mut journal, next.clone());
    drop(journal);
    let capture = Arc::new(Mutex::new(Vec::new()));
    let before = owner_bytes(path.path());
    let stage = boxed_stage(
        path.path(),
        &retained,
        retained.operation.clone(),
        original_file(path.path()),
        fixed_clock,
        MemScorer {
            capture: Arc::clone(&capture),
            mode: ScoreMode::Exact,
        },
    );
    assert!(
        complete(
            stage,
            canonical_input(&value),
            value.inputs.intuition_request
        )
        .await
        .is_err()
    );
    assert_eq!(owner_bytes(path.path()), before);
    assert_eq!(
        open_owner(path.path(), &retained)
            .pending_mem(&retained.operation.scope)
            .expect("pending"),
        Some(next)
    );
    assert!(capture.lock().expect("capture").is_empty());
    assert_eq!(native.calls, 9);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn mem_scores_cannot_change_state_identity_assignment_template_or_feature_binding() {
    for mode in [
        ScoreMode::WrongState,
        ScoreMode::ChangedIdentity,
        ScoreMode::ChangedAssignment,
        ScoreMode::ChangedTemplate,
        ScoreMode::WrongFeature,
    ] {
        let path = authority_test_directory().expect("directory");
        let value = two_actions();
        let retained = retain(
            path.path(),
            &value,
            [0, MEM_Q24 / 2],
            &mut LiteralMemPort::default(),
        );
        let capture = Arc::new(Mutex::new(Vec::new()));
        let stage = boxed_stage(
            path.path(),
            &retained,
            retained.operation.clone(),
            original_file(path.path()),
            fixed_clock,
            MemScorer {
                capture: Arc::clone(&capture),
                mode,
            },
        );
        assert!(
            matches!(
                complete(
                    stage,
                    canonical_input(&value),
                    value.inputs.intuition_request
                )
                .await,
                Err(CanonicalPortFailureV1 {
                    class: CanonicalPortFailureClassV1::Rejected,
                    ..
                })
            ),
            "{mode:?}"
        );
        assert_eq!(capture.lock().expect("capture").len(), 1);
        assert_eq!(
            open_owner(path.path(), &retained)
                .pending_mem(&retained.operation.scope)
                .expect("committed owner"),
            None
        );
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn mem_original_expiry_and_clock_changes_never_score_late_owner_results() {
    for change in ["already-expired", "backward", "epoch", "late"] {
        let path = authority_test_directory().expect("directory");
        let value = two_actions();
        let retained = retain(
            path.path(),
            &value,
            [0, MEM_Q24 / 2],
            &mut LiteralMemPort::default(),
        );
        let calls = Arc::new(AtomicUsize::new(0));
        let clock_calls = Arc::clone(&calls);
        let clock = move || {
            let call = clock_calls.fetch_add(1, Ordering::SeqCst);
            let mut sample = fixed_clock();
            if change == "already-expired" {
                sample.micros = ORIGINAL_DEADLINE;
            } else if call > 0 {
                match change {
                    "backward" => sample.micros -= 1,
                    "epoch" => sample.epoch = digest("changed-clock-epoch"),
                    "late" => sample.micros = ORIGINAL_DEADLINE,
                    _ => unreachable!(),
                }
            }
            sample
        };
        let capture = Arc::new(Mutex::new(Vec::new()));
        let before = owner_bytes(path.path());
        let stage = boxed_stage(
            path.path(),
            &retained,
            retained.operation.clone(),
            original_file(path.path()),
            clock,
            MemScorer {
                capture: Arc::clone(&capture),
                mode: ScoreMode::Exact,
            },
        );
        assert!(
            complete(
                stage,
                canonical_input(&value),
                value.inputs.intuition_request
            )
            .await
            .is_err()
        );
        assert!(capture.lock().expect("capture").is_empty());
        let after = owner_bytes(path.path());
        let journal = open_owner(path.path(), &retained);
        if change == "already-expired" {
            assert_eq!(after, before);
            assert_eq!(
                journal
                    .pending_mem(&retained.operation.scope)
                    .expect("pending"),
                Some(retained.input)
            );
            assert_eq!(calls.load(Ordering::SeqCst), 1);
        } else {
            assert_eq!(
                journal
                    .pending_mem(&retained.operation.scope)
                    .expect("committed"),
                None
            );
            assert_eq!(calls.load(Ordering::SeqCst), 2);
        }
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn mem_completion_retains_private_expiry_and_rejects_new_context_or_template() {
    let path = authority_test_directory().expect("directory");
    let value = two_actions();
    let retained = retain(
        path.path(),
        &value,
        [0, MEM_Q24 / 2],
        &mut LiteralMemPort::default(),
    );
    let input = canonical_input(&value);
    let template = value.inputs.intuition_request;
    let stage = boxed_stage(
        path.path(),
        &retained,
        retained.operation.clone(),
        original_file(path.path()),
        || crate::AgentdMemClockSampleV1 {
            micros: ORIGINAL_DEADLINE - 1_000_000,
            ..fixed_clock()
        },
        MemScorer {
            capture: Arc::new(Mutex::new(Vec::new())),
            mode: ScoreMode::Exact,
        },
    );
    let completion = complete(stage, input.clone(), template.clone())
        .await
        .expect("timely exact completion");
    assert!(completion.binds(&input, &template));
    let before = owner_bytes(path.path());
    for change in ["run", "snapshot", "candidate", "ndu", "template"] {
        let mut changed_input = input.clone();
        let mut changed_template = template.clone();
        match change {
            "run" => changed_input.run_id = id("another-run"),
            "snapshot" => changed_input.snapshot_digest = digest("another-snapshot"),
            "candidate" => changed_input.candidate_set_digest = digest("another-set"),
            "ndu" => changed_input.predecessor_digest = digest("another-ndu"),
            "template" => changed_template.sequence += 1,
            _ => unreachable!(),
        }
        assert!(!completion.binds(&changed_input, &changed_template));
    }
    tokio::time::sleep(Duration::from_millis(1_050)).await;
    assert!(!completion.binds(&input, &template));
    assert_eq!(owner_bytes(path.path()), before);
}
