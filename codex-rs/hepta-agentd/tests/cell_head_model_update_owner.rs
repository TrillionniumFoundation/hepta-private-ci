//! Actual kernel.authority files and original Neuron fit/persistence boundaries.
//! Source consent/labels and the protected-clock/frontier dependencies are
//! explicitly authored test fixtures; this does not assert production rollout.
#![cfg(unix)]

use codex_hepta_agentd::cell_head_model_update_binding_v1;
use codex_hepta_contracts::authority_lease::AuthorityLeaseRegistry;
use codex_hepta_neuron::budgeted_cell_head_training::CellHeadTrainingJournalV1;
use codex_hepta_neuron::budgeted_cell_head_training::CellHeadTrainingStatusV1;
use codex_hepta_neuron::*;
use codex_hepta_types::AuthorityPosture;
use pretty_assertions::assert_eq;
use std::fs;
use std::process::Command;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

#[path = "support/cell_head_model_update.rs"]
mod support;
use support::*;

#[test]
fn cold_authority_executes_original_fit_despite_unrelated_lease_append() -> TestResult {
    let root = tempfile::tempdir()?;
    let (clock, frontier, original) = authority(root.path())?;
    let numerical = Numerical::new(Q / 7)?;
    let mut learner = numerical.learner()?;
    let request = numerical.request(&learner)?;
    let mut journal = open_journal(root.path())?;
    let preview = journal.preview(&learner, &request, numerical.context())?;
    let original_lease = lease(cell_head_model_update_binding_v1(&preview)?);
    original.put_lease(original_lease.clone(), /*expected_revision*/ 0)?;
    drop(original);
    let owner = registry(root.path(), clock, frontier)?;
    assert_eq!(
        owner.read_lease(LEASE)?.ok_or("missing cold lease")?.lease,
        original_lease
    );
    let mut authorization = authorization(&owner, &preview)?;
    let permit = journal.admit(
        &mut learner,
        &request,
        numerical.context(),
        &mut authorization,
    )?;
    let mut unrelated = original_lease;
    unrelated.lease_id = "unrelated-new-grant".to_owned();
    unrelated.binding.payload_sha256 = d("other-bounded-operation").into_array();
    owner.put_lease(unrelated, /*expected_revision*/ 0)?;
    let completed = permit.run()?;
    assert_eq!(authorization.entries, 1);
    assert_eq!(learner.attempt_receipt(), Some(&completed.attempt));
    assert!(completed.attempt.fit_attempted);
    assert!(matches!(
        completed.attempt.result,
        Ok(CellUpdateOutcomeV1::Candidate(_))
    ));
    assert_eq!(completed.attempt.authority, AuthorityPosture::DENY_ALL);
    let expected = journal.readback(&request)?;
    let bytes = completed
        .artifact
        .ok_or("missing ordinary artifact")?
        .to_bytes()?;
    drop(journal);
    let CellHeadTrainingStatusV1::Completed { completion, .. } =
        open_journal(root.path())?.readback(&request)?
    else {
        return Err("missing cold original result".into());
    };
    assert_eq!(
        completion
            .artifact
            .as_ref()
            .ok_or("missing cold artifact")?
            .to_bytes()?,
        bytes
    );
    assert_eq!(open_journal(root.path())?.readback(&request)?, expected);
    Ok(())
}

#[derive(Clone, Copy)]
enum Change {
    Expired,
    FinalEntryExpired,
    NotYetValid,
    Revoked,
    Replaced,
    EpochReissued,
}

struct RevokeDuringCompletion<'a> {
    inner: FileAnchorWitnessStore,
    owner: &'a AuthorityLeaseRegistry,
    active: Arc<AtomicBool>,
}
impl AnchorWitnessStore for RevokeDuringCompletion<'_> {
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
            // The real ConsumerEntry mutex has been released. Revocation after
            // entry must not erase the numerical attempt or block its record.
            self.owner
                .revoke(
                    LEASE,
                    /*expected_revision*/ 1,
                    d("revoke-after-fit-entry").into_array(),
                )
                .map_err(|_| WitnessStoreError::Unavailable)?;
        }
        self.inner.compare_and_swap(expected, next)
    }
}

