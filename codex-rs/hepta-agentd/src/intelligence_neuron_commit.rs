//! Final owner publication used by the ordinary Agentd Ready admission path.

use super::*;
use crate::AgentdNeuronBridgeErrorV1;
use codex_hepta_neuron::NeuronRuntimeOutputV1;

impl AgentdIntelligenceProductRunnerV1 {
    pub(crate) fn commit_prepared_neuron(
        &self,
        prepared: &mut PreparedAgentdIntelligenceRunV1,
        mut current_run_start: impl FnMut() -> Result<(), crate::AgentdError>,
    ) -> Result<Option<NeuronRuntimeOutputV1>, AgentdNeuronBridgeErrorV1> {
        let Some(commit) = &prepared.neuron_commit else {
            return Ok(None);
        };
        let mut oracle = FileBackedFreshnessOracleV1::new(
            self.authority_file.clone(),
            self.authority_verifier.clone(),
        );
        let snapshot = &prepared.snapshot;
        let deadline_ms = prepared.run_snapshot.deadline_ms;
        let receipt = commit.commit(&prepared.envelope, snapshot, &mut || {
            current_run_start()
                .map_err(|error| AgentdNeuronBridgeErrorV1::RunStart(Box::new(error)))?;
            validate_current_snapshot(snapshot, &mut oracle)
                .map_err(AgentdNeuronBridgeErrorV1::Authority)?;
            if wall_clock_ms().map_err(|_| AgentdNeuronBridgeErrorV1::Unavailable)? >= deadline_ms {
                return Err(AgentdNeuronBridgeErrorV1::ReadyExpired);
            }
            current_run_start()
                .map_err(|error| AgentdNeuronBridgeErrorV1::RunStart(Box::new(error)))
        })?;
        prepared.committed_neuron = Some(receipt.clone());
        if receipt.tick.abstain || receipt.signal.abstain {
            return Err(AgentdNeuronBridgeErrorV1::CommittedAbstention(Box::new(
                receipt,
            )));
        }
        Ok(Some(receipt))
    }
}
