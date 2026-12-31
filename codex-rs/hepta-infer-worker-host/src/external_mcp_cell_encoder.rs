//! Opaque pairing of an original external observation and the actual physical
//! two-matrix plan. An arbitrary SharedEncoderDriver cannot enter this adapter.
use codex_hepta_agentd::NativeQ24EncoderBindingV1;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_neuron::{SharedEncoderOwnerV1, SharedEncoderRequestV1};
use codex_hepta_types::Digest32;
use crate::native_app_server::{NativeQ24EncoderDriverV1, NativeQ24EncoderErrorV1,
    NativeQ24EncoderRuntimeV1, PreparedNativeQ24EncoderV1};
use crate::neuron_microbatch::{NeuronMicrobatchPlanV1, NeuronMicrobatchWorkerV1};

pub struct PreparedExternalMcpQ24EncoderV1<'a> {
    pub(crate) prepared: PreparedNativeQ24EncoderV1<'a>,
    pub(crate) observation_digest: Digest32,
}
pub struct ExternalMcpQ24EncoderV1<'a, 'b> {
    pub(super) encoder: SharedEncoderOwnerV1<NativeQ24EncoderDriverV1<'a, 'b>>,
    pub(super) source_binding: Digest32,
    pub(super) observation_digest: Digest32,
    pub(super) original_request: SharedEncoderRequestV1,
}
impl<'a> PreparedExternalMcpQ24EncoderV1<'a> {
    pub fn plan(&self) -> &NeuronMicrobatchPlanV1 { self.prepared.plan() }
    pub fn request(&self) -> &SharedEncoderRequestV1 { self.prepared.request() }
    pub fn weight_binding(&self) -> &NativeQ24EncoderBindingV1 { self.prepared.weight_binding() }
    pub fn runtime(&self) -> &NativeQ24EncoderRuntimeV1 { self.prepared.runtime() }
    pub fn source_binding_digest(&self) -> Digest32 { self.prepared.source_binding_digest() }
    pub fn into_shared_encoder<'b>(self, worker: &'b mut NeuronMicrobatchWorkerV1,
        signed: &'b SignedFinalUseGrant) -> Result<ExternalMcpQ24EncoderV1<'a, 'b>, NativeQ24EncoderErrorV1>
    {
        let source_binding = self.prepared.source_binding_digest();
        let original_request = self.prepared.request().clone();
        Ok(ExternalMcpQ24EncoderV1 { encoder: self.prepared.into_shared_encoder(worker, signed)?,
            source_binding, observation_digest: self.observation_digest, original_request })
    }
}
impl<'a, 'b> ExternalMcpQ24EncoderV1<'a, 'b> {
    /// Preserve actual physical counters, real historical WAL ACK and failures.
    /// Dropping/reading this driver does not authorize another execution.
    pub fn into_driver(self) -> NativeQ24EncoderDriverV1<'a, 'b> { self.encoder.into_driver() }
}
