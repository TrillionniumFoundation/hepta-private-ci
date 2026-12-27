//! Opt-in host-owned cursor for one frozen learning iteration. A reservation
//! is durable before the caller can send work to an existing stage owner.
//! Only the host can authenticate those owners and retain an independent,
//! non-rollbackable witness. This module does not grant adoption or dispatch.
use codex_hepta_learning_artifacts::CellCompatibilityBundleV1;
use codex_hepta_learning_artifacts::FrozenLearningScopeV2;
use codex_hepta_learning_artifacts::LearningIterationCoordinatorV1 as Coordinator;
use codex_hepta_learning_artifacts::LearningIterationError;
use codex_hepta_learning_artifacts::LearningIterationOwnersV1;
use codex_hepta_learning_artifacts::LearningIterationReceiptV1 as Receipt;
use codex_hepta_learning_artifacts::LearningIterationRequestV1;
use codex_hepta_learning_artifacts::LearningIterationSnapshotV1;
use codex_hepta_learning_artifacts::LearningIterationStageV1 as Stage;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::FileAnchorWitnessStore;
use codex_hepta_neuron::JournalAnchor;
use codex_hepta_neuron::JournalScope;
use codex_hepta_types::Digest32;
use std::fs::File;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;

#[path = "learning_owner_codec.rs"]
mod codec;

const STAGES: usize = 7;
const RECORDS: usize = 2 * STAGES + 1;

