//! Actual canonical runner and independent evaluation with typed MEM features.
//! Ordinary tests use a literal ABI fixture. Native qualification is explicit.
use pretty_assertions::assert_eq;

use super::*;
use codex_hepta_neuron::*;
use std::path::Path;
use std::time::Duration;
use std::time::Instant;

#[path = "intelligence_mem_test_support.rs"]
pub(super) mod support;
use support::*;
#[path = "intelligence_mem_scoring_fixture.rs"]
mod scoring;
use scoring::*;
#[path = "intelligence_mem_boundary_tests.rs"]
mod boundaries;
#[path = "intelligence_mem_native_qualification.rs"]
#[cfg(target_os = "linux")]
mod native_qualification;

struct ObservedMemRun {
    result: Result<AgentdPreparedCellRunV1, AgentdIntelligenceProductError>,
    base_binding: AgentdEvaluationBindingV1,
    observed: Vec<AgentdEvaluationBindingV1>,
    checkpoints: Vec<CellMemWitnessedCheckpointV1>,
}

async fn consume<K>(
    mut value: Fixture,
    path: &Path,
    retained: &Retained,
    mode: ReturnMode,
    clock: K,
) -> ObservedMemRun
where
    K: FnMut() -> crate::AgentdMemClockSampleV1 + Send + 'static,
{
    let context = compile(value.inputs.context_request.clone()).expect("expected actual context");
    let candidates =
        build_legal_candidates(value.request.legal_candidates.clone()).expect("candidate set");
    let base_binding = AgentdEvaluationBindingV1 {
        run_id: value.request.run_id.clone(),
        objective_digest: value.request.snapshot.objective_digest(),
        snapshot_digest: value.request.snapshot.digest(),
        context_receipt_digest: context.context_digest,
        candidate_set_digest: candidates.candidate_set_digest,
        selected_candidate_id: id("action.read"),
    };
    let mut qualified_binding = base_binding.clone();
    qualified_binding.context_receipt_digest = digest("context-before-online-compilation");
    let now = wall_clock_ms().expect("wall clock");
    let (trust, first) = evidence_fixture(&qualified_binding, now);
    qualified_binding.selected_candidate_id = id("action.read.alternate");
    let (_, alternate) = evidence_fixture(&qualified_binding, now);
    // A valid old A material is deliberately present: installed evaluator
    // refusal must not fall back to this unrelated prebuilt evidence.
    let mut old_a = first.clone();
    attest_use(&mut old_a, &base_binding);
    value.inputs.signed_evaluation = Some(old_a.into());
    let observed = Arc::new(Mutex::new(Vec::new()));
    let selected = Box::new(SelectedEvaluator {
        qualified: vec![first, alternate],
        observed: Arc::clone(&observed),
        mode,
    });
    let authority = path.join("authority.json");
    write_authority_file(
        &authority,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let runner = fixture_runner(authority, authority_verifier())
        .expect("runner")
        .with_evaluation_trust(trust)
        .expect("independent evaluator trust");
    let record = cell::live_record(&value);
    let capture = Arc::new(Mutex::new(Vec::new()));
    let stage = crate::AgentdMemReadbackStageV1::new(
        open_owner(path, retained),
        retained.operation.clone(),
        original_file(path),
        clock,
        MemScorer {
            capture: Arc::clone(&capture),
            mode: ScoreMode::Exact,
        },
    )
    .expect("original MEM stage");
    let result = runner
        .prepare_canonical_cell_for_run_start(
            &record,
            value.request,
            value.inputs,
            retained.operation.scope.clone(),
            crate::AgentdCanonicalCellStageV2::MemPair(Box::new(stage)),
            Some(selected),
        )
        .await;
    ObservedMemRun {
        result,
        base_binding,
        observed: observed.lock().expect("observed").clone(),
        checkpoints: capture.lock().expect("capture").clone(),
    }
}

fn assert_ready(result: &ObservedMemRun, values: [i32; 2], selected: &str) {
    let mut expected = result.base_binding.clone();
    expected.selected_candidate_id = id(selected);
    assert_eq!(result.observed, vec![expected.clone()]);
    assert_eq!(result.checkpoints.len(), 1);
    let checkpoint = &result.checkpoints[0];
    let [first, latest] = checkpoint
        .partition_snapshot
        .checkpoint
        .registers()
        .expect("actual values");
    assert_eq!(
        (
            [first.present, latest.present],
            [first.value_q24, latest.value_q24]
        ),
        ([true, true], values)
    );
    let completed = result
        .result
        .as_ref()
        .expect("actual canonical continuation");
    assert_eq!(
        completed.policy.request.state_digest,
        checkpoint.partition_snapshot.checkpoint.digest()
    );
    let a = completed
        .policy
        .request
        .candidates
        .iter()
        .find(|candidate| candidate.candidate_id == id("action.read"))
        .expect("candidate A");
    assert_eq!(
        a.calibrated_confidence.raw(),
        u64::try_from(values[0] + values[1]).expect("fixture mean") << 7
    );
    let AgentdIntelligenceProductOutcomeV1::Ready(prepared) = &completed.outcome else {
        panic!("Ready after independent selected evaluator");
    };
    assert_eq!(
        prepared.envelope.decision.decision,
        AdvisoryDecisionV1::Selected {
            candidate_id: expected.selected_candidate_id,
            propensity: ProbabilityQ32::ONE
        }
    );
    assert_eq!(
        prepared.envelope.context_receipt_digest,
        expected.context_receipt_digest
    );
    assert!(!prepared.envelope.evaluation_receipt_digest.is_zero());
    assert_eq!(completed.policy.product.runtime_evidence.signature, [0; 64]);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn retained_mem_values_change_real_v4_selection_and_cold_duplicate_uses_no_new_native() {
    let mut profiles = Vec::new();
    for (values, selected) in [
        ([MEM_Q24 / 2, MEM_Q24], "action.read"),
        ([0, MEM_Q24 / 2], "action.read.alternate"),
    ] {
        let path = authority_test_directory().expect("directory");
        let value = two_actions();
        let mut native = LiteralMemPort::default();
        let retained = retain(path.path(), &value, values, &mut native);
        assert_eq!(native.calls, 9);
        let first = consume(
            value,
            path.path(),
            &retained,
            ReturnMode::Exact,
            fixed_clock,
        )
        .await;
        assert_ready(&first, values, selected);
        profiles.push(
            first
                .result
                .as_ref()
                .expect("policy")
                .policy
                .product
                .profile
                .clone(),
        );
        let committed_bytes = owner_bytes(path.path());
        let duplicate = consume(
            two_actions(),
            path.path(),
            &retained,
            ReturnMode::Exact,
            fixed_clock,
        )
        .await;
        assert_ready(&duplicate, values, selected);
        assert_eq!(duplicate.checkpoints, first.checkpoints);
        assert_eq!(
            duplicate.result.as_ref().expect("duplicate").policy.request,
            first.result.as_ref().expect("first").policy.request
        );
        assert_eq!(owner_bytes(path.path()), committed_bytes);
        assert_eq!(native.calls, 9);
    }
    assert_eq!(profiles[0], profiles[1]);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn mem_selected_evaluation_refuses_wrong_candidate_old_context_and_failure_without_fallback()
{
    for mode in [
        ReturnMode::WrongCandidate,
        ReturnMode::OldContext,
        ReturnMode::Rejected,
    ] {
        let path = authority_test_directory().expect("directory");
        let value = two_actions();
        let mut native = LiteralMemPort::default();
        let retained = retain(path.path(), &value, [0, MEM_Q24 / 2], &mut native);
        let result = consume(value, path.path(), &retained, mode, fixed_clock).await;
        let mut expected = result.base_binding;
        expected.selected_candidate_id = id("action.read.alternate");
        assert_eq!(result.observed, vec![expected]);
        assert_eq!(result.checkpoints.len(), 1);
        assert!(matches!(
            result.result,
            Err(AgentdIntelligenceProductError::Canonical(_))
        ));
        assert_eq!(native.calls, 9);
    }
}
