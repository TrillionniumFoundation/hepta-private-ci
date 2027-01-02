//! A fixture-only barrier for the second acknowledgement path of one send.
//!
//! The ordinary /sync composer still commits the complete response and cursor.
//! This state only exists when the explicit qualification-failpoints module is
//! compiled. It is owned by the same private SDK instance that sends and syncs.

use std::fs;
use std::io;
use std::path::Path;
use std::sync::Mutex;

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_matrix_protocol::MatrixEventId;
use codex_hepta_matrix_store::OutboxRecord;
use codex_hepta_matrix_store::OutboxState;
use tokio::sync::watch;

use super::ARM_NAME;
use super::ROOT_NAME;
use super::expected_payload_sha256;

#[derive(Default)]
struct GateState {
    next_token: u64,
    pending: Option<PendingAcknowledgement>,
}

struct PendingAcknowledgement {
    token: u64,
    record: OutboxRecord,
    first_event_id: Option<MatrixEventId>,
}

impl PendingAcknowledgement {
    fn matches_identity(&self, record: &OutboxRecord) -> bool {
        self.record.outbox_id == record.outbox_id
            && self.record.stable_txn_id == record.stable_txn_id
            && self.record.room_id == record.room_id
            && self.record.kind == record.kind
            && self.record.payload == record.payload
            && self.record.logical_txn_count == record.logical_txn_count
            && self.record.binding_revision == record.binding_revision
            && self.record.generation == record.generation
            && self.record.created_at_ms == record.created_at_ms
            && self.record.replaces_event_id == record.replaces_event_id
    }
}

pub(crate) struct SyncAcknowledgementGate {
    state: Mutex<GateState>,
    held: watch::Sender<u64>,
}

impl Default for SyncAcknowledgementGate {
    fn default() -> Self {
        Self {
            state: Mutex::new(GateState::default()),
            held: watch::channel(/*init*/ 0).0,
        }
    }
}

