//! Actual AuthBus/RunStart observations and original file/witness integration.
//! The structured policy values are explicit fixtures; this is not an external
//! teacher run, a signed Decision relation, a grant or a model-benefit test.

use super::*;
use crate::AgentdPredecisionInputOwnerV1;
use crate::PredecisionInputErrorV1 as E;
use crate::PredecisionInputScopeV1;
use crate::intelligence_product::CellPredecisionV1;
use crate::predecision_input::PreparedCanonicalPredecisionCaptureV1;
use codex_hepta_intelligence::*;
use codex_hepta_intuition::*;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::FileAnchorWitnessStore;
use codex_hepta_neuron::JournalAnchor;
use codex_hepta_neuron::JournalScope;
use codex_hepta_neuron::WitnessStoreError;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use pretty_assertions::assert_eq;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Write;
use std::path::Path;
use std::time::Duration;
use std::time::Instant;

fn file(root: &Path, name: &str) -> File {
    OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .open(root.join(name))
        .unwrap()
}

fn witness(root: &Path, scope: &PredecisionInputScopeV1) -> FileAnchorWitnessStore {
    FileAnchorWitnessStore::open(
        file(root, "witness"),
        JournalScope {
            scope_digest: scope.digest().unwrap(),
            objective_digest: digest("predecision-test-original-owner"),
        },
        Generation::new(/*value*/ 1).unwrap(),
        scope.maximum_records as usize,
    )
    .unwrap()
}

fn open(root: &Path, scope: &PredecisionInputScopeV1) -> Result<AgentdPredecisionInputOwnerV1, E> {
    let original = file(root, "capture");
    let independent = witness(root, scope);
    File::open(root).unwrap().sync_all().unwrap();
    AgentdPredecisionInputOwnerV1::open(original, independent, scope.clone())
}

fn scope(source: &crate::AgentdObservedObjectiveInputV1) -> PredecisionInputScopeV1 {
    PredecisionInputScopeV1 {
        owner: source.owner().clone(),
        spawn_generation: source.generation(),
        maximum_records: 4,
        maximum_record_bytes: 128 * 1024,
    }
}

