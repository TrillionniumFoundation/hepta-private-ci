//! Original exact provider recovery; immutable evidence never authorizes redispatch.
use super::*;

impl AgentdAutomationEffectHost {
    pub(super) async fn observe_chain_at_boundary(
        &self,
        pending: &AuthorizedEffectPending,
        before_lookup: &(dyn Fn() -> Result<(), AgentdError> + Sync),
    ) -> Option<crate::AutomationEffectChainObservation> {
        self.observe_chain_with_wire_at_boundary(
            pending,
            pending.wire_payload.as_deref(),
            before_lookup,
        )
        .await
    }

    pub(super) async fn observe_chain_with_wire_at_boundary(
        &self,
        pending: &AuthorizedEffectPending,
        wire_payload: Option<&[u8]>,
        before_lookup: &(dyn Fn() -> Result<(), AgentdError> + Sync),
    ) -> Option<crate::AutomationEffectChainObservation> {
        let EffectProvider::Adapter(adapter @ AgentdProviderEffectAdapter::Pon(_)) = &self.adapter
        else {
            return None;
        };
        before_lookup().ok()?;
        let intent = self.provider_intent(pending).ok()?;
        let observation = adapter
            .current_chain_observation_at_contact(&intent, wire_payload, before_lookup)
            .await
            .ok()
            .flatten();
        before_lookup().ok()?;
        observation
    }

    pub(super) async fn reconcile_original_at_boundary(
        &self,
        store: &AutomationStore,
        pending: &AuthorizedEffectPending,
        now_ms: u64,
        before_lookup: &(dyn Fn() -> Result<(), AgentdError> + Sync),
    ) -> Result<AgentdAutomationEffectReconcileOutcome, AgentdError> {
        let run_id = pending.run_id.as_str();
        let step_id = pending.step_id.as_str();
        let attempt = pending.attempt;
        if let Some(receipt) = store
            .read_terminal_authorized_taskflow_effect(run_id, step_id, attempt)
            .await
            .map_err(|error| {
                AgentdError::Protocol(format!("read settled provider occurrence: {error}"))
            })?
        {
            let chain = if pending.provider_effect_key.is_some() && pending.wire_payload.is_some() {
                self.observe_chain_at_boundary(&pending, before_lookup)
                    .await
            } else {
                None
            };
            return Ok(AgentdAutomationEffectReconcileOutcome::observed(
                Box::new(receipt),
                chain,
            ));
        }
        if store
            .read_settled_authorized_taskflow_effect_absence(run_id, step_id, attempt)
            .await
            .map_err(|error| {
                AgentdError::Protocol(format!("read settled provider absence: {error}"))
            })?
            .is_some()
        {
            return Ok(AgentdAutomationEffectReconcileOutcome::ProvenAbsent);
        }
        let run = store
            .taskflow_run(run_id)
            .await
            .map_err(|error| AgentdError::Protocol(format!("read effect TaskFlow run: {error}")))?
            .ok_or_else(|| {
                AgentdError::Invalid("effect TaskFlow run does not exist".to_string())
            })?;
        let fence = self.owner_fence(&run)?;
        // The profile is not authority: before any external status I/O, read
        // the real immutable step under its original owner/generation fence.
        let step = store
            .read_taskflow_step(run_id, step_id, attempt, &fence)
            .await
            .map_err(|error| AgentdError::Protocol(format!("read original effect fence: {error}")))?
            .ok_or_else(|| AgentdError::Protocol("original effect step is missing".into()))?;
        if step.intent_digest != pending.intent_digest
            || step.payload_digest != pending.payload_digest
        {
            return Err(AgentdError::GenerationFenced(
                "original effect differs from its immutable step bytes".into(),
            ));
        }
        if let Some(local) = store
            .settle_authorized_taskflow_effect_observation(run_id, step_id, attempt, &fence)
            .await
            .map_err(|error| {
                AgentdError::Protocol(format!(
                    "settle durable authorized effect observation: {error}"
                ))
            })?
        {
            match local {
                AuthorizedEffectRecoveryResult::Observed(receipt)
                    if receipt.final_outcome.is_some()
                        || matches!(
                            receipt.observation,
                            Some(
                                TaskFlowStepObservation::Succeeded
                                    | TaskFlowStepObservation::Failed
                            )
                        ) =>
                {
                    let chain = if pending.provider_effect_key.is_some()
                        && pending.wire_payload.is_some()
                    {
                        self.observe_chain_at_boundary(&pending, before_lookup)
                            .await
                    } else {
                        None
                    };
                    return Ok(AgentdAutomationEffectReconcileOutcome::observed(
                        receipt, chain,
                    ));
                }
                AuthorizedEffectRecoveryResult::ProvenAbsent => {
                    return Ok(AgentdAutomationEffectReconcileOutcome::ProvenAbsent);
                }
                AuthorizedEffectRecoveryResult::Observed(_) => {}
            }
        }
        if pending.provider_effect_key.is_none() || pending.wire_payload.is_none() {
            return Ok(AgentdAutomationEffectReconcileOutcome::Indeterminate);
        }
        let provider_intent = self.provider_intent(&pending)?;
        let EffectProvider::Adapter(adapter) = &self.adapter else {
            return Err(AgentdError::Invalid(
                "exact ordinary recovery requires its original provider adapter".into(),
            ));
        };
        let observation = adapter
            .lookup_for_reconciliation_at_contact(
                &provider_intent,
                pending.wire_payload.as_deref(),
                before_lookup,
            )
            .await?;
        before_lookup()?;
        match observation {
            ProviderEffectLookup::Ack(ack) => {
                if ack.validate_for(&provider_intent).is_err() {
                    return Ok(AgentdAutomationEffectReconcileOutcome::Indeterminate);
                }
                let receipt = AuthorizedEffectProviderReceipt::from_provider_ack(
                    ack,
                    ProviderEffectAckSource::StatusLookup,
                );
                match store
                    .recover_authorized_taskflow_effect(
                        run_id,
                        step_id,
                        attempt,
                        &fence,
                        AuthorizedEffectRecovery::Observed(receipt),
                        now_ms,
                    )
                    .await
                    .map_err(|error| {
                        AgentdError::Protocol(format!(
                            "reconcile authorized effect terminal observation: {error}"
                        ))
                    })? {
                    AuthorizedEffectRecoveryResult::Observed(receipt) => {
                        let chain = self
                            .observe_chain_at_boundary(&pending, before_lookup)
                            .await;
                        Ok(AgentdAutomationEffectReconcileOutcome::observed(
                            receipt, chain,
                        ))
                    }
                    AuthorizedEffectRecoveryResult::ProvenAbsent => Err(AgentdError::Protocol(
                        "status lookup cannot manufacture provider absence".to_string(),
                    )),
                }
            }
            ProviderEffectLookup::Conflict { .. } => Err(AgentdError::Protocol(
                "provider reports a same-key payload conflict".to_string(),
            )),
            ProviderEffectLookup::NotFound | ProviderEffectLookup::Unknown => {
                Ok(AgentdAutomationEffectReconcileOutcome::Indeterminate)
            }
        }
    }
}
