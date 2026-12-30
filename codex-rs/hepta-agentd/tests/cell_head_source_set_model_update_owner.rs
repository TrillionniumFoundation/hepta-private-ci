//! Actual strict Neuron fit/persistence inside the real model authority consumer.
//! Source consent, clock and frontier remain authored fixtures.
#![cfg(unix)]

use codex_hepta_agentd::cell_head_source_set_model_update_binding_v1;
use codex_hepta_contracts::authority_lease::AuthorityLeaseRegistry;
use codex_hepta_neuron::*;
use codex_hepta_types::AuthorityPosture;
use pretty_assertions::assert_eq;
use std::fs;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

#[path = "support/cell_head_source_set_model_update.rs"]
mod support;
use support::*;

#[path = "support/cell_head_source_set_model_update_authorization.rs"]
mod authorization_support;
use authorization_support::authorization;

#[test]
fn strict_fit_uses_cold_model_owner_and_preserves_exact_completed_artifact() -> TestResult {
    let root = tempfile::tempdir()?;
    let (clock, frontier, original) = authority(root.path())?;
    let n = Numerical::new(Q / 7)?;
    let sources = Sources::new(&n)?;
    let owners = sources.owners(&n);
    let mut learner = sources.learner(&n)?;
    let request = n.request(&learner)?;
    let mut journal = open_journal(root.path(), owners.clone())?;
    let preview = journal.preview(&learner, &request, &n.binding)?;
    let original_lease = lease(cell_head_source_set_model_update_binding_v1(&preview)?);
    original.put_lease(original_lease.clone(), /*expected_revision*/ 0)?;
    drop(original);
    let owner = registry(root.path(), clock, frontier)?;
    assert_eq!(
        owner.read_lease(LEASE)?.ok_or("missing cold lease")?.lease,
        original_lease
    );
    let mut authorization = authorization(&owner, &preview)?;
    let permit = journal.admit(&mut learner, &request, &n.binding, &mut authorization)?;
    let mut unrelated = original_lease;
    unrelated.lease_id = "unrelated-authorized-operation".to_owned();
    unrelated.binding.payload_sha256 = d("another-operation").into_array();
    owner.put_lease(unrelated, /*expected_revision*/ 0)?;
    let completion = permit.run()?;
    assert_eq!(authorization.source_reads, vec![2; 3]);
    assert_eq!(authorization.entries, 1);
    assert_eq!(learner.attempt_receipt(), Some(&completion.attempt));
    assert!(matches!(
        completion.attempt.result,
        Ok(CellUpdateOutcomeV1::Candidate(_))
    ));
    assert_eq!(completion.attempt.authority, AuthorityPosture::DENY_ALL);
    let expected = journal.readback(&request)?;
    let bytes = completion
        .artifact
        .as_ref()
        .ok_or("missing actual strict artifact")?
        .to_bytes()?;
    drop(journal);
    let mut cold = open_journal(root.path(), owners)?;
    assert_eq!(cold.readback(&request)?, expected);
    let CellHeadSourceSetTrainingStatusV1::Completed { completion, .. } =
        cold.readback(&request)?
    else {
        return Err("missing cold strict completion".into());
    };
    assert_eq!(
        completion
            .artifact
            .as_ref()
            .ok_or("missing cold artifact")?
            .to_bytes()?,
        bytes
    );
    let mut fresh = sources.learner(&n)?;
    assert!(matches!(
        cold.admit(&mut fresh, &request, &n.binding, &mut authorization),
        Err(E::AttemptAlreadyAdmitted)
    ));
    assert!(fresh.attempt_receipt().is_none());
    assert_eq!(authorization.entries, 1);
    Ok(())
}

#[derive(Clone, Copy)]
enum AuthorityChange {
    Expired,
    FinalEntryExpired,
    Revoked,
    Replaced,
    EpochReissued,
}

