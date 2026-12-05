#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
struct PersistedLedgerRecordV1 {
    schema_version: u16,
    sequence: u64,
    operation_id: String,
    plan_digest: String,
    phase: CellSplitPhaseV1,
    receipt_digest: String,
    previous_record_digest: String,
    record_digest: String,
}

/// The fsync-backed execution ledger for one split operation.
#[derive(Debug)]
pub struct CellSplitLedgerV1 {
    file: File,
    plan: CellSplitPlanV1,
    plan_digest: Digest32,
    sequence: u64,
    head_digest: Digest32,
    phase: CellSplitPhaseV1,
    last_receipt_digest: Digest32,
    /// Receipt digest of the durable `StateMigrated` frame.  Keeping this
    /// separately from the current head prevents a later recovery replay
    /// from substituting a different migration receipt after route/fence
    /// frames have already been committed.
    migration_receipt_digest: Option<Digest32>,
    durable_length: u64,
    poisoned: bool,
}

impl Drop for CellSplitLedgerV1 {
    fn drop(&mut self) {
        let _ = self.file.unlock();
    }
}

impl CellSplitLedgerV1 {
    /// Create a new execution ledger and persist its immutable operation header.
    pub fn create(
        path: impl AsRef<Path>,
        plan: CellSplitPlanV1,
    ) -> Result<Self, CellSplitExecutionErrorV1> {
        let plan_digest = plan.validate()?;
        let path = path.as_ref();
        if let Some(parent) = path.parent() {
            fs::create_dir_all(parent)?;
        }
        let mut file = OpenOptions::new()
            .create(true)
            .read(true)
            .write(true)
            .open(path)?;
        acquire_lock(&file)?;
        if file.metadata()?.len() != 0 {
            return Err(CellSplitExecutionErrorV1::CorruptJournal);
        }
        let header = format!(
            "{JOURNAL_MAGIC}\t{JOURNAL_SCHEMA_VERSION}\t{}\t{}\n",
            plan.operation_id, plan_digest
        );
        file.write_all(header.as_bytes())?;
        file.sync_all()?;
        if let Some(parent) = path.parent().filter(|path| !path.as_os_str().is_empty()) {
            sync_directory(parent)?;
        }
        Ok(Self {
            file,
            plan,
            plan_digest,
            sequence: 0,
            head_digest: Digest32::ZERO,
            phase: CellSplitPhaseV1::Prepared,
            last_receipt_digest: plan_digest,
            migration_receipt_digest: None,
            durable_length: header.len() as u64,
            poisoned: false,
        })
    }

