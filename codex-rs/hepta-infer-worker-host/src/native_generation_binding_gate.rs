//! A borrowed, single-step gate; the original owner still claims and enters use.

use std::time::Duration;

use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::native::NativeNduFinalUseEvidenceV1;
use codex_hepta_infer_core::durable_control::native::NativeRequest;
use codex_hepta_infer_core::durable_control::native::NativeRunRecord;
use codex_hepta_types::Digest32;

use super::super::super::unix_time_ms;
use super::NativeGenerationFinalUseV1;
use super::NativeGenerationNduPolicyV1;
use super::NativeGenerationStepInputsV1;
use super::NativeGenerationStepProviderV1;
use super::NativeGenerationStepQueryV1;
use super::NativeGenerationUseV1;
use super::Result;

pub(crate) struct NativeGenerationBindingSessionV1<'a> {
    pub policy: &'a NativeGenerationNduPolicyV1,
    pub provider: &'a mut dyn NativeGenerationStepProviderV1,
    pub timeout: Duration,
}

impl NativeGenerationBindingSessionV1<'_> {
    pub async fn prepare(
        &mut self,
        query: NativeGenerationStepQueryV1,
        use_at: NativeGenerationUseV1,
    ) -> Result<NativeGenerationStepGateV1<'_>> {
        let admitted = tokio::time::timeout(
            self.timeout,
            self.provider.produce(self.policy, &query, &use_at),
        )
        .await
        .map_err(|_| "native per-step input production exceeded its deadline")??;
        admitted.require(self.policy, &query, &use_at.refreshed(unix_time_ms()?)?)?;
        Ok(NativeGenerationStepGateV1 {
            policy: self.policy,
            provider: &mut *self.provider,
            query,
            use_at,
            admitted,
            native_request: None,
            effect_attempted: false,
            effect: None,
        })
    }
}

pub(crate) struct NativeGenerationStepGateV1<'a> {
    policy: &'a NativeGenerationNduPolicyV1,
    provider: &'a mut dyn NativeGenerationStepProviderV1,
    query: NativeGenerationStepQueryV1,
    use_at: NativeGenerationUseV1,
    admitted: NativeGenerationStepInputsV1,
    native_request: Option<NativeRequest>,
    effect_attempted: bool,
    // Retain the original shared Cell lease through the actual physical send.
    effect: Option<(NativeGenerationStepInputsV1, NativeGenerationUseV1)>,
}

impl NativeGenerationStepGateV1<'_> {
    pub fn source_payload_digest(&self, original: &str) -> Result<String> {
        let original: Digest32 = original.parse()?;
        Ok(Digest32::of_parts(&[
            b"hepta.native-generation.bound-request.v1\0",
            original.as_array(),
            self.admitted.binding_digest().as_array(),
        ])
        .to_string())
    }

    pub fn bind_native(
        &mut self,
        request: &NativeRequest,
        prompt: &str,
        maximum_in_flight: usize,
        original_payload_digest: &str,
    ) -> Result<()> {
        if self.native_request.is_some()
            || self.effect_attempted
            || !matches!(&self.use_at, NativeGenerationUseV1::Admission { .. })
            || request.request_id != self.query.request_id()
            || request.principal_id != self.query.principal_id().as_str()
            || request.worker_generation != self.query.worker_generation()
            || request.model != self.query.model()
            || maximum_in_flight != self.query.maximum_in_flight()
            || self.query.prompt() != Some(prompt)
            || request.payload_digest != self.source_payload_digest(original_payload_digest)?
        {
            return Err("native step gate does not match the exact reservation request".into());
        }
        self.admitted.require(
            self.policy,
            &self.query,
            &self.use_at.refreshed(unix_time_ms()?)?,
        )?;
        self.native_request = Some(request.clone());
        Ok(())
    }

    /// Called only after the original owner has claimed and durably recorded
    /// its dispatch. This method cannot construct, replace or enter its token.
    pub async fn before_effect(
        &mut self,
        binding: FinalUseBinding,
        record: NativeRunRecord,
        now_ms: u64,
    ) -> Result<()> {
        if self.effect_attempted
            || self.native_request.as_ref() != Some(&record.request)
            || binding.subject_id != self.query.principal_id().as_str()
        {
            return Err(
                "native final-use attempt is repeated or belongs to another request".into(),
            );
        }
        self.effect_attempted = true;
        let use_at = NativeGenerationUseV1::FinalUse(NativeGenerationFinalUseV1::from_owner(
            binding, record, now_ms,
        )?);
        let inputs = self
            .provider
            .produce(self.policy, &self.query, &use_at)
            .await?;
        if inputs.cell() != self.admitted.cell() {
            return Err("native Cell observation changed between admission and final use".into());
        }
        inputs.require(
            self.policy,
            &self.query,
            &use_at.refreshed(unix_time_ms()?)?,
        )?;
        self.effect = Some((inputs, use_at));
        Ok(())
    }

    /// Synchronous final freshness check after the original owner health fence
    /// and immediately before its VerifiedUseToken.enter call.
    pub fn require_before_enter(
        &self,
        binding: &FinalUseBinding,
        record: &NativeRunRecord,
        now_ms: u64,
    ) -> Result<()> {
        let (inputs, original_use) = self
            .effect
            .as_ref()
            .ok_or("native per-step final-use evaluation is missing")?;
        let current_use = NativeGenerationUseV1::FinalUse(NativeGenerationFinalUseV1::from_owner(
            binding.clone(),
            record.clone(),
            now_ms,
        )?);
        if original_use.digest()? != current_use.digest()? {
            return Err(
                "native original owner record changed after NDU final-use evaluation".into(),
            );
        }
        inputs.require(self.policy, &self.query, &current_use)
    }

    /// Same original writer and dispatch revision; no effect permission here.
    pub fn persist_before_enter(&self, control: &mut DurableInferenceControl) -> Result<()> {
        let (inputs, use_at) = self
            .effect
            .as_ref()
            .ok_or("native numeric FinalUse input is missing before journal sync")?;
        let encoded = inputs.final_use_evidence(&self.query, use_at)?;
        control.record_native_ndu_final_use(self.query.request_id(), encoded)?;
        Ok(())
    }

    pub fn require_persisted_before_enter(
        &self,
        binding: &FinalUseBinding,
        record: &NativeRunRecord,
        now_ms: u64,
        saved: Option<&NativeNduFinalUseEvidenceV1>,
    ) -> Result<()> {
        self.require_before_enter(binding, record, now_ms)?;
        let (inputs, use_at) = self
            .effect
            .as_ref()
            .ok_or("native numerical input is absent")?;
        let expected = inputs.final_use_evidence(&self.query, use_at)?;
        let saved = saved.ok_or("native numerical FinalUse evidence was not synced")?;
        if saved.native_request_id != self.query.request_id()
            || saved.evidence_json != expected
            || saved.owner_record_digest
                != codex_hepta_infer_core::durable_control::native::native_ndu_record_digest_v1(
                    record,
                )?
                .to_string()
        {
            return Err("native persisted numerical FinalUse evidence differs".into());
        }
        Ok(())
    }

    pub fn local_binding_digest(&self) -> Result<Digest32> {
        if !matches!(&self.use_at, NativeGenerationUseV1::LocalSeal { .. })
            || self.native_request.is_some()
            || self.effect_attempted
        {
            return Err("native local completion is not a local-seal binding".into());
        }
        self.admitted.require(
            self.policy,
            &self.query,
            &self.use_at.refreshed(unix_time_ms()?)?,
        )?;
        Ok(self.admitted.binding_digest())
    }
}
