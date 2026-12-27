//! A long-lived Agentd owner whose private port accepts one verified readback.

use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_agentd::AgentdNeuronOwner;
use codex_hepta_neuron::NeuronInferenceControlPort;
use codex_hepta_neuron::NeuronModelError;
use codex_hepta_neuron::NeuronRuntime;

use super::*;

type Slot = Arc<Mutex<Option<(NeuronFeatureRequestV1, NeuronFeatureReceiptV1)>>>;

pub(super) struct OriginalFeaturePort(Slot);

impl NeuronInferenceControlPort for OriginalFeaturePort {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        let (expected, receipt) = self
            .0
            .lock()
            .map_err(|_| NeuronModelError::Indeterminate)?
            .take()
            .ok_or(NeuronModelError::Indeterminate)?;
        if request != &expected {
            return Err(NeuronModelError::Rejected);
        }
        Ok(receipt)
    }
}

/// Explicit host composition over an existing bound runtime. No startup switch,
/// source selection, grant issuer, reservation or evaluator is installed here.
pub struct SequenceNeuronOwnerV1<W: AnchorWitnessStore> {
    pub(super) owner: AgentdNeuronOwner<W, OriginalFeaturePort>,
    pub(super) slot: Slot,
    // Bounded live-owner admission, derived from its actual request and plan.
    // Exact retries cannot renew the original monotonic cutoff or change source.
    pub(super) pending: Option<(NeuronFeatureRequestV1, Digest32, Instant)>,
}

impl<W: AnchorWitnessStore> SequenceNeuronOwnerV1<W> {
    pub fn new(runtime: NeuronRuntime<W>) -> Result<Self, NeuronSequenceBridgeErrorV1> {
        if runtime.runtime_binding_v2().is_none() {
            return Err(NeuronSequenceBridgeErrorV1::BindingMismatch);
        }
        let slot = Arc::new(Mutex::new(None));
        Ok(Self {
            owner: AgentdNeuronOwner::new(runtime, OriginalFeaturePort(Arc::clone(&slot))),
            slot,
            pending: None,
        })
    }

    pub fn runtime(&self) -> &NeuronRuntime<W> {
        self.owner.runtime()
    }

    /// Reconcile only a publication retained as pending by this same owner.
    /// The empty private port cannot execute or fabricate a missing result.
    /// A completed/reopened checkpoint is not permission to repeat its tick.
    pub fn reconcile_witness(
        &mut self,
        input: NeuronTickInputV1,
    ) -> Result<NeuronRuntimeOutputV1, NeuronSequenceBridgeErrorV1> {
        if self
            .slot
            .lock()
            .map_err(|_| NeuronSequenceBridgeErrorV1::ReconcileOnly)?
            .is_some()
        {
            return Err(NeuronSequenceBridgeErrorV1::ReconcileOnly);
        }
        let output = self
            .owner
            .tick(input)
            .map_err(NeuronSequenceBridgeErrorV1::Owner)?;
        self.pending = None;
        Ok(output)
    }
}