    /// Reopen and verify a ledger against the exact operation plan. Incomplete
    /// final bytes are truncated only when all complete records remain valid.
    pub fn recover(
        path: impl AsRef<Path>,
        plan: CellSplitPlanV1,
    ) -> Result<Self, CellSplitExecutionErrorV1> {
        let plan_digest = plan.validate()?;
        let mut file = OpenOptions::new().read(true).write(true).open(path)?;
        acquire_lock(&file)?;
        let mut bytes = Vec::new();
        file.read_to_end(&mut bytes)?;
        if bytes.len() as u64 > MAX_JOURNAL_BYTES {
            return Err(CellSplitExecutionErrorV1::JournalTooLarge);
        }
        let complete_length = bytes
            .iter()
            .rposition(|byte| *byte == b'\n')
            .map_or(0, |index| index + 1);
        if complete_length == 0 {
            return Err(CellSplitExecutionErrorV1::CorruptJournal);
        }
        if complete_length != bytes.len() {
            file.set_len(complete_length as u64)?;
            file.sync_all()?;
            bytes.truncate(complete_length);
        }
        let mut lines = bytes.split(|byte| *byte == b'\n');
        let header = lines
            .next()
            .ok_or(CellSplitExecutionErrorV1::CorruptJournal)?;
        let header =
            std::str::from_utf8(header).map_err(|_| CellSplitExecutionErrorV1::CorruptJournal)?;
        let fields = header.split('\t').collect::<Vec<_>>();
        if fields.len() != 4
            || fields[0] != JOURNAL_MAGIC
            || fields[1].parse::<u16>().ok() != Some(JOURNAL_SCHEMA_VERSION)
            || fields[2] != plan.operation_id.as_str()
            || Digest32::from_str(fields[3]).ok() != Some(plan_digest)
        {
            return Err(CellSplitExecutionErrorV1::PlanMismatch);
        }
        let mut sequence = 0;
        let mut head_digest = Digest32::ZERO;
        let mut phase = CellSplitPhaseV1::Prepared;
        let mut last_receipt_digest = plan_digest;
        let mut migration_receipt_digest = None;
        for line in lines {
            if line.is_empty() {
                continue;
            }
            if line.len() > MAX_RECORD_BYTES {
                return Err(CellSplitExecutionErrorV1::RecordTooLarge);
            }
            let persisted: PersistedLedgerRecordV1 = serde_json::from_slice(line)
                .map_err(|_| CellSplitExecutionErrorV1::CorruptJournal)?;
            let record = decode_record(persisted)?;
            if record.sequence != sequence + 1
                || record.operation_id != plan.operation_id
                || record.plan_digest != plan_digest
                || record.previous_record_digest != head_digest
                || record.record_digest != record_digest(&record)
                || !valid_transition(phase, record.phase)
            {
                return Err(CellSplitExecutionErrorV1::CorruptJournal);
            }
            sequence = record.sequence;
            head_digest = record.record_digest;
            phase = record.phase;
            last_receipt_digest = record.receipt_digest;
            if record.phase == CellSplitPhaseV1::StateMigrated {
                migration_receipt_digest = Some(record.receipt_digest);
            }
        }
        file.seek(SeekFrom::End(0))?;
        Ok(Self {
            file,
            plan,
            plan_digest,
            sequence,
            head_digest,
            phase,
            last_receipt_digest,
            migration_receipt_digest,
            durable_length: complete_length as u64,
            poisoned: false,
        })
    }

    /// Append one phase after validating the strict successor transition.
    pub fn append(
        &mut self,
        phase: CellSplitPhaseV1,
        receipt_digest: Digest32,
    ) -> Result<CellSplitLedgerReceiptV1, CellSplitExecutionErrorV1> {
        if self.poisoned {
            return Err(CellSplitExecutionErrorV1::CorruptJournal);
        }
        if receipt_digest.is_zero() {
            return Err(CellSplitExecutionErrorV1::InvalidReceipt("ledger evidence"));
        }
        let previous_phase = self.latest_phase();
        if !valid_transition(previous_phase, phase) {
            return Err(CellSplitExecutionErrorV1::InvalidTransition {
                from: previous_phase,
                to: phase,
            });
        }
        let record = LedgerRecordV1 {
            sequence: self
                .sequence
                .checked_add(1)
                .ok_or(CellSplitExecutionErrorV1::CorruptJournal)?,
            operation_id: self.plan.operation_id.clone(),
            plan_digest: self.plan_digest,
            phase,
            receipt_digest,
            previous_record_digest: self.head_digest,
            record_digest: Digest32::ZERO,
        };
        let mut record = record;
        record.record_digest = record_digest(&record);
        let persisted = PersistedLedgerRecordV1::from(&record);
        let bytes = serde_json::to_vec(&persisted)
            .map_err(|_| CellSplitExecutionErrorV1::CorruptJournal)?;
        if bytes.len() > MAX_RECORD_BYTES {
            return Err(CellSplitExecutionErrorV1::RecordTooLarge);
        }
        let next_length = self
            .durable_length
            .checked_add(bytes.len() as u64 + 1)
            .ok_or(CellSplitExecutionErrorV1::JournalTooLarge)?;
        if next_length > MAX_JOURNAL_BYTES {
            return Err(CellSplitExecutionErrorV1::JournalTooLarge);
        }
        self.poisoned = true;
        if self.file.seek(SeekFrom::End(0))? != self.durable_length {
            return Err(CellSplitExecutionErrorV1::CorruptJournal);
        }
        self.file.write_all(&bytes)?;
        self.file.write_all(b"\n")?;
        self.file
            .sync_all()
            .map_err(|_| CellSplitExecutionErrorV1::Io(io::ErrorKind::Other))?;
        self.sequence = record.sequence;
        self.head_digest = record.record_digest;
        self.phase = phase;
        self.last_receipt_digest = receipt_digest;
        if phase == CellSplitPhaseV1::StateMigrated {
            self.migration_receipt_digest = Some(receipt_digest);
        }
        self.durable_length = next_length;
        self.poisoned = false;
        Ok(CellSplitLedgerReceiptV1 {
            operation_id: record.operation_id,
            sequence: record.sequence,
            phase,
            previous_record_digest: record.previous_record_digest,
            record_digest: record.record_digest,
            authority: AuthorityPosture::DENY_ALL,
        })
    }

