//! Original Decision journal. A returned record cannot authorize a new commit.
use std::fs::File;
use std::io;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;

use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_learning_ledger::HistoricalAppendReceiptV1 as History;
use codex_hepta_learning_ledger::HistoricalAppendStateV1 as State;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::sync_directory_handle;
use codex_hepta_types::Digest32;

use super::Error;
use super::Intent;
use super::Result;
use super::wire;
use crate::SharedTerminalRuntimeHandleV1 as Handle;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;

const LEN: usize = 73;
const TAIL: usize = LEN + 32;

fn receipt(r: &AppendReceipt, ack: bool) -> [u8; LEN] {
    let mut b = [0; LEN];
    b[0] = u8::from(ack);
    b[1..9].copy_from_slice(&r.sequence.get().to_be_bytes());
    b[9..41].copy_from_slice(r.event_digest.as_array());
    b[41..].copy_from_slice(r.chain_digest.as_array());
    b
}

fn tag(id: Digest32, buf: &[u8]) -> Digest32 {
    Digest32::of_parts(&[
        b"hepta.agentd.private-decision-reply.v1",
        id.as_array(),
        buf,
    ])
}

pub(super) fn lock(file: &File) -> Result<()> {
    if !file.metadata()?.is_file() {
        return Err(Error::Malformed);
    }
    file.try_lock().map_err(io::Error::from)?;
    Ok(())
}

/// Read the exact journaled generator evidence on cold start. Never use the
/// local suffix alone as an acknowledgement. No writer capability is stored.
pub struct OrdinaryDecisionFileV1 {
    operation: Digest32,
    ledger: Digest32,
    intent: Intent,
    observed: Option<[u8; LEN]>,
    uncertain: bool,
}

pub(super) struct Slot {
    file: File,
    operation: Digest32,
    pub(super) id: Digest32,
    len: u64,
}

impl Slot {
    #[cfg(test)]
    pub(super) fn partial_reply(&mut self) -> Result<()> {
        self.file.seek(SeekFrom::End(0))?;
        self.file.write_all(&[1, 0])?;
        Ok(())
    }
    pub(super) fn create(
        mut file: File,
        directory: &File,
        ledger: Digest32,
        operation: Digest32,
        intent: &Intent,
    ) -> Result<Self> {
        let body = wire::encode(ledger, operation, intent)?;
        lock(&file)?;
        if file.metadata()?.len() != 0 || !directory.metadata()?.is_dir() {
            return Err(Error::Malformed);
        }
        let id = Digest32::of_bytes(&body);
        let size = u32::try_from(body.len()).map_err(|_| Error::Malformed)?;
        file.rewind()?;
        file.write_all(&size.to_be_bytes())?;
        file.write_all(&body)?;
        file.sync_all()?;
        sync_directory_handle(directory).map_err(|_| Error::Directory)?;
        let mut slot = Self {
            file,
            operation,
            id,
            len: u64::from(size) + 4,
        };
        slot.verify(ledger, intent)?;
        Ok(slot)
    }

    pub(super) fn verify(&mut self, ledger: Digest32, original: &Intent) -> Result<()> {
        let recovered =
            OrdinaryDecisionFileV1::read(&mut self.file, ledger, self.operation, self.id)?;
        if recovered.intent != *original || recovered.uncertain || recovered.observed.is_some() {
            return Err(Error::Conflict);
        }
        Ok(())
    }

    pub(super) fn save(&mut self, r: &AppendReceipt, ack: bool) -> Result<()> {
        if self.file.seek(SeekFrom::End(0))? != self.len {
            return Err(Error::Conflict);
        }
        let bytes = receipt(r, ack);
        self.file.write_all(&bytes)?;
        self.file.write_all(tag(self.id, &bytes).as_array())?;
        self.file.sync_all()?;
        Ok(())
    }
}

impl OrdinaryDecisionFileV1 {
    /// The three identities must be supplied from the independent host record.
    /// An incomplete suffix permits only historical readback of the original.
    pub fn reopen(
        mut file: File,
        ledger: Digest32,
        operation: Digest32,
        id: Digest32,
    ) -> Result<Self> {
        lock(&file)?;
        Self::read(&mut file, ledger, operation, id)
    }