#[test]
fn completion_is_persisted_inside_real_consumer_even_after_later_revocation() -> TestResult {
    let root = tempfile::tempdir()?;
    let (_clock, _frontier, owner) = authority(root.path())?;
    let active = Arc::new(AtomicBool::new(false));
    let witness = RevokeDuringCompletion {
        inner: witness(root.path())?,
        owner: &owner,
        active: active.clone(),
    };
    let mut journal =
        CellHeadTrainingJournalV1::open(file(root.path(), "attempt")?, witness, owners())?;
    let numerical = Numerical::new(Q / 7)?;
    let mut learner = numerical.learner()?;
    let request = numerical.request(&learner)?;
    let preview = journal.preview(&learner, &request, numerical.context())?;
    owner.put_lease(
        lease(cell_head_model_update_binding_v1(&preview)?),
        /*expected_revision*/ 0,
    )?;
    let mut authorization = authorization(&owner, &preview)?;
    authorization.active = active.clone();
    let completion = journal
        .admit(
            &mut learner,
            &request,
            numerical.context(),
            &mut authorization,
        )?
        .run()?;
    assert!(completion.attempt.fit_attempted);
    assert_eq!(learner.attempt_receipt(), Some(&completion.attempt));
    assert!(!active.load(Ordering::SeqCst));
    assert!(owner.read_revocation(LEASE)?.is_some());
    let original = journal.readback(&request)?;
    drop(journal);
    assert_eq!(open_journal(root.path())?.readback(&request)?, original);
    Ok(())
}

#[test]
fn current_model_authority_changes_refuse_numeric_entry_and_completion() -> TestResult {
    for change in [
        Change::Expired,
        Change::FinalEntryExpired,
        Change::NotYetValid,
        Change::Revoked,
        Change::Replaced,
        Change::EpochReissued,
    ] {
        let root = tempfile::tempdir()?;
        let (clock, _frontier, owner) = authority(root.path())?;
        let numerical = Numerical::new(Q / 7)?;
        let mut learner = numerical.learner()?;
        let request = numerical.request(&learner)?;
        let mut journal = open_journal(root.path())?;
        let preview = journal.preview(&learner, &request, numerical.context())?;
        let original_lease = lease(cell_head_model_update_binding_v1(&preview)?);
        owner.put_lease(original_lease.clone(), /*expected_revision*/ 0)?;
        let mut authorization = authorization(&owner, &preview)?;
        let permit = journal.admit(
            &mut learner,
            &request,
            numerical.context(),
            &mut authorization,
        )?;
        let before = fs::read(root.path().join("attempt"))?;
        let (expected_error, expected_entries) = match change {
            Change::Expired => {
                clock.now.store(4_000, Ordering::SeqCst);
                (E::ModelUpdateDenied, 0)
            }
            Change::FinalEntryExpired => {
                let next = clock.reads.load(Ordering::SeqCst) + 2;
                clock.expire_at_read.store(next, Ordering::SeqCst);
                (E::ModelUpdateDenied, 0)
            }
            Change::NotYetValid => {
                clock.now.store(999, Ordering::SeqCst);
                (E::ModelUpdateDenied, 0)
            }
            Change::Revoked => {
                owner.revoke(
                    LEASE,
                    /*expected_revision*/ 1,
                    d("explicit-revoke").into_array(),
                )?;
                (E::ModelUpdateDenied, 0)
            }
            Change::Replaced => {
                let mut replacement = original_lease;
                replacement.revision = 2;
                owner.put_lease(replacement, /*expected_revision*/ 1)?;
                (E::ModelUpdateDenied, 0)
            }
            Change::EpochReissued => {
                owner.advance_epoch(
                    owner.frontier()?.store_revision,
                    /*new_authority_epoch*/ 8,
                )?;
                let mut fresh_epoch = original_lease;
                fresh_epoch.authority_epoch = 8;
                owner.put_lease(fresh_epoch, /*expected_revision*/ 0)?;
                // New authority is not the original admission's lease. Its
                // callback enters, but the journal refuses before any fitting.
                (E::AuthorizationChanged, 1)
            }
        };
        assert_eq!(permit.run(), Err(expected_error));
        assert_eq!(authorization.entries, expected_entries);
        assert!(learner.attempt_receipt().is_none());
        assert!(learner.candidate_artifact().is_none());
        assert_eq!(fs::read(root.path().join("attempt"))?, before);
        let state = journal.readback(&request)?;
        assert!(matches!(
            state,
            CellHeadTrainingStatusV1::AdmittedUnknown(_)
        ));
        drop(journal);
        assert_eq!(open_journal(root.path())?.readback(&request)?, state);
    }
    Ok(())
}