fn policy_inputs(
    source: &crate::AgentdObservedObjectiveInputV1,
) -> (
    CanonicalIntelligenceRunRequestV1,
    CalibratedDecisionRequestV1,
) {
    let original = &source.record().snapshot;
    let candidates: Vec<_> = ["action.read", "action.wait"]
        .into_iter()
        .map(|name| CalibratedActionCandidateV1 {
            candidate_id: id(name),
            legal: true,
            hard_veto: false,
            utility: FixedQ32::ONE,
            calibrated_confidence: ProbabilityQ32::ONE,
            ood_score: ProbabilityQ32::ZERO,
            assignment_probability: ProbabilityQ32::ZERO,
            support_digest: digest(name),
        })
        .collect();
    let policy = digest("controlled-predecision-policy");
    let class = digest("controlled-objective-class");
    let request = CalibratedDecisionRequestV1 {
        decision_id: id("predecision.fixture"),
        objective_digest: original.objective_digest,
        objective_class_digest: class,
        state_digest: digest("actual-supplied-structured-state"),
        policy_digest: policy,
        policy_generation: 1,
        sequence: 1,
        minimum_confidence: ProbabilityQ32::ZERO,
        maximum_ece_ppm: 50_000,
        maximum_ood_false_acceptance_ppm: 5_000,
        risk_class: RiskClass::Low,
        completeness: CandidateSetCompletenessBindingV1 {
            receipt_digest: digest("completeness"),
            generator_digest: digest("generator"),
            grammar_digest: digest("grammar"),
            hard_filter_digest: digest("filter"),
            truncation_digest: digest("truncation"),
            candidate_set_digest: canonical_candidate_set_digest_v1(&candidates).unwrap(),
            canonical_order_digest: canonical_candidate_order_digest_v1(&candidates).unwrap(),
            candidate_count: 2,
            omitted_count_bound: 0,
        },
        calibration: CalibrationArtifactV1 {
            artifact_digest: digest("calibration"),
            policy_digest: policy,
            objective_class_digest: class,
            generation: 1,
            valid_from_sequence: 1,
            expires_after_sequence: 10,
            measured_ece_ppm: 1000,
            subgroup_audit_digest: digest("subgroups"),
        },
        ood: OodArtifactV1 {
            artifact_digest: digest("ood"),
            policy_digest: policy,
            detector_digest: digest("detector"),
            support_digest: digest("ood-support"),
            generation: 1,
            valid_from_sequence: 1,
            expires_after_sequence: 10,
            maximum_in_domain_score: ProbabilityQ32::ONE,
            measured_false_acceptance_ppm: 100,
        },
        assignment: AssignmentModeV1::Deterministic,
        candidates,
    };
    let snapshot = CanonicalIntelligenceSnapshotV1::admit(CanonicalSnapshotRequestV1 {
        objective_digest: original.objective_digest,
        authority_epoch: original.authority_epoch,
        body_generation: Generation::new(original.generation).unwrap(),
        configuration_digest: digest("capture-configuration"),
        revocation_frontier_digest: digest("capture-frontier"),
        owner_bindings: [
            "objective.compiler",
            "utility.ndu",
            "neuron.runtime",
            "prompt.optimizer",
            "intuition.policy",
            "context.compiler",
            "learning.eval",
        ]
        .into_iter()
        .map(|name| OwnerBindingV1 {
            owner_id: id(name),
            generation: Generation::new(/*value*/ 1).unwrap(),
            implementation_digest: digest(name),
            key_digest: digest("fixture-owner-key"),
            key_epoch: 1,
        })
        .collect(),
    })
    .unwrap();
    let run = CanonicalIntelligenceRunRequestV1 {
        run_id: original.run_id.clone(),
        snapshot,
        legal_candidates: LegalActionCandidateSetRequestV1 {
            candidate_set_id: id("capture-candidates"),
            state_digest: original.objective_digest,
            generator_id: id("capture-generator"),
            grammar_digest: digest("capture-grammar"),
            candidates: request
                .candidates
                .iter()
                .map(|c| LegalActionCandidateV1 {
                    candidate_id: c.candidate_id.clone(),
                    support_digest: c.support_digest,
                })
                .collect(),
            support_floor_ppm: 1,
        },
        budget: CanonicalBudgetV1 {
            total_micros: 7000,
            objective_micros: 1000,
            utility_micros: 1000,
            neural_micros: 1000,
            prompt_micros: 1000,
            intuition_micros: 1000,
            context_micros: 1000,
            evaluation_micros: 1000,
        },
    };
    (run, request)
}

async fn capture_input(
    state: &crate::AgentdState,
    record: &codex_hepta_learning_ledger::RunStartRecordV1,
    run: &CanonicalIntelligenceRunRequestV1,
    request: &CalibratedDecisionRequestV1,
) -> Result<Option<crate::AgentdObservedInvocationInputV1>, crate::AgentdError> {
    let (runner, _) = crate::intelligence_product::objective_start_fixture(
        &state.identity().home_root,
        Generation::new(record.snapshot.generation).unwrap(),
    );
    crate::predecision_input::capture_canonical_input(
        state,
        record,
        run,
        request,
        crate::predecision_input::CanonicalPredecisionCaptureV1 {
            runner: &runner,
            deadline: Instant::now() + Duration::from_secs(30),
            writer_custody: None,
        },
    )
    .await
}