#[test]
fn changed_model_authority_never_fits_and_cold_unknown_never_remints() -> TestResult {
    for change in [
        AuthorityChange::Expired,
        AuthorityChange::FinalEntryExpired,
        AuthorityChange::Revoked,
        AuthorityChange::Replaced,
        AuthorityChange::EpochReissued,
    ] {
        let root = tempfile::tempdir()?;
        let (clock, _frontier, owner) = authority(root.path())?;
        let n = Numerical::new(Q / 7)?;
        let sources = Sources::new(&n)?;
        let owners = sources.owners(&n);
        let mut learner = sources.learner(&n)?;
        let request = n.request(&learner)?;
        let mut journal = open_journal(root.path(), owners.clone())?;
        let preview = journal.preview(&learner, &request, &n.binding)?;
        let original_lease = lease(cell_head_source_set_model_update_binding_v1(&preview)?);
        owner.put_lease(original_lease.clone(), /*expected_revision*/ 0)?;
        let mut authorization = authorization(&owner, &preview)?;
        let permit = journal.admit(&mut learner, &request, &n.binding, &mut authorization)?;
        let before = fs::read(root.path().join("strict-attempt"))?;
        let (error, entries) = match change {
            AuthorityChange::Expired => {
                clock.now.store(4_000, Ordering::SeqCst);
                (E::ModelUpdateDenied, 0)
            }
            AuthorityChange::FinalEntryExpired => {
                clock
                    .expire_at_read
                    .store(clock.reads.load(Ordering::SeqCst) + 2, Ordering::SeqCst);
                (E::ModelUpdateDenied, 0)
            }
            AuthorityChange::Revoked => {
                owner.revoke(
                    LEASE,
                    /*expected_revision*/ 1,
                    d("actual-revocation").into_array(),
                )?;
                (E::ModelUpdateDenied, 0)
            }
            AuthorityChange::Replaced => {
                let mut replacement = original_lease;
                replacement.revision = 2;
                owner.put_lease(replacement, /*expected_revision*/ 1)?;
                (E::ModelUpdateDenied, 0)
            }
            AuthorityChange::EpochReissued => {
                owner.advance_epoch(
                    owner.frontier()?.store_revision,
                    /*new_authority_epoch*/ 8,
                )?;
                let mut reissued = original_lease;
                reissued.authority_epoch = 8;
                owner.put_lease(reissued, /*expected_revision*/ 0)?;
                // The new valid token may enter ConsumerEntry. The original
                // journal compares full observations and refuses BEFORE fit.
                (E::AuthorizationChanged, 1)
            }
        };
        assert_eq!(permit.run(), Err(error));
        assert_eq!(authorization.entries, entries);
        assert_eq!(authorization.source_reads, vec![2; 3]);
        assert!(learner.attempt_receipt().is_none());
        assert!(learner.candidate_artifact().is_none());
        assert_eq!(fs::read(root.path().join("strict-attempt"))?, before);
        let status = journal.readback(&request)?;
        assert!(matches!(
            status,
            CellHeadSourceSetTrainingStatusV1::AdmittedUnknown(_)
        ));
        drop(journal);
        let mut cold = open_journal(root.path(), owners)?;
        assert_eq!(cold.readback(&request)?, status);
        let mut fresh = sources.learner(&n)?;
        assert!(matches!(
            cold.admit(&mut fresh, &request, &n.binding, &mut authorization),
            Err(E::AttemptAlreadyAdmitted)
        ));
        assert!(fresh.attempt_receipt().is_none());
        assert_eq!(authorization.entries, entries);
    }
    Ok(())
}

#[derive(Clone, Copy, Debug)]
enum InputChange {
    Parent,
    RowContent,
    FeatureContent,
    Label,
    TrainingMembership,
    RetentionMembership,
    GrantFrontier,
    GrantIdentity,
    GrantCover,
    MissingCoauthor,
    MaterialBudget,
    FrameBudget,
    DatasetBudget,
    StepsBudget,
    ElapsedBudget,
    WorkingBudget,
    SolverPayloadBudget,
    SolverWorkBudget,
    RetentionErrorBudget,
    RetentionOutputBudget,
    Ridge,
    ParameterDeltaBudget,
}

