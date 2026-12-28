//! Single-use Credit intent on a host-authorized private file. Recovery reads
//! the existing ledger and cannot enqueue another write. The host supplies
//! the actual containing directory and an independent run/attempt binding.
use std::fs::File;
use std::io;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;

use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_learning_ledger::HistoricalAppendReceiptV1;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::sync_directory_handle;
use codex_hepta_types::Digest32;

use super::SharedTerminalCreditV1;
use super::SharedTerminalRuntimeErrorV1 as RuntimeError;
use super::SharedTerminalRuntimeHandleV1 as Handle;
use super::SharedTerminalRuntimeRecoveryV1 as Recovery;
use super::SharedTerminalRuntimeReplyV1 as Reply;
use super::SharedTerminalRuntimeRequestV1 as Request;

#[path = "shared_terminal_credit_wire.rs"]
mod wire;

#[derive(Debug, thiserror::Error)]
pub enum SharedTerminalCreditJournalErrorV1 {
    #[error("private credit journal file: {0}")]
    Io(#[from] io::Error),
    #[error("invalid private credit record, scope or length")]
    Malformed,
    #[error("cannot sync credit journal directory")]
    Directory,
    #[error("a recovered or submitted credit may only be inspected")]
    HistoricalOnly,
    #[error("no new receipt is available to persist")]
    NoReceipt,
    #[error("credit history conflicts with the retained receipt")]
    Conflict,
    #[error("credit receipt storage is indeterminate, preserve this file")]
    StorageUncertain,
    #[error(transparent)]
    Runtime(#[from] RuntimeError),
}
use SharedTerminalCreditJournalErrorV1 as Error;
type Result<T> = std::result::Result<T, Error>;

// Fixed suffix is advisory. Only a new historical query verifies the receipt.
const RECEIPT: usize = 1 + 8 + 32 + 32;
const TAIL: usize = RECEIPT + 32;
const PREFIX: usize = 4 + 32;

fn receipt_bytes(receipt: &AppendReceipt, acknowledged: bool) -> [u8; RECEIPT] {
    let mut raw = [0; RECEIPT];
    raw[0] = u8::from(acknowledged);
    raw[1..9].copy_from_slice(&receipt.sequence.get().to_be_bytes());
    raw[9..41].copy_from_slice(receipt.event_digest.as_array());
    raw[41..].copy_from_slice(receipt.chain_digest.as_array());
    raw
}

fn tag(id: Digest32, data: &[u8]) -> Digest32 {
    Digest32::of_parts(&[b"hepta.agentd.private-credit-reply.v1", id.as_array(), data])
}

fn lock(file: &File) -> Result<()> {
    if !file.metadata()?.is_file() {
        return Err(Error::Malformed);
    }
    file.try_lock().map_err(io::Error::from)?;
    Ok(())
}

/// Do not clone or inherit the authorized file. Keep this file private and
/// retain the returned identity in the host's independent attempt record.
/// Local bytes alone never prove an append, grant or witness acknowledgement.
pub struct SharedTerminalCreditJournalV1 {
    file: File,
    intent: SharedTerminalCreditV1,
    id: Digest32,
    offset: u64,
    fresh: bool,
    observed: Option<[u8; RECEIPT]>,
    saved: bool,
    verified_here: bool,
    uncertain: bool,
}

impl SharedTerminalCreditJournalV1 {
    /// Blocking. The host provides a newly created, private read/write file
    /// and its actual containing directory. No work is submitted here.
    pub fn prepare(
        mut file: File,
        directory: &File,
        operation: Digest32,
        intent: SharedTerminalCreditV1,
    ) -> Result<Self> {
        let body = wire::encode(operation, &intent)?;
        lock(&file)?;
        if file.metadata()?.len() != 0 || !directory.metadata()?.is_dir() {
            return Err(Error::Malformed);
        }
        let id = Digest32::of_bytes(&body);
        let size = u32::try_from(body.len()).map_err(|_| Error::Malformed)?;
        file.rewind()?;
        file.write_all(&size.to_be_bytes())?;
        file.write_all(id.as_array())?;
        file.write_all(&body)?;
        file.sync_all()?;
        sync_directory_handle(directory).map_err(|_| Error::Directory)?;
        // Decode exactly what is durable before arming this one caller.
        let mut record = Self::load(file, operation, id)?;
        if record.saved || record.uncertain {
            return Err(Error::Malformed);
        }
        record.fresh = true;
        Ok(record)
    }

    pub fn intent_digest(&self) -> Digest32 {
        self.id
    }

    /// Reopening cannot arm a submission. Supply both identities from outside
    /// the file. An incomplete suffix still permits the original read-only query.
    pub fn reopen(file: File, operation: Digest32, id: Digest32) -> Result<Self> {
        lock(&file)?;
        Self::load(file, operation, id)
    }

    fn load(mut file: File, operation: Digest32, id: Digest32) -> Result<Self> {
        file.rewind()?;
        let mut header = [0; PREFIX];
        file.read_exact(&mut header)?;
        let size =
            u32::from_be_bytes(header[..4].try_into().map_err(|_| Error::Malformed)?) as usize;
        if !(1..=wire::LIMIT).contains(&size) || header[4..] != id.into_array() {
            return Err(Error::Malformed);
        }
        let offset = (PREFIX + size) as u64;
        let trailing = file
            .metadata()?
            .len()
            .checked_sub(offset)
            .ok_or(Error::Malformed)?;
        if trailing > TAIL as u64 {
            return Err(Error::Malformed);
        }
        let mut body = vec![0; size];
        file.read_exact(&mut body)?;
        if Digest32::of_bytes(&body) != id {
            return Err(Error::Malformed);
        }
        let intent = wire::decode(operation, &body)?;
        let mut observed = None;
        if trailing == TAIL as u64 {
            let mut raw = [0; RECEIPT];
            let mut digest = [0; 32];
            file.read_exact(&mut raw)?;
            file.read_exact(&mut digest)?;
            if raw[0] > 1 || tag(id, &raw).into_array() != digest {
                return Err(Error::Malformed);
            }
            observed = Some(raw);
        }
        Ok(Self {
            file,
            intent,
            id,
            offset,
            fresh: false,
            observed,
            saved: observed.is_some(),
            verified_here: false,
            uncertain: trailing != 0 && observed.is_none(),
        })
    }

    /// Spend this handle's single opportunity before polling the queue. If the
    /// reply is lost or rejected, reconciliation is always a read. A caller
    /// receiving a receipt must persist it before reporting local completion.
    pub async fn submit(&mut self, handle: &Handle) -> Result<AppendReceipt> {
        if !std::mem::take(&mut self.fresh) {
            return Err(Error::HistoricalOnly);
        }
        match handle
            .call(Request::Credit(Box::new(self.intent.clone())))
            .await
        {
            Ok(Reply::Append(receipt)) => {
                self.observed = Some(receipt_bytes(&receipt, true));
                self.verified_here = true;
                Ok(*receipt)
            }
            Ok(_) => Err(Error::Conflict),
            Err(error) => {
                self.observed = match error.recovery() {
                    Some(Recovery::LedgerAcknowledged(r)) => Some(receipt_bytes(&r, true)),
                    Some(Recovery::LedgerCommittedUnacknowledged(r)) => {
                        Some(receipt_bytes(&r, false))
                    }
                    _ => None,
                };
                self.verified_here = self.observed.is_some();
                Err(error.into())
            }
        }
    }

    /// None means no matching receipt was observed, including when an append
    /// is still in flight. This never advances the witness or resubmits.
    pub async fn inspect(&mut self, handle: &Handle) -> Result<Option<HistoricalAppendReceiptV1>> {
        self.fresh = false;
        self.verified_here = false;
        let Reply::HistoricalAppend(record) = handle
            .call(Request::HistoricalCredit(Box::new(self.intent.clone())))
            .await?
        else {
            return Err(Error::Conflict);
        };
        let Some(record) = record else {
            return if self.observed.is_some() {
                Err(Error::Conflict)
            } else {
                Ok(None)
            };
        };
        if record.ledger_binding_digest != self.intent.ledger_binding_digest {
            return Err(Error::Conflict);
        }
        let acknowledged = record.state == HistoricalAppendStateV1::WitnessAcknowledged;
        let current = receipt_bytes(&record.append, acknowledged);
        if let Some(previous) = self.observed {
            if previous[1..] != current[1..] || previous[0] > current[0] {
                return Err(Error::Conflict);
            }
        } else {
            self.observed = Some(current);
        }
        self.verified_here = true;
        Ok(Some(*record))
    }

    /// Blocking. Persist only a reply from the owner, including a known
    /// unwitnessed commit. An I/O failure does not erase the owner's receipt.
    /// The original first observation is immutable if the witness later moves.
    pub fn persist_receipt(&mut self) -> Result<()> {
        if self.uncertain {
            return Err(Error::StorageUncertain);
        }
        if !self.verified_here {
            return Err(Error::NoReceipt);
        }
        let raw = self.observed.ok_or(Error::NoReceipt)?;
        if self.saved {
            return Ok(());
        }
        self.uncertain = true;
        if self.file.seek(SeekFrom::End(0))? != self.offset {
            return Err(Error::Conflict);
        }
        self.file.write_all(&raw)?;
        self.file.write_all(tag(self.id, &raw).as_array())?;
        self.file.sync_all()?;
        self.saved = true;
        self.uncertain = false;
        Ok(())
    }

    /// Torn suffix or an indeterminate local write. Never overwrite or truncate.
    pub fn storage_uncertain(&self) -> bool {
        self.uncertain
    }
}
