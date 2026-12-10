//! Explicit maintenance of the same owner, separate from admitting new work.

use super::*;
use crate::AgentdCanonicalNeuronOwnerV1;
use crate::AgentdNeuronBridgeErrorV1;
use crate::AgentdPendingNeuronTickV1;
use codex_hepta_neuron::NeuronRuntimeOutputV1;
use std::fs::File;

impl AgentdIntelligenceProductRunnerV1 {
    /// Complete the exact existing witness CAS under current owner authority.
    /// This never reruns inference, appends another frame, or reconstructs a
    /// Ready capability. A failed attempt leaves the ticket available; only an
    /// acknowledged witness consumes it. Original run expiry is not new work.
    pub fn reconcile_neuron_pending(
        &self,
        ticket: &mut AgentdPendingNeuronTickV1,
    ) -> Result<NeuronRuntimeOutputV1, AgentdNeuronBridgeErrorV1> {
        let pending = ticket
            .pending
            .as_ref()
            .ok_or(AgentdNeuronBridgeErrorV1::AlreadyConsumed)?;
        if pending.owner.snapshot != ticket.snapshot
            || pending.input.tick_id != ticket.envelope.run_id
            || pending.input.objective_digest != ticket.envelope.objective_digest
            || pending.input.ndu_snapshot_digest != ticket.envelope.utility_receipt_digest
            || ticket.anchor.checkpoint_digest != ticket.envelope.neural_receipt_digest
        {
            return Err(AgentdNeuronBridgeErrorV1::Binding);
        }
        let mut oracle = FileBackedFreshnessOracleV1::new(
            self.authority_file.clone(),
            self.authority_verifier.clone(),
        );
        let output = pending
            .owner
            .owner
            .reconcile(&pending.input, ticket.anchor, &mut || {
                validate_current_snapshot(&ticket.snapshot, &mut oracle)
                    .map_err(AgentdNeuronBridgeErrorV1::Authority)
            })?;
        ticket.pending = None;
        Ok(output)
    }

    /// Rotate the original owner to a host-owned file. The original runtime
    /// enforces pending/frontier/segment rules; no checkpoint is imported.
    pub fn rollover_neuron(
        &self,
        owner: &AgentdCanonicalNeuronOwnerV1,
        file: File,
        max_records: usize,
    ) -> Result<(), AgentdNeuronBridgeErrorV1> {
        let mut oracle = FileBackedFreshnessOracleV1::new(
            self.authority_file.clone(),
            self.authority_verifier.clone(),
        );
        owner.owner.rollover(file, max_records, &mut || {
            validate_current_snapshot(&owner.snapshot, &mut oracle)
                .map_err(AgentdNeuronBridgeErrorV1::Authority)
        })
    }

    /// Traverse an existing successor using the original independent witness
    /// and segment verification. Callers must supply exclusively owned files.
    pub fn recover_neuron_next_segment(
        &self,
        owner: &AgentdCanonicalNeuronOwnerV1,
        file: File,
        max_records: usize,
    ) -> Result<(), AgentdNeuronBridgeErrorV1> {
        let mut oracle = FileBackedFreshnessOracleV1::new(
            self.authority_file.clone(),
            self.authority_verifier.clone(),
        );
        owner
            .owner
            .recover_next_segment(file, max_records, &mut || {
                validate_current_snapshot(&owner.snapshot, &mut oracle)
                    .map_err(AgentdNeuronBridgeErrorV1::Authority)
            })
    }
}