#[test]
fn full_material_grants_cover_parent_and_every_budget_refuse_the_previous_lease() -> TestResult {
    for change in [
        InputChange::Parent,
        InputChange::RowContent,
        InputChange::FeatureContent,
        InputChange::Label,
        InputChange::TrainingMembership,
        InputChange::RetentionMembership,
        InputChange::GrantFrontier,
        InputChange::GrantIdentity,
        InputChange::GrantCover,
        InputChange::MissingCoauthor,
        InputChange::MaterialBudget,
        InputChange::FrameBudget,
        InputChange::DatasetBudget,
        InputChange::StepsBudget,
        InputChange::ElapsedBudget,
        InputChange::WorkingBudget,
        InputChange::SolverPayloadBudget,
        InputChange::SolverWorkBudget,
        InputChange::RetentionErrorBudget,
        InputChange::RetentionOutputBudget,
        InputChange::Ridge,
        InputChange::ParameterDeltaBudget,
    ] {
        let root = tempfile::tempdir()?;
        let (_clock, _frontier, owner) = authority(root.path())?;
        let original = Numerical::new(Q / 7)?;
        let sources = Sources::new(&original)?;
        let learner = sources.learner(&original)?;
        let request = original.request(&learner)?;
        let mut journal = open_journal(root.path(), sources.owners(&original))?;
        let preview = journal.preview(&learner, &request, &original.binding)?;
        let binding = cell_head_source_set_model_update_binding_v1(&preview)?;
        owner.put_lease(lease(binding.clone()), /*expected_revision*/ 0)?;
        let mut changed = Numerical::new_with_first_input(
            if matches!(change, InputChange::Parent) {
                Q / 5
            } else {
                Q / 7
            },
            if matches!(change, InputChange::FeatureContent) {
                9 * Q / 8
            } else {
                Q
            },
        )?;
        match change {
            InputChange::RowContent => {
                changed.data.training[0].source_digest = d("changed-original-row-content")
            }
            InputChange::Label => changed.data.training[0].targets_q24 = vec![0, Q],
            InputChange::TrainingMembership => changed.data.training.swap(0, 2),
            InputChange::RetentionMembership => changed.data.retention.swap(0, 1),
            InputChange::SolverPayloadBudget => {
                changed.plan.ridge.maximum_solver_payload_bytes += 1
            }
            InputChange::SolverWorkBudget => changed.plan.ridge.maximum_solver_multiply_adds += 1,
            InputChange::RetentionErrorBudget => {
                changed.plan.maximum_retention_error_increase_q48 += 1
            }
            InputChange::RetentionOutputBudget => {
                changed.plan.maximum_retention_output_delta_q24 += 1
            }
            InputChange::Ridge => changed.plan.ridge.ridge += 1.0,
            InputChange::ParameterDeltaBudget => {
                changed.plan.ridge.maximum_parameter_delta_q24 += 1
            }
            InputChange::Parent
            | InputChange::FeatureContent
            | InputChange::GrantFrontier
            | InputChange::GrantIdentity
            | InputChange::GrantCover
            | InputChange::MissingCoauthor
            | InputChange::MaterialBudget
            | InputChange::FrameBudget
            | InputChange::DatasetBudget
            | InputChange::StepsBudget
            | InputChange::ElapsedBudget
            | InputChange::WorkingBudget => {}
        }
        let sources = Sources::new(&changed)?;
        let mut learner = sources.learner(&changed)?;
        let mut request = changed.request(&learner)?;
        let mut owners = sources.owners(&changed);
        match change {
            InputChange::GrantFrontier => {
                owners.sources[1].frozen_frontier = d("another-frozen-slice")
            }
            InputChange::GrantIdentity => {
                owners.sources[1].authorization_id = id("another-original-grant")
            }
            InputChange::GrantCover => {
                owners.sources[0].rows.remove(0);
            }
            InputChange::MissingCoauthor => {
                owners.sources.pop();
            }
            InputChange::MaterialBudget => owners.budget.maximum_material_bytes -= 1,
            InputChange::FrameBudget => owners.budget.maximum_frame_payload_bytes -= 1,
            InputChange::DatasetBudget => request.budget.maximum_dataset_bytes += 1,
            InputChange::StepsBudget => request.budget.maximum_steps += 1,
            InputChange::ElapsedBudget => request.budget.maximum_elapsed_micros += 1,
            InputChange::WorkingBudget => request.budget.maximum_working_bytes += 1,
            InputChange::Parent
            | InputChange::RowContent
            | InputChange::FeatureContent
            | InputChange::Label
            | InputChange::TrainingMembership
            | InputChange::RetentionMembership
            | InputChange::SolverPayloadBudget
            | InputChange::SolverWorkBudget
            | InputChange::RetentionErrorBudget
            | InputChange::RetentionOutputBudget
            | InputChange::Ridge
            | InputChange::ParameterDeltaBudget => {}
        }
        // Deliberately simulate a misrouted new owner envelope, not a permitted
        // ownership transfer or a legitimate retry of an UNKNOWN original use.
        let alternate = root.path().join("misbound-owner-envelope");
        fs::create_dir(&alternate)?;
        let mut other = open_journal(&alternate, owners)?;
        let other_preview = other.preview(&learner, &request, &changed.binding)?;
        let other_binding = cell_head_source_set_model_update_binding_v1(&other_preview)?;
        assert_ne!(
            other_binding.scope_sha256, binding.scope_sha256,
            "{change:?}"
        );
        assert_ne!(
            other_binding.payload_sha256, binding.payload_sha256,
            "{change:?}"
        );
        // Give the modified data its own explicit fixture source permission so
        // refusal here is attributable to the old MODEL lease, not source denial.
        let mut authorization = authorization(&owner, &other_preview)?;
        assert!(
            matches!(
                other.admit(&mut learner, &request, &changed.binding, &mut authorization),
                Err(E::ModelUpdateDenied)
            ),
            "{change:?}"
        );
        assert_eq!(
            other.readback(&request)?,
            CellHeadSourceSetTrainingStatusV1::Empty
        );
        assert_eq!(authorization.entries, 0);
        assert!(learner.attempt_receipt().is_none());
    }
    Ok(())
}

