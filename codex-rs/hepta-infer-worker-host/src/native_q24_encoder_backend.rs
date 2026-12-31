//! Physical execution runs only inside the original signed worker fence/WAL.
use std::time::Instant;
use codex_hepta_agentd::{CurrentNativeQ24EncoderV1, NativeQ24EncoderBindingV1};
use codex_hepta_infer_core::shared_feature_v2::SharedFeatureIdentityV2;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_types::Digest32;
use crate::neuron_microbatch::{NeuronBatchHeadResultV1, NeuronBatchHeadV1, NeuronFrozenFeatureV1,
    NeuronMicrobatchBackendV1, NeuronMicrobatchErrorV1};
use crate::sequence_reader_runtime_v1::unix_ms;
use super::{NativeQ24EncoderErrorV1 as E, NativeQ24EncoderWorkV1, require_live_source};
use super::kernel::Kernel;
use codex_hepta_memory::SharedExperienceUseV1;

pub(super) struct Backend<'s, 'a> {
    pub session: &'s mut CurrentNativeQ24EncoderV1<'a>,
    pub expected: &'s NativeQ24EncoderBindingV1,
    pub source: &'s SharedExperienceUseV1,
    pub source_owner: &'s CognitiveStore,
    pub request: &'s SharedEncoderRequestV1,
    pub kernel: &'s Kernel,
    pub identity: &'s SharedFeatureIdentityV2,
    pub snapshot_digest: Digest32,
    pub deadline: u64,
    pub work: &'s mut NativeQ24EncoderWorkV1,
    pub failure: Option<E>,
}

impl Backend<'_, '_> {
    fn compute(&mut self, snapshot: &NeuronFrozenFeatureV1, heads: &[NeuronBatchHeadV1])
        -> Result<Vec<NeuronBatchHeadResultV1>, E>
    {
        if snapshot.semantic_digest() != self.snapshot_digest
            || snapshot.features_q24() != self.request.input_features_q24.as_slice()
            || heads.len() != 1 || heads[0].request_id != self.request.request_id
            || heads[0].head_digest != self.kernel.digest()
            || heads[0].expected_width != self.expected.feature_width()
        { return Err(E::Binding("exact original frozen request and operator")); }
        // The original worker has already claimed FinalUse and durably written
        // dispatch intent. Its waiting time never extends source/artifact expiry.
        self.work.authorized_backend_entries += 1;
        let began = Instant::now();
        super::source::revalidate(self.source_owner, self.source, self.deadline, self.work)?;
        let now = unix_ms()?;
        if self.session.current_binding(now)? != *self.expected {
            return Err(E::Binding("selected weights changed before physical projection"));
        }
        super::source::revalidate(self.source_owner, self.source, self.deadline, self.work)?;
        let now = unix_ms()?;
        self.session.revalidate_readback(now)?;
        require_live_source(self.source, self.deadline, now)?;
        let values = self.kernel.evaluate(&self.request.input_features_q24, self.identity,
            now, self.deadline, self.work)?;
        let now = unix_ms()?;
        if self.session.current_binding(now)? != *self.expected {
            return Err(E::Binding("selected weights changed after physical projection"));
        }
        super::source::revalidate(self.source_owner, self.source, self.deadline, self.work)?;
        let now = unix_ms()?;
        self.session.revalidate_readback(now)?;
        require_live_source(self.source, self.deadline, now)?;
        Ok(vec![NeuronBatchHeadResultV1 {
            request_id: self.request.request_id.clone(), head_digest: self.kernel.digest(),
            // This explicitly declared encoder profile consumes only drive.
            // The old paired wire's prediction vector is reserved zero data,
            // never a value/uncertainty/calibration or model-quality claim.
            prediction_q24: vec![0; values.len()], drive_q24: values,
            elapsed_micros: u64::try_from(began.elapsed().as_micros()).unwrap_or(u64::MAX),
        }])
    }
}

impl NeuronMicrobatchBackendV1 for Backend<'_, '_> {
    fn execute_batch(&mut self, snapshot: &NeuronFrozenFeatureV1, heads: &[NeuronBatchHeadV1])
        -> Result<Vec<NeuronBatchHeadResultV1>, NeuronMicrobatchErrorV1>
    {
        match self.compute(snapshot, heads) {
            Ok(output) => Ok(output),
            Err(error) => {
                self.failure = Some(error);
                Err(NeuronMicrobatchErrorV1::BackendRejected)
            }
        }
    }
}
