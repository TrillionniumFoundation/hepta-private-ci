//! One host-owned journal for many independently scoped Cell state partitions.
//! The host supplies an exclusive regular file and an independent durable
//! AnchorWitnessStore. Frames bind policy receipts and sparse ticks; recovery
//! recomputes checkpoints without executing a model. No effect rights.
//! Hosts preserve the monotonic Cell clock epoch across this journal's lifetime.

use std::fs::File;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;
use std::sync::Arc;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AnchorWitnessStore;
use crate::CellGenerationCurrentV1;
use crate::CellGenerationOwnerBindingV1;
use crate::JournalAnchor;
use crate::CellKernelV1;
use crate::SparseConfig;
use crate::cell_journal_codec::MAX_FRAME_BYTES;
#[cfg(test)]
use crate::cell_journal_codec::apply_record;
use crate::cell_journal_codec::encode_admission;
use crate::cell_journal_codec::encode_commit;
use crate::cell_journal_codec::encode_host_queue_age;
use crate::cell_journal_codec::encode_reset;
use crate::cell_journal_codec::validate_admission_model;
use crate::cell_journal_codec::validate_commit;
use crate::cell_mem_owner::CellMemJournalPartitionV1;
use crate::cell_mem_owner::CellMemStoreV1;
use crate::cell_owner::CellPartitionOwnerV1;
use crate::cell_types::*;
use crate::journal_lock::LockedFile;

#[path = "cell_journal_export.rs"]
mod export;
pub use export::CellWitnessedCheckpointV1;
#[path = "cell_mem_export.rs"]
mod mem_export;
pub use mem_export::CellMemWitnessedCheckpointV1;
#[path = "cell_journal_composite.rs"]
mod composite;
pub use composite::CELL_SPARSE_MEM_QUERY_MAX_BYTES_V1;
pub use composite::CELL_SPARSE_MEM_READSET_MAX_BYTES_V1;
pub use composite::CellMemCurrentCommitKeyV1;
pub use composite::CellSparseCurrentCommitKeyV1;
pub use composite::CellSparseMemReadSetQueryV1;
pub use composite::CellSparseMemWitnessedReadSetV1;
#[path = "cell_journal_history.rs"]
mod history;
pub use history::CellHistoricalCheckpointQueryV1;
pub use history::CellHistoricalCheckpointV1;
pub use history::CellWitnessedHistoryV1;

#[path = "cell_journal_readback.rs"]
mod readback;
pub use readback::CellOwnerJournalReadbackV1;

#[cfg(target_os = "linux")]
#[path = "cell_journal_image.rs"]
mod image;
#[cfg(target_os = "linux")]
#[path = "cell_journal_observer.rs"]
mod observer;
#[cfg(target_os = "linux")]
pub use observer::CellOriginalJournalFilesV1;
#[cfg(target_os = "linux")]
pub use observer::CellOriginalJournalObservationV1;
#[cfg(target_os = "linux")]
pub use observer::observe_original_guarded_cell_v1;

#[path = "cell_mem_credit_owner.rs"]
mod mem_credit;
pub use mem_credit::CellMemCreditOwnerV1;

#[path = "cell_mem_journal.rs"]
mod memory;
pub use memory::CellJournalPartitionV2;

#[path = "cell_split_profile.rs"]
mod split;
pub use split::PreparedSparseSplitV1;
pub use split::SparseSplitDescriptorV1;
pub use split::SparseSplitReceiptV1;
pub use split::SparseSplitRequestV1;

const MAGIC: &[u8; 8] = b"HPTACJ03";
const HEADER_BYTES: usize = 40;
const MAX_JOURNAL_BYTES: u64 = 64 * 1024 * 1024;

/// Frozen admission table: recovery requires the same definitions, source
/// frontiers and initial writer epochs. Changing this table requires host-owned
/// lifecycle transfer and journal replacement; this type does not migrate it.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellJournalPartitionV1<K: CellKernelV1 = SparseConfig> {
    pub scope: CellScopeV1,
    pub definition: CellDefinitionV1<K>,
    pub source_frontier: Digest32,
    pub writer_epoch: u64,
}

