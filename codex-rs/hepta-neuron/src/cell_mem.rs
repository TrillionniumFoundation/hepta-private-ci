//! Frozen width-one first/latest MEM state. Register bytes retain the HIA V1 ABI.

use crate::CellExecutionError;
use crate::CellScopeV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

pub const CELL_MEM_ABI_V1: &str = "hepta.hia.persistent-register-q24.v1";
pub const CELL_MEM_PAIR_BYTES_V1: usize = 160;
pub(crate) const LIMIT: i32 = 8 << 24;
pub(crate) const MAX: u64 = i64::MAX as u64;

pub(crate) fn word(bytes: &[u8], index: usize) -> u64 {
    let mut raw = [0; 8];
    raw.copy_from_slice(&bytes[index * 8..index * 8 + 8]);
    u64::from_le_bytes(raw)
}

pub(crate) fn decode_register(raw: &[u8; 68]) -> Result<CellMemRegisterV1, CellExecutionError> {
    let generation = word(raw, 2);
    let epoch = word(raw, 3);
    let revision = word(raw, 4);
    let sequence = word(raw, 5);
    let present = word(raw, 6);
    let mut value = [0; 4];
    value.copy_from_slice(&raw[64..]);
    let value = i32::from_le_bytes(value);
    if word(raw, 0) != 1
        || word(raw, 1) != 1
        || word(raw, 7) != 0
        || !(1..=MAX).contains(&generation)
        || !(1..=MAX).contains(&epoch)
        || revision > MAX
        || !(revision..=MAX).contains(&sequence)
        || epoch > revision + 1
        || present > 1
        || (revision == 0 && (epoch, sequence, present) != (1, 0, 0))
        || !(-LIMIT..=LIMIT).contains(&value)
        || (present == 0 && value != 0)
    {
        return Err(CellExecutionError::InvalidInput);
    }
    Ok(CellMemRegisterV1 {
        generation,
        memory_epoch: epoch,
        revision,
        request_sequence: sequence,
        present: present == 1,
        value_q24: value,
    })
}

pub(crate) fn encode_register(value: CellMemRegisterV1) -> [u8; 68] {
    let mut raw = [0; 68];
    for (index, word) in [
        1,
        1,
        value.generation,
        value.memory_epoch,
        value.revision,
        value.request_sequence,
        u64::from(value.present),
        0,
    ]
    .into_iter()
    .enumerate()
    {
        raw[index * 8..index * 8 + 8].copy_from_slice(&word.to_le_bytes());
    }
    raw[64..].copy_from_slice(&value.value_q24.to_le_bytes());
    raw
}

/// This profile reads both slots after HOLD, WRITE or RESET. The host binds
/// actual library bytes; a digest is identity, not execution authority.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellMemDefinitionV1 {
    pub cell_id: StableId,
    pub library_digest: Digest32,
    pub generations: [u64; 2],
}

impl CellMemDefinitionV1 {
    pub fn semantic_digest(&self) -> Result<Digest32, CellExecutionError> {
        if self.library_digest.is_zero() || self.generations.iter().any(|g| !(1..=MAX).contains(g))
        {
            return Err(CellExecutionError::InvalidDefinition);
        }
        let mut bytes = b"hepta.cell.mem-pair.hwr-both-reads.v1".to_vec();
        bytes.extend_from_slice(CELL_MEM_ABI_V1.as_bytes());
        bytes.extend_from_slice(self.library_digest.as_array());
        for generation in self.generations {
            bytes.extend_from_slice(&generation.to_be_bytes());
        }
        bytes.extend_from_slice(self.cell_id.as_str().as_bytes());
        Ok(Digest32::of_bytes(&bytes))
    }
}

