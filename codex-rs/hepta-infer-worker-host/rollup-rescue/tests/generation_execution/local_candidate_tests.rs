use super::*;
use codex_hepta_infer_core::durable_control::Assignment;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::Error as OwnerError;
use codex_hepta_infer_core::durable_control::InferenceRequest;
use codex_hepta_infer_core::durable_control::RequestState;
use codex_hepta_infer_core::durable_control::Reservation;
use codex_hepta_infer_core::durable_control::TerminalObservation;
use codex_hepta_infer_core::durable_control::local_candidate::LocalCandidateBindingV1;
use codex_hepta_infer_core::durable_control::local_candidate::LocalCandidatePhaseV1;
use pretty_assertions::assert_eq;
use std::io::Write;
use std::path::Path;

type TestResult = Result<(), Box<dyn std::error::Error>>;

// This fixture task accepts the observed value 5 as a complete local answer.
// The existing V1 fixture's generated terminal output remains the value 8.
struct LocalValidator {
    store: Rc<RefCell<Store>>,
    config: GenerationExecutionConfigV1,
}
impl GenerationOutputValidatorV1 for LocalValidator {
    fn validate(
        &mut self,
        decision: &GenerationExecutionDecisionV1,
        observation: &InferenceExecutionObservation,
    ) -> Result<GenerationWorkerEvidenceV1, String> {
        let digest = observation.output_digest.as_deref().ok_or("no output")?;
        let bytes = self
            .store
            .borrow()
            .outputs
            .get(digest)
            .cloned()
            .ok_or("no bytes")?;
        if bytes != 5_i64.to_le_bytes() || Digest32::of_bytes(&bytes).to_string() != digest {
            return Err("candidate is not the fixture's complete answer".into());
        }
        let interpretation = match decision.action {
            GenerationActionV1::Refine(1) => GenerationWorkerInterpretationV1::Refined {
                next_state: 2,
                observation_digest: Digest32::of_bytes(&bytes),
            },
            GenerationActionV1::Emit => GenerationWorkerInterpretationV1::Completed,
            GenerationActionV1::Refine(_) => return Err("unexpected refinement".into()),
        };
        Ok(GenerationWorkerEvidenceV1 {
            task_digest: self.config.task_digest,
            validator_digest: self.config.validator_digest,
            output_digest: Digest32::of_bytes(&bytes),
            interpretation,
        })
    }
}
fn validator(f: &Fixture) -> LocalValidator {
    LocalValidator {
        store: Rc::clone(&f.store),
        config: f.validator.config,
    }
}

fn observed(
    path: &Path,
) -> Result<(Fixture, DurableInferenceControl, Vec<u8>), Box<dyn std::error::Error>> {
    let mut f = fixture(ExecutionStatus::Succeeded)?;
    let mut owner = DurableInferenceControl::open(path, /*capacity*/ 8)?;
    let request = request(&f.manifest, "candidate", b"input-one");
    owner.submit(
        /*now_ms*/ 1,
        InferenceRequest {
            request_id: request.request_id.clone(),
            principal_id: "principal".into(),
            model_digest: request.model_digest.clone(),
            payload_digest: request.payload_digest.clone(),
            maximum_tokens: request.maximum_tokens,
            deadline_ms: request.deadline_ms,
            semantic_digest: f.validator.config.task_digest.to_string(),
        },
    )?;
    owner.reserve(
        /*now_ms*/ 1,
        "candidate",
        /*expected_revision*/ 1,
        Reservation {
            reservation_id: request.reservation_id.clone(),
            quota_units: 16,
            maximum_tokens: 16,
            authority_epoch: 1,
            valid_until_ms: 100,
        },
    )?;
    owner.assign(
        "candidate",
        /*expected_revision*/ 2,
        Assignment {
            worker_id: "worker".into(),
            worker_generation: 2,
            assignment_digest: Digest32::of_bytes(b"authorized fixture assignment").to_string(),
        },
    )?;
    let decision = f.session.plan()?;
    let mut validation = validator(&f);
    let receipt = f.session.execute(
        &mut f.worker,
        /*now_ms*/ 2,
        decision,
        request,
        &mut validation,
    )?;
    let execution = &receipt.execution;
    owner.settle(
        "candidate",
        /*expected_revision*/ 3,
        Digest32::of_bytes(b"retained actual fixture observation").to_string(),
        TerminalObservation {
            request_id: execution.request_id.clone(),
            reservation_id: execution.reservation_id.clone(),
            worker_id: "worker".into(),
            worker_generation: execution.worker_generation,
            model_digest: execution.model_digest.clone(),
            payload_digest: execution.payload_digest.clone(),
            terminal_observed: execution.terminal_observed,
            terminal_status: Some(RequestState::Completed),
            output_digest: execution.output_digest.clone(),
            consumed_tokens: execution.consumed_tokens,
            usage_units: 1,
        },
    )?;
    let output = execution
        .output_digest
        .as_ref()
        .ok_or("missing actual output")?;
    let bytes = f.store.borrow().outputs[output].clone();
    Ok((f, owner, bytes))
}