pub struct CellOwnerJournalV1<W: AnchorWitnessStore, K: CellKernelV1 = SparseConfig> {
    file: LockedFile,
    witness: W,
    specs: Vec<CellJournalPartitionV1<K>>,
    owner: CellPartitionOwnerV1<K>,
    mem_specs: Vec<CellMemJournalPartitionV1>,
    mem_owner: CellMemStoreV1,
    split: Option<split::State>,
    header: Vec<u8>,
    head: Option<JournalAnchor>,
    max_records: usize,
    length: u64,
    healthy: bool,
    replay_profile: JournalReplayV1<K>,
    current: Option<(
        Arc<dyn CellGenerationCurrentV1>,
        CellGenerationOwnerBindingV1,
    )>,
}

impl<W: AnchorWitnessStore, K: CellKernelV1> CellOwnerJournalV1<W, K> {
    pub fn open(
        file: File,
        witness: W,
        specs: Vec<CellJournalPartitionV1<K>>,
        max_records: usize,
    ) -> Result<Self, CellExecutionError> {
        Self::open_inner(file, witness, specs, max_records, /*current*/ None)
    }



    fn open_inner(
        file: File,
        witness: W,
        specs: Vec<CellJournalPartitionV1<K>>,
        max_records: usize,
        current: Option<(
            Arc<dyn CellGenerationCurrentV1>,
            CellGenerationOwnerBindingV1,
        )>,
    ) -> Result<Self, CellExecutionError> {
        check_journal_limits(&specs, max_records)?;
        let header = if let Some((guard, binding)) = &current {
            guard
                .check_current(binding)
                .map_err(|_| CellExecutionError::OwnerUnavailable)?;
            guarded_header(&specs, max_records, binding)?
        } else {
            header(&specs)?
        };
        Self::open_profile_current(
            file,
            witness,
            specs,
            Vec::new(),
            header,
            max_records,
            /*split_descriptor*/ None,
            current,
            JournalReplayV1::ordinary(),
        )
    }



    #[allow(clippy::too_many_arguments)]
    fn open_profile_current(
        file: File,
        witness: W,
        specs: Vec<CellJournalPartitionV1<K>>,
        mem_specs: Vec<CellMemJournalPartitionV1>,
        header: Vec<u8>,
        max_records: usize,
        split_descriptor: Option<SparseSplitDescriptorV1>,
        current: Option<(
            Arc<dyn CellGenerationCurrentV1>,
            CellGenerationOwnerBindingV1,
        )>,
        replay_profile: JournalReplayV1<K>,
    ) -> Result<Self, CellExecutionError> {
        if (current.is_some() && (!mem_specs.is_empty() || split_descriptor.is_some()))
            || header.starts_with(split::MAGIC) != split_descriptor.is_some()
            || (split_descriptor.is_some() && !mem_specs.is_empty())
        {
            return Err(CellExecutionError::InvalidDefinition);
        }
        let split = split_descriptor.map(split::State::new);
        let owner = (replay_profile.initialize)(&specs, split.as_ref())?;
        let mem_owner = CellMemStoreV1::new(&mem_specs)?;
        let mut file =
            LockedFile::acquire(file).map_err(|_| CellExecutionError::OwnerUnavailable)?;
        if file
            .metadata()
            .map_err(|_| CellExecutionError::OwnerUnavailable)?
            .len()
            == 0
        {
            if witness
                .current()
                .map_err(|_| CellExecutionError::OwnerUnavailable)?
                .is_some()
            {
                return Err(CellExecutionError::AcknowledgedHistoryMissing);
            }
            file.seek(SeekFrom::Start(0))
                .map_err(|_| CellExecutionError::OwnerUnavailable)?;
            file.write_all(&header)
                .map_err(|_| CellExecutionError::CommitUncertain)?;
            file.sync_all()
                .map_err(|_| CellExecutionError::CommitUncertain)?;
        }
        let mut journal = Self {
            file,
            witness,
            specs,
            owner,
            mem_specs,
            mem_owner,
            split,
            header,
            head: None,
            max_records,
            length: 0,
            healthy: false,
            current,
            replay_profile,
        };
        journal.recover()?;
        Ok(journal)
    }

