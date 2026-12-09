//! Opaque recovery evidence for a real journal commit whose witness is pending.

use crate::AgentdCanonicalNeuronOwnerV1;
use codex_hepta_intelligence::CanonicalIntelligenceSnapshotV1;
use codex_hepta_intelligence::IntelligenceHostEnvelopeV1;
use codex_hepta_neuron::JournalAnchor;
use codex_hepta_neuron::NeuronTickInputV1;

pub(crate) struct PendingNeuronWitnessV1 {
    pub owner: AgentdCanonicalNeuronOwnerV1,
    pub input: NeuronTickInputV1,
}

/// Non-Clone evidence of an already-written journal frame. Only the actual
/// Ready commit error can create it. Settling it does not produce a Ready run
/// or authorize action admission, even if the original run deadline expired.
pub struct AgentdPendingNeuronTickV1 {
    pub(crate) pending: Option<PendingNeuronWitnessV1>,
    pub(crate) anchor: JournalAnchor,
    pub(crate) envelope: IntelligenceHostEnvelopeV1,
    pub(crate) snapshot: CanonicalIntelligenceSnapshotV1,
}

impl std::fmt::Debug for AgentdPendingNeuronTickV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.debug_struct("AgentdPendingNeuronTickV1")
            .field("run_id", &self.envelope.run_id)
            .field("anchor", &self.anchor)
            .finish_non_exhaustive()
    }
}

impl AgentdPendingNeuronTickV1 {
    pub(crate) fn new(
        owner: AgentdCanonicalNeuronOwnerV1,
        input: NeuronTickInputV1,
        anchor: JournalAnchor,
        envelope: IntelligenceHostEnvelopeV1,
        snapshot: CanonicalIntelligenceSnapshotV1,
    ) -> Self {
        Self {
            pending: Some(PendingNeuronWitnessV1 { owner, input }),
            anchor,
            envelope,
            snapshot,
        }
    }
    pub fn anchor(&self) -> JournalAnchor {
        self.anchor
    }
    pub fn envelope(&self) -> &IntelligenceHostEnvelopeV1 {
        &self.envelope
    }
    pub fn input(&self) -> Option<&NeuronTickInputV1> {
        self.pending.as_ref().map(|pending| &pending.input)
    }
}