    fn read(file: &mut File, ledger: Digest32, operation: Digest32, id: Digest32) -> Result<Self> {
        file.rewind()?;
        let mut h = [0; 4];
        file.read_exact(&mut h)?;
        let n = u32::from_be_bytes(h) as usize;
        if !(1..=wire::LIMIT).contains(&n) {
            return Err(Error::Malformed);
        }
        let extra = file
            .metadata()?
            .len()
            .checked_sub((4 + n) as u64)
            .ok_or(Error::Malformed)?;
        if extra > TAIL as u64 {
            return Err(Error::Malformed);
        }
        let mut bytes = vec![0; n];
        file.read_exact(&mut bytes)?;
        if Digest32::of_bytes(&bytes) != id {
            return Err(Error::Malformed);
        }
        let intent = wire::decode(ledger, operation, &bytes)?;
        let observed = if extra == TAIL as u64 {
            let mut raw = [0; LEN];
            let mut digest = [0; 32];
            file.read_exact(&mut raw)?;
            file.read_exact(&mut digest)?;
            if raw[0] > 1 || tag(id, &raw).into_array() != digest {
                return Err(Error::Malformed);
            }
            Some(raw)
        } else {
            None
        };
        Ok(Self {
            operation,
            ledger,
            intent,
            observed,
            uncertain: extra != 0 && observed.is_none(),
        })
    }

    pub fn operation_digest(&self) -> Digest32 {
        self.operation
    }
    pub fn episode_id(&self) -> &codex_hepta_types::StableId {
        &self.intent.decision.episode_id
    }

    /// Distinguish an actual local acknowledgement from a matching signed
    /// Decision observed on another attempt. This is only a local prerequisite
    /// for first dispatch. An exact live history check must still follow.
    pub fn has_local_acknowledgement(&self) -> bool {
        self.observed.is_some_and(|raw| raw[0] == 1)
    }

    pub fn storage_uncertain(&self) -> bool {
        self.uncertain
    }

    fn check(&self, found: Option<History>) -> Result<Option<History>> {
        let Some(found) = found else {
            return if self.observed.is_some() {
                Err(Error::Conflict)
            } else {
                Ok(None)
            };
        };
        if found.ledger_binding_digest != self.ledger {
            return Err(Error::Conflict);
        }
        let now = receipt(&found.append, found.state == State::WitnessAcknowledged);
        if let Some(old) = self.observed
            && (old[1..] != now[1..] || old[0] > now[0])
        {
            return Err(Error::Conflict);
        }
        Ok(Some(found))
    }

    /// For an existing offline owner. Only immutable operations are used.
    pub fn inspect_owner(&self, writer: &LedgerWriter) -> Result<Option<History>> {
        if writer.ledger_binding_digest() != self.ledger {
            return Err(Error::Conflict);
        }
        let i = &self.intent;
        self.check(writer.historical_decision_receipt(i.predecessor, &i.decision, &i.evidence)?)
    }

    /// Query through the live Agentd runtime, including its normal readiness checks.
    pub async fn inspect(&self, handle: &Handle) -> Result<Option<History>> {
        let reply = handle
            .call(Request::BoundHistoricalDecision {
                ledger: self.ledger,
                original: Box::new(self.intent.clone()),
            })
            .await?;
        let Reply::HistoricalAppend(found) = reply else {
            return Err(Error::Conflict);
        };
        self.check(found.map(|b| *b))
    }

    /// Recover inputs for the normal native preparation path. The native owner
    /// must still check the run, observed source and live grants in that path.
    pub async fn for_capture(&self, handle: &Handle) -> Result<Intent> {
        Ok(self.confirmed_for_capture(handle).await?.0)
    }

    /// Return both the authenticated input and the exact receipt observed in
    /// the same query. Neither substitutes for current native admission.
    pub async fn confirmed_for_capture(&self, handle: &Handle) -> Result<(Intent, History)> {
        match self.inspect(handle).await? {
            Some(h) if h.state == State::WitnessAcknowledged => Ok((self.intent.clone(), h)),
            _ => Err(Error::Unconfirmed),
        }
    }
}

/// A saved physical attempt constrains the event digest that the ledger must
/// return. The offline reader cannot issue tickets or recover dispatch inputs.
pub struct OrdinaryDecisionInspectionV1 {
    saved: OrdinaryDecisionFileV1,
    event: Digest32,
}

impl OrdinaryDecisionFileV1 {
    pub fn for_inspection(self, expected: Digest32) -> Result<OrdinaryDecisionInspectionV1> {
        if expected.is_zero() {
            return Err(Error::Malformed);
        }
        Ok(OrdinaryDecisionInspectionV1 {
            saved: self,
            event: expected,
        })
    }
}

impl OrdinaryDecisionInspectionV1 {
    pub fn inspect_owner(&self, writer: &LedgerWriter) -> Result<History> {
        let history = self
            .saved
            .inspect_owner(writer)?
            .ok_or(Error::Unconfirmed)?;
        if history.append.event_digest != self.event {
            return Err(Error::Conflict);
        }
        Ok(history)
    }
}
