//! Read the original durable publication; never mint or append a new run.
use super::*;
use codex_hepta_learning_ledger::RunStartAppendReceipt;

impl ObjectiveRuntimeHost {
    pub(crate) fn read_existing_output_publication(
        &self,
        run_id: &StableId,
    ) -> Result<(RunStartRecordV1, RunStartAppendReceipt), AgentdError> {
        let state = self
            .state
            .lock()
            .map_err(|_| AgentdError::Protocol("objective runtime mutex is poisoned".to_owned()))?;
        let record = state
            .journal
            .get(run_id)
            .map_err(store_error)?
            .ok_or_else(|| invalid("output has no original RunStart publication"))?
            .clone();
        let publication = state
            .journal
            .publication_receipt(run_id)
            .map_err(store_error)?
            .ok_or_else(|| invalid("output has no original RunStart acknowledgement"))?;
        Ok((record, publication))
    }
}
