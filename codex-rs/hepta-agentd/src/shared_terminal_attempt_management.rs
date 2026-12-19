//! Management facts in the existing serialized owner; no automatic training.
use super::super::SharedTerminalRuntimeOwnerV1;
use super::{TerminalAttemptCheckpointV3, TerminalAttemptHistoryV3};
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeReplyV1 as Reply;

impl SharedTerminalRuntimeOwnerV1 {
    pub(crate) fn read_terminal_attempt_store_v3(&self) -> Result<Reply, Error> {
        let owner=self.terminal_attempts.as_ref().ok_or(Error::Binding("attempt store not configured"))?;
        Ok(Reply::TerminalAttemptHistoryV3(Box::new(owner.store.history_v3())))
    }
    pub(crate) fn manage_terminal_attempt_v3(&mut self, expected: &TerminalAttemptCheckpointV3, roll: bool) -> Result<Reply, Error> {
        let owner=self.terminal_attempts.as_mut().ok_or(Error::Binding("attempt store not configured"))?;
        if owner.active.is_some() || owner.legacy_active || owner.management_active {
            return Err(Error::Binding("attempt management while active"));
        }
        owner.management_active=true;
        let history: TerminalAttemptHistoryV3 = if roll { owner.store.roll_v3(expected)? }
            else { owner.store.resume_v3(expected)? };
        Ok(Reply::TerminalAttemptHistoryV3(Box::new(history)))
    }
    /// Called after the same final admission check as all original operations.
    pub(crate) fn finish_terminal_management_v3(&mut self, result: Result<Reply, Error>) -> Result<Reply, Error> {
        let Some(owner)=self.terminal_attempts.as_mut() else { return result; };
        if !owner.management_active { return result; }
        owner.management_active=false;
        let original=match result {
            Ok(reply @ Reply::TerminalAttemptHistoryV3(_)) => return Ok(reply),
            Ok(reply) => Self::admission_changed_reply(reply),
            Err(error) => error,
        };
        owner.store.hold_v3();
        Err(Error::TerminalAttemptManagementV3 {
            original:Box::new(original), history:Box::new(owner.store.history_v3()),
        })
    }
}
