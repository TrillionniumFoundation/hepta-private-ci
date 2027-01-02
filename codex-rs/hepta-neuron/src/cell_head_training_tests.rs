use super::*;
use crate::*;
use pretty_assertions::assert_eq;
use std::fs;

#[path = "cell_head_training_test_support.rs"]
pub(super) mod support;
use support::*;
#[path = "cell_head_training_boundary_tests.rs"]
mod boundary;
#[path = "cell_head_training_budget_tests.rs"]
pub(super) mod budgets;
#[path = "cell_head_training_crash_tests.rs"]
mod crash;
#[path = "cell_head_training_lock_tests.rs"]
mod lock_owner;

#[test]
fn durable_original_fit_cold_loads_exact_receipt_rows_and_ordinary_artifact() -> TestResult {
    let temp = Temp::new()?;
    let (numerical, mut authorization) = numerical(&temp, "candidate")?;
    let original_parent = numerical.parent.to_bytes()?;
    let mut learner = numerical.learner()?;
    let request = numerical.request(&learner)?;
    let mut journal = temp.open()?;
    let completion = journal
        .admit(
            &mut learner,
            &request,
            numerical.context(),
            &mut authorization,
        )?
        .run()?;
    assert_eq!(authorization.reads, (2, 2));
    assert_eq!(learner.attempt_receipt(), Some(&completion.attempt));
    let CellUpdateOutcomeV1::Candidate(candidate) = completion
        .attempt
        .result
        .as_ref()
        .map_err(|_| "expected actual candidate")?
    else {
        return Err("expected fitted candidate".into());
    };
    let artifact = completion
        .artifact
        .as_ref()
        .ok_or("missing ordinary artifact")?;
    let bytes = artifact.to_bytes()?;
    assert_eq!(
        candidate.candidate_artifact_digest,
        Digest32::of_bytes(&bytes)
    );
    assert_eq!(candidate.authority, AuthorityPosture::DENY_ALL);
    let expected = journal.readback(&request)?;
    assert!(
        matches!(&expected, CellHeadTrainingStatusV1::Completed { admission, .. } if admission.inputs.dataset_observations == learner.training_admission_material(&numerical.binding, &numerical.supervision, owners().budget.maximum_observation_bytes as usize).unwrap().1)
    );
    assert_eq!(numerical.parent.to_bytes()?, original_parent);
    drop(journal);
    let mut reopened = temp.open()?;
    assert_eq!(reopened.readback(&request)?, expected);
    let CellHeadTrainingStatusV1::Completed {
        admission,
        completion: restored,
    } = reopened.readback(&request)?
    else {
        return Err("missing completion".into());
    };
    assert_eq!(*restored, completion);
    let loaded = restored.artifact.ok_or("lost cold artifact")?;
    assert_eq!(loaded.to_bytes()?, bytes);
    let mut spec = admission.inputs.binding.spec;
    spec.artifact_digest = candidate.candidate_artifact_digest;
    let mut cold = FrozenCellActionHeadV1::from_activation_identity_bytes(&bytes, spec)?;
    let row = &numerical.data.retention[0];
    let input = row.candidate_features.feature_vector_q24().to_vec();
    let output = cold
        .execute(&CellActionHeadRequestV1 {
            request_id: crate::cell_test_support::id("cold-original-trained-head"),
            binding_digest: cold.binding().binding_digest,
            source_cell_id: admission.inputs.supervision.source_scope.cell_id,
            source_evidence_digest: row.source_digest,
            source_profile_digest: cold.binding().spec.source_profile_digest,
            input_digest: canonical_shared_encoder_input_digest_v1(&input),
            input_q24: input,
        })
        .outcome?;
    assert_eq!(output, artifact.head().evaluate(&row.candidate_features)?);
    let mut fresh = numerical.learner()?;
    assert!(matches!(
        reopened.admit(
            &mut fresh,
            &request,
            numerical.context(),
            &mut authorization
        ),
        Err(E::AttemptAlreadyAdmitted)
    ));
    assert!(fresh.attempt_receipt().is_none());
    assert_eq!(authorization.reads, (2, 2));
    let mut changed = request.clone();
    changed.budget.maximum_steps += 1;
    assert_eq!(reopened.readback(&changed), Err(E::ContextMismatch));
    assert_eq!(reopened.readback(&request)?, expected);
    Ok(())
}

