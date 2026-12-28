//! Provider selection stays inside the existing Agentd effect owner.
//! PoN reconciliation uses the owner's persisted exact wire bytes; it never sends.
use super::pon_adapter::PonLocalProviderEffectAdapter;
use super::pon_observation::chain_observation_matches_intent;
use codex_hepta_contracts::ProviderEffectAdapter;
use codex_hepta_contracts::ProviderEffectDispatch;
use codex_hepta_contracts::ProviderEffectFuture;
use codex_hepta_contracts::ProviderEffectIdempotencyCapability;
use codex_hepta_contracts::ProviderEffectIntent;
use codex_hepta_contracts::ProviderEffectKey;
use codex_hepta_contracts::ProviderEffectLookup;
use codex_model_provider::HttpProviderEffectAdapter;

#[derive(Clone)]
pub(super) enum AgentdProviderEffectAdapter {
    Http(HttpProviderEffectAdapter),
    Pon(PonLocalProviderEffectAdapter),
}

impl std::fmt::Debug for AgentdProviderEffectAdapter {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::Http(adapter) => formatter.debug_tuple("Http").field(adapter).finish(),
            Self::Pon(adapter) => formatter.debug_tuple("Pon").field(adapter).finish(),
        }
    }
}

impl ProviderEffectAdapter for AgentdProviderEffectAdapter {
    fn capability(&self) -> ProviderEffectIdempotencyCapability {
        match self {
            Self::Http(adapter) => adapter.capability(),
            Self::Pon(adapter) => adapter.capability(),
        }
    }

    fn dispatch<'a>(
        &'a self,
        intent: &'a ProviderEffectIntent,
    ) -> ProviderEffectFuture<'a, ProviderEffectDispatch> {
        match self {
            Self::Http(adapter) => adapter.dispatch(intent),
            Self::Pon(adapter) => adapter.dispatch(intent),
        }
    }

    fn dispatch_with_payload<'a>(
        &'a self,
        intent: &'a ProviderEffectIntent,
        wire_payload: &'a [u8],
    ) -> ProviderEffectFuture<'a, ProviderEffectDispatch> {
        match self {
            Self::Http(adapter) => adapter.dispatch_with_payload(intent, wire_payload),
            Self::Pon(adapter) => adapter.dispatch_with_payload(intent, wire_payload),
        }
    }

    fn lookup<'a>(
        &'a self,
        key: &'a ProviderEffectKey,
    ) -> ProviderEffectFuture<'a, ProviderEffectLookup> {
        match self {
            Self::Http(adapter) => adapter.lookup(key),
            Self::Pon(adapter) => adapter.lookup(key),
        }
    }

    fn lookup_for_intent<'a>(
        &'a self,
        intent: &'a ProviderEffectIntent,
    ) -> ProviderEffectFuture<'a, ProviderEffectLookup> {
        match self {
            Self::Http(adapter) => adapter.lookup_for_intent(intent),
            Self::Pon(adapter) => adapter.lookup_for_intent(intent),
        }
    }

    fn lookup_for_reconciliation<'a>(
        &'a self,
        intent: &'a ProviderEffectIntent,
        wire_payload: Option<&'a [u8]>,
    ) -> ProviderEffectFuture<'a, ProviderEffectLookup> {
        Self::lookup_for_reconciliation(self, intent, wire_payload)
    }
}

impl AgentdProviderEffectAdapter {
    /// Driven by the owner's joined worker so a borrowed live boundary stays
    /// in scope through completion of the actual provider exchange.
    pub(super) async fn dispatch_with_payload_at_contact<E>(
        &self,
        intent: &ProviderEffectIntent,
        wire_payload: &[u8],
        at_contact: impl FnOnce() -> Result<(), E> + Send,
    ) -> Result<ProviderEffectDispatch, E> {
        match self {
            Self::Http(adapter) => {
                adapter
                    .dispatch_with_payload_at_contact(intent, wire_payload, at_contact)
                    .await
            }
            Self::Pon(adapter) => {
                adapter
                    .dispatch_with_payload_at_contact(intent, wire_payload, at_contact)
                    .await
            }
        }
    }

    pub(super) async fn lookup_for_reconciliation_at_contact<E>(
        &self,
        intent: &ProviderEffectIntent,
        wire_payload: Option<&[u8]>,
        at_contact: impl FnOnce() -> Result<(), E> + Send,
    ) -> Result<ProviderEffectLookup, E> {
        match self {
            Self::Http(adapter) => {
                adapter
                    .lookup_for_intent_at_contact(intent, at_contact)
                    .await
            }
            Self::Pon(adapter) => {
                let Some(wire_payload) = wire_payload.filter(|bytes| bytes.len() <= 1024 * 1024)
                else {
                    return Ok(ProviderEffectLookup::Unknown);
                };
                adapter
                    .lookup_at_contact(intent, wire_payload, at_contact)
                    .await
            }
        }
    }

    pub(super) async fn current_chain_observation_at_contact<E>(
        &self,
        intent: &ProviderEffectIntent,
        wire_payload: Option<&[u8]>,
        at_contact: impl FnOnce() -> Result<(), E> + Send,
    ) -> Result<Option<crate::AutomationEffectChainObservation>, E> {
        let Self::Pon(adapter) = self else {
            return Ok(None);
        };
        let Some(wire_payload) = wire_payload.filter(|bytes| bytes.len() <= 1024 * 1024) else {
            return Ok(None);
        };
        Ok(adapter
            .observe_at_contact(intent, wire_payload, at_contact)
            .await?
            .filter(|observation| chain_observation_matches_intent(observation, intent)))
    }

    pub(super) fn lookup_for_reconciliation<'a>(
        &'a self,
        intent: &'a ProviderEffectIntent,
        wire_payload: Option<&'a [u8]>,
    ) -> ProviderEffectFuture<'a, ProviderEffectLookup> {
        match self {
            Self::Http(adapter) => adapter.lookup_for_reconciliation(intent, wire_payload),
            Self::Pon(adapter) => adapter.lookup_for_reconciliation(intent, wire_payload),
        }
    }

    pub(super) async fn current_chain_observation(
        &self,
        intent: &ProviderEffectIntent,
        wire_payload: Option<&[u8]>,
    ) -> Option<crate::AutomationEffectChainObservation> {
        let Self::Pon(adapter) = self else {
            return None;
        };
        let wire_payload = wire_payload?;
        if wire_payload.len() > 1024 * 1024 {
            return None;
        }
        let wire_payload = wire_payload.to_vec();
        let adapter = adapter.clone();
        let intent = intent.clone();
        let expected = intent.clone();
        let observation =
            tokio::task::spawn_blocking(move || adapter.observe_blocking(intent, wire_payload))
                .await
                .ok()
                .flatten()?;
        chain_observation_matches_intent(&observation, &expected).then_some(observation)
    }
}