#[test]
fn local_completion_seals_observed_bytes_without_another_model_call() -> TestResult {
    let dir = tempfile::tempdir()?;
    let (mut f, mut owner, bytes) = observed(&dir.path().join("owner"))?;
    let source_before = owner.get("candidate").cloned().ok_or("missing source")?;
    let mut validation = validator(&f);
    let prepared = f.session.prepare_local_candidate_completion(
        &mut owner,
        "run",
        "principal",
        bytes.clone(),
        &mut validation,
    )?;
    assert_eq!(prepared.phase, LocalCandidatePhaseV1::Prepared);
    assert_eq!(f.session.phase(), GenerationExecutionPhaseV1::AwaitOutputs);
    assert!(f.session.plan().is_err());
    let committed =
        f.session
            .complete_local_candidate(&mut owner, "run", &prepared.preparation_digest)?;
    assert_eq!(committed.output_bytes, bytes);
    assert_eq!(committed.phase, LocalCandidatePhaseV1::Committed);
    assert_eq!(
        (
            committed.binding.source_consumed_tokens,
            committed.binding.source_usage_units
        ),
        (1, 1)
    );
    assert_eq!(owner.get("candidate"), Some(&source_before));
    assert_eq!(f.session.phase(), GenerationExecutionPhaseV1::Sealed);
    assert_eq!(
        f.session
            .completion()
            .ok_or("missing completion")?
            .output_digest,
        Digest32::of_bytes(&bytes)
    );
    assert_eq!(f.session.snapshot().remaining_units, 0);
    assert_eq!(f.store.borrow().calls, 1);
    assert_eq!(
        f.session
            .complete_local_candidate(&mut owner, "run", &prepared.preparation_digest)?,
        committed
    );
    assert_eq!(f.store.borrow().calls, 1);
    Ok(())
}

#[test]
fn prepared_and_lost_commit_reply_recover_exactly_without_a_worker() -> TestResult {
    let dir = tempfile::tempdir()?;
    let path = dir.path().join("owner");
    let (mut f, mut owner, bytes) = observed(&path)?;
    let mut validation = validator(&f);
    let prepared = f.session.prepare_local_candidate_completion(
        &mut owner,
        "run",
        "principal",
        bytes,
        &mut validation,
    )?;
    drop(owner);
    let mut owner = DurableInferenceControl::open(&path, /*capacity*/ 8)?;
    assert_eq!(owner.local_candidate("run"), Some(&prepared));
    let committed = owner.commit_local_candidate("run", &prepared.preparation_digest)?;
    drop(owner); // The caller receives no acknowledgement across this crash cut.
    let mut owner = DurableInferenceControl::open(&path, /*capacity*/ 8)?;
    let before = owner.qualification_file_bytes(1024 * 1024)?;
    assert_eq!(owner.local_candidate("run"), Some(&committed));
    assert_eq!(
        owner.commit_local_candidate("run", &prepared.preparation_digest)?,
        committed
    );
    assert_eq!(owner.qualification_file_bytes(1024 * 1024)?, before);
    assert_eq!(
        f.session
            .complete_local_candidate(&mut owner, "run", &prepared.preparation_digest)?,
        committed
    );
    assert_eq!(f.store.borrow().calls, 1);
    Ok(())
}

#[test]
fn missing_or_unpersisted_candidate_never_becomes_a_new_model_request() -> TestResult {
    let dir = tempfile::tempdir()?;
    let mut owner = DurableInferenceControl::open(dir.path().join("empty"), /*capacity*/ 8)?;
    let mut f = fixture(ExecutionStatus::Succeeded)?;
    let mut validation = validator(&f);
    assert!(matches!(
        f.session.prepare_local_candidate_completion(
            &mut owner,
            "run",
            "principal",
            vec![],
            &mut validation
        ),
        Err(LocalCandidateCompletionErrorV1::MissingCandidate)
    ));
    assert_eq!(f.store.borrow().calls, 0);
    let decision = f.session.plan()?;
    f.session.execute(
        &mut f.worker,
        /*now_ms*/ 2,
        decision,
        request(&f.manifest, "unpersisted", b"input-one"),
        &mut validation,
    )?;
    assert!(matches!(
        f.session.prepare_local_candidate_completion(
            &mut owner,
            "run",
            "principal",
            5_i64.to_le_bytes().to_vec(),
            &mut validation
        ),
        Err(LocalCandidateCompletionErrorV1::Owner(
            OwnerError::RequestNotFound
        ))
    ));
    assert_eq!(f.store.borrow().calls, 1);
    assert!(owner.local_candidate("run").is_none());
    Ok(())
}