#[test]
fn no_update_and_real_retention_failure_are_durable_original_outcomes() -> TestResult {
    for mode in ["no-update", "fitter-refusal", "retention-refusal"] {
        let temp = Temp::new()?;
        let (numerical, mut authorization) = numerical(&temp, mode)?;
        let mut learner = numerical.learner()?;
        let request = numerical.request(&learner)?;
        let mut journal = temp.open()?;
        let completion = journal
            .admit(
                &mut learner,
                &request,
                numerical.context(),
                &mut authorization,
            )?
            .run()?;
        assert_eq!(
            completion.attempt.result,
            if mode == "no-update" {
                Ok(CellUpdateOutcomeV1::NoUpdate)
            } else {
                Err(CellExecutionError::InvalidInput)
            }
        );
        assert!(completion.artifact.is_none());
        assert!(completion.attempt.fit_attempted);
        assert_eq!(
            completion.attempt.parent_retention_evaluations_attempted,
            match mode {
                "no-update" => 2,
                "fitter-refusal" => 0,
                _ => 1,
            }
        );
        let expected = journal.readback(&request)?;
        drop(journal);
        assert_eq!(temp.open()?.readback(&request)?, expected);
    }
    Ok(())
}

#[test]
fn source_permission_and_model_update_permission_are_independently_required() -> TestResult {
    for source in [true, false] {
        let temp = Temp::new()?;
        let (numerical, mut authorization) = numerical(&temp, "candidate")?;
        temp.change_policy(source, 0)?;
        let mut learner = numerical.learner()?;
        let request = numerical.request(&learner)?;
        let mut journal = temp.open()?;
        let before = crate::journal_lock::snapshot_bytes(&mut journal.store.file)?;
        let expected = if source {
            E::SourceUseDenied
        } else {
            E::ModelUpdateDenied
        };
        assert!(
            matches!(journal.admit(&mut learner, &request, numerical.context(), &mut authorization), Err(error) if error == expected)
        );
        assert!(learner.attempt_receipt().is_none());
        assert_eq!(journal.readback(&request)?, CellHeadTrainingStatusV1::Empty);
        assert_eq!(
            crate::journal_lock::snapshot_bytes(&mut journal.store.file)?,
            before
        );
        assert_eq!(authorization.reads, if source { (1, 0) } else { (1, 1) });
    }
    Ok(())
}

#[test]
fn changed_or_withdrawn_permission_consumes_live_permit_without_fitting() -> TestResult {
    for (source, revision) in [(true, 0), (false, 0), (true, 2), (false, 2)] {
        let temp = Temp::new()?;
        let (numerical, mut authorization) = numerical(&temp, "candidate")?;
        let mut learner = numerical.learner()?;
        let request = numerical.request(&learner)?;
        let mut journal = temp.open()?;
        let permit = journal.admit(
            &mut learner,
            &request,
            numerical.context(),
            &mut authorization,
        )?;
        // An independent fixture administrator changes its own durable policy;
        // this is not a caller-supplied allow/deny flag passed to the journal.
        temp.change_policy(source, revision)?;
        let expected = if revision != 0 {
            E::AuthorizationChanged
        } else if source {
            E::SourceUseDenied
        } else {
            E::ModelUpdateDenied
        };
        assert_eq!(permit.run(), Err(expected));
        assert_eq!(authorization.reads, if source { (2, 1) } else { (2, 2) });
        assert!(learner.attempt_receipt().is_none());
        let original = journal.readback(&request)?;
        assert!(matches!(
            original,
            CellHeadTrainingStatusV1::AdmittedUnknown(_)
        ));
        drop(journal);
        let mut cold = temp.open()?;
        assert_eq!(cold.readback(&request)?, original);
        assert!(matches!(
            cold.admit(
                &mut learner,
                &request,
                numerical.context(),
                &mut authorization
            ),
            Err(E::AttemptAlreadyAdmitted)
        ));
    }
    Ok(())
}

