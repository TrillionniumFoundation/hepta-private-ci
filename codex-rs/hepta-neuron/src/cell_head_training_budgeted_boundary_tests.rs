use super::*;
use pretty_assertions::assert_eq;

#[test]
fn original_preview_matches_admission_without_writing_or_issuing_a_permit() -> TestResult {
    let temp = Temp::new()?;
    let (numerical, mut authorization) = numerical(&temp, "candidate")?;
    let mut learner = numerical.learner()?;
    let request = numerical.request(&learner)?;
    let mut journal = temp.open()?;
    let before = crate::journal_lock::snapshot_bytes(&mut journal.store.file)?;
    let preview = journal.preview(&learner, &request, numerical.context())?;
    assert_eq!(
        journal.preview(&learner, &request, numerical.context())?,
        preview
    );
    assert_eq!(preview.owners(), &owners());
    assert_eq!(preview.inputs().request, request);
    assert_eq!(preview.inputs().parent, numerical.parent);
    assert_eq!(authorization.reads, (0, 0));
    assert!(learner.attempt_receipt().is_none());
    assert_eq!(journal.readback(&request)?, CellHeadTrainingStatusV1::Empty);
    assert_eq!(
        crate::journal_lock::snapshot_bytes(&mut journal.store.file)?,
        before
    );
    let completion = journal
        .admit(
            &mut learner,
            &request,
            numerical.context(),
            &mut authorization,
        )?
        .run()?;
    let CellHeadTrainingStatusV1::Completed { admission, .. } = journal.readback(&request)? else {
        return Err("missing actual completion".into());
    };
    assert_eq!(admission.inputs, *preview.inputs());
    assert_eq!(admission.use_digest, preview.digest());
    assert_eq!(learner.attempt_receipt(), Some(&completion.attempt));
    assert_eq!(
        journal.preview(&learner, &request, numerical.context()),
        Err(E::AttemptAlreadyAdmitted)
    );
    Ok(())
}

#[derive(Clone, Copy)]
enum BoundaryFailure {
    Denied,
    Changed,
}

struct BoundaryAuthority {
    fixture: FixtureAuthority,
    failure: BoundaryFailure,
    entered: usize,
}

impl CellHeadTrainingAuthorizationOwnerV1 for BoundaryAuthority {
    fn read_source_use(
        &mut self,
        usage: &CellHeadTrainingUseV1<'_>,
    ) -> Result<CellHeadTrainingAuthorizationReadbackV1, E> {
        self.fixture.read_source_use(usage)
    }
    fn read_model_update(
        &mut self,
        usage: &CellHeadTrainingUseV1<'_>,
    ) -> Result<CellHeadTrainingAuthorizationReadbackV1, E> {
        self.fixture.read_model_update(usage)
    }
    fn with_model_update<T>(
        &mut self,
        usage: &CellHeadTrainingUseV1<'_>,
        consume: impl FnOnce(CellHeadTrainingAuthorizationReadbackV1) -> Result<T, E>,
    ) -> Result<T, E> {
        match self.failure {
            BoundaryFailure::Denied => Err(E::ModelUpdateDenied),
            BoundaryFailure::Changed => {
                let mut changed = self.fixture.read_model_update(usage)?;
                changed.authorization_digest = crate::cell_test_support::d("changed-actual-grant");
                self.entered += 1;
                consume(changed)
            }
        }
    }
}

#[test]
fn admission_readback_cannot_bypass_the_actual_model_consumer_boundary() -> TestResult {
    for failure in [BoundaryFailure::Denied, BoundaryFailure::Changed] {
        let temp = Temp::new()?;
        let (numerical, fixture) = numerical(&temp, "candidate")?;
        let mut authority = BoundaryAuthority {
            fixture,
            failure,
            entered: 0,
        };
        let mut learner = numerical.learner()?;
        let request = numerical.request(&learner)?;
        let mut journal = temp.open()?;
        let permit = journal.admit(&mut learner, &request, numerical.context(), &mut authority)?;
        let before = crate::journal_lock::snapshot_bytes(&mut permit.journal.store.file)?;
        let (error, entered, reads) = match failure {
            BoundaryFailure::Denied => (E::ModelUpdateDenied, 0, (2, 1)),
            BoundaryFailure::Changed => (E::AuthorizationChanged, 1, (2, 2)),
        };
        assert_eq!(permit.run(), Err(error));
        assert_eq!(authority.entered, entered);
        assert_eq!(authority.fixture.reads, reads);
        assert!(learner.attempt_receipt().is_none());
        assert!(learner.candidate_artifact().is_none());
        let state = journal.readback(&request)?;
        assert!(matches!(
            state,
            CellHeadTrainingStatusV1::AdmittedUnknown(_)
        ));
        assert_eq!(
            crate::journal_lock::snapshot_bytes(&mut journal.store.file)?,
            before
        );
        drop(journal);
        assert_eq!(temp.open()?.readback(&request)?, state);
    }
    Ok(())
}
