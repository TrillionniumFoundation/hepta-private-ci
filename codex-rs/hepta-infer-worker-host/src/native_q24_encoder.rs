//! Actual selected base/adapter bytes executed behind existing FinalUse + WAL.
//! This finite CPU model is not a pretrained Encoder or a model-quality claim.
use codex_hepta_agentd::NativeQ24EncoderBindingV1;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_neuron::{SharedEncoderDriver, SharedEncoderDriverError, SharedEncoderOutputV1,
    SharedEncoderOwnerV1, SharedEncoderRequestV1, canonical_shared_encoder_feature_digest_v1};
use codex_hepta_types::Digest32;
use crate::neuron_microbatch::{NeuronHostResourceSampleV1, NeuronMicrobatchExecutionV1,
    NeuronMicrobatchPlanV1, NeuronMicrobatchWorkerV1};
use crate::sequence_reader_runtime_v1::{sample_process_rss, unix_ms};
use super::super::NativeReplayTurnV1;

#[path = "native_q24_encoder_error.rs"]
mod error;
#[path = "native_q24_encoder_runtime.rs"]
mod runtime;
#[path = "native_q24_encoder_kernel.rs"]
mod kernel;
#[path = "native_q24_encoder_plan.rs"]
mod plan;
#[path = "native_q24_encoder_backend.rs"]
mod backend;
#[path = "native_q24_encoder_source.rs"]
mod source;
pub use error::{NativeQ24EncoderErrorV1, NativeQ24EncoderWorkV1};
pub use runtime::NativeQ24EncoderRuntimeV1;
pub use plan::{NativeQ24EncoderPlanContextV1, PreparedNativeQ24EncoderV1};
use NativeQ24EncoderErrorV1 as E;

pub struct NativeQ24EncoderDriverV1<'a, 'b> {
    prepared: PreparedNativeQ24EncoderV1<'a>,
    worker: &'b mut NeuronMicrobatchWorkerV1,
    signed: &'b SignedFinalUseGrant,
    attempted: bool,
    work: NativeQ24EncoderWorkV1,
    execution: Option<NeuronMicrobatchExecutionV1>,
    failure: Option<E>,
}

impl<'a> PreparedNativeQ24EncoderV1<'a> {
    /// The generation and encoder identity come from the actual current loaded
    /// head. The separate signed grant is checked by the original worker.
    pub fn into_shared_encoder<'b>(self, worker: &'b mut NeuronMicrobatchWorkerV1,
        signed: &'b SignedFinalUseGrant)
        -> Result<SharedEncoderOwnerV1<NativeQ24EncoderDriverV1<'a, 'b>>, E>
    {
        let encoder = self.request.encoder_digest;
        let generation = self.request.generation;
        Ok(SharedEncoderOwnerV1::new(encoder, generation, NativeQ24EncoderDriverV1 {
            prepared: self, worker, signed, attempted: false, work: NativeQ24EncoderWorkV1::default(),
            execution: None, failure: None,
        })?)
    }
}

impl NativeQ24EncoderDriverV1<'_, '_> {
    pub fn plan(&self) -> &NeuronMicrobatchPlanV1 { &self.prepared.plan }
    pub fn weight_binding(&self) -> &NativeQ24EncoderBindingV1 { self.prepared.material.binding() }
    pub fn source_binding_digest(&self) -> Digest32 { self.prepared.replay.binding_digest() }
    pub fn work(&self) -> &NativeQ24EncoderWorkV1 { &self.work }
    pub fn last_failure(&self) -> Option<&E> { self.failure.as_ref() }
    /// Historical actual worker ACK only; a later current/source failure can
    /// leave this present while no SharedFeatureBatch was released.
    pub fn execution_receipt(&self) -> Option<&NeuronMicrobatchExecutionV1> { self.execution.as_ref() }

    fn verify_current(&mut self, deadline: u64) -> Result<(), E> {
        source::revalidate(&self.prepared.source_owner, &self.prepared.replay, deadline, &mut self.work)?;
        if self.prepared.session.current_binding(unix_ms()?)? != *self.prepared.material.binding() {
            return Err(E::Binding("actual current weights/bundle/head changed"));
        }
        source::revalidate(&self.prepared.source_owner, &self.prepared.replay, deadline, &mut self.work)?;
        let now = unix_ms()?;
        self.prepared.session.revalidate_readback(now)?;
        require_live_source(&self.prepared.replay, deadline, now)
    }

    fn execute(&mut self, request: &SharedEncoderRequestV1) -> Result<SharedEncoderOutputV1, E> {
        if request != &self.prepared.request { return Err(E::Binding("original complete Native request")); }
        if self.attempted { return Err(E::Binding("prepared physical request already attempted")); }
        self.attempted = true;
        let deadline = self.prepared.deadline.min(self.signed.grant.expires_at_unix_ms);
        self.verify_current(deadline)?;
        let resources = NeuronHostResourceSampleV1 {
            process_cpu_micros: None, resident_bytes: Some(sample_process_rss()?), lock_wait_micros: None,
        };
        let now = unix_ms()?;
        let (attempted, backend_failure) = {
            let p = &mut self.prepared;
            let mut backend = backend::Backend {
                session: &mut p.session, expected: p.material.binding(), replay: &p.replay,
                source_owner: &p.source_owner,
                request: &p.request, kernel: &p.kernel, identity: &p.identity,
                snapshot_digest: p.snapshot_digest, deadline, work: &mut self.work, failure: None,
            };
            let result = self.worker.run_authorized(now, &p.plan, self.signed, &mut backend, resources);
            (result, backend.failure.take())
        };
        if let Some(error) = backend_failure { return Err(error); }
        let receipt = attempted?;
        // Keep the real durable historical receipt even if subsequent owner I/O
        // observes expiry/revocation. It never licenses re-execution or reuse.
        self.execution = Some(receipt);
        self.verify_current(deadline)?;
        let observed = self.execution.as_ref().and_then(|r| r.results.first())
            .ok_or(E::Binding("actual worker result missing"))?;
        let features = observed.drive_q24.clone();
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(), generation: request.generation,
            encoder_digest: request.encoder_digest, input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&features),
            feature_vector_q24: features,
        })
    }
}

impl SharedEncoderDriver for NativeQ24EncoderDriverV1<'_, '_> {
    fn encode(&mut self, request: &SharedEncoderRequestV1)
        -> Result<SharedEncoderOutputV1, SharedEncoderDriverError>
    {
        match self.execute(request) {
            Ok(output) => { self.failure = None; Ok(output) }
            Err(error) => { self.failure = Some(error); Err(SharedEncoderDriverError::Rejected) }
        }
    }
}

fn require_live_source(replay: &NativeReplayTurnV1, deadline: u64, now: u64) -> Result<(), E> {
    if now >= deadline { return Err(E::Binding("physical execution deadline")); }
    let seconds = i64::try_from(now / 1000).map_err(|_| E::Binding("source clock conversion"))?;
    replay.source_use().revalidate_time_window(seconds)?;
    Ok(())
}
