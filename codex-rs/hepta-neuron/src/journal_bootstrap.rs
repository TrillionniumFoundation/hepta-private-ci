//! Keep an empty journal exclusively owned across binding-record publication.

use super::*;

pub(crate) struct PreparedEmptyJournal {
    file: LockedFile,
    config: SparseConfig,
    scope: JournalScope,
    max_records: usize,
    header: Vec<u8>,
}

impl PreparedEmptyJournal {
    pub(crate) fn new(
        file: File,
        config: SparseConfig,
        scope: JournalScope,
        max_records: usize,
    ) -> Result<Self, JournalError> {
        validate_limit(max_records)?;
        validate_scope(scope)?;
        let header = root_header(config.digest().map_err(JournalError::Mechanism)?, scope);
        let file = LockedFile::acquire(file)?;
        if file.metadata()?.len() != 0 {
            return Err(JournalError::Conflict);
        }
        Ok(Self {
            file,
            config,
            scope,
            max_records,
            header,
        })
    }

    pub(crate) fn initialize(mut self) -> Result<SparseJournal, JournalError> {
        self.file.seek(SeekFrom::Start(0))?;
        self.file
            .write_all(&self.header)
            .map_err(|_| JournalError::Indeterminate)?;
        self.file
            .sync_all()
            .map_err(|_| JournalError::Indeterminate)?;
        SparseJournal::recover_frames(
            self.file,
            self.config,
            self.scope,
            self.max_records,
            RecoveryPolicy::Unanchored,
            /*seed*/ None,
            HEADER,
        )
    }
}

impl SparseJournal {
    pub(crate) fn recover_sealed_root(
        file: File,
        config: SparseConfig,
        scope: JournalScope,
        max_records: usize,
    ) -> Result<Self, JournalError> {
        Self::open_with_policy(
            file,
            config,
            scope,
            max_records,
            RecoveryPolicy::SealedPrefix,
        )
    }

    /// A witness beyond this segment has acknowledged every frame in it.
    /// Reject any missing frame or trailing bytes before modifying the file.
    pub(crate) fn recover_sealed_successor(
        &self,
        file: File,
        max_records: usize,
    ) -> Result<Self, JournalError> {
        if self.poisoned {
            return Err(JournalError::Poisoned);
        }
        let seed = self.current.as_ref().ok_or(JournalError::InvalidAnchor)?;
        Self::open_successor_with_policy(
            file,
            self.config.clone(),
            self.scope,
            max_records,
            seed,
            RecoveryPolicy::SealedPrefix,
        )
    }
}
