//! A visible ordinary deployment record is accepted only after real sync.
use super::*;
use pretty_assertions::assert_eq;
use std::cell::RefCell;

#[derive(Clone, Copy, Eq, PartialEq)]
pub(super) enum SyncStage {
    Record,
    Directory,
}

struct Failure {
    directory: PathBuf,
    stage: SyncStage,
    attempts: usize,
    successes_before_failure: usize,
}

thread_local! {
    static FAILURE: RefCell<Option<Failure>> = const { RefCell::new(None) };
}

struct FailureGuard;

impl FailureGuard {
    fn enter(directory: &Path, stage: SyncStage) -> Self {
        Self::enter_after(directory, stage, 0)
    }

    fn enter_after(directory: &Path, stage: SyncStage, successes_before_failure: usize) -> Self {
        FAILURE.with(|slot| {
            assert!(
                slot.borrow().is_none(),
                "one scoped sync failure per thread"
            );
            *slot.borrow_mut() = Some(Failure {
                directory: directory.to_owned(),
                stage,
                attempts: 0,
                successes_before_failure,
            });
        });
        Self
    }

    fn attempts(&self) -> usize {
        FAILURE.with(|slot| slot.borrow().as_ref().unwrap().attempts)
    }
}

impl Drop for FailureGuard {
    fn drop(&mut self) {
        FAILURE.with(|slot| *slot.borrow_mut() = None);
    }
}

pub(super) fn before_sync(directory: &Path, stage: SyncStage) -> io::Result<()> {
    FAILURE.with(|slot| {
        let mut failure = slot.borrow_mut();
        if let Some(failure) = failure.as_mut()
            && failure.directory == directory
            && failure.stage == stage
        {
            failure.attempts += 1;
            if failure.attempts > failure.successes_before_failure {
                return Err(io::Error::other(
                    "injected original deployment sync failure",
                ));
            }
        }
        Ok(())
    })
}

#[test]
fn visible_uncertain_publication_requires_independent_directory_confirmation() {
    let temporary = tempfile::tempdir().unwrap();
    let directory = temporary.path().join("external-frontier");
    let store = DeploymentFrontierStore::<u64>::create(&directory).unwrap();
    store.provision("owner", &1).unwrap();

    // The CAS first confirms its old record. Permit that real directory sync,
    // then fail the publication sync after rename and every readback sync.
    let failure = FailureGuard::enter_after(&directory, SyncStage::Directory, 1);
    assert_eq!(
        store.compare_and_set("owner", &1, &2),
        Err(AuthorityTrustError::Unavailable)
    );
    assert_eq!(failure.attempts(), 2);
    // The failed publication reached rename. These bytes are visibility
    // evidence only; inspecting them must not authorize the new frontier.
    let path = store.record_path("owner").unwrap();
    let published = std::fs::read(&path).unwrap();
    let record: Record<u64> = serde_json::from_slice(&published).unwrap();
    assert_eq!(record.frontier, 2);
    let reopened = DeploymentFrontierStore::<u64>::open(&directory).unwrap();
    assert_eq!(
        reopened.load("owner"),
        Err(AuthorityTrustError::Unavailable)
    );
    assert_eq!(failure.attempts(), 3);
    assert_eq!(std::fs::read(&path).unwrap(), published);

    drop(failure);
    // This fresh owner performs the actual file and directory sync. It keeps
    // the visible successor; no reset, replay or replacement owner is allowed.
    assert_eq!(reopened.load("owner"), Ok(2));
    assert_eq!(
        reopened.compare_and_set("owner", &1, &3),
        Err(AuthorityTrustError::Conflict)
    );
    assert_eq!(store.load("owner"), Ok(2));
    assert_eq!(std::fs::read(path).unwrap(), published);
}

#[test]
fn ordinary_read_refuses_each_failed_durability_barrier_without_mutating_record() {
    let temporary = tempfile::tempdir().unwrap();
    let directory = temporary.path().join("external-frontier");
    let store = DeploymentFrontierStore::<u64>::create(&directory).unwrap();
    store.provision("owner", &7).unwrap();
    let path = store.record_path("owner").unwrap();
    let original = std::fs::read(&path).unwrap();

    for stage in [SyncStage::Record, SyncStage::Directory] {
        let failure = FailureGuard::enter(&directory, stage);
        let reopened = DeploymentFrontierStore::<u64>::open(&directory).unwrap();
        assert_eq!(
            reopened.load("owner"),
            Err(AuthorityTrustError::Unavailable)
        );
        assert_eq!(failure.attempts(), 1);
        assert_eq!(std::fs::read(&path).unwrap(), original);
        drop(failure);
        assert_eq!(reopened.load("owner"), Ok(7));
    }
    assert_eq!(std::fs::read(path).unwrap(), original);
}
