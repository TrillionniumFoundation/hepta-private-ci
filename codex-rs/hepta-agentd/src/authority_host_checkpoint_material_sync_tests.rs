//! Scoped failure injection at the actual immutable record durability boundary.
//! Each test owns one exact candidate path; other records and parallel tests
//! retain the ordinary file and directory synchronization paths.

use super::*;
use std::collections::BTreeMap;
use std::path::Path;
use std::sync::LazyLock;
use std::sync::atomic::AtomicUsize;

#[derive(Clone, Copy, Eq, PartialEq)]
pub(in crate::authority_host_checkpoint) enum SyncStage {
    Record,
    Directory,
}

struct Failure {
    path: PathBuf,
    stage: SyncStage,
    attempts: AtomicUsize,
}

static FAILURES: LazyLock<Mutex<BTreeMap<PathBuf, Arc<Failure>>>> =
    LazyLock::new(|| Mutex::new(BTreeMap::new()));

pub(in crate::authority_host_checkpoint) struct FailureGuard {
    failure: Arc<Failure>,
}

impl FailureGuard {
    pub(in crate::authority_host_checkpoint) fn enter(path: &Path, stage: SyncStage) -> Self {
        let failure = Arc::new(Failure {
            path: path.to_owned(),
            stage,
            attempts: AtomicUsize::new(0),
        });
        let mut entries = FAILURES.lock().expect("material fault registry");
        assert!(
            entries
                .insert(path.to_owned(), Arc::clone(&failure))
                .is_none(),
            "one original material fault per candidate path"
        );
        Self { failure }
    }

    pub(in crate::authority_host_checkpoint) fn attempts(&self) -> usize {
        self.failure.attempts.load(Ordering::SeqCst)
    }
}

impl Drop for FailureGuard {
    fn drop(&mut self) {
        let removed = FAILURES
            .lock()
            .expect("material fault registry")
            .remove(&self.failure.path)
            .expect("original scoped material fault");
        assert!(Arc::ptr_eq(&removed, &self.failure));
    }
}

pub(super) fn before_sync(path: &Path, stage: SyncStage) -> Result<(), AuthorityTrustError> {
    let failure = FAILURES
        .lock()
        .map_err(|_| AuthorityTrustError::Unavailable)?
        .get(path)
        .cloned();
    if let Some(failure) = failure
        && failure.stage == stage
    {
        failure.attempts.fetch_add(1, Ordering::SeqCst);
        return Err(AuthorityTrustError::Unavailable);
    }
    Ok(())
}