fn require_cold_wire_rejects_impossible_run(bytes: &[u8], scope: &PredecisionInputScopeV1) {
    let original = std::str::from_utf8(&bytes[44..bytes.len() - 32]).unwrap();
    let record: serde_json::Value = serde_json::from_str(original).unwrap();
    let original_context = record["run_context"].as_str().unwrap();
    let original_literal = serde_json::to_string(original_context).unwrap();
    for (field, value) in [
        (1, serde_json::json!(digest("different-state").into_array())),
        (0, serde_json::json!("")),
        (2, serde_json::json!("invalid generator")),
    ] {
        let mut context: serde_json::Value = serde_json::from_str(original_context).unwrap();
        context[3][field] = value;
        let changed_context = serde_json::to_string(&context).unwrap();
        // Preserve the original Record field order, so canonical JSON validation
        // succeeds and this reaches the specific impossible owner-field check.
        let changed = original.replacen(
            &original_literal,
            &serde_json::to_string(&changed_context).unwrap(),
            1,
        );
        assert_ne!(changed, original);
        let header_digest = Digest32::of_bytes(&bytes[..40]);
        let anchor = Digest32::of_parts(&[
            b"hepta.agentd.predecision-frame.v1",
            header_digest.as_array(),
            &1_u64.to_be_bytes(),
            &(changed.len() as u64).to_be_bytes(),
            changed.as_bytes(),
        ]);
        let mut frame = bytes[..40].to_vec();
        frame.extend_from_slice(&(changed.len() as u32).to_be_bytes());
        frame.extend_from_slice(changed.as_bytes());
        frame.extend_from_slice(anchor.as_array());
        let temp = tempfile::tempdir().unwrap();
        std::fs::write(temp.path().join("capture"), frame).unwrap();
        assert!(matches!(open(temp.path(), scope), Err(E::ContextMismatch)));
    }
}

#[tokio::test]
async fn original_authbus_capture_has_exact_durable_input_and_cold_readback() {
    let fixture = Fixture::with_profile(ServingProfile::Development).await;
    let identity = fixture.state.identity().clone();
    let objectives = Arc::new(
        AgentdObjectiveInputOwnerV1::new(
            identity.agent_id.clone(),
            identity.spawn_generation,
            ObjectiveInputCapacityV1 {
                maximum_records: 4,
                maximum_objective_bytes: 1_048_576,
            },
        )
        .unwrap(),
    );
    let (client, cancellation, task) = attach(&fixture, Arc::clone(&objectives)).await;
    client
        .objective_start(request(&fixture, /*sequence*/ 1, &["read"]))
        .await
        .unwrap();
    let source = objectives.get(&id("run.capture.1")).unwrap().unwrap();
    let temp = tempfile::tempdir().unwrap();
    let scope = scope(&source);
    let owner = Arc::new(open(temp.path(), &scope).unwrap());
    assert!(
        fixture
            .state
            .predecision_input_owner
            .set(Arc::clone(&owner))
            .is_ok()
    );
    let (run, request) = policy_inputs(&source);
    assert!(owner.readback(&source).unwrap().is_none());
    let mut oversized = request.clone();
    oversized.candidates = vec![request.candidates[0].clone(); 129];
    assert!(
        matches!(capture_input(&fixture.state, source.record(), &run, &oversized).await,
        Err(crate::AgentdError::Invalid(message)) if message == E::Capacity.to_string())
    );
    assert!(owner.readback(&source).unwrap().is_none());
    // Invoke the retained capture gate used before qualified preparation. The
    // standalone capture cutoff does not claim a full canonical invocation.
    capture_input(&fixture.state, source.record(), &run, &request)
        .await
        .unwrap();
    let original = owner.readback(&source).unwrap().unwrap();
    assert_eq!(original.authority(), AuthorityPosture::DENY_ALL);
    original.require_invocation(&run, &request).unwrap();
    let mut changed = request.clone();
    changed.candidates[0].utility = FixedQ32::ZERO;
    assert!(original.require_invocation(&run, &changed).is_err());
    assert!(owner.capture(&identity, &source, &run, &changed).is_err());
    changed = request.clone();
    changed.candidates.reverse();
    assert!(owner.capture(&identity, &source, &run, &changed).is_err());
    let mut wrong_run = run.clone();
    wrong_run.run_id = id("another-original-run");
    assert!(
        owner
            .capture(&identity, &source, &wrong_run, &request)
            .is_err()
    );
    let mut wrong_identity = identity.clone();
    wrong_identity.agent_id =
        codex_hepta_contracts::AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c13").unwrap();
    assert!(
        owner
            .capture(&wrong_identity, &source, &run, &request)
            .is_err()
    );
    assert!(original.require_invocation(&wrong_run, &request).is_err());
    let mut changed_run = run.clone();
    changed_run.budget.total_micros += 1;
    assert!(
        owner
            .capture(&identity, &source, &changed_run, &request)
            .is_err()
    );
    changed_run = run.clone();
    changed_run.legal_candidates.candidates[0].support_digest = digest("other-support");
    assert!(
        owner
            .capture(&identity, &source, &changed_run, &request)
            .is_err()
    );
    let contender = tempfile::tempdir().unwrap();
    for _ in 0..2 {
        let independent = witness(contender.path(), &scope);
        assert!(matches!(
            AgentdPredecisionInputOwnerV1::open(
                file(temp.path(), "capture"),
                independent,
                scope.clone()
            ),
            Err(E::OwnerUnavailable)
        ));
        assert_eq!(owner.readback(&source).unwrap(), Some(original.clone()));
    }
    assert_eq!(owner.readback(&source).unwrap(), Some(original.clone()));
    cancellation.cancel();
    task.await.unwrap().unwrap();
    drop(client);
    drop(fixture);
    drop(owner);
    let cold = open(temp.path(), &scope).unwrap();
    assert_eq!(cold.readback(&source).unwrap(), Some(original));
    drop(cold);
    let before = std::fs::read(temp.path().join("capture")).unwrap();
    require_cold_wire_rejects_impossible_run(&before, &scope);
    let mut tail = OpenOptions::new()
        .append(true)
        .open(temp.path().join("capture"))
        .unwrap();
    tail.write_all(&[0, 0]).unwrap();
    tail.sync_all().unwrap();
    drop(tail);
    let recovered = open(temp.path(), &scope).unwrap();
    assert!(recovered.readback(&source).unwrap().is_some());
    drop(recovered);
    assert_eq!(std::fs::read(temp.path().join("capture")).unwrap(), before);
    file(temp.path(), "capture").set_len(40).unwrap();
    assert!(matches!(
        open(temp.path(), &scope),
        Err(E::AcknowledgedHistoryMissing)
    ));
    assert_eq!(
        std::fs::metadata(temp.path().join("capture"))
            .unwrap()
            .len(),
        40
    );
}

