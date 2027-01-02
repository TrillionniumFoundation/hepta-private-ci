//! Real-file append faults for the existing qualification-only library.
//! This module is absent from default product builds.

use super::LedgerWitnessStore;
use std::fs::File;

impl LedgerWitnessStore {
    /// Inject the existing short-witness fault through its actual locked owner.
    /// This changes the real file and leaves the normal append/poison logic intact.
    pub(crate) fn truncate_for_qualification(&mut self, length: u64) -> std::io::Result<()> {
        self.file.set_len(length)
    }

    /// Redirect only subsequent append I/O after normal recovery has succeeded.
    ///
    /// The fixture supplies a real read-only handle and verifies that it refers
    /// to the same file as the recovered owner. The owner keeps its original
    /// exclusive lock and performs the usual seek/write/sync operations; an
    /// actual operating-system error must reject the append.
    #[must_use]
    pub fn with_append_file_for_qualification(mut self, file: File) -> Self {
        self.qualification_append_file = Some(file);
        self
    }
}