#[test]
fn every_binding_drift_and_changed_bytes_leave_the_preparation_unchanged() -> TestResult {
    let dir = tempfile::tempdir()?;
    let (mut f, mut owner, bytes) = observed(&dir.path().join("owner"))?;
    let mut validation = validator(&f);
    let prepared = f.session.prepare_local_candidate_completion(
        &mut owner,
        "run",
        "principal",
        bytes.clone(),
        &mut validation,
    )?;
    let mutations: [fn(&mut LocalCandidateBindingV1); 13] = [
        |b| b.principal_id = "other".into(),
        |b| b.task_digest = "a".repeat(64),
        |b| b.profile_digest = "b".repeat(64),
        |b| b.model_digest = "c".repeat(64),
        |b| b.model_manifest_digest = "d".repeat(64),
        |b| b.worker_generation += 1,
        |b| b.decision_version += 1,
        |b| b.decision_digest = "e".repeat(64),
        |b| b.source_revision += 1,
        |b| b.source_payload_digest = "f".repeat(64),
        |b| b.source_request_id = "unobserved".into(),
        |b| b.source_consumed_tokens += 1,
        |b| b.source_usage_units += 1,
    ];
    for mutate in mutations {
        let mut binding = prepared.binding.clone();
        mutate(&mut binding);
        assert!(
            owner
                .prepare_local_candidate(binding, bytes.clone())
                .is_err()
        );
        assert_eq!(owner.local_candidate("run"), Some(&prepared));
    }
    assert!(
        owner
            .prepare_local_candidate(prepared.binding.clone(), b"replacement".to_vec())
            .is_err()
    );
    assert!(
        f.session
            .complete_local_candidate(&mut owner, "run", &"f".repeat(64))
            .is_err()
    );
    assert_eq!(owner.local_candidate("run"), Some(&prepared));
    assert_eq!(f.store.borrow().calls, 1);
    Ok(())
}

#[test]
fn validator_rejection_and_wrong_bytes_do_not_prepare_or_regenerate() -> TestResult {
    let dir = tempfile::tempdir()?;
    let (mut f, mut owner, bytes) = observed(&dir.path().join("owner"))?;
    assert!(matches!(
        f.session.prepare_local_candidate_completion(
            &mut owner,
            "run",
            "principal",
            bytes,
            &mut f.validator
        ),
        Err(LocalCandidateCompletionErrorV1::Validation(_))
    ));
    let mut validation = validator(&f);
    assert!(matches!(
        f.session.prepare_local_candidate_completion(
            &mut owner,
            "run",
            "principal",
            b"new".to_vec(),
            &mut validation
        ),
        Err(LocalCandidateCompletionErrorV1::BindingMismatch)
    ));
    assert!(owner.local_candidate("run").is_none());
    assert_eq!(f.session.phase(), GenerationExecutionPhaseV1::Ready);
    assert_eq!(f.store.borrow().calls, 1);
    Ok(())
}

#[test]
fn torn_commit_is_not_replayed_as_success_and_existing_owner_lock_is_preserved() -> TestResult {
    let dir = tempfile::tempdir()?;
    let path = dir.path().join("owner");
    let (mut f, mut owner, bytes) = observed(&path)?;
    let mut validation = validator(&f);
    f.session.prepare_local_candidate_completion(
        &mut owner,
        "run",
        "principal",
        bytes,
        &mut validation,
    )?;
    assert!(matches!(
        DurableInferenceControl::open(&path, /*capacity*/ 8),
        Err(OwnerError::WriterUnavailable)
    ));
    drop(owner);
    let mut file = std::fs::OpenOptions::new().append(true).open(&path)?;
    file.write_all(b"local-candidate-completion-v1|{\"kind\":\"commit\",\"run_id\":\"run\"")?;
    file.sync_all()?;
    let exact_failed_tail = std::fs::read(&path)?;
    assert!(matches!(
        DurableInferenceControl::open(&path, /*capacity*/ 8),
        Err(OwnerError::CorruptJournal("incomplete line"))
    ));
    assert_eq!(std::fs::read(&path)?, exact_failed_tail);
    assert_eq!(f.store.borrow().calls, 1);
    Ok(())
}

#[cfg(unix)]
#[test]
fn raw_candidate_requires_the_existing_owner_only_file_mode() -> TestResult {
    use std::os::unix::fs::PermissionsExt;
    let dir = tempfile::tempdir()?;
    let path = dir.path().join("owner");
    let (mut f, mut owner, bytes) = observed(&path)?;
    let mut validation = validator(&f);
    std::fs::set_permissions(&path, std::fs::Permissions::from_mode(/*mode*/ 0o644))?;
    assert!(matches!(
        f.session.prepare_local_candidate_completion(
            &mut owner,
            "run",
            "principal",
            bytes,
            &mut validation
        ),
        Err(LocalCandidateCompletionErrorV1::Owner(
            OwnerError::InvalidIdentity("local candidate journal must be owner-only")
        ))
    ));
    assert!(owner.local_candidate("run").is_none());
    assert_eq!(f.store.borrow().calls, 1);
    Ok(())
}

#[path = "local_candidate_checkpoint_tests.rs"]
mod checkpoint_tests;