#[test]
fn fabricated_public_admission_readback_cannot_substitute_for_owner_token() -> TestResult {
    let root = tempfile::tempdir()?;
    let (_clock, _frontier, owner) = authority(root.path())?;
    let numerical = Numerical::new(Q / 7)?;
    let mut learner = numerical.learner()?;
    let request = numerical.request(&learner)?;
    let mut journal = open_journal(root.path())?;
    let preview = journal.preview(&learner, &request, numerical.context())?;
    let mut authorization = authorization(&owner, &preview)?;
    authorization.observation = ModelObservation::Forged;
    // No administrator has issued any lease, despite this plausible public data.
    let permit = journal.admit(
        &mut learner,
        &request,
        numerical.context(),
        &mut authorization,
    )?;
    assert_eq!(permit.run(), Err(E::ModelUpdateDenied));
    assert_eq!(authorization.entries, 0);
    assert!(learner.attempt_receipt().is_none());
    assert!(matches!(
        journal.readback(&request)?,
        CellHeadTrainingStatusV1::AdmittedUnknown(_)
    ));
    Ok(())
}

#[test]
fn exact_parent_and_complete_budget_are_bound_before_admission() -> TestResult {
    for change_parent in [true, false] {
        let root = tempfile::tempdir()?;
        let (_clock, _frontier, owner) = authority(root.path())?;
        let original = Numerical::new(Q / 7)?;
        let original_learner = original.learner()?;
        let original_request = original.request(&original_learner)?;
        let mut journal = open_journal(root.path())?;
        let original_preview =
            journal.preview(&original_learner, &original_request, original.context())?;
        let original_binding = cell_head_model_update_binding_v1(&original_preview)?;
        owner.put_lease(
            lease(original_binding.clone()),
            /*expected_revision*/ 0,
        )?;
        let changed = Numerical::new(if change_parent { Q / 5 } else { Q / 7 })?;
        let mut learner = changed.learner()?;
        let mut request = changed.request(&learner)?;
        if !change_parent {
            request.budget.maximum_elapsed_micros += 1;
        }
        let changed_preview = journal.preview(&learner, &request, changed.context())?;
        let changed_binding = cell_head_model_update_binding_v1(&changed_preview)?;
        assert_ne!(changed_binding, original_binding);
        assert_ne!(
            changed_binding.payload_sha256,
            original_binding.payload_sha256
        );
        let mut authorization = authorization(&owner, &changed_preview)?;
        assert!(matches!(
            journal.admit(
                &mut learner,
                &request,
                changed.context(),
                &mut authorization
            ),
            Err(E::ModelUpdateDenied)
        ));
        assert_eq!(journal.readback(&request)?, CellHeadTrainingStatusV1::Empty);
        assert!(learner.attempt_receipt().is_none());
        assert_eq!(authorization.entries, 0);
    }
    Ok(())
}

