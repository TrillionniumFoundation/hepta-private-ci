use std::collections::BTreeMap;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::LogicalSequence;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use super::ProductionOwnerError;
use super::StateCommitReceiptV1;
use super::StateTombstoneReceiptV1;

#[derive(Clone, Debug)]
struct StateEntryV1 {
    receipt: StateCommitReceiptV1,
    bytes: Vec<u8>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct StateCheckpointSnapshotV1 {
    pub entries: Vec<(StateCommitReceiptV1, Vec<u8>)>,
    pub tombstones: Vec<StateTombstoneReceiptV1>,
    /// The active head is separate from append-only history.  Rollback moves
    /// this pointer to an existing predecessor while retaining every receipt
    /// so sequence numbers, signatures and tombstone evidence cannot be
    /// reused after a restart.
    pub active_heads: Vec<(StableId, Digest32)>,
}

#[derive(Clone, Debug)]
pub struct StateCheckpointOwnerV1 {
    owner_id: StableId,
    signing_key: SigningKey,
    entries: BTreeMap<StableId, Vec<StateEntryV1>>,
    tombstones: BTreeMap<StableId, StateTombstoneReceiptV1>,
    active_heads: BTreeMap<StableId, Digest32>,
}

impl StateCheckpointOwnerV1 {
    pub fn new(owner_id: StableId, signing_key: SigningKey) -> Result<Self, ProductionOwnerError> {
        if owner_id.as_str().is_empty() {
            return Err(ProductionOwnerError::InvalidReceipt);
        }
        Ok(Self {
            owner_id,
            signing_key,
            entries: BTreeMap::new(),
            tombstones: BTreeMap::new(),
            active_heads: BTreeMap::new(),
        })
    }

    #[allow(clippy::too_many_arguments)]
    pub fn commit(
        &mut self,
        operation_id: StableId,
        cell_id: StableId,
        generation: Generation,
        state_schema_digest: Digest32,
        predecessor_state_digest: Digest32,
        bytes: Vec<u8>,
        host_evidence_digest: Option<Digest32>,
        observer_evidence_digest: Option<Digest32>,
    ) -> Result<StateCommitReceiptV1, ProductionOwnerError> {
        if state_schema_digest.is_zero() || bytes.is_empty() {
            return Err(ProductionOwnerError::InvalidReceipt);
        }
        if self.tombstones.contains_key(&cell_id) {
            return Err(ProductionOwnerError::StateTombstoned(cell_id));
        }
        // Validate against the immutable current state before ever creating
        // a history entry. A rejected first commit must leave no ghost cell
        // that can later be tombstoned or exported as a partial snapshot.
        let history = self.entries.get(&cell_id);
        if let Some(existing) = history.and_then(|history| {
            history
                .iter()
                .find(|entry| entry.receipt.operation_id == operation_id)
        }) {
            if existing.bytes == bytes
                && existing.receipt.generation == generation
                && existing.receipt.state_schema_digest == state_schema_digest
                && existing.receipt.predecessor_state_digest == predecessor_state_digest
                && existing.receipt.host_evidence_digest == host_evidence_digest
                && existing.receipt.observer_evidence_digest == observer_evidence_digest
            {
                return Ok(existing.receipt.clone());
            }
            return Err(ProductionOwnerError::StateConflict(cell_id));
        }
        let active_head = self.active_heads.get(&cell_id).copied().or_else(|| {
            history.and_then(|history| history.last().map(|entry| entry.receipt.state_digest))
        });
        if let Some(active_head) = active_head {
            let active_generation = history
                .and_then(|history| {
                    history
                        .iter()
                        .find(|entry| entry.receipt.state_digest == active_head)
                })
                .map(|entry| entry.receipt.generation)
                .ok_or(ProductionOwnerError::StateConflict(cell_id.clone()))?;
            // A byte-identical state can be committed in a newer generation.
            // Never resolve its generation from the first matching digest: an
            // older signed receipt with the same bytes must not reopen an old
            // generation after cutover or rollback.
            let highest_signed_generation = history
                .and_then(|history| history.iter().map(|entry| entry.receipt.generation).max())
                .ok_or(ProductionOwnerError::StateConflict(cell_id.clone()))?;
            if predecessor_state_digest != active_head
                || generation < active_generation
                || generation < highest_signed_generation
            {
                return Err(ProductionOwnerError::StateConflict(cell_id));
            }
        } else if !predecessor_state_digest.is_zero() {
            return Err(ProductionOwnerError::StateConflict(cell_id));
        }
        let sequence = LogicalSequence::new(
            u64::try_from(history.map_or(0, |history| history.len()))
                .map_err(|_| ProductionOwnerError::InvalidSequence)?
                .checked_add(1)
                .ok_or(ProductionOwnerError::InvalidSequence)?,
        )
        .map_err(|_| ProductionOwnerError::InvalidSequence)?;
        let mut receipt = StateCommitReceiptV1 {
            operation_id,
            cell_id,
            generation,
            state_schema_digest,
            predecessor_state_digest,
            state_digest: Digest32::of_bytes(&bytes),
            encoded_size_bytes: bytes.len() as u64,
            sequence,
            owner_id: self.owner_id.clone(),
            host_evidence_digest,
            observer_evidence_digest,
            authority: AuthorityPosture::DENY_ALL,
            receipt_digest: Digest32::ZERO,
            signature: [0; 64],
        };
        receipt.receipt_digest = receipt.content_digest();
        receipt.signature = self.signing_key.sign(&receipt.signing_bytes()).to_bytes();
        self.entries
            .entry(receipt.cell_id.clone())
            .or_default()
            .push(StateEntryV1 {
                receipt: receipt.clone(),
                bytes,
            });
        self.active_heads
            .insert(receipt.cell_id.clone(), receipt.state_digest);
        Ok(receipt)
    }