/// Supply the same independent, trusted inputs on every restart. One journal
/// per operation. Its witness must be outside the payload rollback domain.
#[derive(Clone, Debug)]
pub struct AgentdLearningBindingV1 {
    pub request: LearningIterationRequestV1,
    pub owners: LearningIterationOwnersV1,
    pub scope: FrozenLearningScopeV2,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum AgentdLearningActionV1 {
    /// New durable reservation. Only this return allows a first dispatch.
    Start(Stage),
    /// Query the original operation and predecessor. Never reissue on silence.
    ReadBack(Stage),
    /// A selection AND next task receipt were both acknowledged.
    Complete,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum AgentdLearningErrorV1 {
    Rejected(LearningIterationError),
    InvalidJournal,
    Unavailable,
    Unreserved,
    ConflictingTail,
    /// No decisions may be taken on this handle until recovery.
    Indeterminate,
}

use AgentdLearningActionV1 as Action;
use AgentdLearningErrorV1 as Error;

impl From<LearningIterationError> for Error {
    fn from(value: LearningIterationError) -> Self {
        Self::Rejected(value)
    }
}

/// The caller provides dedicated, independently provisioned regular files
/// opened read/write without append. Keep exclusive ownership of both handles.
/// An acknowledged receipt is never inferred from an unacknowledged slot.
pub struct AgentdLearningOwnerV1 {
    state: Coordinator,
    binding: Digest32,
    payload: File,
    witness: FileAnchorWitnessStore,
    anchor: JournalAnchor,
    uncertain: bool,
}

fn anchor(state: &Coordinator, binding: Digest32, reserved: bool) -> JournalAnchor {
    let snapshot = state.snapshot();
    let sequence = 1 + 2 * snapshot.receipts.len() as u64 + u64::from(reserved);
    JournalAnchor {
        sequence,
        checkpoint_digest: Digest32::of_parts(&[
            b"hepta.agentd.learning-intent.v1\0",
            binding.as_array(),
            &sequence.to_be_bytes(),
            snapshot.head_digest.as_array(),
        ]),
    }
}

fn open(
    payload: &File,
    external: File,
    initial: AgentdLearningBindingV1,
    create: bool,
) -> Result<(Coordinator, Digest32, FileAnchorWitnessStore, u64), Error> {
    let binding = initial.scope.binding();
    let scope = JournalScope {
        scope_digest: binding,
        objective_digest: initial.request.envelope.objective_digest,
    };
    let generation = initial.request.selected_bundle.generation;
    let state =
        Coordinator::new(initial.request, initial.owners)?.with_frozen_scope(initial.scope)?;
    payload.try_lock().map_err(|_| Error::Unavailable)?;
    let metadata = payload.metadata().map_err(|_| Error::Unavailable)?;
    let empty = external.metadata().map_err(|_| Error::Unavailable)?.len() == 0;
    if !metadata.is_file() || empty != create || (create && metadata.len() != 0) {
        return Err(Error::InvalidJournal);
    }
    let witness = FileAnchorWitnessStore::open(external, scope, generation, RECORDS)
        .map_err(|_| Error::Unavailable)?;
    Ok((state, binding, witness, metadata.len()))
}

impl AgentdLearningOwnerV1 {
    pub fn initialize(
        payload: File,
        external: File,
        initial: AgentdLearningBindingV1,
    ) -> Result<Self, Error> {
        let (state, binding, mut witness, _) = open(&payload, external, initial, true)?;
        let first = anchor(&state, binding, false);
        witness
            .compare_and_swap(None, first)
            .map_err(|_| Error::Indeterminate)?;
        Ok(Self {
            state,
            binding,
            payload,
            witness,
            anchor: first,
            uncertain: false,
        })
    }

    /// Reconstitute only confirmed observations, with their original timestamps
    /// and frozen scope. This path never calls an external stage owner.
    pub fn recover(
        mut payload: File,
        external: File,
        initial: AgentdLearningBindingV1,
    ) -> Result<Self, Error> {
        let (mut state, binding, witness, len) = open(&payload, external, initial, false)?;
        let current = witness
            .current()
            .map_err(|_| Error::Unavailable)?
            .ok_or(Error::InvalidJournal)?;
        let reserved = current.sequence.is_multiple_of(2);
        let count = (current
            .sequence
            .checked_sub(1)
            .ok_or(Error::InvalidJournal)?)
            / 2;
        let size = codec::SIZE as u64;
        if current.sequence > RECORDS as u64
            || len < count * size
            || len > (count + u64::from(reserved)) * size
        {
            return Err(Error::InvalidJournal);
        }
        payload.rewind().map_err(|_| Error::Unavailable)?;
        let mut bytes = [0; codec::SIZE];
        for _ in 0..count {
            payload
                .read_exact(&mut bytes)
                .map_err(|_| Error::InvalidJournal)?;
            let receipt = codec::decode(state.snapshot(), &bytes)?;
            let stamp = receipt.observed_unix_seconds;
            state.record(receipt, stamp)?;
        }
        if current != anchor(&state, binding, reserved)
            || (reserved && state.next_stage().is_none())
        {
            return Err(Error::InvalidJournal);
        }
        Ok(Self {
            state,
            binding,
            payload,
            witness,
            anchor: current,
            uncertain: false,
        })
    }

    pub fn snapshot(&self) -> Result<&LearningIterationSnapshotV1, Error> {
        if self.uncertain {
            return Err(Error::Indeterminate);
        }
        Ok(self.state.snapshot())
    }

    /// Expose the selected bundle only after the selection owner has spoken.
    /// An adoption or a state migration still needs its original authorities.
    pub fn selected(&self) -> Result<Option<&CellCompatibilityBundleV1>, Error> {
        self.snapshot()?;
        Ok(
            if matches!(self.state.next_stage(), Some(Stage::NextUse) | None) {
                self.state.next_task_bundle()
            } else {
                None
            },
        )
    }

    fn advance(&mut self, next: JournalAnchor) -> Result<(), Error> {
        self.uncertain = true;
        self.witness
            .compare_and_swap(Some(self.anchor), next)
            .map_err(|_| Error::Indeterminate)?;
        self.anchor = next;
        self.uncertain = false;
        Ok(())
    }

    pub(crate) fn scope_binding(&self) -> Digest32 {
        self.binding
    }

    pub(crate) fn needs_first_dispatch(&self) -> Result<bool, Error> {
        self.snapshot()?;
        Ok(!self.anchor.sequence.is_multiple_of(2) && self.state.next_stage().is_some())
    }

    /// A pending reservation remains readable even after expiry. A fresh one
    /// cannot be issued at or past the request deadline.
    pub fn reserve(&mut self, now: u64) -> Result<Action, Error> {
        let snapshot = self.snapshot()?;
        let Some(stage) = self.state.next_stage() else {
            return Ok(Action::Complete);
        };
        if self.anchor.sequence.is_multiple_of(2) {
            return Ok(Action::ReadBack(stage));
        }
        if now >= snapshot.request.envelope.expiry_unix_seconds {
            return Err(LearningIterationError::DeadlineExceeded.into());
        }
        if now == 0
            || snapshot
                .receipts
                .last()
                .is_some_and(|r| r.observed_unix_seconds > now)
        {
            return Err(LearningIterationError::InvalidTimestamp.into());
        }
        self.advance(anchor(&self.state, self.binding, true))?;
        Ok(Action::Start(stage))
    }

    /// Consume a host-authenticated receipt from the designated owner. Returns
    /// false on exact last-receipt redelivery, including during a later reservation.
    /// An unconfirmed partial write may only be completed with identical bytes.
    pub fn acknowledge(&mut self, receipt: Receipt, now: u64) -> Result<bool, Error> {
        let snapshot = self.snapshot()?;
        if snapshot.receipts.last() == Some(&receipt) {
            return Ok(false);
        }
        if !self.anchor.sequence.is_multiple_of(2) {
            return Err(Error::Unreserved);
        }
        let start = snapshot.receipts.len() as u64 * codec::SIZE as u64;
        let mut next = self.state.clone();
        next.record(receipt.clone(), now)?;
        let bytes = codec::encode(&receipt)?;
        if codec::decode(snapshot, &bytes)? != receipt {
            return Err(Error::InvalidJournal);
        }
        let len = self
            .payload
            .metadata()
            .map_err(|_| Error::Unavailable)?
            .len();
        let offset = len
            .checked_sub(start)
            .filter(|n| *n <= codec::SIZE as u64)
            .ok_or(Error::InvalidJournal)? as usize;
        self.payload
            .seek(SeekFrom::Start(start))
            .map_err(|_| Error::Unavailable)?;
        let mut tail = [0; codec::SIZE];
        self.payload
            .read_exact(&mut tail[..offset])
            .map_err(|_| Error::Unavailable)?;
        if tail[..offset] != bytes[..offset] {
            return Err(Error::ConflictingTail);
        }
        self.uncertain = true;
        self.payload
            .write_all(&bytes[offset..])
            .map_err(|_| Error::Indeterminate)?;
        self.payload.sync_all().map_err(|_| Error::Indeterminate)?;
        self.payload
            .seek(SeekFrom::Start(start))
            .map_err(|_| Error::Indeterminate)?;
        self.payload
            .read_exact(&mut tail)
            .map_err(|_| Error::Indeterminate)?;
        if tail != bytes {
            return Err(Error::Indeterminate);
        }
        self.advance(anchor(&next, self.binding, false))?;
        self.state = next;
        Ok(true)
    }
}

#[cfg(test)]
#[path = "learning_owner_tests.rs"]
mod tests;