#[test]
fn raw_or_other_operation_and_forged_readback_cannot_authorize_strict_fit() -> TestResult {
    for operation in [
        "cell.head.fit.budgeted-raw.action-only.v1",
        "cell.head.fit.action-only.v1",
        "provider.read",
        "absent",
    ] {
        let root = tempfile::tempdir()?;
        let (_clock, _frontier, owner) = authority(root.path())?;
        let n = Numerical::new(Q / 7)?;
        let sources = Sources::new(&n)?;
        let mut learner = sources.learner(&n)?;
        let request = n.request(&learner)?;
        let mut journal = open_journal(root.path(), sources.owners(&n))?;
        let preview = journal.preview(&learner, &request, &n.binding)?;
        let mut authorization = authorization(&owner, &preview)?;
        if operation == "absent" {
            authorization.forged_model_observation = true;
            let permit = journal.admit(&mut learner, &request, &n.binding, &mut authorization)?;
            assert_eq!(permit.run(), Err(E::ModelUpdateDenied));
            assert!(matches!(
                journal.readback(&request)?,
                CellHeadSourceSetTrainingStatusV1::AdmittedUnknown(_)
            ));
        } else {
            let mut wrong = cell_head_source_set_model_update_binding_v1(&preview)?;
            wrong.operation_class = operation.to_owned();
            owner.put_lease(lease(wrong), /*expected_revision*/ 0)?;
            assert!(matches!(
                journal.admit(&mut learner, &request, &n.binding, &mut authorization),
                Err(E::ModelUpdateDenied)
            ));
            assert_eq!(
                journal.readback(&request)?,
                CellHeadSourceSetTrainingStatusV1::Empty
            );
        }
        assert_eq!(authorization.entries, 0);
        assert!(learner.attempt_receipt().is_none());
        assert!(learner.candidate_artifact().is_none());
    }
    Ok(())
}

struct RevokeAtCompletion<'a> {
    inner: FileAnchorWitnessStore,
    owner: &'a AuthorityLeaseRegistry,
    active: Arc<AtomicBool>,
}
impl AnchorWitnessStore for RevokeAtCompletion<'_> {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        self.inner.current()
    }
    fn compare_and_swap(
        &mut self,
        expected: Option<JournalAnchor>,
        next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        if next.sequence == 2 {
            if !self.active.load(Ordering::SeqCst) {
                return Err(WitnessStoreError::ContextMismatch);
            }
            self.owner
                .revoke(
                    LEASE,
                    /*expected_revision*/ 1,
                    d("revoked-after-real-entry").into_array(),
                )
                .map_err(|_| WitnessStoreError::Unavailable)?;
        }
        self.inner.compare_and_swap(expected, next)
    }
}

#[test]
fn strict_completion_is_inside_actual_consumer_and_survives_later_revocation() -> TestResult {
    let root = tempfile::tempdir()?;
    let (_clock, _frontier, owner) = authority(root.path())?;
    let n = Numerical::new(Q / 7)?;
    let sources = Sources::new(&n)?;
    let owners = sources.owners(&n);
    let mut learner = sources.learner(&n)?;
    let request = n.request(&learner)?;
    let active = Arc::new(AtomicBool::new(false));
    let bounded = RevokeAtCompletion {
        inner: witness(root.path())?,
        owner: &owner,
        active: active.clone(),
    };
    let mut journal = CellHeadSourceSetTrainingJournalV1::open(
        file(root.path(), "strict-attempt")?,
        bounded,
        owners.clone(),
    )?;
    let preview = journal.preview(&learner, &request, &n.binding)?;
    owner.put_lease(
        lease(cell_head_source_set_model_update_binding_v1(&preview)?),
        /*expected_revision*/ 0,
    )?;
    let mut authorization = authorization(&owner, &preview)?;
    authorization.active = active.clone();
    let completion = journal
        .admit(&mut learner, &request, &n.binding, &mut authorization)?
        .run()?;
    assert_eq!(learner.attempt_receipt(), Some(&completion.attempt));
    assert!(completion.attempt.fit_attempted);
    assert_eq!(authorization.entries, 1);
    assert!(!active.load(Ordering::SeqCst));
    assert!(owner.read_revocation(LEASE)?.is_some());
    let expected = journal.readback(&request)?;
    drop(journal);
    assert_eq!(
        open_journal(root.path(), owners)?.readback(&request)?,
        expected
    );
    Ok(())
}