struct LostAck(FileAnchorWitnessStore);
impl AnchorWitnessStore for LostAck {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        self.0.current()
    }
    fn compare_and_swap(
        &mut self,
        previous: Option<JournalAnchor>,
        next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        self.0.compare_and_swap(previous, next)?;
        Err(WitnessStoreError::Indeterminate)
    }
}

#[tokio::test]
async fn original_predecision_refuses_capacity_and_reconciles_lost_ack_without_new_input() {
    let fixture = Fixture::with_profile(ServingProfile::Development).await;
    let identity = fixture.state.identity();
    let objectives = Arc::new(
        AgentdObjectiveInputOwnerV1::new(
            identity.agent_id.clone(),
            identity.spawn_generation,
            ObjectiveInputCapacityV1 {
                maximum_records: 2,
                maximum_objective_bytes: 1_048_576,
            },
        )
        .unwrap(),
    );
    let (client, cancellation, task) = attach(&fixture, Arc::clone(&objectives)).await;
    client
        .objective_start(request(&fixture, /*sequence*/ 1, &["read"]))
        .await
        .unwrap();
    let source = objectives.get(&id("run.capture.1")).unwrap().unwrap();
    let (run, request) = policy_inputs(&source);
    let mut tiny = scope(&source);
    tiny.maximum_record_bytes = 1;
    let small = tempfile::tempdir().unwrap();
    let owner = open(small.path(), &tiny).unwrap();
    assert!(matches!(
        owner.capture(identity, &source, &run, &request),
        Err(E::Capacity)
    ));
    assert!(owner.readback(&source).unwrap().is_none());
    drop(owner);
    assert!(
        open(small.path(), &tiny)
            .unwrap()
            .readback(&source)
            .unwrap()
            .is_none()
    );
    let temp = tempfile::tempdir().unwrap();
    let scope = scope(&source);
    let witness = LostAck(witness(temp.path(), &scope));
    let owner =
        AgentdPredecisionInputOwnerV1::open(file(temp.path(), "capture"), witness, scope.clone())
            .unwrap();
    assert!(matches!(
        owner.capture(identity, &source, &run, &request),
        Err(E::CommitUncertain)
    ));
    assert!(matches!(owner.readback(&source), Err(E::CommitUncertain)));
    owner.recover().unwrap();
    let original = owner.readback(&source).unwrap().unwrap();
    assert_eq!(
        owner.capture(identity, &source, &run, &request).unwrap(),
        original
    );
    drop(owner);
    assert_eq!(
        open(temp.path(), &scope)
            .unwrap()
            .readback(&source)
            .unwrap(),
        Some(original)
    );
    cancellation.cancel();
    task.await.unwrap().unwrap();
}

