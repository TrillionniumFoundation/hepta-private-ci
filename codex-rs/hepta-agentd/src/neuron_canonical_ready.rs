//! One-use publication of a real owner preparation after canonical Ready.

use std::fmt;
use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_intelligence::CanonicalIntelligenceSnapshotV1;
use codex_hepta_intelligence::IntelligenceHostEnvelopeV1;
use codex_hepta_neuron::NeuronRuntimeOutputV1;

use crate::AgentdNeuronBridgeErrorV1;
use crate::neuron_canonical_bridge::PreparedCanonicalNeuronV1;

#[derive(Clone)]
pub(crate) struct ReadyNeuronCommitV1 {
    envelope: IntelligenceHostEnvelopeV1,
    snapshot: CanonicalIntelligenceSnapshotV1,
    // Prepared runs remain Clone for compatibility. Every clone shares the
    // same one-use token; no clone duplicates a model or journal capability.
    prepared: Arc<Mutex<Option<PreparedCanonicalNeuronV1>>>,
}

impl fmt::Debug for ReadyNeuronCommitV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("ReadyNeuronCommitV1")
            .field("run_id", &self.envelope.run_id)
            .finish_non_exhaustive()
    }
}

impl PartialEq for ReadyNeuronCommitV1 {
    fn eq(&self, other: &Self) -> bool {
        self.envelope == other.envelope
            && self.snapshot == other.snapshot
            && Arc::ptr_eq(&self.prepared, &other.prepared)
    }
}

impl Eq for ReadyNeuronCommitV1 {}

impl ReadyNeuronCommitV1 {
    pub(crate) fn bind(
        prepared: PreparedCanonicalNeuronV1,
        envelope: &IntelligenceHostEnvelopeV1,
        snapshot: &CanonicalIntelligenceSnapshotV1,
    ) -> Result<Self, AgentdNeuronBridgeErrorV1> {
        let input = &prepared.port;
        if prepared.owner.snapshot != *snapshot
            || envelope.snapshot_digest != snapshot.digest()
            || input.run_id != envelope.run_id
            || input.snapshot_digest != envelope.snapshot_digest
            || input.candidate_set_digest != envelope.candidate_set_digest
            || input.objective_digest != envelope.objective_digest
            || input.predecessor_digest != envelope.utility_receipt_digest
            || prepared.prepared.sparse_receipt().checkpoint_after != envelope.neural_receipt_digest
            || prepared.prepared.checkpoint().digest() != envelope.neural_receipt_digest
            || prepared.prepared.sparse_receipt().authority.grants_any()
        {
            return Err(AgentdNeuronBridgeErrorV1::Binding);
        }
        Ok(Self {
            envelope: envelope.clone(),
            snapshot: snapshot.clone(),
            prepared: Arc::new(Mutex::new(Some(prepared))),
        })
    }

    pub(crate) fn commit(
        &self,
        envelope: &IntelligenceHostEnvelopeV1,
        snapshot: &CanonicalIntelligenceSnapshotV1,
        current: &mut dyn FnMut() -> Result<(), AgentdNeuronBridgeErrorV1>,
    ) -> Result<NeuronRuntimeOutputV1, AgentdNeuronBridgeErrorV1> {
        // Compare complete typed identities, including public envelope fields;
        // comparing only its stored digest would permit a changed projection.
        if *envelope != self.envelope || *snapshot != self.snapshot {
            return Err(AgentdNeuronBridgeErrorV1::Binding);
        }
        let prepared = self
            .prepared
            .lock()
            .map_err(|_| AgentdNeuronBridgeErrorV1::Unavailable)?
            .take()
            .ok_or(AgentdNeuronBridgeErrorV1::AlreadyConsumed)?;
        let input = prepared.prepared.input().clone();
        match prepared.owner.owner.commit(prepared.prepared, current) {
            Err(AgentdNeuronBridgeErrorV1::Runtime(
                error @ codex_hepta_neuron::NeuronRuntimeError::WitnessAfterCommit {
                    anchor, ..
                },
            )) => Err(AgentdNeuronBridgeErrorV1::PendingWitness {
                error,
                recovery: Box::new(crate::AgentdPendingNeuronTickV1::new(
                    prepared.owner,
                    input,
                    anchor,
                    self.envelope.clone(),
                    self.snapshot.clone(),
                )),
            }),
            result => result,
        }
    }
}

/// Keep an acknowledged neuron publication attached to every later run/context
/// admission failure. Publication cannot be rolled back by the run coordinator.
pub(crate) fn finish_neuron_admission<T>(
    admission: Result<T, crate::AgentdError>,
    committed: Option<NeuronRuntimeOutputV1>,
) -> Result<T, crate::AgentdError> {
    admission.map_err(|source| match committed {
        Some(receipt) => AgentdNeuronBridgeErrorV1::AdmissionAfterCommit {
            receipt: Box::new(receipt),
            source: Box::new(source),
        }
        .into(),
        None => source,
    })
}