    /// Read back the original log after an uncertain write. Only an incomplete
    /// tail is trimmed, after proving all witnessed history still exists. A
    /// complete lost-ack frame is retained and witnessed before lookup returns
    /// its exact receipt. No encoding or inference is repeated.
    pub fn recover(&mut self) -> Result<(), CellExecutionError> {
        self.healthy = false;
        self.require_current()?;
        let expected = self
            .witness
            .current()
            .map_err(|_| CellExecutionError::OwnerUnavailable)?;
        let replayed = replay_journal(
            &mut self.file,
            &self.header,
            &self.specs,
            &self.mem_specs,
            self.max_records,
            expected,
            self.split.as_ref().map(|state| &state.descriptor),
            self.current.is_some(),
            &self.replay_profile,
        )?;
        self.require_current()?;
        // Validate the independent anchor before any file repair.
        if !replayed.complete {
            self.file
                .set_len(replayed.length)
                .map_err(|_| CellExecutionError::CommitUncertain)?;
        }
        self.file
            .sync_all()
            .map_err(|_| CellExecutionError::CommitUncertain)?;
        if let Some(next) = replayed.head
            && expected != Some(next)
        {
            self.witness
                .compare_and_swap(expected, next)
                .map_err(|_| CellExecutionError::CommitUncertain)?;
        }
        self.owner = replayed.owner;
        self.mem_owner = replayed.mem_owner;
        self.split = replayed.split;
        self.head = replayed.head;
        self.length = replayed.length;
        self.require_current()?;
        self.healthy = true;
        Ok(())
    }

    /// Persist source invalidation and a new writer fence in the shared journal.
    /// Temporal state resets explicitly; already prepared commits fail CAS.
    pub fn reset_at_frontier(
        &mut self,
        scope: &CellScopeV1,
        source_frontier: Digest32,
        writer_epoch: u64,
    ) -> Result<(), CellExecutionError> {
        self.require_healthy()?;
        if self.current.is_some() {
            return Err(CellExecutionError::ScopeMismatch);
        }
        let index = self.partition_index(scope)?;
        self.owner
            .check_reset(scope, source_frontier, writer_epoch)?;
        let payload = encode_reset(index, source_frontier, writer_epoch);
        self.check_reserved_capacity(payload.len(), self.pending_record_reservations())?;
        self.persist(payload)?;
        if let Err(error) = self
            .owner
            .reset_at_frontier(scope, source_frontier, writer_epoch)
        {
            self.healthy = false;
            return Err(error);
        }
        Ok(())
    }

    fn partition_index(&self, scope: &CellScopeV1) -> Result<usize, CellExecutionError> {
        self.specs
            .iter()
            .position(|s| &s.scope == scope)
            .ok_or(CellExecutionError::ScopeMismatch)
    }

    fn require_healthy(&self) -> Result<(), CellExecutionError> {
        self.require_current()?;
        if self.healthy {
            Ok(())
        } else {
            Err(CellExecutionError::CommitUncertain)
        }
    }

    fn require_current(&self) -> Result<(), CellExecutionError> {
        if let Some((current, binding)) = &self.current {
            current
                .check_current(binding)
                .map_err(|_| CellExecutionError::OwnerUnavailable)?;
        }
        Ok(())
    }

    fn check_reserved_capacity(
        &self,
        payload_bytes: usize,
        remaining_records: usize,
    ) -> Result<(), CellExecutionError> {
        let reserved_records = remaining_records as u64;
        let sequence = self.head.map_or(0, |a| a.sequence);
        let reserved_bytes = reserved_records * (MAX_FRAME_BYTES as u64 + 36);
        if sequence + 1 + reserved_records > self.max_records as u64
            || self.length + payload_bytes as u64 + 36 + reserved_bytes > MAX_JOURNAL_BYTES
        {
            return Err(CellExecutionError::CapacityExceeded);
        }
        Ok(())
    }