#[tokio::test]
async fn opted_in_capture_cannot_fall_back_without_qualified_composition() {
    let fixture = Fixture::with_profile(ServingProfile::Development).await;
    let identity = fixture.state.identity();
    let objectives = Arc::new(
        AgentdObjectiveInputOwnerV1::new(
            identity.agent_id.clone(),
            identity.spawn_generation,
            ObjectiveInputCapacityV1 {
                maximum_records: 4,
                maximum_objective_bytes: 1_048_576,
            },
        )
        .unwrap(),
    );
    let temp = tempfile::tempdir().unwrap();
    let scope = PredecisionInputScopeV1 {
        owner: identity.agent_id.clone(),
        spawn_generation: identity.spawn_generation,
        maximum_records: 4,
        maximum_record_bytes: 128 * 1024,
    };
    let owner = Arc::new(open(temp.path(), &scope).unwrap());
    assert!(
        fixture
            .state
            .predecision_input_owner
            .set(Arc::clone(&owner))
            .is_ok()
    );
    let (client, cancellation, task) = attach(&fixture, Arc::clone(&objectives)).await;
    let error = client
        .objective_start(request(&fixture, /*sequence*/ 1, &["read"]))
        .await
        .unwrap_err();
    assert!(error.to_string().contains("canonical_composition_required"));
    let source = objectives.get(&id("run.capture.1")).unwrap().unwrap();
    assert!(owner.readback(&source).unwrap().is_none());
    assert_eq!(fixture.state.active_run_count().unwrap(), 0);
    cancellation.cancel();
    task.await.unwrap().unwrap();
}

struct WaitingWitness {
    inner: FileAnchorWitnessStore,
    entered: Option<tokio::sync::oneshot::Sender<()>>,
    release: std::sync::mpsc::Receiver<()>,
}

