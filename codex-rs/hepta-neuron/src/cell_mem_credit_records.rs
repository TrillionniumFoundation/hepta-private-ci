//! Companion records retain actual attempts and replies before validation.
use crate::CellDirectQuarterNativeReturnV1;
use crate::CellExecutionError;
use crate::CellMemNativeReturnV1;
use crate::CellVersionTraceNativeReturnV1;
use crate::JournalAnchor;
use crate::cell_mem_credit_materials::BlobRef;
use crate::cell_mem_credit_types::*;
use crate::cell_mem_credit_wire::Decoder;
use crate::cell_mem_credit_wire::Encoder;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

pub(crate) const MAX_RECORD_BYTES: usize = 32 * 1024;
const MAX_RETURN_BYTES: usize = 16 * 1024;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum NativeKind {
    Forward = 1,
    Birth = 2,
    Advance = 3,
    Credit = 4,
    Memory = 5,
}
impl NativeKind {
    fn decode(n: u8) -> Result<Self, CellExecutionError> {
        match n {
            1 => Ok(Self::Forward),
            2 => Ok(Self::Birth),
            3 => Ok(Self::Advance),
            4 => Ok(Self::Credit),
            5 => Ok(Self::Memory),
            _ => Err(CellExecutionError::JournalCorrupt),
        }
    }
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) enum RawReturn {
    Guarded { status: u32, buffers: [Vec<u8>; 6] },
    Memory(CellMemNativeReturnV1),
}
impl RawReturn {
    pub(crate) fn from_forward(r: CellDirectQuarterNativeReturnV1) -> Self {
        Self::Guarded {
            status: r.status,
            buffers: [
                r.input_before,
                r.input_after,
                r.output_before,
                r.output_after,
                r.workspace_before,
                r.workspace_after,
            ],
        }
    }
    pub(crate) fn from_trace(r: CellVersionTraceNativeReturnV1) -> Self {
        Self::Guarded {
            status: r.status,
            buffers: [
                r.input_before,
                r.input_after,
                r.output_before,
                r.output_after,
                r.workspace_before,
                r.workspace_after,
            ],
        }
    }
    pub(crate) fn forward(&self) -> Result<CellDirectQuarterNativeReturnV1, CellExecutionError> {
        let Self::Guarded { status, buffers: b } = self else {
            return Err(CellExecutionError::JournalCorrupt);
        };
        Ok(CellDirectQuarterNativeReturnV1 {
            status: *status,
            input_before: b[0].clone(),
            input_after: b[1].clone(),
            output_before: b[2].clone(),
            output_after: b[3].clone(),
            workspace_before: b[4].clone(),
            workspace_after: b[5].clone(),
        })
    }
    pub(crate) fn trace(&self) -> Result<CellVersionTraceNativeReturnV1, CellExecutionError> {
        let Self::Guarded { status, buffers: b } = self else {
            return Err(CellExecutionError::JournalCorrupt);
        };
        Ok(CellVersionTraceNativeReturnV1 {
            status: *status,
            input_before: b[0].clone(),
            input_after: b[1].clone(),
            output_before: b[2].clone(),
            output_after: b[3].clone(),
            workspace_before: b[4].clone(),
            workspace_after: b[5].clone(),
        })
    }
    pub(crate) fn bounded(&self) -> Result<(), CellExecutionError> {
        let size = match self {
            Self::Guarded { buffers, .. } => buffers
                .iter()
                .try_fold(0_usize, |n, b| n.checked_add(b.len())),
            Self::Memory(r) => Some(r.output.len()),
        };
        if size.is_none_or(|n| n > MAX_RETURN_BYTES) {
            return Err(CellExecutionError::CapacityExceeded);
        }
        Ok(())
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) enum Record {
    Genesis {
        base: Option<JournalAnchor>,
    },
    Write {
        operation: CellMemCreditOperationV1,
        parameters: BlobRef,
    },
    Read(CellMemCreditReadRequestV1),
    Reset(CellMemCreditOperationV1),
    Credit {
        outcome: CellMemCreditOutcomeV1,
        window: CellMemCreditWindowV1,
    },
    Begin {
        kind: NativeKind,
        at: u64,
        library: Digest32,
        input: Vec<u8>,
    },
    Returned {
        kind: NativeKind,
        elapsed_nanos: u64,
        raw: RawReturn,
    },
    OriginReady,
    MemPlanned,
    Envelope(BlobRef),
    Bound {
        observed_at: u64,
    },
    Consumed {
        candidate: BlobRef,
        cumulative: i128,
        observed_at: u64,
    },
    Release(Digest32),
    Abandon {
        use_id: StableId,
        reason: Digest32,
    },
}
impl Record {
    pub(crate) fn encode(&self) -> Result<Vec<u8>, CellExecutionError> {
        let mut e = Encoder::new(MAX_RECORD_BYTES);
        match self {
            Self::Genesis { base } => {
                e.byte(1)?;
                e.anchor(*base)?;
            }
            Self::Write {
                operation,
                parameters,
            } => {
                e.byte(2)?;
                e.operation(operation)?;
                e.blob(*parameters)?;
            }
            Self::Read(r) => {
                e.byte(3)?;
                e.read_request(r)?;
            }
            Self::Reset(o) => {
                e.byte(4)?;
                e.operation(o)?;
            }
            Self::Credit { outcome, window } => {
                e.byte(5)?;
                e.outcome(outcome)?;
                e.window(*window)?;
            }
            Self::Begin {
                kind,
                at,
                library,
                input,
            } => {
                if input.len() > 832 {
                    return Err(CellExecutionError::CapacityExceeded);
                }
                e.byte(6)?;
                e.byte(*kind as u8)?;
                e.u64(*at)?;
                e.digest(*library)?;
                e.raw(input)?;
            }
            Self::Returned {
                kind,
                elapsed_nanos,
                raw,
            } => {
                raw.bounded()?;
                e.byte(7)?;
                e.byte(*kind as u8)?;
                e.u64(*elapsed_nanos)?;
                match raw {
                    RawReturn::Guarded { status, buffers } => {
                        e.byte(0)?;
                        e.put(&status.to_be_bytes())?;
                        for b in buffers {
                            e.raw(b)?;
                        }
                    }
                    RawReturn::Memory(r) => {
                        e.byte(1)?;
                        e.put(&r.status.to_be_bytes())?;
                        e.raw(&r.output)?;
                    }
                }
            }
            Self::OriginReady => e.byte(8)?,
            Self::MemPlanned => e.byte(9)?,
            Self::Envelope(b) => {
                e.byte(10)?;
                e.blob(*b)?;
            }
            Self::Bound { observed_at } => {
                e.byte(11)?;
                e.u64(*observed_at)?;
            }
            Self::Consumed {
                candidate,
                cumulative,
                observed_at,
            } => {
                e.byte(12)?;
                e.blob(*candidate)?;
                e.i128(*cumulative)?;
                e.u64(*observed_at)?;
            }
            Self::Release(d) => {
                e.byte(13)?;
                e.digest(*d)?;
            }
            Self::Abandon { use_id, reason } => {
                e.byte(14)?;
                e.id(use_id)?;
                e.digest(*reason)?;
            }
        }
        Ok(e.finish())
    }