#[test]
fn request_budget_conflicts_are_rejected_before_original_owner_reads() -> TestResult {
    let temp = Temp::new()?;
    let (numerical, mut authorization) = numerical(&temp, "candidate")?;
    let mut learner = numerical.learner()?;
    let request = numerical.request(&learner)?;
    let mut bad = request.clone();
    bad.budget.maximum_steps -= 1;
    let mut journal = temp.open()?;
    assert!(matches!(
        journal.admit(&mut learner, &bad, numerical.context(), &mut authorization),
        Err(E::Learner(CellExecutionError::InvalidInput))
    ));
    assert_eq!(authorization.reads, (0, 0));
    assert!(learner.attempt_receipt().is_none());
    assert_eq!(journal.readback(&request)?, CellHeadTrainingStatusV1::Empty);
    let permit = journal.admit(
        &mut learner,
        &request,
        numerical.context(),
        &mut authorization,
    )?;
    drop(permit);
    assert!(temp.open().is_err());
    assert!(learner.attempt_receipt().is_none());
    Ok(())
}

#[test]
fn misbound_original_owner_readback_cannot_admit_rows_or_enter_fit() -> TestResult {
    struct Misbound(FixtureAuthority, usize);
    impl CellHeadTrainingAuthorizationOwnerV1 for Misbound {
        fn read_source_use(
            &mut self,
            usage: &CellHeadTrainingUseV1<'_>,
        ) -> Result<CellHeadTrainingAuthorizationReadbackV1, E> {
            let mut observed = self.0.read_source_use(usage)?;
            match self.1 {
                0 => observed.owner_id = crate::cell_test_support::id("other-owner"),
                1 => observed.authorization_id = crate::cell_test_support::id("other-permission"),
                2 => observed.current_frontier = crate::cell_test_support::d("other-frontier"),
                3 => observed.use_digest = crate::cell_test_support::d("other-request-and-rows"),
                _ => observed.revision = 0,
            }
            Ok(observed)
        }
        fn read_model_update(
            &mut self,
            usage: &CellHeadTrainingUseV1<'_>,
        ) -> Result<CellHeadTrainingAuthorizationReadbackV1, E> {
            self.0.read_model_update(usage)
        }
        fn with_model_update<T>(
            &mut self,
            usage: &CellHeadTrainingUseV1<'_>,
            consume: impl FnOnce(CellHeadTrainingAuthorizationReadbackV1) -> Result<T, E>,
        ) -> Result<T, E> {
            self.0.with_model_update(usage, consume)
        }
    }
    for field in 0..5 {
        let temp = Temp::new()?;
        let (numerical, authority) = numerical(&temp, "candidate")?;
        let mut authority = Misbound(authority, field);
        let mut learner = numerical.learner()?;
        let request = numerical.request(&learner)?;
        let mut journal = temp.open()?;
        assert!(matches!(
            journal.admit(&mut learner, &request, numerical.context(), &mut authority),
            Err(E::AuthorizationChanged)
        ));
        assert!(learner.attempt_receipt().is_none());
        assert_eq!(journal.readback(&request)?, CellHeadTrainingStatusV1::Empty);
        assert_eq!(authority.0.reads, (1, 0));
    }
    Ok(())
}

