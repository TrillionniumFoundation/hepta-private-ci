//! Optional bounded private file reservations for real intuition product commits.
//! A reservation supplies storage, never policy admission or signing authority.
use std::collections::BTreeMap;
use std::fs::File;
use std::io;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::MutexGuard;
use std::sync::Weak;

use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_learning_ledger::ProductionDecisionV2;
use codex_hepta_learning_ledger::ProductionLedgerError;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdIntuitionPolicyError as PolicyError;
use crate::NativeTerminalDecisionV1 as Intent;
use crate::SharedTerminalRuntimeErrorV1;

#[path = "ordinary_decision_index.rs"]
mod index;
#[path = "ordinary_decision_file.rs"]
mod record;
#[path = "ordinary_decision_wire.rs"]
mod wire;
pub use record::OrdinaryDecisionFileV1;
pub use record::OrdinaryDecisionInspectionV1;
use record::Slot;

#[derive(Debug, thiserror::Error)]
pub enum OrdinaryDecisionErrorV1 {
    #[error("private Decision file: {0}")]
    Io(#[from] io::Error),
    #[error("private Decision directory sync failed")]
    Directory,
    #[error("invalid private Decision record")]
    Malformed,
    #[error("Decision reservation unavailable, occupied, full or poisoned")]
    Unavailable,
    #[error("Decision history or reservation conflict")]
    Conflict,
    #[error("no witnessed Decision was confirmed")]
    Unconfirmed,
    #[error(transparent)]
    Ledger(#[from] ProductionLedgerError),
    #[error(transparent)]
    Runtime(#[from] SharedTerminalRuntimeErrorV1),
}
use OrdinaryDecisionErrorV1 as Error;
type Result<T> = std::result::Result<T, Error>;
type Entries = BTreeMap<String, (Digest32, Option<Slot>, Option<Arc<()>>)>;

/// Non-cloneable process-local submission. A second reservation for identical
/// bytes gets a different slot identity. A ticket can only claim its own slot.
/// The file and both durable identities outlive this transient value.
#[must_use]
pub struct OrdinaryReservedDecisionV1 {
    entries: Weak<Mutex<Entries>>,
    token: Arc<()>,
    pin: Digest32,
    operation: Digest32,
    original: Intent,
}

impl OrdinaryReservedDecisionV1 {
    pub fn intent_digest(&self) -> Digest32 {
        self.pin
    }

    pub fn operation_digest(&self) -> Digest32 {
        self.operation
    }

    pub(crate) fn claim<'a>(
        &self,
        owner: Option<&'a OrdinaryDecisionJournalV1>,
    ) -> std::result::Result<(Pending<'a>, Intent), PolicyError> {
        let journal = owner.ok_or(PolicyError::DecisionJournal)?;
        let pending = journal
            .begin(&self.original, Some(&self.token))
            .map_err(|_| PolicyError::DecisionJournal)?;
        Ok((pending, self.original.clone()))
    }
}

impl Drop for OrdinaryReservedDecisionV1 {
    fn drop(&mut self) {
        if let Some(entries) = self.entries.upgrade()
            && let Ok(mut entries) = entries.lock()
        {
            let k = self.original.decision.record_id.as_str();
            if matches!(entries.get(k), Some((_,Some(_),Some(token))) if Arc::ptr_eq(token,&self.token))
            {
                entries.remove(k);
            }
        }
    }
}

/// One bounded book per configured learning sink. Retain the original operation
/// and returned digest independently. Mode selection is immutable on the sink.
pub struct OrdinaryDecisionJournalV1 {
    pub(crate) ledger: Digest32,
    limit: usize,
    entries: Arc<Mutex<Entries>>,
}

impl OrdinaryDecisionJournalV1 {
    pub fn new(ledger: Digest32, limit: usize) -> Result<Self> {
        if ledger.is_zero() || !(1..=64).contains(&limit) {
            return Err(Error::Malformed);
        }
        Ok(Self {
            ledger,
            limit,
            entries: Arc::new(Mutex::new(BTreeMap::new())),
        })
    }
    fn entries(&self) -> Result<MutexGuard<'_, Entries>> {
        self.entries.lock().map_err(|_| Error::Unavailable)
    }
    /// Host supplies a new private file, its actual syncable directory and
    /// independently bound workspace / generation / request identity. This
    /// call is blocking. Do not retain aliases or pass these handles to peers.
    pub fn reserve(
        &self,
        file: File,
        directory: &File,
        operation: Digest32,
        expected: &Intent,
    ) -> Result<Digest32> {
        self.install(file, directory, operation, expected, None)
    }

    /// Sync before queue admission. Save operation, ledger and intent digests
    /// independently before passing the ticket to the ordinary host.
    pub fn reserve_once(
        &self,
        file: File,
        directory: &File,
        operation: Digest32,
        expected: &Intent,
    ) -> Result<OrdinaryReservedDecisionV1> {
        let token = Arc::new(());
        let pin = self.install(
            file,
            directory,
            operation,
            expected,
            Some(Arc::clone(&token)),
        )?;
        Ok(OrdinaryReservedDecisionV1 {
            entries: Arc::downgrade(&self.entries),
            token,
            pin,
            operation,
            original: expected.clone(),
        })
    }

    fn install(
        &self,
        file: File,
        directory: &File,
        operation: Digest32,
        expected: &Intent,
        token: Option<Arc<()>>,
    ) -> Result<Digest32> {
        let name = expected.decision.record_id.to_string();
        let mut entries = self.entries()?;
        if entries.len() >= self.limit || entries.contains_key(&name) {
            return Err(Error::Unavailable);
        }
        // Charge the capacity before sync, without serializing unrelated files.
        entries.insert(name.clone(), (Digest32::ZERO, None, None));
        drop(entries);
        let result = Slot::create(file, directory, self.ledger, operation, expected);
        let mut entries = self.entries()?;
        match result {
            Ok(slot) => {
                let id = slot.id;
                entries.insert(name, (id, Some(slot), token));
                Ok(id)
            }
            Err(error) => {
                entries.remove(&name);
                Err(error)
            }
        }
    }
    /// Release an unused slot only. Never remove a file or infer non-commit.
    pub fn cancel(&self, record: &StableId, id: Digest32) -> Result<()> {
        let mut entries = self.entries()?;
        let k = record.as_str();
        if !matches!(entries.get(k),Some((pin,Some(_),None)) if *pin==id) {
            return Err(Error::Unavailable);
        }
        entries.remove(k);
        Ok(())
    }
    fn begin(&self, original: &Intent, ticket: Option<&Arc<()>>) -> Result<Pending<'_>> {
        let name = original.decision.record_id.to_string();
        let mut entries = self.entries()?;
        let (_, value, token) = entries.get_mut(&name).ok_or(Error::Unavailable)?;
        match (token.as_ref(), ticket) {
            (None, None) => {}
            (Some(a), Some(b)) if Arc::ptr_eq(a, b) => {}
            _ => return Err(Error::Unavailable),
        }
        let mut slot = value.take().ok_or(Error::Unavailable)?;
        drop(entries);
        if let Err(error) = slot.verify(self.ledger, original) {
            self.entries()?
                .insert(name, (slot.id, Some(slot), ticket.cloned()));
            return Err(error);
        }
        Ok(Pending {
            owner: self,
            name,
            slot,
        })
    }
}

