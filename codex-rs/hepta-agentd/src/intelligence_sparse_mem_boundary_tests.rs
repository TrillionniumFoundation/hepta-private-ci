//! Read-only boundary faults, both-scope authentication and full policy binding.
use pretty_assertions::assert_eq;

use super::*;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

#[path = "intelligence_sparse_mem_physical_tests.rs"]
mod physical;
#[path = "intelligence_sparse_mem_window_tests.rs"]
mod windows;

fn boxed_stage<K>(
    path: &Path,
    source: &Source,
    read_use: crate::AgentdSparseMemReadUseV1,
    clock: K,
    capture: Arc<Mutex<Vec<CellSparseMemWitnessedReadSetV1>>>,
    mode: ScoreMode,
) -> Box<dyn crate::AgentdSparseMemCellStageV1>
where
    K: FnMut() -> crate::AgentdSparseMemClockSampleV1 + Send + 'static,
{
    Box::new(crate::AgentdSparseMemReadStageV1::new(
        open_owner(path, source),
        read_use,
        clock,
        CompositeScorer { capture, mode },
    ))
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn composite_original_context_template_and_budget_refuse_without_score_or_write() {
    for change in [
        "snapshot",
        "ndu",
        "candidates",
        "run",
        "objective",
        "template",
        "stage",
        "budget",
    ] {
        let path = authority_test_directory().expect("directory");
        let value = two_actions();
        let (source, query) = produce(
            path.path(),
            &value,
            /*observation*/ 1,
            MEM_Q24 / 2,
            &mut LiteralMemPort::default(),
        );
        let original = read_use(&value, query);
        let mut input = canonical_input(&value);
        let mut template = value.inputs.intuition_request;
        match change {
            "snapshot" => input.snapshot_digest = digest("changed-snapshot"),
            "ndu" => input.predecessor_digest = digest("changed-ndu"),
            "candidates" => input.candidate_set_digest = digest("changed-candidates"),
            "run" => input.run_id = id("changed-run"),
            "objective" => input.objective_digest = digest("changed-objective"),
            "template" => template.sequence += 1,
            "stage" => input.stage = CanonicalStageV1::EvaluationAdmitted,
            "budget" => input.budget_micros = 1_000_000,
            _ => unreachable!(),
        }
        let capture = Arc::new(Mutex::new(Vec::new()));
        let clocks = Arc::new(AtomicUsize::new(0));
        let called = Arc::clone(&clocks);
        let before = owner_bytes(path.path());
        let stage = boxed_stage(
            path.path(),
            &source,
            original,
            move || {
                called.fetch_add(1, Ordering::SeqCst);
                fixed_clock()
            },
            Arc::clone(&capture),
            ScoreMode::Exact,
        );
        assert!(complete(stage, input, template).await.is_err(), "{change}");
        assert_eq!(owner_bytes(path.path()), before, "{change}");
        assert!(capture.lock().expect("capture").is_empty());
        assert_eq!(
            clocks.load(Ordering::SeqCst),
            usize::from(change == "budget")
        );
    }
}

#[test]
fn composite_read_use_rejects_cross_scope_zero_and_same_cell_plans() {
    let path = authority_test_directory().expect("directory");
    let value = two_actions();
    let (_, original) = produce(
        path.path(),
        &value,
        /*observation*/ 1,
        MEM_Q24 / 2,
        &mut LiteralMemPort::default(),
    );
    let before = owner_bytes(path.path());
    for change in [
        "agent",
        "run",
        "principal",
        "zero-principal",
        "cell",
        "epoch",
        "deadline",
    ] {
        let mut query = original.clone();
        let mut epoch = fixed_clock().epoch;
        let mut deadline = READ_DEADLINE;
        match change {
            "agent" => query.mem.scope.agent_id = id("other-agent"),
            "run" => query.mem.scope.run_id = id("other-run"),
            "principal" => query.mem.scope.principal_digest = digest("other-principal"),
            "zero-principal" => {
                query.sparse.scope.principal_digest = Digest32::ZERO;
                query.mem.scope.principal_digest = Digest32::ZERO;
            }
            "cell" => query.mem.scope.cell_id = query.sparse.scope.cell_id.clone(),
            "epoch" => epoch = Digest32::ZERO,
            "deadline" => deadline = 0,
            _ => unreachable!(),
        }
        assert!(
            crate::AgentdSparseMemReadUseV1::new(
                &canonical_input(&value),
                &value.inputs.intuition_request,
                query,
                epoch,
                deadline
            )
            .is_err(),
            "{change}"
        );
    }
    assert_eq!(owner_bytes(path.path()), before);
}

struct ProbeStage {
    read_use: crate::AgentdSparseMemReadUseV1,
    calls: Arc<AtomicUsize>,
}
impl crate::AgentdSparseMemCellStageV1 for ProbeStage {
    fn read_use(&self) -> &crate::AgentdSparseMemReadUseV1 {
        &self.read_use
    }
    fn complete_in_worker(
        &mut self,
        _: &CanonicalPortInputV1,
        _: CalibratedDecisionRequestV1,
        _: crate::AgentdCellStageExecutionV1,
    ) -> Result<crate::AgentdSparseMemStageCompletionV1, CanonicalPortFailureV1> {
        self.calls.fetch_add(1, Ordering::SeqCst);
        Err(CanonicalPortFailureV1 {
            class: CanonicalPortFailureClassV1::Rejected,
            evidence_digest: digest("must not call probe"),
        })
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn composite_runstart_authenticates_both_scopes_before_stage_work() {
    for change in [
        "both-agent",
        "both-principal",
        "both-run",
        "expected-mem-principal",
        "expected-kind",
    ] {
        let path = authority_test_directory().expect("directory");
        let value = two_actions();
        let (_, mut query) = produce(
            path.path(),
            &value,
            /*observation*/ 1,
            MEM_Q24 / 2,
            &mut LiteralMemPort::default(),
        );
        let mut input = canonical_input(&value);
        match change {
            "both-agent" => {
                query.sparse.scope.agent_id = id("forged-agent");
                query.mem.scope.agent_id = id("forged-agent");
            }
            "both-principal" => {
                query.sparse.scope.principal_digest = digest("forged-principal");
                query.mem.scope.principal_digest = digest("forged-principal");
            }
            "both-run" => {
                input.run_id = id("forged-run");
                query.sparse.scope.run_id = input.run_id.clone();
                query.mem.scope.run_id = input.run_id.clone();
            }
            "expected-mem-principal" | "expected-kind" => {}
            _ => unreachable!(),
        }
        let read_use = crate::AgentdSparseMemReadUseV1::new(
            &input,
            &value.inputs.intuition_request,
            query,
            fixed_clock().epoch,
            READ_DEADLINE,
        )
        .expect("structurally valid, unauthenticated plan");
        let calls = Arc::new(AtomicUsize::new(0));
        let stage = crate::AgentdCanonicalCellStageV3::SparseMem(Box::new(ProbeStage {
            read_use,
            calls: Arc::clone(&calls),
        }));
        let mut scopes = stage.scopes();
        if change == "expected-mem-principal" {
            let crate::AgentdCanonicalCellScopesV1::SparseMem { mem, .. } = &mut scopes else {
                unreachable!()
            };
            mem.principal_digest = digest("only-MEM-principal");
        } else if change == "expected-kind" {
            scopes = crate::AgentdCanonicalCellScopesV1::Single(scopes.primary().clone());
        }
        let before = owner_bytes(path.path());
        let result = run_stage(
            value,
            path.path(),
            stage,
            scopes,
            ReturnMode::Exact,
            Arc::new(Mutex::new(Vec::new())),
        )
        .await;
        assert!(
            matches!(
                result.result,
                Err(AgentdIntelligenceProductError::CellRunBindingMismatch)
            ),
            "{change}"
        );
        assert_eq!(calls.load(Ordering::SeqCst), 0);
        assert!(result.observed.is_empty());
        assert_eq!(owner_bytes(path.path()), before);
    }
}

#[derive(Clone, Copy)]
enum WitnessFault {
    Missing,
    Different,
    Unavailable,
}
#[derive(Default)]
struct WitnessCounts {
    reads: usize,
    writes: usize,
    fault: Option<(usize, WitnessFault)>,
}
struct CountedWitness {
    original: FileAnchorWitnessStore,
    state: Arc<Mutex<WitnessCounts>>,
}
impl AnchorWitnessStore for CountedWitness {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        let actual = self.original.current()?;
        let mut state = self.state.lock().expect("witness state");
        state.reads += 1;
        match state
            .fault
            .filter(|(at, _)| *at == state.reads)
            .map(|(_, fault)| fault)
        {
            None => Ok(actual),
            Some(WitnessFault::Missing) => Ok(None),
            Some(WitnessFault::Different) => Ok(Some(JournalAnchor {
                sequence: actual.expect("committed witness").sequence + 1,
                checkpoint_digest: digest("external-witness"),
            })),
            Some(WitnessFault::Unavailable) => Err(WitnessStoreError::Unavailable),
        }
    }
    fn compare_and_swap(
        &mut self,
        expected: Option<JournalAnchor>,
        next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        self.state.lock().expect("witness state").writes += 1;
        self.original.compare_and_swap(expected, next)
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn composite_capture_and_both_scoring_witness_checks_refuse_without_refresh() {
    for at in 1..=3 {
        for fault in [
            WitnessFault::Missing,
            WitnessFault::Different,
            WitnessFault::Unavailable,
        ] {
            let path = authority_test_directory().expect("directory");
            let value = two_actions();
            let (source, query) = produce(
                path.path(),
                &value,
                /*observation*/ 1,
                MEM_Q24 / 2,
                &mut LiteralMemPort::default(),
            );
            let counts = Arc::new(Mutex::new(WitnessCounts::default()));
            let before = owner_bytes(path.path());
            let journal = open_with_witness(path.path(), &source, |original| CountedWitness {
                original,
                state: Arc::clone(&counts),
            });
            // Cold replay has finished. Count only the new consumer window.
            *counts.lock().expect("reset after open") = WitnessCounts {
                fault: Some((at, fault)),
                ..WitnessCounts::default()
            };
            let capture = Arc::new(Mutex::new(Vec::new()));
            let stage = Box::new(crate::AgentdSparseMemReadStageV1::new(
                journal,
                read_use(&value, query),
                fixed_clock,
                CompositeScorer {
                    capture: Arc::clone(&capture),
                    mode: ScoreMode::Exact,
                },
            ));
            assert!(
                complete(
                    stage,
                    canonical_input(&value),
                    value.inputs.intuition_request
                )
                .await
                .is_err()
            );
            let counts = counts.lock().expect("counts");
            assert_eq!((counts.reads, counts.writes), (at, 0));
            assert_eq!(capture.lock().expect("capture").len(), usize::from(at == 3));
            assert_eq!(owner_bytes(path.path()), before);
        }
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn composite_scores_cannot_replace_state_candidates_assignment_template_or_feature() {
    for mode in [
        ScoreMode::WrongState,
        ScoreMode::ChangedIdentity,
        ScoreMode::ChangedAssignment,
        ScoreMode::ChangedTemplate,
        ScoreMode::WrongFeature,
    ] {
        let path = authority_test_directory().expect("directory");
        let value = two_actions();
        let (source, query) = produce(
            path.path(),
            &value,
            /*observation*/ 1,
            MEM_Q24 / 2,
            &mut LiteralMemPort::default(),
        );
        let capture = Arc::new(Mutex::new(Vec::new()));
        let before = owner_bytes(path.path());
        let stage = boxed_stage(
            path.path(),
            &source,
            read_use(&value, query),
            fixed_clock,
            Arc::clone(&capture),
            mode,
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
        assert_eq!(owner_bytes(path.path()), before);
    }
}