    pub(crate) fn decode(bytes: &[u8]) -> Result<Self, CellExecutionError> {
        if bytes.is_empty() || bytes.len() > MAX_RECORD_BYTES {
            return Err(CellExecutionError::JournalCorrupt);
        }
        let mut d = Decoder::new(bytes);
        let record = match d.byte()? {
            1 => Self::Genesis { base: d.anchor()? },
            2 => Self::Write {
                operation: d.operation()?,
                parameters: d.blob()?,
            },
            3 => Self::Read(d.read_request()?),
            4 => Self::Reset(d.operation()?),
            5 => Self::Credit {
                outcome: d.outcome()?,
                window: d.window()?,
            },
            6 => Self::Begin {
                kind: NativeKind::decode(d.byte()?)?,
                at: d.u64()?,
                library: d.digest()?,
                input: d.raw(832)?.to_vec(),
            },
            7 => {
                let kind = NativeKind::decode(d.byte()?)?;
                let elapsed_nanos = d.u64()?;
                let raw = match d.byte()? {
                    0 => {
                        let status = u32::from_be_bytes(d.array()?);
                        let mut buffers: [Vec<u8>; 6] = std::array::from_fn(|_| Vec::new());
                        let mut remaining = MAX_RETURN_BYTES;
                        for buffer in &mut buffers {
                            let bytes = d.raw(remaining)?;
                            remaining -= bytes.len();
                            *buffer = bytes.to_vec();
                        }
                        RawReturn::Guarded { status, buffers }
                    }
                    1 => RawReturn::Memory(CellMemNativeReturnV1 {
                        status: u32::from_be_bytes(d.array()?),
                        output: d.raw(MAX_RETURN_BYTES)?.to_vec(),
                    }),
                    _ => return Err(CellExecutionError::JournalCorrupt),
                };
                Self::Returned {
                    kind,
                    elapsed_nanos,
                    raw,
                }
            }
            8 => Self::OriginReady,
            9 => Self::MemPlanned,
            10 => Self::Envelope(d.blob()?),
            11 => Self::Bound {
                observed_at: d.u64()?,
            },
            12 => Self::Consumed {
                candidate: d.blob()?,
                cumulative: d.i128()?,
                observed_at: d.u64()?,
            },
            13 => Self::Release(d.digest()?),
            14 => Self::Abandon {
                use_id: d.id()?,
                reason: d.digest()?,
            },
            _ => return Err(CellExecutionError::JournalCorrupt),
        };
        d.finish()?;
        if record.encode()? != bytes {
            return Err(CellExecutionError::JournalCorrupt);
        }
        Ok(record)
    }
}
