//! Opt-in serial forecast persistence for a host with two dedicated file
//! handles. The independent witness selects the live slot. A newer payload
//! without an acknowledgement is not a committed observation.
use super::AgentdForecastFeedbackV1 as Feedback;
use super::AgentdForecastHistoryV1 as History;
use super::AgentdForecastKernelV1 as Kernel;
use super::AgentdPreparedCellRunV1;
use super::AgentdSparseMemForecastV1 as Forecast;
use super::Digest32;
use super::Error;
use super::StableId;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::FileAnchorWitnessStore;
use codex_hepta_neuron::JournalAnchor;
use codex_hepta_neuron::JournalScope;
use codex_hepta_types::Generation;
use std::fs::File;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;

#[path = "intelligence_forecast_read.rs"]
mod partition;
pub use partition::AgentdForecastReadIntentV1;

const MAGIC: &[u8; 8] = b"HFPW0001";
const SLOT: usize = 544;
const HEADER: usize = 18;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum AgentdForecastStorageErrorV1 {
    Rejected(Error),
    Unavailable,
    InvalidCheckpoint,
    Full,
    /// Stop using this handle and recover against the independent witness.
    Indeterminate,
}

use AgentdForecastStorageErrorV1 as Storage;

impl From<Error> for Storage {
    fn from(value: Error) -> Self {
        Self::Rejected(value)
    }
}

/// The host chooses the stable scope and generation, and supplies authorized
/// handles. The files may not be shared with the Sparse/MEM source journal.
pub struct AgentdForecastBindingV1 {
    pub scope: JournalScope,
    pub generation: Generation,
    /// Host limit on acknowledgements, including initialization. Maximum 4096.
    pub max_records: usize,
    pub positive: StableId,
    pub negative: StableId,
}

/// This value owns two exclusive locks. It publishes no external effect and
/// has no authority to authenticate the outcome. The host must keep the
/// witness outside the payload rollback domain and durably name both files.
pub struct AgentdForecastOwnerV1 {
    payload: File,
    witness: FileAnchorWitnessStore,
    anchor: JournalAnchor,
    history: History,
    scope: JournalScope,
    generation: Generation,
    capacity: usize,
    uncertain: bool,
}

fn slot(sequence: u64) -> SeekFrom {
    SeekFrom::Start(((sequence - 1) % 2) * SLOT as u64)
}

fn write_slot(
    payload: &mut File,
    sequence: u64,
    history: &History,
) -> Result<JournalAnchor, Storage> {
    let mut block = [0_u8; SLOT];
    let snapshot = history.checkpoint_bytes();
    let n = u16::try_from(snapshot.len()).map_err(|_| Storage::InvalidCheckpoint)?;
    block[..8].copy_from_slice(MAGIC);
    block[8..16].copy_from_slice(&sequence.to_be_bytes());
    block[16..HEADER].copy_from_slice(&n.to_be_bytes());
    block
        .get_mut(HEADER..HEADER + snapshot.len())
        .ok_or(Storage::InvalidCheckpoint)?
        .copy_from_slice(&snapshot);
    payload
        .seek(slot(sequence))
        .map_err(|_| Storage::Indeterminate)?;
    payload
        .write_all(&block)
        .map_err(|_| Storage::Indeterminate)?;
    payload.sync_all().map_err(|_| Storage::Indeterminate)?;
    let mut stored = [0_u8; SLOT];
    if payload
        .metadata()
        .map_err(|_| Storage::Indeterminate)?
        .len()
        > 2 * SLOT as u64
    {
        return Err(Storage::Indeterminate);
    }
    payload
        .seek(slot(sequence))
        .map_err(|_| Storage::Indeterminate)?;
    payload
        .read_exact(&mut stored)
        .map_err(|_| Storage::Indeterminate)?;
    if stored != block {
        return Err(Storage::Indeterminate);
    }
    Ok(JournalAnchor {
        sequence,
        checkpoint_digest: Digest32::of_bytes(&block),
    })
}

fn lock(payload: &File) -> Result<u64, Storage> {
    payload.try_lock().map_err(|_| Storage::Unavailable)?;
    let info = payload.metadata().map_err(|_| Storage::Unavailable)?;
    if !info.is_file() || info.len() > 2 * SLOT as u64 {
        return Err(Storage::InvalidCheckpoint);
    }
    Ok(info.len())
}

impl AgentdForecastOwnerV1 {
    /// Provision only a new pair. Never initialize over a prior state.
    pub fn initialize(
        mut payload: File,
        external: File,
        binding: AgentdForecastBindingV1,
    ) -> Result<Self, Storage> {
        let history = History::new(binding.positive, binding.negative)?;
        if lock(&payload)? != 0 || external.metadata().map_err(|_| Storage::Unavailable)?.len() != 0
        {
            return Err(Storage::InvalidCheckpoint);
        }
        let mut witness = FileAnchorWitnessStore::open(
            external,
            binding.scope,
            binding.generation,
            binding.max_records,
        )
        .map_err(|_| Storage::Unavailable)?;
        if witness
            .current()
            .map_err(|_| Storage::Unavailable)?
            .is_some()
        {
            return Err(Storage::InvalidCheckpoint);
        }
        let anchor = write_slot(&mut payload, /*sequence*/ 1, &history)?;
        witness
            .compare_and_swap(None, anchor)
            .map_err(|_| Storage::Indeterminate)?;
        Ok(Self {
            payload,
            witness,
            anchor,
            history,
            scope: binding.scope,
            generation: binding.generation,
            capacity: binding.max_records,
            uncertain: false,
        })
    }

