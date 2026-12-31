//! The native journal owns validation, ordering, hashing, selection and wire output.
//! Rust transports sealed state and installs admitted records into its owned caches.

use super::FeasiblePlanReceiptV1;
use super::GlobalStateSnapshotV1;
use super::PlannerJournalEntryV1;
use super::PlannerJournalError;
use super::PlannerJournalHeadV1;
use super::PlannerJournalKindV1;
use super::PlannerJournalV1;
use codex_hepta_types::Digest32;
use std::collections::BTreeMap;
use std::collections::BTreeSet;

#[path = "journal_native_admission.rs"]
mod admission;
#[path = "journal_native_transport.rs"]
mod transport;
use admission::Reply;
use transport::Request;
use transport::WORKSPACE;
use transport::zeroed;

fn invoke(request: &Request) -> Reply {
    let mut bytes = zeroed(request.capacity);
    let mut workspace = [0; WORKSPACE];
    let written = match codex_utils_hia_native::control_planner_journal(
        &request.bytes,
        &mut bytes,
        &mut workspace,
    ) {
        Ok(written) => written,
        Err(error) => panic!("Control Journal native ABI failed: {error:?}"),
    };
    match admission::admit(request, &bytes, &workspace, written) {
        Ok(reply) => reply,
        Err(error) => panic!("Control Journal native reply rejected: {error:?}"),
    }
}

fn install(state: &mut PlannerJournalV1, entry: PlannerJournalEntryV1) {
    assert!(
        !state.identities.contains_key(&entry.identity_digest),
        "admitted journal contains a duplicate owned identity"
    );
    state
        .identities
        .insert(entry.identity_digest, (entry.kind, entry.payload_digest));
    match entry.kind {
        PlannerJournalKindV1::Decision => {
            state.decisions.insert(entry.payload_digest);
        }
        PlannerJournalKindV1::Revocation => {
            state.revocations.insert(entry.payload_digest);
        }
        PlannerJournalKindV1::Snapshot | PlannerJournalKindV1::SelectedPlan => {}
    }
    state.entries.push(entry);
}

impl PlannerJournalV1 {
    #[must_use]
    pub fn new() -> Self {
        Self {
            entries: Vec::new(),
            identities: BTreeMap::new(),
            decisions: BTreeSet::new(),
            revocations: BTreeSet::new(),
        }
    }

    #[must_use]
    pub fn entries(&self) -> &[PlannerJournalEntryV1] {
        &self.entries
    }

    #[must_use]
    pub fn head(&self) -> PlannerJournalHeadV1 {
        invoke(&Request::query(
            &self.entries,
            PlannerJournalHeadV1::empty(),
        ))
        .head
    }

    #[must_use]
    pub fn contains_head(&self, head: PlannerJournalHeadV1) -> bool {
        invoke(&Request::query(&self.entries, head)).contains
    }

    #[must_use]
    pub fn selected_plan_digest(&self) -> Option<Digest32> {
        invoke(&Request::query(
            &self.entries,
            PlannerJournalHeadV1::empty(),
        ))
        .selected
    }

    pub fn record_snapshot(
        &mut self,
        snapshot: &GlobalStateSnapshotV1,
    ) -> Result<PlannerJournalEntryV1, PlannerJournalError> {
        self.append(
            PlannerJournalKindV1::Snapshot,
            snapshot.snapshot_digest(),
            snapshot.snapshot_digest(),
        )
    }

    pub fn record_decision(
        &mut self,
        receipt: &FeasiblePlanReceiptV1,
    ) -> Result<PlannerJournalEntryV1, PlannerJournalError> {
        self.append(
            PlannerJournalKindV1::Decision,
            receipt.receipt_digest(),
            receipt.receipt_digest(),
        )
    }

    pub fn select_plan(
        &mut self,
        operation_identity_digest: Digest32,
        receipt: &FeasiblePlanReceiptV1,
    ) -> Result<PlannerJournalEntryV1, PlannerJournalError> {
        self.append(
            PlannerJournalKindV1::SelectedPlan,
            operation_identity_digest,
            receipt.receipt_digest(),
        )
    }

    pub fn revoke(
        &mut self,
        revocation_identity_digest: Digest32,
        target_digest: Digest32,
    ) -> Result<PlannerJournalEntryV1, PlannerJournalError> {
        self.append(
            PlannerJournalKindV1::Revocation,
            revocation_identity_digest,
            target_digest,
        )
    }

    pub(super) fn append(
        &mut self,
        kind: PlannerJournalKindV1,
        identity_digest: Digest32,
        payload_digest: Digest32,
    ) -> Result<PlannerJournalEntryV1, PlannerJournalError> {
        let reply = invoke(&Request::append(
            &self.entries,
            kind,
            identity_digest,
            payload_digest,
        ));
        if let Some(error) = reply.error {
            return Err(error);
        }
        let returned = match reply.entries.into_iter().next() {
            Some(entry) => entry,
            None => panic!("Control Journal admitted append omitted its entry"),
        };
        if reply.appended {
            install(self, returned.clone());
        }
        Ok(returned)
    }

    #[must_use]
    pub fn export_bytes(&self) -> Vec<u8> {
        invoke(&Request::export(&self.entries)).wire
    }

    pub fn reopen(bytes: &[u8]) -> Result<Self, PlannerJournalError> {
        let reply = invoke(&Request::reopen(bytes));
        if let Some(error) = reply.error {
            return Err(error);
        }
        let mut state = Self::new();
        for entry in reply.entries {
            install(&mut state, entry);
        }
        Ok(state)
    }
}

#[cfg(test)]
#[path = "planner_journal_native_tests.rs"]
mod tests;
