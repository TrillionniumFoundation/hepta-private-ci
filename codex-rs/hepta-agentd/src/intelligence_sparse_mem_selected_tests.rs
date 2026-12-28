//! Same-owner composite read, real v4 choice/context, independent selected evaluator.
//! Ordinary tests use an explicit literal MEM ABI and Sparse model fixture.
use pretty_assertions::assert_eq;

use super::*;
use codex_hepta_neuron::*;
use std::path::Path;
use std::time::Duration;
use std::time::Instant;

const MEM_Q24: i32 = 1 << 24;

#[path = "intelligence_sparse_mem_test_support.rs"]
mod support;
use support::*;
#[path = "intelligence_sparse_mem_scoring_fixture.rs"]
mod scoring;
use scoring::*;
#[path = "intelligence_sparse_mem_boundary_tests.rs"]
mod boundaries;
#[path = "intelligence_forecast_tests.rs"]
mod forecast;
#[path = "intelligence_sparse_mem_native_qualification.rs"]
#[cfg(target_os = "linux")]
mod native_qualification;

use super::memory::support::LiteralMemPort;

struct ObservedCompositeRun {
    result: Result<AgentdPreparedCellRunV1, AgentdIntelligenceProductError>,
    base_binding: AgentdEvaluationBindingV1,
    observed: Vec<AgentdEvaluationBindingV1>,
    readsets: Vec<CellSparseMemWitnessedReadSetV1>,
}

async fn consume<K>(
    value: Fixture,
    path: &Path,
    source: &Source,
    query: CellSparseMemReadSetQueryV1,
    mode: ReturnMode,
    clock: K,
) -> ObservedCompositeRun
where
    K: FnMut() -> crate::AgentdSparseMemClockSampleV1 + Send + 'static,
{
    let original = read_use(&value, query);
    consume_original_use(value, path, source, original, mode, clock).await
}

async fn consume_original_use<K>(
    value: Fixture,
    path: &Path,
    source: &Source,
    original: crate::AgentdSparseMemReadUseV1,
    mode: ReturnMode,
    clock: K,
) -> ObservedCompositeRun
where
    K: FnMut() -> crate::AgentdSparseMemClockSampleV1 + Send + 'static,
{
    let capture = Arc::new(Mutex::new(Vec::new()));
    let stage = crate::AgentdSparseMemReadStageV1::new(
        open_owner(path, source),
        original,
        clock,
        CompositeScorer {
            capture: Arc::clone(&capture),
            mode: ScoreMode::Exact,
        },
    );
    let stage = crate::AgentdCanonicalCellStageV3::SparseMem(Box::new(stage));
    let scopes = stage.scopes();
    run_stage(value, path, stage, scopes, mode, capture).await
}

async fn run_stage(
    mut value: Fixture,
    path: &Path,
    stage: crate::AgentdCanonicalCellStageV3,
    scopes: crate::AgentdCanonicalCellScopesV1,
    mode: ReturnMode,
    capture: Arc<Mutex<Vec<CellSparseMemWitnessedReadSetV1>>>,
) -> ObservedCompositeRun {
    let context = compile(value.inputs.context_request.clone()).expect("actual context");
    let candidates =
        build_legal_candidates(value.request.legal_candidates.clone()).expect("legal candidates");
    let base_binding = AgentdEvaluationBindingV1 {
        run_id: value.request.run_id.clone(),
        objective_digest: value.request.snapshot.objective_digest(),
        snapshot_digest: value.request.snapshot.digest(),
        context_receipt_digest: context.context_digest,
        candidate_set_digest: candidates.candidate_set_digest,
        selected_candidate_id: id("action.read"),
    };
    let mut qualified = base_binding.clone();
    qualified.context_receipt_digest = digest("context-before-online-compilation");
    let now = wall_clock_ms().expect("wall clock");
    let (trust, first) = evidence_fixture(&qualified, now);
    qualified.selected_candidate_id = id("action.read.alternate");
    let (_, alternate) = evidence_fixture(&qualified, now);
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
    let result = runner
        .prepare_canonical_cell_v3_for_run_start(
            &record,
            value.request,
            value.inputs,
            scopes,
            stage,
            Some(selected),
        )
        .await;
    ObservedCompositeRun {
        result,
        base_binding,
        observed: observed.lock().expect("observed").clone(),
        readsets: capture.lock().expect("capture").clone(),
    }
}

