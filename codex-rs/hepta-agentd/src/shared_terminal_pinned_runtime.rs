//! Expected-model consumption through the existing resident owner and gates.

use tokio_util::sync::CancellationToken;

use crate::AgentdState;
use crate::SharedTerminalCandidateV1;
use crate::SharedTerminalCellError;
use crate::SharedTerminalModelPinV1;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeModelV1;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::shared_terminal_clock::SharedTerminalClockV1;
use codex_hepta_types::StableId;

use super::ResidentValue;
use super::SharedTerminalRuntimeOwnerV1;

impl SharedTerminalRuntimeOwnerV1 {
    #[allow(clippy::too_many_arguments)]
    pub(super) async fn predict_bound<F>(
        &mut self,
        model: &SharedTerminalRuntimeModelV1,
        expected: &SharedTerminalModelPinV1,
        sensor: &StableId,
        action: &StableId,
        state: &AgentdState,
        cancellation: &CancellationToken,
        check_ledger: F,
    ) -> Result<Reply, Error>
    where
        F: FnMut(&SharedTerminalCandidateV1, u64) -> Result<(), SharedTerminalCellError>,
    {
        // Removing the actual owner slot precedes identity and current-use
        // checks. Any failure drops its bytes; cloned handles cannot revive it.
        let mut resident = self.take_model(model)?;
        let ResidentValue::Terminal(terminal) = &mut resident.model else {
            return Err(Error::Binding("model family"));
        };
        let prediction = tokio::select! {
            biased;
            _ = cancellation.cancelled() => return Err(Error::NotReady),
            prediction = self.replay.predict_bound_with_ledger_check(
                terminal,
                expected,
                &self.artifacts,
                sensor,
                action,
                SharedTerminalClockV1::NativeMilliseconds,
                check_ledger,
            ) => prediction?,
        };
        Self::require_admission(state, cancellation)?;
        self.models.push(resident);
        Ok(Reply::BoundPrediction(prediction))
    }
}