#[derive(Clone, Copy)]
enum OwnerBudgetChange {
    Observation,
    Frame,
}

#[test]
fn independently_budgeted_material_cannot_reuse_another_preview_lease() -> TestResult {
    for change in [OwnerBudgetChange::Observation, OwnerBudgetChange::Frame] {
        let root = tempfile::tempdir()?;
        let (_clock, _frontier, owner) = authority(root.path())?;
        let numerical = Numerical::new(Q / 7)?;
        let mut learner = numerical.learner()?;
        let request = numerical.request(&learner)?;
        let mut original = open_journal(root.path())?;
        let preview = original.preview(&learner, &request, numerical.context())?;
        let original_binding = cell_head_model_update_binding_v1(&preview)?;
        owner.put_lease(
            lease(original_binding.clone()),
            /*expected_revision*/ 0,
        )?;

        // Deliberately model a caller trying to use a different owner envelope.
        // A second file is not a permitted ownership transfer of the attempt.
        // Even before routing uniqueness is considered, the model lease refuses.
        let alternative = root.path().join("misbound-owner-envelope");
        fs::create_dir(&alternative)?;
        let mut altered = owners();
        match change {
            OwnerBudgetChange::Observation => altered.budget.maximum_observation_bytes -= 1,
            OwnerBudgetChange::Frame => altered.budget.maximum_frame_payload_bytes -= 1,
        }
        let mut changed = CellHeadTrainingJournalV1::open(
            file(&alternative, "attempt")?,
            witness(&alternative)?,
            altered,
        )?;
        let changed_preview = changed.preview(&learner, &request, numerical.context())?;
        let changed_binding = cell_head_model_update_binding_v1(&changed_preview)?;
        assert_ne!(changed_binding.scope_sha256, original_binding.scope_sha256);
        assert_ne!(
            changed_binding.payload_sha256,
            original_binding.payload_sha256
        );
        let mut authorization = authorization(&owner, &changed_preview)?;
        assert!(matches!(
            changed.admit(
                &mut learner,
                &request,
                numerical.context(),
                &mut authorization
            ),
            Err(E::ModelUpdateDenied)
        ));
        assert_eq!(authorization.entries, 0);
        assert!(learner.attempt_receipt().is_none());
        assert_eq!(changed.readback(&request)?, CellHeadTrainingStatusV1::Empty);
        assert_eq!(
            original.readback(&request)?,
            CellHeadTrainingStatusV1::Empty
        );
    }
    Ok(())
}

#[test]
fn old_unbudgeted_or_other_operation_lease_never_authorizes_budgeted_training() -> TestResult {
    for operation in ["cell.head.fit.action-only.v1", "provider.read"] {
        let root = tempfile::tempdir()?;
        let (_clock, _frontier, owner) = authority(root.path())?;
        let numerical = Numerical::new(Q / 7)?;
        let mut learner = numerical.learner()?;
        let request = numerical.request(&learner)?;
        let mut journal = open_journal(root.path())?;
        let preview = journal.preview(&learner, &request, numerical.context())?;
        let mut wrong_operation = cell_head_model_update_binding_v1(&preview)?;
        wrong_operation.operation_class = operation.to_owned();
        owner.put_lease(lease(wrong_operation), /*expected_revision*/ 0)?;
        let mut authorization = authorization(&owner, &preview)?;
        assert!(matches!(
            journal.admit(
                &mut learner,
                &request,
                numerical.context(),
                &mut authorization
            ),
            Err(E::ModelUpdateDenied)
        ));
        assert_eq!(authorization.entries, 0);
        assert!(learner.attempt_receipt().is_none());
        assert_eq!(journal.readback(&request)?, CellHeadTrainingStatusV1::Empty);
    }
    Ok(())
}