impl AnchorWitnessStore for WaitingWitness {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        self.inner.current()
    }

    fn compare_and_swap(
        &mut self,
        previous: Option<JournalAnchor>,
        next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        if let Some(entered) = self.entered.take() {
            let _ = entered.send(());
            self.release
                .recv_timeout(Duration::from_secs(5))
                .map_err(|_| WitnessStoreError::Indeterminate)?;
        }
        self.inner.compare_and_swap(previous, next)
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn capture_timeout_keeps_same_writer_and_original_acknowledgement() {
    let fixture = Fixture::with_profile(ServingProfile::Development).await;
    let identity = fixture.state.identity().clone();
    let objectives = Arc::new(
        AgentdObjectiveInputOwnerV1::new(
            identity.agent_id.clone(),
            identity.spawn_generation,
            ObjectiveInputCapacityV1 {
                maximum_records: 4,
                maximum_objective_bytes: 1_048_576,
            },
        )
        .unwrap(),
    );
    let (client, cancellation, task) = attach(&fixture, Arc::clone(&objectives)).await;
    client
        .objective_start(request(&fixture, /*sequence*/ 1, &["read"]))
        .await
        .unwrap();
    let source = objectives.get(&id("run.capture.1")).unwrap().unwrap();
    let temp = tempfile::tempdir().unwrap();
    let scope = scope(&source);
    let (entered, reached) = tokio::sync::oneshot::channel();
    let (release, wait) = std::sync::mpsc::channel();
    let witness = WaitingWitness {
        inner: witness(temp.path(), &scope),
        entered: Some(entered),
        release: wait,
    };
    let owner = Arc::new(
        AgentdPredecisionInputOwnerV1::open(file(temp.path(), "capture"), witness, scope).unwrap(),
    );
    File::open(temp.path()).unwrap().sync_all().unwrap();
    assert!(
        fixture
            .state
            .predecision_input_owner
            .set(Arc::clone(&owner))
            .is_ok()
    );
    let writer = Arc::new(file(temp.path(), "physical-writer"));
    writer.try_lock().unwrap();
    let weak = Arc::downgrade(&writer);
    let contender = file(temp.path(), "physical-writer");
    let (runner, _) = crate::intelligence_product::objective_start_fixture(
        &identity.home_root,
        Generation::new(source.record().snapshot.generation).unwrap(),
    );
    let (run, request) = policy_inputs(&source);
    let state = Arc::clone(&fixture.state);
    let record = source.record().clone();
    let deadline = Instant::now() + Duration::from_secs(2);
    let capture = tokio::spawn(async move {
        crate::predecision_input::capture_canonical_input(
            &state,
            &record,
            &run,
            &request,
            crate::predecision_input::CanonicalPredecisionCaptureV1 {
                runner: &runner,
                deadline,
                writer_custody: Some(writer),
            },
        )
        .await
    });
    tokio::time::timeout(Duration::from_secs(3), reached)
        .await
        .unwrap()
        .unwrap();
    let outcome = tokio::time::timeout(Duration::from_secs(3), capture)
        .await
        .unwrap()
        .unwrap();
    assert!(matches!(
        outcome,
        Err(crate::AgentdError::Invalid(message)) if message == E::CommitUncertain.to_string()
    ));
    assert!(weak.upgrade().is_some());
    assert!(contender.try_lock().is_err());
    release.send(()).unwrap();
    let read_owner = Arc::clone(&owner);
    let read_source = source.clone();
    let original = tokio::time::timeout(
        Duration::from_secs(3),
        tokio::task::spawn_blocking(move || read_owner.readback(&read_source)),
    )
    .await
    .unwrap()
    .unwrap()
    .unwrap()
    .unwrap();
    assert_eq!(original.authority(), AuthorityPosture::DENY_ALL);
    assert_eq!(original.anchor().sequence, 1);
    tokio::time::timeout(Duration::from_secs(3), async {
        while weak.upgrade().is_some() {
            tokio::task::yield_now().await;
        }
    })
    .await
    .unwrap();
    contender.try_lock().unwrap();
    contender.unlock().unwrap();
    cancellation.cancel();
    task.await.unwrap().unwrap();
}

#[path = "cell_learning_runtime_tests.rs"]
mod cell_learning;

#[tokio::test]
async fn cell_boundary_holds_original_owner_and_records_only_the_consumed_request() {
    let fixture = Fixture::with_profile(ServingProfile::Development).await;
    let identity = fixture.state.identity().clone();
    let objectives = Arc::new(
        AgentdObjectiveInputOwnerV1::new(
            identity.agent_id.clone(),
            identity.spawn_generation,
            ObjectiveInputCapacityV1 {
                maximum_records: 4,
                maximum_objective_bytes: 1_048_576,
            },
        )
        .unwrap(),
    );
    let (client, cancellation, task) = attach(&fixture, Arc::clone(&objectives)).await;
    client
        .objective_start(request(&fixture, /*sequence*/ 1, &["read"]))
        .await
        .unwrap();
    let source = objectives.get(&id("run.capture.1")).unwrap().unwrap();
    let temp = tempfile::tempdir().unwrap();
    let owner = Arc::new(open(temp.path(), &scope(&source)).unwrap());
    assert!(
        fixture
            .state
            .predecision_input_owner
            .set(Arc::clone(&owner))
            .is_ok()
    );
    let (run, template) = policy_inputs(&source);
    let original_bytes = std::fs::read(temp.path().join("capture")).unwrap();
    let mut wrong_run = run.clone();
    wrong_run.run_id = id("different-run");
    assert!(matches!(
        PreparedCanonicalPredecisionCaptureV1::prepare(&fixture.state, source.record(), &wrong_run),
        Err(crate::AgentdError::Invalid(message)) if message == E::ContextMismatch.to_string()
    ));
    let prepared =
        PreparedCanonicalPredecisionCaptureV1::prepare(&fixture.state, source.record(), &run)
            .unwrap()
            .unwrap();
    assert!(owner.readback(&source).unwrap().is_none());
    assert_eq!(
        std::fs::read(temp.path().join("capture")).unwrap(),
        original_bytes
    );
    assert!(matches!(
        PreparedCanonicalPredecisionCaptureV1::prepare(&fixture.state, source.record(), &run),
        Err(crate::AgentdError::Invalid(message)) if message == "predecision original owner busy"
    ));
    let mut oversized = template.clone();
    oversized.candidates = vec![template.candidates[0].clone(); 129];
    assert!(matches!(
        prepared.capture(&oversized),
        Err(crate::AgentdError::Invalid(message)) if message == E::Capacity.to_string()
    ));
    assert_eq!(
        std::fs::read(temp.path().join("capture")).unwrap(),
        original_bytes
    );
    assert!(owner.readback(&source).unwrap().is_none());

    let prepared =
        PreparedCanonicalPredecisionCaptureV1::prepare(&fixture.state, source.record(), &run)
            .unwrap()
            .unwrap();
    let entered = crate::intelligence_run_start::wall_clock_micros().unwrap();
    let original =
        crate::intelligence_run_start::RunStartProvenance::from_record(source.record()).unwrap();
    let remaining = original
        .remaining_budget_at(entered, /*requested_micros*/ 30_000_000)
        .unwrap();
    let deadline = Instant::now() + Duration::from_micros(remaining);
    let context = crate::AgentdIntelligenceInvocationContextV1::from_window(
        source.record().clone(),
        original,
        entered,
        deadline,
        /*writer*/ None,
    )
    .unwrap();
    assert!(matches!(
        CellPredecisionV1 {
            capture: Some(prepared),
            prediction: None,
            context: context.clone(),
            deadline: Instant::now(),
        }
        .capture(&template),
        Err(error) if error.class == CanonicalPortFailureClassV1::TimedOut
    ));
    assert_eq!(
        std::fs::read(temp.path().join("capture")).unwrap(),
        original_bytes
    );
    assert!(owner.readback(&source).unwrap().is_none());
    let prepared =
        PreparedCanonicalPredecisionCaptureV1::prepare(&fixture.state, source.record(), &run)
            .unwrap()
            .unwrap();
    let mut actual = template.clone();
    actual.state_digest = digest("actual committed Cell state");
    actual.candidates[0].calibrated_confidence = ProbabilityQ32::ZERO;
    actual.completeness.candidate_set_digest =
        canonical_candidate_set_digest_v1(&actual.candidates).unwrap();
    let observation = CellPredecisionV1 {
        capture: Some(prepared),
        prediction: None,
        context,
        deadline,
    }
    .capture(&actual)
    .unwrap();
    assert!(observation.semantic.is_none());
    let observed = observation.input.unwrap();
    observed.require_invocation(&run, &actual).unwrap();
    assert!(matches!(
        observed.require_invocation(&run, &template),
        Err(E::ContextMismatch)
    ));
    assert_eq!(
        crate::descriptive_calibrated_request_from_bytes_v1(observed.request_bytes()).unwrap(),
        actual
    );
    assert_eq!(owner.readback(&source).unwrap(), Some(observed.clone()));
    assert_eq!(
        PreparedCanonicalPredecisionCaptureV1::prepare(&fixture.state, source.record(), &run)
            .unwrap()
            .unwrap()
            .capture(&actual)
            .unwrap(),
        observed
    );
    cancellation.cancel();
    task.await.unwrap().unwrap();
}
