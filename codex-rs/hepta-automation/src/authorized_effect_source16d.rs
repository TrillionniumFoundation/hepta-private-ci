//! Explicit source16d full-packet request compatibility.
//!
//! Both entry points use current live owner, transaction, final-use and
//! projection barriers. Current APIs keep their digest-only default.
use super::*;

pub(super) enum AsyncDispatchProfile {
    Current,
    Source16d,
}

/// Exact claimed step, provider bytes, and final-use grant submitted to the
/// automation owner. The owner validates every binding before consuming the
/// nonce or contacting the provider.
pub struct AuthorizedEffectDispatchRequest<'a> {
    pub intent: &'a AuthorizedEffectIntent,
    pub wire_payload: &'a [u8],
    pub fence: &'a TaskFlowFence,
    pub signed_grant: &'a SignedFinalUseGrant,
    pub expected_binding: &'a FinalUseBinding,
    pub command_id: &'a str,
    pub now_ms: u64,
}

pub(super) fn validate_wire(
    intent: &AuthorizedEffectIntent,
    wire_payload: &[u8],
) -> Result<(), AuthorizedEffectError> {
    if Sha256Digest::for_bytes(wire_payload) != intent.payload_digest {
        return Err(AuthorizedEffectError::BindingMismatch);
    }
    if wire_payload.is_empty() || wire_payload.len() > 64 * 1024 {
        return Err(TaskFlowError::Invalid("effect dispatch recovery material".to_string()).into());
    }
    Ok(())
}

struct SourceRecoveryDriver<'a, D>(&'a mut D);
impl<D: AuthorizedEffectDriver> AuthorizedEffectDriver for SourceRecoveryDriver<'_, D> {
    fn provider_effect_key(
        &self,
        intent: &AuthorizedEffectIntent,
    ) -> Result<Option<ProviderEffectKey>, AuthorizedEffectDriverError> {
        self.0.recovery_key(intent).map(Some)
    }
    fn prepare_claim(
        &mut self,
        token: &VerifiedUseToken,
    ) -> Result<(), AuthorizedEffectDriverError> {
        self.0.prepare_claim(token)
    }
    fn dispatch(
        &mut self,
        request: &AuthorizedEffectRequest<'_>,
    ) -> Result<AuthorizedEffectProviderReceipt, AuthorizedEffectDriverError> {
        self.0.dispatch(request)
    }
}

impl AutomationStore {
    /// Explicit full-packet source compatibility through current owner barriers.
    pub async fn execute_authorized_taskflow_effect_dispatch<D: AuthorizedEffectDriver>(
        &self,
        authority: &FinalUseAuthority,
        driver: &mut D,
        request: AuthorizedEffectDispatchRequest<'_>,
    ) -> Result<TaskFlowStepReceipt, AuthorizedEffectError> {
        let AuthorizedEffectDispatchRequest {
            intent,
            wire_payload,
            fence,
            signed_grant,
            expected_binding,
            command_id,
            now_ms,
        } = request;
        validate_wire(intent, wire_payload)?;
        let mut source_driver = SourceRecoveryDriver(driver);
        self.execute_authorized_taskflow_effect_with_retention(
            authority,
            &mut source_driver,
            AuthorizedEffectExecutionRequest {
                intent,
                wire_payload,
                fence,
                command_id,
                now_ms,
            },
            signed_grant,
            expected_binding,
            EffectWireRetention::RetainExact,
        )
        .await
    }

    /// Explicit full-packet source compatibility through current owner barriers.
    pub async fn execute_authorized_taskflow_effect_dispatch_async<
        D: AsyncAuthorizedEffectDriver,
    >(
        &self,
        authority: &FinalUseAuthority,
        driver: &mut D,
        request: AuthorizedEffectDispatchRequest<'_>,
    ) -> Result<TaskFlowStepReceipt, AuthorizedEffectError> {
        let AuthorizedEffectDispatchRequest {
            intent,
            wire_payload,
            fence,
            signed_grant,
            expected_binding,
            command_id,
            now_ms,
        } = request;
        self.execute_authorized_taskflow_effect_async_with_profile(
            authority,
            driver,
            AuthorizedEffectExecutionRequest {
                intent,
                wire_payload,
                fence,
                command_id,
                now_ms,
            },
            signed_grant,
            expected_binding,
            AsyncDispatchProfile::Source16d,
        )
        .await
    }

    pub(super) async fn source16d_taskflow_provider_effect_intent(
        &self,
        intent: &AuthorizedEffectIntent,
        wire_payload: &[u8],
    ) -> Result<ProviderEffectIntent, AuthorizedEffectError> {
        validate_wire(intent, wire_payload)?;
        let logical_effect_id = format!("taskflow:{}:{}", intent.run_id, intent.step_id);
        let key = ProviderEffectKey::for_logical_effect(&intent.destination_id, &logical_effect_id)
            .map_err(|_| AuthorizedEffectError::BindingMismatch)?;
        let mut provider = ProviderEffectIntent::new(key, intent.payload_digest.clone());
        if let Some(first) = self
            .first_effect_dispatch_attempt(&intent.run_id, &intent.step_id, &intent.destination_id)
            .await?
        {
            provider.key = provider_recovery_key(&first.into())?;
        }
        Ok(provider)
    }
}