const CRASH_ROOT: &str = "HEPTA_MODEL_LEASE_CRASH_ROOT";
const CRASH_PHASE: &str = "HEPTA_MODEL_LEASE_CRASH_PHASE";
struct CrashWitness(FileAnchorWitnessStore);
impl AnchorWitnessStore for CrashWitness {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        self.0.current()
    }
    fn compare_and_swap(
        &mut self,
        expected: Option<JournalAnchor>,
        next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        if next.sequence == 2 {
            std::process::exit(42);
        }
        self.0.compare_and_swap(expected, next)
    }
}

#[test]
fn model_update_lease_crash_child() -> TestResult {
    let Some(root) = std::env::var_os(CRASH_ROOT) else {
        return Ok(());
    };
    let root = std::path::PathBuf::from(root);
    let phase = std::env::var(CRASH_PHASE)?;
    let (_clock, _frontier, owner) = authority(&root)?;
    let numerical = Numerical::new(Q / 7)?;
    let mut learner = numerical.learner()?;
    let request = numerical.request(&learner)?;
    let mut journal = CellHeadTrainingJournalV1::open(
        file(&root, "attempt")?,
        CrashWitness(witness(&root)?),
        owners(),
    )?;
    let preview = journal.preview(&learner, &request, numerical.context())?;
    owner.put_lease(
        lease(cell_head_model_update_binding_v1(&preview)?),
        /*expected_revision*/ 0,
    )?;
    let mut authorization = authorization(&owner, &preview)?;
    match phase.as_str() {
        "consumer-entry" => authorization.entry_action = EntryAction::ExitProcess,
        "completion-before-witness" => {}
        _ => return Err("unknown model lease crash phase".into()),
    }
    journal
        .admit(
            &mut learner,
            &request,
            numerical.context(),
            &mut authorization,
        )?
        .run()?;
    Err("child did not reach actual crash boundary".into())
}

#[test]
fn actual_process_exit_inside_lease_consumer_preserves_unknown_or_original_result() -> TestResult {
    for phase in ["consumer-entry", "completion-before-witness"] {
        let root = tempfile::tempdir()?;
        let child = Command::new(std::env::current_exe()?)
            .args(["--exact", "model_update_lease_crash_child", "--nocapture"])
            .env(CRASH_ROOT, root.path())
            .env(CRASH_PHASE, phase)
            .output()?;
        assert_eq!(
            child.status.code(),
            Some(42),
            "{}",
            String::from_utf8_lossy(&child.stderr)
        );
        let before = fs::read(root.path().join("attempt"))?;
        let numerical = Numerical::new(Q / 7)?;
        let learner = numerical.learner()?;
        let request = numerical.request(&learner)?;
        // Cold recovery consults only original training bytes and witness. It
        // never opens the model authority or reconstructs its consumed token.
        let mut cold = open_journal(root.path())?;
        let state = cold.readback(&request)?;
        match &state {
            CellHeadTrainingStatusV1::AdmittedUnknown(_) if phase == "consumer-entry" => {}
            CellHeadTrainingStatusV1::Completed { completion, .. }
                if phase == "completion-before-witness" =>
            {
                assert!(completion.attempt.fit_attempted);
                assert_eq!(completion.attempt.authority, AuthorityPosture::DENY_ALL);
                let artifact = completion
                    .artifact
                    .as_ref()
                    .ok_or("missing original fitted artifact")?;
                assert_eq!(
                    CellHeadArtifactV1::from_bytes(&artifact.to_bytes()?)?,
                    *artifact
                );
            }
            _ => return Err("wrong actual crash outcome".into()),
        }
        assert_eq!(
            cold.preview(&learner, &request, numerical.context()),
            Err(E::AttemptAlreadyAdmitted)
        );
        assert_eq!(cold.readback(&request)?, state);
        assert_eq!(fs::read(root.path().join("attempt"))?, before);
        assert!(learner.attempt_receipt().is_none());
    }
    Ok(())
}
