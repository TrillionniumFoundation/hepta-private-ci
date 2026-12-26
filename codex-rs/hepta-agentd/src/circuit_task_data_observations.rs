//! Original activation observations remain stable as the Circuit grows. This
//! data copy never creates a completion or settles an unresolved Circuit.

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_ledger::RunStartRecordV1;
use serde_json::json;

use super::RetainedCircuitTaskDataV1;
use super::request_value;
use crate::AgentdIdentity;
use crate::CircuitTaskErrorV1 as Error;
use crate::CircuitTaskReceiptV1;

impl<C> RetainedCircuitTaskDataV1<C> {
    /// Copy only completed activations from an original sealed readback. This
    /// does not settle an unfinished Circuit, continue a withdrawn source, or
    /// replace the original Cell owner. The embedding must invoke this method
    /// after obtaining partial readback; no automatic retry is installed here.
    pub fn retain_observed_results(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        receipt: &CircuitTaskReceiptV1,
    ) -> Result<(), Error> {
        let mut data = self.inner.lock().map_err(|_| Error::Unavailable)?;
        let request = data.request(identity, record)?;
        let run_id = &request.start.run_id;
        if data.archive.journal.get(&format!("request:{run_id}"))? != Some(&request_value(&request))
            || receipt.trace().run().run_id() != run_id
            || receipt.executions().len() != receipt.trace().completions().len()
        {
            return Err(Error::InvalidBinding);
        }
        for (activation, execution) in receipt.executions() {
            let original = data
                .archive
                .journal
                .get(&format!("input:{run_id}:{activation}"))?
                .ok_or(Error::ReconciliationRequired)?;
            if original["semantic_request_digest"]
                != json!(execution.decision.semantic_request_digest.to_string())
                || original["dispatch"]["invocation_digest"]
                    != json!(execution.completion.invocation_digest)
                || receipt.trace().completions().get(activation) != Some(&execution.completion)
                || Sha256Digest::for_bytes(&execution.output) != execution.completion.output_digest
            {
                return Err(Error::InvalidBinding);
            }
            let encoded = crate::circuit_cell_output::encode_receipt(&execution.decision)?;
            // Run-wide revision/history would change between a partial and a
            // terminal receipt, so they belong only in the terminal marker.
            data.archive.journal.retain(format!("result:{run_id}:{activation}"), json!({
                "completion": execution.completion, "decision_bytes": encoded,
                "output": execution.output, "drive_q24": execution.decision.representation.drive_q24,
                "prediction_q24": execution.decision.representation.prediction_q24,
                "computation_times": receipt.trace().computation_times().get(activation)
                    .map(|time| (time.claimed_at_ms, time.completed_at_ms)),
            }))?;
        }
        Ok(())
    }
}