fn assert_ready(result: &ObservedCompositeRun, observation: u8, mem_value: i32, selected: &str) {
    let mut expected = result.base_binding.clone();
    expected.selected_candidate_id = id(selected);
    assert_eq!(result.observed, vec![expected.clone()]);
    assert_eq!(result.readsets.len(), 1);
    let readset = &result.readsets[0];
    let activation = i64::from(observation) * Q24 / 4;
    assert_eq!(
        readset.sparse.activation_q24().expect("activation")[0],
        activation
    );
    let [first, latest] = readset
        .mem
        .partition_snapshot
        .checkpoint
        .registers()
        .expect("registers");
    assert_eq!(
        (
            [first.present, latest.present],
            [first.value_q24, latest.value_q24]
        ),
        ([true, true], [mem_value; 2])
    );
    assert_eq!(
        (
            readset.sparse.shared_frame_anchor,
            readset.mem.shared_frame_anchor
        ),
        (readset.shared_frame_anchor, readset.shared_frame_anchor)
    );
    let completed = result
        .result
        .as_ref()
        .expect("actual canonical continuation");
    assert_eq!(
        completed.policy.request.state_digest,
        readset.state_digest().expect("composite state identity")
    );
    let a = completed
        .policy
        .request
        .candidates
        .iter()
        .find(|candidate| candidate.candidate_id == id("action.read"))
        .expect("A");
    assert_eq!(
        a.calibrated_confidence.raw(),
        u64::try_from(activation + i64::from(mem_value)).expect("bounded mean") << 7
    );
    let AgentdIntelligenceProductOutcomeV1::Ready(prepared) = &completed.outcome else {
        panic!("Ready after independent selected evaluator")
    };
    assert_eq!(
        prepared.envelope.decision.decision,
        AdvisoryDecisionV1::Selected {
            candidate_id: expected.selected_candidate_id,
            propensity: ProbabilityQ32::ONE,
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
async fn each_composite_state_changes_actual_selection_with_the_other_value_fixed() {
    let mut profiles = Vec::new();
    for (observation, mem_value, selected) in [
        (1, MEM_Q24 / 2, "action.read.alternate"),
        (3, MEM_Q24 / 2, "action.read"),
        (2, MEM_Q24 / 4, "action.read.alternate"),
        (2, 3 * MEM_Q24 / 4, "action.read"),
    ] {
        let path = authority_test_directory().expect("directory");
        let value = two_actions();
        let mut native = LiteralMemPort::default();
        let (source, query) = produce(path.path(), &value, observation, mem_value, &mut native);
        let before = owner_bytes(path.path());
        let first = consume(
            value,
            path.path(),
            &source,
            query.clone(),
            ReturnMode::Exact,
            fixed_clock,
        )
        .await;
        assert_ready(&first, observation, mem_value, selected);
        let duplicate = consume(
            two_actions(),
            path.path(),
            &source,
            query,
            ReturnMode::Exact,
            fixed_clock,
        )
        .await;
        assert_ready(&duplicate, observation, mem_value, selected);
        assert_eq!(duplicate.readsets, first.readsets);
        assert_eq!(
            duplicate.result.as_ref().expect("duplicate").policy.request,
            first.result.as_ref().expect("first").policy.request
        );
        assert_eq!(owner_bytes(path.path()), before);
        assert_eq!(native.calls, 5);
        profiles.push(first.result.expect("policy").policy.product.profile);
    }
    assert!(profiles.windows(2).all(|pair| pair[0] == pair[1]));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn composite_selected_evaluator_refusal_has_no_old_material_fallback() {
    for mode in [
        ReturnMode::WrongCandidate,
        ReturnMode::OldContext,
        ReturnMode::Rejected,
    ] {
        let path = authority_test_directory().expect("directory");
        let value = two_actions();
        let mut native = LiteralMemPort::default();
        let (source, query) = produce(
            path.path(),
            &value,
            /*observation*/ 1,
            MEM_Q24 / 2,
            &mut native,
        );
        let before = owner_bytes(path.path());
        let result = consume(value, path.path(), &source, query, mode, fixed_clock).await;
        assert_eq!(result.readsets.len(), 1);
        let mut expected = result.base_binding;
        expected.selected_candidate_id = id("action.read.alternate");
        assert_eq!(result.observed, vec![expected]);
        assert!(matches!(
            result.result,
            Err(AgentdIntelligenceProductError::Canonical(_))
        ));
        assert_eq!(owner_bytes(path.path()), before);
        assert_eq!(native.calls, 5);
    }
}
