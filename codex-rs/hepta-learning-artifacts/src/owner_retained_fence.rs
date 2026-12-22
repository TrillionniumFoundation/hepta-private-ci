//! Retain the actual owner lock for metadata work that outlives its service.
//! This is storage exclusion, never a lease or an admission capability.

use std::fs::File;
use std::path::PathBuf;
use std::sync::Arc;

use super::LearningArtifactOwnerHost;

#[derive(Debug)]
pub(crate) struct RetainedArtifactOwnerFence {
    pub(super) file: File,
}

// Existing owner checks borrow the same descriptor retained by the journal.
impl std::ops::Deref for RetainedArtifactOwnerFence {
    type Target = File;

    fn deref(&self) -> &Self::Target {
        &self.file
    }
}

impl Drop for RetainedArtifactOwnerFence {
    fn drop(&mut self) {
        let _ = self.file.unlock();
    }
}

impl LearningArtifactOwnerHost {
    // The root and lock must come from the same live owner. Returning a retained
    // handle avoids opening a second lock or unlocking when only the host drops.
    pub(crate) fn retain_journal_fence(&self) -> (PathBuf, Arc<RetainedArtifactOwnerFence>) {
        (self.root.clone(), Arc::clone(&self.writer_fence))
    }
}