    pub fn reload(
        &self,
        cell_id: &StableId,
        receipt: &StateCommitReceiptV1,
    ) -> Result<Vec<u8>, ProductionOwnerError> {
        // Serving a tombstoned cell must not recover historical bytes.
        if self.tombstones.contains_key(cell_id) {
            return Err(ProductionOwnerError::StateTombstoned(cell_id.clone()));
        }
        receipt.verify(&self.signing_key.verifying_key())?;
        let entry = self
            .entries
            .get(cell_id)
            .and_then(|history| history.iter().find(|entry| entry.receipt == *receipt))
            .ok_or_else(|| ProductionOwnerError::StateNotFound(cell_id.clone()))?;
        if Digest32::of_bytes(&entry.bytes) != receipt.state_digest
            || entry.bytes.len() as u64 != receipt.encoded_size_bytes
        {
            return Err(ProductionOwnerError::InvalidReceipt);
        }
        Ok(entry.bytes.clone())
    }

    /// Restore only the active state for serving. The ordinary `reload`
    /// method can inspect historical signed bytes for audit/replay, but
    /// production inference must never load a non-active predecessor or a
    /// superseded generation simply because its signature is valid.
    pub fn reload_active(
        &self,
        cell_id: &StableId,
        receipt: &StateCommitReceiptV1,
    ) -> Result<Vec<u8>, ProductionOwnerError> {
        if self.tombstones.contains_key(cell_id) {
            return Err(ProductionOwnerError::StateTombstoned(cell_id.clone()));
        }
        let active_digest = self
            .active_heads
            .get(cell_id)
            .copied()
            .ok_or_else(|| ProductionOwnerError::StateNotFound(cell_id.clone()))?;
        let maximum_matching_generation = self
            .entries
            .get(cell_id)
            .and_then(|history| {
                history
                    .iter()
                    .filter(|entry| entry.receipt.state_digest == active_digest)
                    .map(|entry| entry.receipt.generation)
                    .max()
            })
            .ok_or_else(|| ProductionOwnerError::StateNotFound(cell_id.clone()))?;
        if receipt.state_digest != active_digest
            || receipt.generation != maximum_matching_generation
        {
            return Err(ProductionOwnerError::StateConflict(cell_id.clone()));
        }
        self.reload(cell_id, receipt)
    }

    pub fn rollback(
        &mut self,
        cell_id: &StableId,
        target: &StateCommitReceiptV1,
    ) -> Result<Vec<u8>, ProductionOwnerError> {
        // Tombstones are terminal, including for an old but valid signed target.
        if self.tombstones.contains_key(cell_id) {
            return Err(ProductionOwnerError::StateTombstoned(cell_id.clone()));
        }
        target.verify(&self.signing_key.verifying_key())?;
        let history = self
            .entries
            .get_mut(cell_id)
            .ok_or_else(|| ProductionOwnerError::StateNotFound(cell_id.clone()))?;
        let target_index = history
            .iter()
            .position(|entry| entry.receipt == *target)
            .ok_or_else(|| ProductionOwnerError::StateNotFound(cell_id.clone()))?;
        let bytes = history[target_index].bytes.clone();
        self.active_heads
            .insert(cell_id.clone(), target.state_digest);
        Ok(bytes)
    }

    pub fn tombstone(
        &mut self,
        cell_id: StableId,
        generation: Generation,
        reason_digest: Digest32,
    ) -> Result<StateTombstoneReceiptV1, ProductionOwnerError> {
        self.tombstone_with_evidence(cell_id, generation, reason_digest, None, None)
    }