    /// Return the current phase, or `Prepared` for a newly created ledger.
    pub fn latest_phase(&self) -> CellSplitPhaseV1 {
        self.phase
    }

    /// Return the current chain head used as a recovery fence.
    pub const fn head_digest(&self) -> Digest32 {
        self.head_digest
    }

    /// Return the plan digest bound into every frame.
    pub const fn plan_digest(&self) -> Digest32 {
        self.plan_digest
    }

    /// Return the number of durable phase frames.
    pub const fn sequence(&self) -> u64 {
        self.sequence
    }

    /// Return the exact operation receipt digest from the latest frame.
    pub const fn last_receipt_digest(&self) -> Digest32 {
        self.last_receipt_digest
    }

    /// Return the migration receipt digest retained from the durable chain.
    pub const fn migration_receipt_digest(&self) -> Option<Digest32> {
        self.migration_receipt_digest
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
struct LedgerRecordV1 {
    sequence: u64,
    operation_id: StableId,
    plan_digest: Digest32,
    phase: CellSplitPhaseV1,
    receipt_digest: Digest32,
    previous_record_digest: Digest32,
    record_digest: Digest32,
}

impl From<&LedgerRecordV1> for PersistedLedgerRecordV1 {
    fn from(value: &LedgerRecordV1) -> Self {
        Self {
            schema_version: JOURNAL_SCHEMA_VERSION,
            sequence: value.sequence,
            operation_id: value.operation_id.to_string(),
            plan_digest: value.plan_digest.to_string(),
            phase: value.phase,
            receipt_digest: value.receipt_digest.to_string(),
            previous_record_digest: value.previous_record_digest.to_string(),
            record_digest: value.record_digest.to_string(),
        }
    }
}

fn decode_record(
    value: PersistedLedgerRecordV1,
) -> Result<LedgerRecordV1, CellSplitExecutionErrorV1> {
    if value.schema_version != JOURNAL_SCHEMA_VERSION {
        return Err(CellSplitExecutionErrorV1::CorruptJournal);
    }
    let receipt_digest = Digest32::from_str(&value.receipt_digest)
        .map_err(|_| CellSplitExecutionErrorV1::CorruptJournal)?;
    if receipt_digest.is_zero() {
        return Err(CellSplitExecutionErrorV1::CorruptJournal);
    }
    Ok(LedgerRecordV1 {
        sequence: value.sequence,
        operation_id: StableId::new(value.operation_id)
            .map_err(|_| CellSplitExecutionErrorV1::CorruptJournal)?,
        plan_digest: Digest32::from_str(&value.plan_digest)
            .map_err(|_| CellSplitExecutionErrorV1::CorruptJournal)?,
        phase: value.phase,
        receipt_digest,
        previous_record_digest: Digest32::from_str(&value.previous_record_digest)
            .map_err(|_| CellSplitExecutionErrorV1::CorruptJournal)?,
        record_digest: Digest32::from_str(&value.record_digest)
            .map_err(|_| CellSplitExecutionErrorV1::CorruptJournal)?,
    })
}

fn record_digest(record: &LedgerRecordV1) -> Digest32 {
    let mut bytes = b"hepta.cell-split.ledger-record.v1\0".to_vec();
    bytes.extend_from_slice(&record.sequence.to_be_bytes());
    push_id(&mut bytes, &record.operation_id);
    bytes.extend_from_slice(record.plan_digest.as_array());
    bytes.push(record.phase.tag());
    bytes.extend_from_slice(record.receipt_digest.as_array());
    bytes.extend_from_slice(record.previous_record_digest.as_array());
    Digest32::of_bytes(&bytes)
}

fn valid_transition(from: CellSplitPhaseV1, to: CellSplitPhaseV1) -> bool {
    if to == CellSplitPhaseV1::Quarantined {
        return !from.terminal();
    }
    matches!(
        (from, to),
        (
            CellSplitPhaseV1::Prepared,
            CellSplitPhaseV1::ArtifactDurable
        ) | (
            CellSplitPhaseV1::ArtifactDurable,
            CellSplitPhaseV1::StateSnapshotted
        ) | (
            CellSplitPhaseV1::StateSnapshotted,
            CellSplitPhaseV1::StateMigrated
        ) | (
            CellSplitPhaseV1::StateSnapshotted,
            CellSplitPhaseV1::MigrationInFlight
        ) | (
            CellSplitPhaseV1::MigrationInFlight,
            CellSplitPhaseV1::StateMigrated
        ) | (
            CellSplitPhaseV1::StateMigrated,
            CellSplitPhaseV1::RoutePublished
        ) | (
            CellSplitPhaseV1::RoutePublished,
            CellSplitPhaseV1::GenerationFenced
        ) | (
            CellSplitPhaseV1::GenerationFenced,
            CellSplitPhaseV1::LedgerCommitted
        ) | (
            CellSplitPhaseV1::LedgerCommitted,
            CellSplitPhaseV1::Completed
        )
    )
}

fn acquire_lock(file: &File) -> Result<(), CellSplitExecutionErrorV1> {
    if !file.metadata()?.is_file() {
        return Err(CellSplitExecutionErrorV1::Io(io::ErrorKind::InvalidInput));
    }
    match file.try_lock() {
        Ok(()) => Ok(()),
        Err(TryLockError::WouldBlock) => Err(CellSplitExecutionErrorV1::Busy),
        Err(TryLockError::Error(error)) => Err(error.into()),
    }
}

// A ledger header is the durable operation intent.  Syncing the file alone
// does not make a newly-created directory entry durable after a host crash on
// Unix, so create() also syncs its parent directory.  Windows does not expose
// the same directory fsync contract through std, and the file sync remains the
// strongest portable guarantee there.
#[cfg(unix)]
fn sync_directory(path: &Path) -> Result<(), CellSplitExecutionErrorV1> {
    OpenOptions::new()
        .read(true)
        .open(path)
        .map_err(CellSplitExecutionErrorV1::from)?
        .sync_all()
        .map_err(CellSplitExecutionErrorV1::from)
}

#[cfg(not(unix))]
fn sync_directory(_path: &Path) -> Result<(), CellSplitExecutionErrorV1> {
    Ok(())
}

/// Production execution is exclusively owned by the independently reviewed
/// canonical native owner. This secondary supervisor example is test-only.
/// DENY_ALL in a returned receipt is not itself an execution permission check.
fn require_fixture_execution() -> Result<(), CellSplitExecutionErrorV1> {
    if cfg!(test) {
        Ok(())
    } else {
        Err(CellSplitExecutionErrorV1::CanonicalOwnerRequired)
    }
}

/// Only a frozen intent digest, NEVER an external operation receipt.
fn migration_intent_digest(plan_digest: Digest32, snapshot_receipt: Digest32) -> Digest32 {
    Digest32::of_parts(&[
        b"hepta.cell-split.migration-in-flight.v1\0",
        plan_digest.as_array(),
        snapshot_receipt.as_array(),
    ])
}

fn push_id(bytes: &mut Vec<u8>, value: &StableId) {
    let raw = value.as_str().as_bytes();
    bytes.extend_from_slice(&(raw.len() as u32).to_be_bytes());
    bytes.extend_from_slice(raw);
}

