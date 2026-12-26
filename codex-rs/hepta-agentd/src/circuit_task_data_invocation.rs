//! Original frontend invocation and sealed result publication for retained data.

use codex_hepta_learning_ledger::RunStartRecordV1;
use serde_json::json;

use super::RetainedCircuitTaskDataV1;
use crate::AgentdCircuitTaskInvocationProviderV1;
use crate::AgentdError;
use crate::AgentdIdentity;
use crate::CircuitTaskErrorV1 as Error;
use crate::CircuitTaskReceiptV1;
use crate::CircuitTaskRequestV1;

impl<C: Send> AgentdCircuitTaskInvocationProviderV1 for RetainedCircuitTaskDataV1<C> {
    fn build(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<CircuitTaskRequestV1, AgentdError> {
        self.bind_run_start(identity, record).map_err(host_error)
    }

    fn publish_result(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        receipt: &CircuitTaskReceiptV1,
    ) -> Result<(), AgentdError> {
        if receipt.trace().run().outcome().is_none() || receipt.trace().run().unresolved() != 0 {
            return Err(host_error(Error::InvalidBinding));
        }
        self.retain_observed_results(identity, record, receipt)
            .map_err(host_error)?;
        let mut data = self
            .inner
            .lock()
            .map_err(|_| host_error(Error::Unavailable))?;
        data.archive.journal.retain(format!("published:{}", record.snapshot.run_id), json!({
            "history_digest": receipt.trace().history_digest(),
            "revision": receipt.trace().run().revision(), "outcome": receipt.trace().run().outcome(),
            "completion_count": receipt.trace().completions().len(),
        })).map_err(host_error)
    }
}

fn host_error(error: Error) -> AgentdError {
    AgentdError::Protocol(format!("Circuit task data owner: {error}"))
}