pub(crate) struct Pending<'a> {
    owner: &'a OrdinaryDecisionJournalV1,
    name: String,
    slot: Slot,
}

#[cfg(test)]
impl Pending<'_> {
    pub(crate) fn partial_reply(&mut self) -> Result<()> {
        self.slot.partial_reply()
    }
}

impl Drop for Pending<'_> {
    fn drop(&mut self) {
        if let Ok(mut entries) = self.owner.entries() {
            entries.remove(&self.name);
        }
    }
}

pub(crate) fn start<'a>(
    owner: Option<&'a OrdinaryDecisionJournalV1>,
    predecessor: Digest32,
    decision: Option<&ProductionDecisionV2>,
    evidence: Option<&SignedLearningEvidenceV1>,
) -> std::result::Result<Option<Pending<'a>>, PolicyError> {
    let (Some(owner), Some(d), Some(e)) = (owner, decision, evidence) else {
        // Missing or unexpected evidence is rejected in the existing policy path.
        return Ok(None);
    };
    if d.candidate_ids.len() > 128 {
        return Err(PolicyError::DecisionJournal);
    }
    let intent = Intent {
        predecessor,
        decision: d.clone(),
        evidence: e.clone(),
    };
    owner
        .begin(&intent, None)
        .map(Some)
        .map_err(|_| PolicyError::DecisionJournal)
}

type Append = std::result::Result<(Option<StableId>, Option<AppendReceipt>), PolicyError>;

pub(crate) fn retain(mut pending: Option<Pending<'_>>, result: Append) -> Append {
    if let Some(p) = pending.as_mut() {
        match &result {
            Ok((_, Some(r))) => {
                if p.slot.save(r, true).is_err() {
                    return Err(PolicyError::DecisionJournalAfterCommit { receipt: r.clone() });
                }
            }
            Err(PolicyError::IndeterminateAfterLedgerCommit { receipt }) => {
                // Retain the known unwitnessed commit even if the suffix fails.
                let _ = p.slot.save(receipt, false);
            }
            _ => {}
        }
    }
    result
}

/// Keep the original terminal error (including the actual witness failure).
/// If a local suffix fails after acknowledgment, preserve that receipt exactly.
pub(crate) fn retain_terminal(
    mut pending: Option<Pending<'_>>,
    result: std::result::Result<AppendReceipt, SharedTerminalRuntimeErrorV1>,
) -> std::result::Result<AppendReceipt, SharedTerminalRuntimeErrorV1> {
    if let Some(p) = pending.as_mut() {
        match &result {
            Ok(receipt) => {
                if p.slot.save(receipt, true).is_err() {
                    return Err(PolicyError::DecisionJournalAfterCommit {
                        receipt: receipt.clone(),
                    }
                    .into());
                }
            }
            Err(SharedTerminalRuntimeErrorV1::Ledger(
                ProductionLedgerError::IndeterminateAfterLedgerCommit { receipt, .. },
            )) => {
                let _ = p.slot.save(receipt, false);
            }
            _ => {}
        }
    }
    result
}