    #[allow(clippy::too_many_arguments)]
    pub fn tombstone_with_evidence(
        &mut self,
        cell_id: StableId,
        generation: Generation,
        reason_digest: Digest32,
        host_evidence_digest: Option<Digest32>,
        observer_evidence_digest: Option<Digest32>,
    ) -> Result<StateTombstoneReceiptV1, ProductionOwnerError> {
        if reason_digest.is_zero()
            || !self
                .entries
                .get(&cell_id)
                .is_some_and(|history| !history.is_empty())
        {
            return Err(ProductionOwnerError::StateNotFound(cell_id));
        }
        if self.tombstones.contains_key(&cell_id) {
            return Err(ProductionOwnerError::StateTombstoned(cell_id));
        }
        // A retirement generation may never precede a signed generation that
        // this owner already committed, even when the active head was rolled back.
        if self.entries[&cell_id]
            .iter()
            .any(|entry| entry.receipt.generation > generation)
        {
            return Err(ProductionOwnerError::StateConflict(cell_id));
        }
        let mut receipt = StateTombstoneReceiptV1 {
            cell_id: cell_id.clone(),
            generation,
            reason_digest,
            owner_id: self.owner_id.clone(),
            host_evidence_digest,
            observer_evidence_digest,
            authority: AuthorityPosture::DENY_ALL,
            receipt_digest: Digest32::ZERO,
            signature: [0; 64],
        };
        receipt.receipt_digest = receipt.content_digest();
        receipt.signature = self.signing_key.sign(&receipt.signing_bytes()).to_bytes();
        self.tombstones.insert(cell_id, receipt.clone());
        Ok(receipt)
    }

    #[must_use]
    pub fn snapshot(&self) -> StateCheckpointSnapshotV1 {
        let entries = self
            .entries
            .values()
            .flat_map(|history| {
                history
                    .iter()
                    .map(|entry| (entry.receipt.clone(), entry.bytes.clone()))
            })
            .collect();
        let tombstones = self.tombstones.values().cloned().collect();
        let active_heads = self
            .active_heads
            .iter()
            .map(|(cell_id, digest)| (cell_id.clone(), *digest))
            .collect();
        StateCheckpointSnapshotV1 {
            entries,
            tombstones,
            active_heads,
        }
    }

    pub fn from_snapshot(
        snapshot: StateCheckpointSnapshotV1,
        owner_id: StableId,
        signing_key: SigningKey,
    ) -> Result<Self, ProductionOwnerError> {
        let expected_active_heads = snapshot.active_heads.clone();
        let mut owner = Self::new(owner_id, signing_key)?;
        for (receipt, bytes) in snapshot.entries {
            receipt.verify(&owner.signing_key.verifying_key())?;
            if receipt.owner_id != owner.owner_id
                || Digest32::of_bytes(&bytes) != receipt.state_digest
                || bytes.len() as u64 != receipt.encoded_size_bytes
            {
                return Err(ProductionOwnerError::InvalidReceipt);
            }
            let history = owner.entries.entry(receipt.cell_id.clone()).or_default();
            // All signed events must be present in sequence. A missing signed
            // middle event is not an acceptable predecessor on clean reopen.
            let next_sequence = u64::try_from(history.len())
                .ok()
                .and_then(|value| value.checked_add(1))
                .ok_or(ProductionOwnerError::InvalidReceipt)?;
            if receipt.sequence.get() != next_sequence
                || history
                    .iter()
                    .any(|entry| entry.receipt.operation_id == receipt.operation_id)
            {
                return Err(ProductionOwnerError::InvalidReceipt);
            }
            // Successors can refer to any *earlier* signed state following a
            // rollback, but never to an absent, future or later-generation state.
            if history.is_empty() {
                if !receipt.predecessor_state_digest.is_zero() {
                    return Err(ProductionOwnerError::InvalidReceipt);
                }
            } else if !history.iter().any(|entry| {
                entry.receipt.state_digest == receipt.predecessor_state_digest
                    && entry.receipt.generation <= receipt.generation
            }) {
                return Err(ProductionOwnerError::InvalidReceipt);
            }
            // Generation fencing is monotonic across the entire signed
            // append-only history, not only across the active rollback head.
            if history
                .last()
                .is_some_and(|entry| entry.receipt.generation > receipt.generation)
            {
                return Err(ProductionOwnerError::InvalidReceipt);
            }
            history.push(StateEntryV1 { receipt, bytes });
        }
        if owner
            .entries
            .keys()
            .any(|cell_id| !expected_active_heads.iter().any(|(id, _)| id == cell_id))
        {
            return Err(ProductionOwnerError::InvalidReceipt);
        }
        for receipt in snapshot.tombstones {
            receipt.verify(&owner.signing_key.verifying_key())?;
            let history = owner
                .entries
                .get(&receipt.cell_id)
                .ok_or(ProductionOwnerError::InvalidReceipt)?;
            if receipt.owner_id != owner.owner_id
                || receipt.reason_digest.is_zero()
                || history
                    .iter()
                    .any(|entry| entry.receipt.generation > receipt.generation)
                || owner.tombstones.contains_key(&receipt.cell_id)
            {
                return Err(ProductionOwnerError::InvalidReceipt);
            }
            owner.tombstones.insert(receipt.cell_id.clone(), receipt);
        }
        for (cell_id, active_head) in snapshot.active_heads {
            let history = owner
                .entries
                .get(&cell_id)
                .ok_or(ProductionOwnerError::InvalidReceipt)?;
            if !history
                .iter()
                .any(|entry| entry.receipt.state_digest == active_head)
            {
                return Err(ProductionOwnerError::InvalidReceipt);
            }
            if owner.active_heads.insert(cell_id, active_head).is_some() {
                return Err(ProductionOwnerError::InvalidReceipt);
            }
        }
        Ok(owner)
    }
}
