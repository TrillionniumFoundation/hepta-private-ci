//! Explicit CJ04 entry point; CJ03 and its Sparse wire meaning stay unchanged.

use super::CellJournalPartitionV1;
use super::CellOwnerJournalV1;
use super::MAX_FRAME_BYTES;
use super::MAX_JOURNAL_BYTES;
use crate::AnchorWitnessStore;
use crate::CellExecutionError;
use crate::CellScopeV1;
use crate::cell_mem::*;
use crate::cell_mem_codec as codec;
use crate::cell_mem_owner::CellMemJournalPartitionV1;
use crate::cell_mem_owner::CellMemStoreV1;
use crate::cell_mem_result::CellMemResultMaterialV1;
use crate::cell_owner::CellPartitionOwnerV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use std::fs::File;

pub(super) const MAGIC: &[u8; 8] = b"HPTACJ04";

/// Frozen heterogeneous table. A scope appears once, with exactly one state kind.
/// Changing its layout requires a new host-owned journal, never an implicit cast.
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellJournalPartitionV2 {
    Sparse(CellJournalPartitionV1),
    MemPair(CellMemJournalPartitionV1),
}

impl<W: AnchorWitnessStore> CellOwnerJournalV1<W> {
    /// Own both kinds under one file lock, frame sequence, witness and capacity
    /// budget. This accepts heterogeneous CJ04 only. Ordinary CJ03 and guarded
    /// Sparse CJ04 retain their separate entry points and complete headers.
    pub fn open_heterogeneous(
        file: File,
        witness: W,
        partitions: Vec<CellJournalPartitionV2>,
        max_records: usize,
    ) -> Result<Self, CellExecutionError> {
        if partitions.is_empty() || partitions.len() > 1024 || !(1..=65_536).contains(&max_records)
        {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let mut table = b"hepta.cell.journal.admission.v2".to_vec();
        table.extend_from_slice(&(partitions.len() as u64).to_be_bytes());
        let mut scopes = Vec::new();
        let mut sparse = Vec::new();
        let mut memory = Vec::new();
        for partition in partitions {
            let (kind, scope, definition, frontier, epoch) = match &partition {
                CellJournalPartitionV2::Sparse(p) => (
                    0,
                    &p.scope,
                    p.definition.semantic_digest()?,
                    p.source_frontier,
                    p.writer_epoch,
                ),
                CellJournalPartitionV2::MemPair(p) => (
                    1,
                    &p.scope,
                    p.definition.semantic_digest()?,
                    p.source_frontier,
                    p.writer_epoch,
                ),
            };
            if scopes.contains(scope) {
                return Err(CellExecutionError::ScopeMismatch);
            }
            scopes.push(scope.clone());
            table.push(kind);
            for digest in [scope.digest(), definition, frontier] {
                table.extend_from_slice(digest.as_array());
            }
            table.extend_from_slice(&epoch.to_be_bytes());
            match partition {
                CellJournalPartitionV2::Sparse(p) => sparse.push(p),
                CellJournalPartitionV2::MemPair(p) => memory.push(p),
            }
        }
        let mut header = MAGIC.to_vec();
        header.extend_from_slice(Digest32::of_bytes(&table).as_array());
        Self::open_profile(
            file,
            witness,
            sparse,
            memory,
            header,
            max_records,
            /*split_descriptor*/ None,
        )
    }

    pub fn prepare_mem(
        &self,
        input: CellMemStepInputV1,
    ) -> Result<CellMemStepEntryV1, CellExecutionError> {
        self.require_healthy()?;
        self.mem_owner.prepare(input)
    }

    /// Persist and witness intent before returning a one-shot native dispatch
    /// token. Every MEM and Sparse pending record shares the same reservation.
    pub fn admit_mem(
        &mut self,
        prepared: CellMemPreparedV1,
    ) -> Result<CellMemAdmittedV1, CellExecutionError> {
        self.require_healthy()?;
        self.mem_owner.check_admission(&prepared)?;
        let index = self.mem_owner.index(&prepared.input.snapshot.scope)?;
        let payload = codec::admission(index, &prepared)?;
        self.check_reserved_capacity(payload.len(), self.pending_record_reservations() + 1)?;
        self.persist(payload)?;
        if let Err(error) = self.mem_owner.admit(&prepared) {
            self.healthy = false;
            return Err(error);
        }
        Ok(CellMemAdmittedV1(prepared))
    }

    /// Validate every actual returned byte and the complete successor state
    /// before append. The same pure checks run during cold replay without HIA.
    pub fn commit_mem(
        &mut self,
        proposal: CellMemProposalV1,
    ) -> Result<CellMemReceiptV1, CellExecutionError> {
        self.require_healthy()?;
        if let Some(receipt) = self.mem_owner.check_commit(&proposal)? {
            return Ok(receipt);
        }
        let index = self
            .mem_owner
            .index(&proposal.prepared.input.snapshot.scope)?;
        let payload = codec::commit(index, &proposal)?;
        self.persist(payload)?;
        match self.mem_owner.commit(proposal) {
            Ok(receipt) => Ok(receipt),
            Err(error) => {
                self.healthy = false;
                Err(error)
            }
        }
    }

    fn require_mem_result_owner(&self) -> Result<(), CellExecutionError> {
        self.require_healthy()?;
        if self.current.is_some()
            || self.header.len() != 40
            || !self.header.starts_with(MAGIC)
        {
            return Err(CellExecutionError::JournalCorrupt);
        }
        if self
            .witness
            .current()
            .map_err(|_| CellExecutionError::OwnerUnavailable)?
            != self.head
        {
            return Err(CellExecutionError::CommitUncertain);
        }
        Ok(())
    }

    /// Seal a fully validated native result for the current durable pending
    /// operation. This writes nothing. The host must durably retain the returned
    /// material before treating a crash as recoverable without another dispatch.
    pub fn seal_mem_result(
        &self,
        proposal: &CellMemProposalV1,
    ) -> Result<CellMemResultMaterialV1, CellExecutionError> {
        self.require_mem_result_owner()?;
        if self.mem_owner.check_commit(proposal)?.is_some() {
            return Err(CellExecutionError::OperationAlreadyCommitted);
        }
        let index = self
            .mem_owner
            .index(&proposal.prepared.input.snapshot.scope)?;
        CellMemResultMaterialV1::seal(&self.header, index, proposal)
    }

    /// Check retained material against this owner and return its original input.
    /// This runs the same complete proposal/return/receipt checks as readback,
    /// without writing, recovering, clearing pending or granting a dispatch token.
    /// Consumers can bind their original context before submitting any commit.
    pub fn checked_mem_result_input(
        &self,
        material: &CellMemResultMaterialV1,
    ) -> Result<CellMemStepInputV1, CellExecutionError> {
        self.require_mem_result_owner()?;
        let proposal = material.proposal(&self.header, &self.mem_specs)?;
        self.mem_owner.check_commit(&proposal)?;
        Ok(proposal.prepared.input)
    }

    /// Consume retained original results through the existing commit checks.
    /// No execution token or native/model port is reconstructed. An identical
    /// completed receipt returns without changing current state or newer pending
    /// work, even after other partitions have advanced the shared journal.
    pub fn commit_mem_readback(
        &mut self,
        material: &CellMemResultMaterialV1,
    ) -> Result<CellMemReceiptV1, CellExecutionError> {
        self.require_mem_result_owner()?;
        let proposal = material.proposal(&self.header, &self.mem_specs)?;
        self.commit_mem(proposal)
    }

    pub fn mem_snapshot(
        &self,
        scope: &CellScopeV1,
    ) -> Result<CellMemSnapshotV1, CellExecutionError> {
        self.require_healthy()?;
        self.mem_owner.snapshot(scope)
    }

    /// An unresolved input is evidence of intent, never permission to redispatch.
    pub fn pending_mem(
        &self,
        scope: &CellScopeV1,
    ) -> Result<Option<CellMemStepInputV1>, CellExecutionError> {
        self.require_healthy()?;
        self.mem_owner.pending(scope)
    }

    pub fn lookup_mem(
        &self,
        scope: &CellScopeV1,
        operation: &StableId,
        digest: Digest32,
    ) -> Result<Option<CellMemReceiptV1>, CellExecutionError> {
        self.require_healthy()?;
        self.mem_owner.lookup(scope, operation, digest)
    }

    /// Invalidate the old source and all prepared work. This owner epoch change
    /// creates fresh local register epochs; it is distinct from a MEM RESET.
    pub fn reset_mem_at_frontier(
        &mut self,
        scope: &CellScopeV1,
        frontier: Digest32,
        epoch: u64,
    ) -> Result<(), CellExecutionError> {
        self.require_healthy()?;
        self.mem_owner.check_reset(scope, frontier, epoch)?;
        let payload = codec::reset(self.mem_owner.index(scope)?, frontier, epoch)?;
        self.check_reserved_capacity(payload.len(), self.pending_record_reservations())?;
        self.persist(payload)?;
        if let Err(error) = self.mem_owner.reset(scope, frontier, epoch) {
            self.healthy = false;
            return Err(error);
        }
        Ok(())
    }
}

pub(super) fn apply_record(
    payload: &[u8],
    header: &[u8],
    specs: &[CellJournalPartitionV1],
    mem_specs: &[CellMemJournalPartitionV1],
    owner: &mut CellPartitionOwnerV1,
    memory: &mut CellMemStoreV1,
) -> Result<(), CellExecutionError> {
    if payload.first() == Some(&codec::TAG) {
        if !header.starts_with(MAGIC) {
            return Err(CellExecutionError::JournalCorrupt);
        }
        codec::apply(payload, mem_specs, memory)
    } else {
        crate::cell_journal_codec::apply_record(payload, specs, owner)
    }
}

/// Cold recovery and historical scans enforce the same CJ04/CJ05 reservation bound.
pub(super) fn check_replayed_capacity(
    header: &[u8],
    sequence: u64,
    length: u64,
    max_records: usize,
    reservations: usize,
) -> Result<(), CellExecutionError> {
    let reserved = reservations as u64;
    if (header.starts_with(MAGIC) || header.starts_with(super::split::MAGIC))
        && (sequence + reserved > max_records as u64
            || length + reserved * (MAX_FRAME_BYTES as u64 + 36) > MAX_JOURNAL_BYTES)
    {
        return Err(CellExecutionError::CapacityExceeded);
    }
    Ok(())
}