    fn pending_record_reservations(&self) -> usize {
        self.owner.pending_record_reservations() + self.mem_owner.reservations()
    }

    fn persist(&mut self, payload: Vec<u8>) -> Result<(), CellExecutionError> {
        self.require_healthy()?;
        let next = next_anchor(&self.header, self.head, &payload)?;
        if next.sequence > self.max_records as u64
            || payload.len() > MAX_FRAME_BYTES
            || self.length + payload.len() as u64 + 36 > MAX_JOURNAL_BYTES
        {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let mut frame = Vec::with_capacity(payload.len() + 36);
        frame.extend_from_slice(&(payload.len() as u32).to_be_bytes());
        frame.extend_from_slice(&payload);
        frame.extend_from_slice(next.checkpoint_digest.as_array());
        self.healthy = false;
        if self
            .file
            .metadata()
            .map_err(|_| CellExecutionError::CommitUncertain)?
            .len()
            != self.length
        {
            return Err(CellExecutionError::CommitUncertain);
        }
        self.file
            .seek(SeekFrom::Start(self.length))
            .map_err(|_| CellExecutionError::CommitUncertain)?;
        self.file
            .write_all(&frame)
            .map_err(|_| CellExecutionError::CommitUncertain)?;
        self.file
            .sync_all()
            .map_err(|_| CellExecutionError::CommitUncertain)?;
        self.witness
            .compare_and_swap(self.head, next)
            .map_err(|_| CellExecutionError::CommitUncertain)?;
        self.head = Some(next);
        self.length += frame.len() as u64;
        // Keep the owner fenced if CURRENT/withdrawal changed across fsync.
        // The complete frame remains available to original guarded recovery.
        self.require_current()
            .map_err(|_| CellExecutionError::CommitUncertain)?;
        self.healthy = true;
        Ok(())
    }
}

impl<W: AnchorWitnessStore> CellOwnerJournalV1<W> {
    /// An original published task guards every read/admission/commit. The
    /// distinct header binds that exact owner; ordinary open cannot bypass it.
    pub fn open_guarded(
        file: File,
        witness: W,
        specs: Vec<CellJournalPartitionV1>,
        max_records: usize,
        binding: CellGenerationOwnerBindingV1,
        current: Arc<dyn CellGenerationCurrentV1>,
    ) -> Result<Self, CellExecutionError> {
        check_guarded_partition(&specs, &binding)?;
        current
            .check_current(&binding)
            .map_err(|_| CellExecutionError::OwnerUnavailable)?;
        Self::open_inner(file, witness, specs, max_records, Some((current, binding)))
    }

