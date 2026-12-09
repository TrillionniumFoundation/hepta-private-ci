//! A live recorder can only retire the original, completed invocation. A
//! denied read alone carries no terminal fact. No model or checkpoint is used.
use super::*;
use codex_hepta_neuron::NeuronWithdrawnTerminalV1;
use codex_hepta_neuron::RecordedNeuronWithdrawalV1;
use codex_hepta_types::Digest32;

pub(super) struct Basis {
    manifest: Digest32,
    datasets: Vec<Digest32>,
    owner_trust: Digest32,
}
impl Basis {
    pub(super) fn from_admission(a: &Admission) -> Self {
        Self {
            manifest: a.manifest.manifest_digest,
            datasets: a.manifest.manifest.source_dataset_digests.clone(),
            owner_trust: a.owner_trust,
        }
    }
}

pub struct RegisteredCellWithdrawalRecorderV1 {
    owner: Owner,
    slot: Slot,
}
impl RegisteredCellReadbackV1 {
    /// Pin this fresh pair to the original worker's recovered retirement index.
    pub fn bind_worker(&mut self, worker: &NeuronMicrobatchWorkerV1) -> Result<()> {
        if self.slot.get().is_some() {
            return Err("worker binding requires a fresh slot".into());
        }
        self.retired_requests
            .set(worker.metrics.retired_requests())
            .map_err(|_| "worker already bound".into())
    }
    pub fn withdrawal_recorder(&self) -> RegisteredCellWithdrawalRecorderV1 {
        RegisteredCellWithdrawalRecorderV1 {
            owner: Arc::clone(&self.owner),
            slot: Arc::clone(&self.slot),
        }
    }
}
impl RegisteredCellWithdrawalRecorderV1 {
    /// Requires the original worker incarnation, its durable success, and a
    /// matching actual withdrawal record from the captured artifact owner.
    pub fn record(
        &self,
        dispatched: &DispatchedNeuronInferenceV1,
        worker: &mut NeuronMicrobatchWorkerV1,
    ) -> Result<RecordedNeuronWithdrawalV1> {
        let slot = self
            .slot
            .get()
            .ok_or("original worker terminal is absent")?;
        let mut original = slot
            .try_lock()
            .map_err(|_| "original terminal unavailable")?;
        if !original.permit.belongs_to(dispatched)
            || !original.worker.ptr_eq(&Arc::downgrade(&worker.incarnation))
        {
            return Err("different original attempt or worker".into());
        }
        if let Some(record) = original.retired {
            return Ok(record);
        }
        let owner = self
            .owner
            .try_lock()
            .map_err(|_| "original artifact owner unavailable")?;
        if owner.trust_digest() != original.basis.owner_trust {
            return Err("original owner trust changed".into());
        }
        let frontier = owner.withdrawal_registry();
        let snapshot = frontier.snapshot();
        let notice = snapshot
            .records()
            .iter()
            .find(|r| original.basis.datasets.contains(&r.notice.dataset_digest))
            .ok_or("none of this registered artifact's datasets has been withdrawn")?;
        let terminal = &original.original.execution;
        let request = original.permit.feature_request();
        let event = NeuronWithdrawnTerminalV1 {
            input_digest: request.input_digest,
            request_key: NeuronWithdrawnTerminalV1::request_key(
                worker.scope_digest,
                worker.generation,
                &request.request_id,
                request.input_digest,
            ),
            plan_digest: terminal.plan_digest,
            execution_digest: terminal.execution_digest,
            terminal_sequence: terminal.metric_sequence,
            terminal_head: terminal.metric_head,
            manifest_digest: original.basis.manifest,
            dataset_digest: notice.notice.dataset_digest,
            withdrawal_event: notice.event_digest,
            withdrawal_frontier: frontier.head_digest(),
        };
        drop(owner);
        let record = worker.metrics.record_withdrawn_terminal(event)?;
        original.retired = Some(record);
        original.admission = None;
        Ok(record)
    }
}