struct LostAck {
    inner: FileAnchorWitnessStore,
    sequence: u64,
    fired: bool,
}
impl AnchorWitnessStore for LostAck {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        self.inner.current()
    }
    fn compare_and_swap(
        &mut self,
        expected: Option<JournalAnchor>,
        next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        self.inner.compare_and_swap(expected, next)?;
        if next.sequence == self.sequence && !self.fired {
            self.fired = true;
            return Err(WitnessStoreError::Indeterminate);
        }
        Ok(())
    }
}

#[test]
fn lost_ack_reads_original_admission_or_result_without_reissuing_a_permit() -> TestResult {
    for sequence in [1, 2] {
        let temp = Temp::new()?;
        let (numerical, mut authorization) = numerical(&temp, "candidate")?;
        let mut learner = numerical.learner()?;
        let request = numerical.request(&learner)?;
        let witness = LostAck {
            inner: temp.witness()?,
            sequence,
            fired: false,
        };
        let mut journal =
            CellHeadTrainingJournalV1::open(temp.file("training")?, witness, owners())?;
        let result = match journal.admit(
            &mut learner,
            &request,
            numerical.context(),
            &mut authorization,
        ) {
            Ok(permit) => permit.run().map(|_| ()),
            Err(error) => Err(error),
        };
        assert_eq!(result, Err(E::CommitUncertain));
        assert_eq!(journal.readback(&request), Err(E::CommitUncertain));
        let original = learner.attempt_receipt().cloned();
        journal.recover()?;
        let expected = journal.readback(&request)?;
        match &expected {
            CellHeadTrainingStatusV1::AdmittedUnknown(_) => {
                assert_eq!(sequence, 1);
                assert!(original.is_none());
            }
            CellHeadTrainingStatusV1::Completed { completion, .. } => {
                assert_eq!(sequence, 2);
                assert_eq!(Some(&completion.attempt), original.as_ref());
            }
            _ => return Err("lost original admission".into()),
        }
        drop(journal);
        assert_eq!(temp.open()?.readback(&request)?, expected);
        assert_eq!(learner.attempt_receipt(), original.as_ref());
        assert_eq!(
            authorization.reads,
            if sequence == 1 { (1, 1) } else { (2, 2) }
        );
    }
    Ok(())
}

#[test]
fn acknowledged_completion_cannot_be_rolled_back_or_hidden_by_a_partial_tail() -> TestResult {
    let temp = Temp::new()?;
    let (numerical, mut authorization) = numerical(&temp, "candidate")?;
    let mut learner = numerical.learner()?;
    let request = numerical.request(&learner)?;
    let mut journal = temp.open()?;
    let permit = journal.admit(
        &mut learner,
        &request,
        numerical.context(),
        &mut authorization,
    )?;
    let completion = permit.run()?;
    let complete_bytes = crate::journal_lock::snapshot_bytes(&mut journal.store.file)?;
    let first_size = u32::from_be_bytes(complete_bytes[40..44].try_into()?) as usize;
    let first_end = 40 + 4 + first_size + 32;
    drop(journal);
    let mut tail = complete_bytes.clone();
    tail.extend_from_slice(&[0, 0]);
    temp.write("training", &tail)?;
    let mut recovered = temp.open()?;
    assert!(
        matches!(recovered.readback(&request)?, CellHeadTrainingStatusV1::Completed { completion: c, .. } if *c == completion)
    );
    assert_eq!(
        crate::journal_lock::snapshot_bytes(&mut recovered.store.file)?,
        complete_bytes
    );
    drop(recovered);
    let mut rolled_back = complete_bytes[..first_end].to_vec();
    rolled_back.extend_from_slice(&[0, 0]);
    temp.write("training", &rolled_back)?;
    assert!(matches!(
        CellHeadTrainingJournalV1::open(temp.file("training")?, temp.witness()?, owners()),
        Err(E::AcknowledgedHistoryMissing)
    ));
    assert_eq!(fs::read(temp.0.join("training"))?, rolled_back);
    Ok(())
}

#[path = "cell_head_training_compatibility_tests.rs"]
mod compatibility;