    fn open_profile(
        file: File,
        witness: W,
        specs: Vec<CellJournalPartitionV1>,
        mem_specs: Vec<CellMemJournalPartitionV1>,
        header: Vec<u8>,
        max_records: usize,
        split_descriptor: Option<SparseSplitDescriptorV1>,
    ) -> Result<Self, CellExecutionError> {
        Self::open_profile_current(
            file, witness, specs, mem_specs, header, max_records, split_descriptor,
            /*current*/ None,
            JournalReplayV1 { initialize: initial_profile_owner, apply_record: apply_owner_profile_record },
        )
    }
}

fn check_guarded_partition<K: CellKernelV1>(
    specs: &[CellJournalPartitionV1<K>],
    binding: &CellGenerationOwnerBindingV1,
) -> Result<(), CellExecutionError> {
    let scope = binding.scope();
    if specs.len() != 1
        || specs.iter().any(|spec| {
            spec.scope.agent_id.as_str() != scope.agent_id
                || spec.scope.cell_id.as_str() != scope.cell_id
                || spec.scope.run_id.as_str() != scope.run_id
                || spec.scope.principal_digest.into_array() != scope.principal_digest
                || spec.source_frontier.into_array() != binding.source_frontier()
                || spec.writer_epoch != binding.writer_epoch()
        })
    {
        return Err(CellExecutionError::ScopeMismatch);
    }
    Ok(())
}

fn guarded_header<K: CellKernelV1>(
    specs: &[CellJournalPartitionV1<K>],
    max_records: usize,
    binding: &CellGenerationOwnerBindingV1,
) -> Result<Vec<u8>, CellExecutionError> {
    check_guarded_partition(specs, binding)?;
    let ordinary = header(specs)?;
    let digest = Digest32::of_parts(&[
        b"hepta.cell.published-feature-journal.v1\0",
        &ordinary,
        &binding
            .digest()
            .map_err(|_| CellExecutionError::ScopeMismatch)?,
        &(max_records as u64).to_be_bytes(),
    ]);
    let mut header = b"HPTACJ04".to_vec();
    header.extend_from_slice(digest.as_array());
    Ok(header)
}

fn check_journal_limits<K: CellKernelV1>(
    specs: &[CellJournalPartitionV1<K>],
    max_records: usize,
) -> Result<(), CellExecutionError> {
    if specs.is_empty() || specs.len() > 1024 || !(1..=65_536).contains(&max_records) {
        return Err(CellExecutionError::CapacityExceeded);
    }
    Ok(())
}

struct ReplayedJournal<K: CellKernelV1> {
    owner: CellPartitionOwnerV1<K>,
    mem_owner: CellMemStoreV1,
    split: Option<split::State>,
    head: Option<JournalAnchor>,
    length: u64,
    complete: bool,
}

fn replay_journal<K: CellKernelV1>(
    file: &mut File,
    header: &[u8],
    specs: &[CellJournalPartitionV1<K>],
    mem_specs: &[CellMemJournalPartitionV1],
    max_records: usize,
    expected: Option<JournalAnchor>,
    split_descriptor: Option<&SparseSplitDescriptorV1>,
    guarded_sparse: bool,
    replay_profile: &JournalReplayV1<K>,
) -> Result<ReplayedJournal<K>, CellExecutionError> {
    let length = file
        .metadata()
        .map_err(|_| CellExecutionError::OwnerUnavailable)?
        .len();
    if length < HEADER_BYTES as u64 || length > MAX_JOURNAL_BYTES {
        return Err(CellExecutionError::JournalCorrupt);
    }
    file.seek(SeekFrom::Start(0))
        .map_err(|_| CellExecutionError::OwnerUnavailable)?;
    let mut bytes = vec![0; length as usize];
    file.read_exact(&mut bytes)
        .map_err(|_| CellExecutionError::OwnerUnavailable)?;
    if bytes[..HEADER_BYTES] != *header {
        return Err(CellExecutionError::JournalCorrupt);
    }
    let mut split = split_descriptor.cloned().map(split::State::new);
    let mut owner = (replay_profile.initialize)(specs, split.as_ref())?;
    let mut mem_owner = CellMemStoreV1::new(mem_specs)?;
    let mut offset = HEADER_BYTES;
    let mut head = None;
    let mut count = 0;
    let mut witnessed = expected.is_none();
    while offset < bytes.len() {
        if bytes.len() - offset < 4 {
            break;
        }
        let size = u32::from_be_bytes(
            bytes[offset..offset + 4]
                .try_into()
                .map_err(|_| CellExecutionError::JournalCorrupt)?,
        ) as usize;
        if size == 0 || size > MAX_FRAME_BYTES {
            return Err(CellExecutionError::JournalCorrupt);
        }
        let end = offset
            .checked_add(4 + size + 32)
            .ok_or(CellExecutionError::JournalCorrupt)?;
        if end > bytes.len() {
            break;
        }
        count += 1;
        if count > max_records {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let payload = &bytes[offset + 4..end - 32];
        let anchor = next_anchor(header, head, payload)?;
        if anchor.checkpoint_digest.as_array() != &bytes[end - 32..end] {
            return Err(CellExecutionError::JournalCorrupt);
        }
        (replay_profile.apply_record)(
            payload,
            header,
            specs,
            mem_specs,
            &mut owner,
            &mut mem_owner,
            &mut split,
            head,
            anchor,
            guarded_sparse,
        )?;
        if !guarded_sparse {
            memory::check_replayed_capacity(
                header,
                anchor.sequence,
                end as u64,
                max_records,
                owner.pending_record_reservations() + mem_owner.reservations(),
            )?;
        }
        if expected == Some(anchor) {
            witnessed = true;
        }
        head = Some(anchor);
        offset = end;
    }
    if !witnessed {
        return Err(CellExecutionError::AcknowledgedHistoryMissing);
    }
    Ok(ReplayedJournal {
        owner,
        mem_owner,
        split,
        head,
        length: offset as u64,
        complete: offset == bytes.len(),
    })
}

impl<W: AnchorWitnessStore, K: CellKernelV1> CellStateOwnerV1<K> for CellOwnerJournalV1<W, K> {
    fn admit_inference(
        &mut self,
        admission: CellInferenceAdmissionV1<K>,
    ) -> Result<(), CellExecutionError> {
        self.require_healthy()?;
        let index = self.partition_index(&admission.snapshot.scope)?;
        self.owner.check_admission(&admission)?;
        validate_admission_model(&self.specs[index].definition, &admission.model_request)?;
        let payload = encode_admission(index, &admission);
        let reservations = self.pending_record_reservations()
            + 1
            + usize::from(admission.host_queue_age_micros.is_none());
        self.check_reserved_capacity(payload.len(), reservations)?;
        self.persist(payload)?;
        if let Err(error) = self.owner.admit_inference(admission) {
            self.healthy = false;
            return Err(error);
        }
        Ok(())
    }

    fn pending_inference(
        &self,
        scope: &CellScopeV1,
    ) -> Result<Option<CellInferenceAdmissionV1<K>>, CellExecutionError> {
        self.require_healthy()?;
        self.owner.pending_inference(scope)
    }

    fn record_host_queue_age(
        &mut self,
        scope: &CellScopeV1,
        operation_id: &StableId,
        request_digest: Digest32,
        host_queue_age_micros: u64,
    ) -> Result<(), CellExecutionError> {
        self.require_healthy()?;
        let index = self.partition_index(scope)?;
        if self
            .owner
            .check_host_queue_age(scope, operation_id, request_digest, host_queue_age_micros)?
            .is_some()
        {
            return Ok(());
        }
        let payload =
            encode_host_queue_age(index, operation_id, request_digest, host_queue_age_micros);
        self.check_reserved_capacity(payload.len(), self.pending_record_reservations() - 1)?;
        self.persist(payload)?;
        if let Err(error) = self.owner.record_host_queue_age(
            scope,
            operation_id,
            request_digest,
            host_queue_age_micros,
        ) {
            self.healthy = false;
            return Err(error);
        }
        Ok(())
    }

    fn snapshot(&self, scope: &CellScopeV1) -> Result<CellOwnerSnapshotV1<K>, CellExecutionError> {
        self.require_healthy()?;
        self.owner.snapshot(scope)
    }

    fn lookup(
        &self,
        scope: &CellScopeV1,
        operation_id: &StableId,
        semantic_request_digest: Digest32,
    ) -> Result<Option<CellDecisionReceiptV1>, CellExecutionError> {
        self.require_healthy()?;
        self.owner
            .lookup(scope, operation_id, semantic_request_digest)
    }

    fn reconcile(
        &self,
        scope: &CellScopeV1,
        operation_id: &StableId,
        operation_digest: Digest32,
    ) -> Result<Option<CellDecisionReceiptV1>, CellExecutionError> {
        self.require_healthy()?;
        self.owner.reconcile(scope, operation_id, operation_digest)
    }

    fn commit(
        &mut self,
        proposal: CellStateProposalV1<K>,
        now_micros: u64,
    ) -> Result<CellDecisionReceiptV1, CellExecutionError> {
        self.require_healthy()?;
        let index = self.partition_index(&proposal.snapshot.scope)?;
        if let Some(receipt) = self.owner.check_commit(&proposal, now_micros)? {
            return Ok(receipt);
        }
        let proposal = proposal.settle_at(now_micros)?;
        let checkpoint = validate_commit(
            &self.specs[index],
            &proposal.snapshot,
            &proposal.tick,
            &proposal.receipt,
            proposal.deadline_micros,
            proposal.decided_at_micros,
            now_micros,
        )?;
        if checkpoint != proposal.checkpoint {
            return Err(CellExecutionError::InvalidInput);
        }
        let payload = encode_commit(index, &proposal, now_micros);
        self.persist(payload)?;
        // Exclusive mutable ownership preserves the validated CAS while file
        // and witness are written; only the target partition is then updated.
        match self.owner.commit(proposal, now_micros) {
            Ok(receipt) => Ok(receipt),
            Err(error) => {
                self.healthy = false;
                Err(error)
            }
        }
    }
}

fn initial_owner<K: CellKernelV1>(
    specs: &[CellJournalPartitionV1<K>],
) -> Result<CellPartitionOwnerV1<K>, CellExecutionError> {
    let mut owner =
        CellPartitionOwnerV1::new(specs.len().max(1), /*max_receipts_per_partition*/ 4096)?;
    for spec in specs {
        owner.admit(
            spec.scope.clone(),
            &spec.definition,
            spec.source_frontier,
            spec.writer_epoch,
        )?;
    }
    Ok(owner)
}

// Private builtin dispatch: arbitrary hosts cannot register replay behavior.
// Ordinary typed kernels and the original Sparse MEM/Split owner share the
// complete frame, witness and current-fence recovery loop.
struct JournalReplayV1<K: CellKernelV1> {
    initialize: fn(&[CellJournalPartitionV1<K>], Option<&split::State>)
        -> Result<CellPartitionOwnerV1<K>, CellExecutionError>,
    apply_record: fn(
        &[u8], &[u8], &[CellJournalPartitionV1<K>], &[CellMemJournalPartitionV1],
        &mut CellPartitionOwnerV1<K>, &mut CellMemStoreV1, &mut Option<split::State>,
        Option<JournalAnchor>, JournalAnchor, bool,
    ) -> Result<(), CellExecutionError>,
}

impl<K: CellKernelV1> JournalReplayV1<K> {
    fn ordinary() -> Self {
        Self { initialize: initial_kernel_owner::<K>, apply_record: apply_kernel_record::<K> }
    }
}

fn initial_kernel_owner<K: CellKernelV1>(
    specs: &[CellJournalPartitionV1<K>],
    split: Option<&split::State>,
) -> Result<CellPartitionOwnerV1<K>, CellExecutionError> {
    if split.is_some() {
        return Err(CellExecutionError::InvalidDefinition);
    }
    initial_owner(specs)
}

#[allow(clippy::too_many_arguments)]
fn apply_kernel_record<K: CellKernelV1>(
    payload: &[u8],
    header: &[u8],
    specs: &[CellJournalPartitionV1<K>],
    mem_specs: &[CellMemJournalPartitionV1],
    owner: &mut CellPartitionOwnerV1<K>,
    _mem_owner: &mut CellMemStoreV1,
    split: &mut Option<split::State>,
    _before: Option<JournalAnchor>,
    _after: JournalAnchor,
    guarded_sparse: bool,
) -> Result<(), CellExecutionError> {
    if !mem_specs.is_empty() || split.is_some() || (!guarded_sparse && !header.starts_with(MAGIC)) {
        return Err(CellExecutionError::JournalCorrupt);
    }
    crate::cell_journal_codec::apply_record(payload, specs, owner)
}

fn initial_profile_owner(
    specs: &[CellJournalPartitionV1],
    split: Option<&split::State>,
) -> Result<CellPartitionOwnerV1, CellExecutionError> {
    let mut owner = initial_owner(specs)?;
    if let Some(state) = split {
        state.descriptor.indices(specs)?;
        owner.initialize_dormant(&state.descriptor.child_scopes)?;
    }
    Ok(owner)
}

// The same complete profile dispatcher is used by recovery and historical scans.
#[allow(clippy::too_many_arguments)]
// Guarded Sparse and heterogeneous owners retain distinct admission headers
// even though their historical eight-byte magic is CJ04 in both profiles.
#[allow(clippy::too_many_arguments)]
fn apply_owner_profile_record(
    payload: &[u8],
    header: &[u8],
    specs: &[CellJournalPartitionV1],
    mem_specs: &[CellMemJournalPartitionV1],
    owner: &mut CellPartitionOwnerV1,
    mem_owner: &mut CellMemStoreV1,
    split: &mut Option<split::State>,
    before: Option<JournalAnchor>,
    after: JournalAnchor,
    guarded_sparse: bool,
) -> Result<(), CellExecutionError> {
    if guarded_sparse {
        if !mem_specs.is_empty() || split.is_some() {
            return Err(CellExecutionError::JournalCorrupt);
        }
        crate::cell_journal_codec::apply_record(payload, specs, owner)
    } else {
        apply_profile_record(
            payload, header, specs, mem_specs, owner, mem_owner, split, before, after,
        )
    }
}

fn apply_profile_record(
    payload: &[u8],
    header: &[u8],
    specs: &[CellJournalPartitionV1],
    mem_specs: &[CellMemJournalPartitionV1],
    owner: &mut CellPartitionOwnerV1,
    mem_owner: &mut CellMemStoreV1,
    split: &mut Option<split::State>,
    before: Option<JournalAnchor>,
    after: JournalAnchor,
) -> Result<(), CellExecutionError> {
    if payload.first() == Some(&split::INSTALL_TAG) {
        let state = split.as_mut().ok_or(CellExecutionError::JournalCorrupt)?;
        split::install::apply_record(payload, specs, header, before, after, owner, state)
    } else {
        memory::apply_record(payload, header, specs, mem_specs, owner, mem_owner)
    }
}

fn header<K: CellKernelV1>(specs: &[CellJournalPartitionV1<K>]) -> Result<Vec<u8>, CellExecutionError> {
    let mut table = b"hepta.cell.journal.admission.v1".to_vec();
    table.extend_from_slice(&(specs.len() as u64).to_be_bytes());
    for spec in specs {
        for digest in [
            spec.scope.digest(),
            spec.definition.semantic_digest()?,
            spec.source_frontier,
        ] {
            table.extend_from_slice(digest.as_array());
        }
        table.extend_from_slice(&spec.writer_epoch.to_be_bytes());
    }
    let mut bytes = MAGIC.to_vec();
    bytes.extend_from_slice(Digest32::of_bytes(&table).as_array());
    Ok(bytes)
}

fn next_anchor(
    header: &[u8],
    previous: Option<JournalAnchor>,
    payload: &[u8],
) -> Result<JournalAnchor, CellExecutionError> {
    let sequence = previous
        .map_or(0, |a| a.sequence)
        .checked_add(1)
        .ok_or(CellExecutionError::CapacityExceeded)?;
    let mut bytes = b"hepta.cell.journal.frame.v1".to_vec();
    bytes.extend_from_slice(
        previous
            .map_or_else(|| Digest32::of_bytes(header), |a| a.checkpoint_digest)
            .as_array(),
    );
    bytes.extend_from_slice(&sequence.to_be_bytes());
    bytes.extend_from_slice(&(payload.len() as u64).to_be_bytes());
    bytes.extend_from_slice(payload);
    Ok(JournalAnchor {
        sequence,
        checkpoint_digest: Digest32::of_bytes(&bytes),
    })
}

#[cfg(test)]
#[path = "cell_journal_tests.rs"]
mod tests;