    /// Use only the acknowledged slot, including after an interrupted write
    /// of the inactive slot. Missing or damaged current bytes are an error.
    pub fn recover(
        mut payload: File,
        external: File,
        binding: AgentdForecastBindingV1,
    ) -> Result<Self, Storage> {
        if lock(&payload)? < SLOT as u64
            || external.metadata().map_err(|_| Storage::Unavailable)?.len() == 0
        {
            return Err(Storage::InvalidCheckpoint);
        }
        let witness = FileAnchorWitnessStore::open(
            external,
            binding.scope,
            binding.generation,
            binding.max_records,
        )
        .map_err(|_| Storage::Unavailable)?;
        let anchor = witness
            .current()
            .map_err(|_| Storage::Unavailable)?
            .ok_or(Storage::InvalidCheckpoint)?;
        let mut block = [0_u8; SLOT];
        payload
            .seek(slot(anchor.sequence))
            .map_err(|_| Storage::Unavailable)?;
        payload
            .read_exact(&mut block)
            .map_err(|_| Storage::InvalidCheckpoint)?;
        if Digest32::of_bytes(&block) != anchor.checkpoint_digest
            || &block[..8] != MAGIC
            || block[8..16] != anchor.sequence.to_be_bytes()
        {
            return Err(Storage::InvalidCheckpoint);
        }
        let n = usize::from(u16::from_be_bytes([block[16], block[17]]));
        let bytes = block
            .get(HEADER..HEADER + n)
            .ok_or(Storage::InvalidCheckpoint)?;
        if block[HEADER + n..].iter().any(|&b| b != 0) {
            return Err(Storage::InvalidCheckpoint);
        }
        let history = History::from_checkpoint(
            binding.positive,
            binding.negative,
            Digest32::of_bytes(bytes),
            bytes,
        )?;
        if history.pending().is_some() && anchor.sequence >= binding.max_records as u64 {
            return Err(Storage::Full);
        }
        if history.pending().is_some() != anchor.sequence.is_multiple_of(2) {
            return Err(Storage::InvalidCheckpoint);
        }
        Ok(Self {
            payload,
            witness,
            anchor,
            history,
            scope: binding.scope,
            generation: binding.generation,
            capacity: binding.max_records,
            uncertain: false,
        })
    }

    pub fn history(&self) -> Result<&History, Storage> {
        if self.uncertain {
            return Err(Storage::Indeterminate);
        }
        Ok(&self.history)
    }

    pub fn anchor(&self) -> Result<JournalAnchor, Storage> {
        self.history()?;
        Ok(self.anchor)
    }

    /// Test-only observation through the retained witness file description.
    #[cfg(test)]
    pub(crate) fn qualification_witness_bytes(&mut self) -> Result<Vec<u8>, Storage> {
        self.witness
            .qualification_file_bytes(112 + 112 * self.capacity)
            .map_err(|_| Storage::Unavailable)
    }

    fn stage(&self) -> Result<History, Storage> {
        let original = self.history()?;
        let bytes = original.checkpoint_bytes();
        Ok(History::from_checkpoint(
            original.positive.clone(),
            original.negative.clone(),
            Digest32::of_bytes(&bytes),
            &bytes,
        )?)
    }

    fn publish(&mut self, candidate: History) -> Result<JournalAnchor, Storage> {
        if self.history == candidate {
            return Ok(self.anchor);
        }
        let sequence = self.anchor.sequence + 1;
        if sequence + u64::from(candidate.pending().is_some()) > self.capacity as u64 {
            return Err(Storage::Full);
        }
        self.uncertain = true;
        let next = write_slot(&mut self.payload, sequence, &candidate)?;
        self.witness
            .compare_and_swap(Some(self.anchor), next)
            .map_err(|_| Storage::Indeterminate)?;
        self.history = candidate;
        self.anchor = next;
        self.uncertain = false;
        Ok(next)
    }

    /// Reserve witness capacity for the feedback before publishing a question.
    pub fn record(
        &mut self,
        proposal: Forecast,
        prepared: &AgentdPreparedCellRunV1,
    ) -> Result<JournalAnchor, Storage> {
        let mut candidate = self.stage()?;
        if prepared.policy().request.objective_digest != self.scope.objective_digest {
            return Err(Storage::Rejected(Error::Binding));
        }
        candidate.record(proposal, prepared)?;
        self.publish(candidate)
    }

    /// Repeated delivery of the latest receipt has no storage or kernel cost.
    /// Arithmetic performed before an interrupted publication can be repeated.
    pub fn settle(
        &mut self,
        feedback: Feedback,
        kernel: &mut impl Kernel,
    ) -> Result<JournalAnchor, Storage> {
        let mut candidate = self.stage()?;
        candidate.settle(feedback, kernel)?;
        self.publish(candidate)
    }
}