impl SyncAcknowledgementGate {
    /// Install the barrier before polling the exact first physical send.
    /// Unrelated records never acquire or release this barrier.
    pub(crate) fn before_send<'a>(
        &'a self,
        paths_root: &Path,
        record: &OutboxRecord,
    ) -> io::Result<SendGateGuard<'a>> {
        // Only the exact retry can clean up an existing pending send. A
        // malformed marker for an unrelated record must not release its owner.
        let token = {
            let state = self.state.lock().map_err(|_| invalid_gate())?;
            state.pending.as_ref().and_then(|pending| {
                (pending.matches_identity(record)
                    && record.state == OutboxState::InFlight
                    && record.attempts == 2
                    && pending.first_event_id.is_some())
                .then_some(pending.token)
            })
        };
        let mut failure = SendGateGuard {
            gate: self,
            token,
            retain_for_retry: false,
        };
        let matrix_root = paths_root.parent().ok_or_else(|| {
            io::Error::new(io::ErrorKind::InvalidInput, "Matrix SDK root has no parent")
        })?;
        let marker = match fs::read(matrix_root.join(ROOT_NAME).join(ARM_NAME)) {
            Ok(body) => Some(expected_payload_sha256(&body)?),
            Err(error) if error.kind() == io::ErrorKind::NotFound => None,
            Err(error) => return Err(error),
        };
        let matches_marker = marker
            .as_ref()
            .is_some_and(|digest| digest == &Sha256Digest::for_bytes(&record.payload));
        let mut state = self.state.lock().map_err(|_| invalid_gate())?;
        let token = if let Some(pending) = state.pending.as_ref() {
            if pending.record.stable_txn_id == record.stable_txn_id {
                if !pending.matches_identity(record)
                    || record.state != OutboxState::InFlight
                    || record.attempts != 2
                    || pending.first_event_id.is_none()
                {
                    return Err(invalid_gate());
                }
                Some(pending.token)
            } else if matches_marker {
                return Err(invalid_gate());
            } else {
                None
            }
        } else if matches_marker {
            if record.state != OutboxState::InFlight || record.attempts != 1 {
                return Err(invalid_gate());
            }
            let token = state
                .next_token
                .checked_add(/*rhs*/ 1)
                .ok_or_else(invalid_gate)?;
            state.next_token = token;
            state.pending = Some(PendingAcknowledgement {
                token,
                record: record.clone(),
                first_event_id: None,
            });
            self.held.send_replace(token);
            Some(token)
        } else {
            None
        };
        failure.retain_for_retry = true;
        Ok(SendGateGuard {
            gate: self,
            token,
            retain_for_retry: false,
        })
    }

    fn response(
        &self,
        token: u64,
        record: &OutboxRecord,
        event_id: &MatrixEventId,
        dropped: bool,
    ) -> io::Result<bool> {
        let mut state = self.state.lock().map_err(|_| invalid_gate())?;
        let pending = state.pending.as_mut().ok_or_else(invalid_gate)?;
        if pending.token != token || !pending.matches_identity(record) {
            return Err(invalid_gate());
        }
        if dropped {
            if record.attempts != 1 || pending.first_event_id.is_some() {
                return Err(invalid_gate());
            }
            pending.first_event_id = Some(event_id.clone());
            return Ok(true);
        }
        if record.attempts != 2 || pending.first_event_id.as_ref() != Some(event_id) {
            return Err(invalid_gate());
        }
        state.pending = None;
        self.held.send_replace(/*value*/ 0);
        Ok(false)
    }

    /// Called after a complete SDK response was received, before composing it.
    /// The caller retains the entire response and original Hepta checkpoint.
    pub(crate) async fn wait_for_second_response(&self) -> io::Result<()> {
        let mut held = self.held.subscribe();
        loop {
            let token = *held.borrow_and_update();
            if token == 0 {
                return Ok(());
            }
            held.changed().await.map_err(|_| invalid_gate())?;
        }
    }

    /// Only a caller that acquired the SDK sync fence may own this cleanup.
    /// Its cancellation or failure must not leave fixture state installed.
    pub(crate) fn sync_cycle(&self) -> SyncCycleGuard<'_> {
        SyncCycleGuard {
            gate: self,
            completed: false,
        }
    }

    fn release(&self, token: Option<u64>) {
        let mut state = self
            .state
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        if state
            .pending
            .as_ref()
            .is_some_and(|pending| token.is_none() || token == Some(pending.token))
        {
            state.pending = None;
            self.held.send_replace(/*value*/ 0);
        }
    }
}

pub(crate) struct SendGateGuard<'a> {
    gate: &'a SyncAcknowledgementGate,
    token: Option<u64>,
    retain_for_retry: bool,
}

impl SendGateGuard<'_> {
    /// The first, deliberately lost response retains the barrier. The second
    /// successful response releases it only after its event ID matches exactly.
    pub(crate) fn response(
        mut self,
        record: &OutboxRecord,
        event_id: &MatrixEventId,
        dropped: bool,
    ) -> io::Result<()> {
        if let Some(token) = self.token {
            self.retain_for_retry = self.gate.response(token, record, event_id, dropped)?;
        } else if dropped {
            return Err(invalid_gate());
        }
        Ok(())
    }
}

impl Drop for SendGateGuard<'_> {
    fn drop(&mut self) {
        if !self.retain_for_retry
            && let Some(token) = self.token
        {
            self.gate.release(Some(token));
        }
    }
}

pub(crate) struct SyncCycleGuard<'a> {
    gate: &'a SyncAcknowledgementGate,
    completed: bool,
}

impl SyncCycleGuard<'_> {
    pub(crate) fn complete(mut self) {
        self.completed = true;
    }
}

impl Drop for SyncCycleGuard<'_> {
    fn drop(&mut self) {
        if !self.completed {
            self.gate.release(/*token*/ None);
        }
    }
}

fn invalid_gate() -> io::Error {
    io::Error::new(
        io::ErrorKind::InvalidData,
        "post-send/pre-mark sync qualification identity or phase changed",
    )
}

#[cfg(test)]
#[path = "qualification_sync_gate_tests.rs"]
mod tests;