/// Observed register fields. Constructing this value does not create a checkpoint.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CellMemRegisterV1 {
    pub generation: u64,
    pub memory_epoch: u64,
    pub revision: u64,
    pub request_sequence: u64,
    pub present: bool,
    pub value_q24: i32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellMemPairStateV1 {
    pub(crate) frames: [[u8; 68]; 2],
    pub(crate) macro_revision: u64,
    pub(crate) macro_sequence: u64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CellMemActionV1 {
    Hold,
    Write(i32),
    Reset,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellMemSnapshotV1 {
    pub scope: CellScopeV1,
    pub definition_digest: Digest32,
    pub source_frontier: Digest32,
    pub writer_epoch: u64,
    pub revision: u64,
    pub checkpoint: CellMemPairStateV1,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellMemStepInputV1 {
    pub operation_id: StableId,
    pub snapshot: CellMemSnapshotV1,
    pub macro_sequence: u64,
    pub action: CellMemActionV1,
}

impl CellMemStepInputV1 {
    /// Identity of the complete scoped request, usable for receipt lookup.
    pub fn digest(&self) -> Digest32 {
        let mut bytes = b"hepta.cell.mem-pair.request.v1".to_vec();
        let s = &self.snapshot;
        for digest in [
            s.scope.digest(),
            s.definition_digest,
            s.source_frontier,
            s.checkpoint.digest(),
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        for value in [s.writer_epoch, s.revision, self.macro_sequence] {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        let (tag, value) = match self.action {
            CellMemActionV1::Hold => (0, 0),
            CellMemActionV1::Write(value) => (1, value),
            CellMemActionV1::Reset => (2, 0),
        };
        bytes.push(tag);
        bytes.extend_from_slice(&value.to_be_bytes());
        bytes.extend_from_slice(self.operation_id.as_str().as_bytes());
        Digest32::of_bytes(&bytes)
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellMemReceiptV1 {
    pub operation_id: StableId,
    pub operation_digest: Digest32,
    pub before: CellMemSnapshotV1,
    pub after: CellMemSnapshotV1,
    pub native_calls: usize,
    /// Host port wall time including transport, not isolated kernel latency.
    pub dispatch_wall_nanos: u64,
}

#[derive(Debug)]
pub enum CellMemStepEntryV1 {
    Ready(Box<CellMemPreparedV1>),
    Replayed(Box<CellMemReceiptV1>),
}

#[derive(Debug)]
pub struct CellMemPreparedV1 {
    pub(crate) definition: CellMemDefinitionV1,
    pub(crate) input: CellMemStepInputV1,
}

/// One successful durable admission grants one local dispatch attempt. Recovery
/// never reconstructs an execution token from a retained pending admission.
#[derive(Debug)]
pub struct CellMemAdmittedV1(pub(crate) CellMemPreparedV1);

#[derive(Debug)]
pub struct CellMemProposalV1 {
    pub(crate) prepared: CellMemPreparedV1,
    pub(crate) returns: Vec<crate::cell_mem_native::CellMemNativeReturnV1>,
    pub(crate) checkpoint: CellMemPairStateV1,
    pub(crate) dispatch_wall_nanos: u64,
}

impl CellMemPairStateV1 {
    pub fn macro_sequence(&self) -> u64 {
        self.macro_sequence
    }

    pub fn initial(definition: &CellMemDefinitionV1) -> Result<Self, CellExecutionError> {
        definition.semantic_digest()?;
        Ok(Self {
            frames: definition.generations.map(|generation| {
                encode_register(CellMemRegisterV1 {
                    generation,
                    memory_epoch: 1,
                    revision: 0,
                    request_sequence: 0,
                    present: false,
                    value_q24: 0,
                })
            }),
            macro_revision: 0,
            macro_sequence: 0,
        })
    }

    pub fn decode(
        bytes: &[u8],
        definition: &CellMemDefinitionV1,
    ) -> Result<Self, CellExecutionError> {
        if bytes.len() != CELL_MEM_PAIR_BYTES_V1 || &bytes[..8] != b"HPTAMP01" {
            return Err(CellExecutionError::InvalidInput);
        }
        let mut state = Self::initial(definition)?;
        state.macro_revision = word(bytes, 1);
        state.macro_sequence = word(bytes, 2);
        state.frames[0].copy_from_slice(&bytes[24..92]);
        state.frames[1].copy_from_slice(&bytes[92..160]);
        state.validate(definition)?;
        Ok(state)
    }

    pub fn encode(&self) -> [u8; CELL_MEM_PAIR_BYTES_V1] {
        let mut bytes = [0; CELL_MEM_PAIR_BYTES_V1];
        bytes[..8].copy_from_slice(b"HPTAMP01");
        bytes[8..16].copy_from_slice(&self.macro_revision.to_le_bytes());
        bytes[16..24].copy_from_slice(&self.macro_sequence.to_le_bytes());
        bytes[24..92].copy_from_slice(&self.frames[0]);
        bytes[92..160].copy_from_slice(&self.frames[1]);
        bytes
    }

    pub fn digest(&self) -> Digest32 {
        Digest32::of_bytes(&self.encode())
    }

    pub fn registers(&self) -> Result<[CellMemRegisterV1; 2], CellExecutionError> {
        Ok([
            decode_register(&self.frames[0])?,
            decode_register(&self.frames[1])?,
        ])
    }

    pub fn validate(&self, definition: &CellMemDefinitionV1) -> Result<(), CellExecutionError> {
        definition.semantic_digest()?;
        let [first, latest] = self.registers()?;
        if self.macro_revision > MAX
            || !(self.macro_revision..=MAX).contains(&self.macro_sequence)
            || [first.generation, latest.generation] != definition.generations
            || first.present != latest.present
            || first.memory_epoch > latest.memory_epoch
            || first.request_sequence != first.revision
            || latest.request_sequence != latest.revision
        {
            return Err(CellExecutionError::InvalidInput);
        }
        // Necessary identities for this fixed profile; not state authentication.
        let macros = u128::from(self.macro_revision);
        let resets = u128::from(first.memory_epoch - 1);
        let writes = u128::from(latest.memory_epoch - first.memory_epoch);
        let first_writes = u128::from(first.revision).checked_sub(macros + resets);
        if resets + writes > macros
            || u128::from(latest.revision) != macros + resets + 2 * writes
            || (first_writes == Some(writes) && first.value_q24 != latest.value_q24)
            || first_writes.is_none_or(|n| {
                n > writes
                    || n > resets + 1
                    || (writes == 0) != (n == 0)
                    || (first.present && n == 0)
                    || (!first.present && n > resets)
            })
            || (self.macro_revision == 0 && self != &Self::initial(definition)?)
        {
            return Err(CellExecutionError::InvalidInput);
        }
        Ok(())
    }
}
