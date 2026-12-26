//! Scoped failure injection at the actual immutable record durability boundary.
//! Each test owns one exact candidate path; other records and parallel tests
//! retain the ordinary file and directory synchronization paths.

use super::*;
use pretty_assertions::assert_eq;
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
    pub(in crate::authority_host_checkpoint) fn enter(
        path: &Path,
        stage: SyncStage,
    ) -> Result<Self, AuthorityTrustError> {
        let failure = Arc::new(Failure {
            path: path.to_owned(),
            stage,
            attempts: AtomicUsize::new(0),
        });
        let mut entries = FAILURES
            .lock()
            .map_err(|_| AuthorityTrustError::Unavailable)?;
        assert!(
            entries
                .insert(path.to_owned(), Arc::clone(&failure))
                .is_none(),
            "one original material fault per candidate path"
        );
        Ok(Self { failure })
    }

    pub(in crate::authority_host_checkpoint) fn attempts(&self) -> usize {
        self.failure.attempts.load(Ordering::SeqCst)
    }
}

impl Drop for FailureGuard {
    fn drop(&mut self) {
        let same_original = FAILURES
            .lock()
            .map_err(|_| "material fault registry poisoned")
            .and_then(|mut entries| {
                entries
                    .remove(&self.failure.path)
                    .ok_or("original scoped material fault missing")
            })
            .map(|removed| Arc::ptr_eq(&removed, &self.failure));
        assert_eq!(same_original, Ok(true), "original material fault cleanup");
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
