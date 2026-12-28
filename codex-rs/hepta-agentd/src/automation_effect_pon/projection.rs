//! Shared owner projection after a complete native query. This does not query,
//! submit or mint authority; the adapter must validate its original packet and
//! provider contract before supplying an observed delivery receipt.

use std::time::Instant;

use codex_hepta_agent_protocol::PonLocalSettlementModeV1;
use codex_hepta_automation::AuthorizedEffectPending;
use codex_hepta_automation::AuthorizedEffectProviderReceipt;
use codex_hepta_automation::AuthorizedEffectRecovery;
use codex_hepta_automation::AuthorizedEffectRecoveryResult;
use codex_hepta_automation::AutomationStore;
use codex_hepta_automation::TaskFlowStepObservation;
use codex_hepta_automation::TaskFlowStepReceipt;

use super::PonReconcileAuthority;
use super::invalid;
use super::now_after;
use crate::AgentdError;

pub(crate) async fn reconcile_delivery_after_observation(
    store: &AutomationStore,
    pending: &AuthorizedEffectPending,
    authority: PonReconcileAuthority<'_>,
    now_ms: u64,
    observation_started: Instant,
    observed_delivery: Option<AuthorizedEffectProviderReceipt>,
) -> Result<(Option<Box<TaskFlowStepReceipt>>, PonLocalSettlementModeV1), AgentdError> {
    // No settlement precedes the async native read. A changed original tuple or
    // a lease lost during that read downgrades the result to observation only.
    let mut observed_at_ms = now_after(now_ms, observation_started)?;
    let authority = match authority {
        PonReconcileAuthority::ObservationOnly => PonReconcileAuthority::ObservationOnly,
        PonReconcileAuthority::CurrentFence(fence) => {
            let run = store.taskflow_run(&pending.run_id).await.map_err(|error| {
                AgentdError::Protocol(format!("reread PoN observation owner: {error}"))
            })?;
            observed_at_ms = now_after(now_ms, observation_started)?;
            if run.as_ref().is_some_and(|run| {
                run.owner_agent_id == fence.owner_agent_id
                    && run.owner_id.as_deref() == Some(fence.owner_id.as_str())
                    && run.owner_epoch == Some(fence.owner_epoch)
                    && run.generation == Some(fence.generation)
                    && run.fencing_token.as_deref() == Some(fence.fencing_token.as_str())
                    && run
                        .lease_expires_at_ms
                        .is_some_and(|expiry| expiry > observed_at_ms)
            }) {
                PonReconcileAuthority::CurrentFence(fence)
            } else {
                PonReconcileAuthority::ObservationOnly
            }
        }
    };
    let (local, settlement) = match authority {
        PonReconcileAuthority::ObservationOnly => (None, PonLocalSettlementModeV1::ReadOnly),
        PonReconcileAuthority::CurrentFence(fence) => (
            store
                .settle_authorized_taskflow_effect_observation(
                    &pending.run_id,
                    &pending.step_id,
                    pending.attempt,
                    fence,
                )
                .await
                .map_err(|error| {
                    AgentdError::Protocol(format!("read historical PoN delivery: {error}"))
                })?,
            PonLocalSettlementModeV1::CurrentTaskflowFence,
        ),
    };
    pon_qualification_phase!("native.reconcile.local_settlement.end");
    let mut historical_delivery = match local {
        Some(AuthorizedEffectRecoveryResult::Observed(receipt)) => Some(receipt),
        Some(AuthorizedEffectRecoveryResult::ProvenAbsent) => {
            return Err(invalid(
                "PoN recovery cannot use provider absence to submit again",
            ));
        }
        None => None,
    };
    if historical_delivery
        .as_ref()
        .is_none_or(|receipt| receipt.observation == Some(TaskFlowStepObservation::Indeterminate))
        && let Some(receipt) = observed_delivery
        && let PonReconcileAuthority::CurrentFence(fence) = authority
    {
        historical_delivery = match store
            .recover_authorized_taskflow_effect(
                &pending.run_id,
                &pending.step_id,
                pending.attempt,
                fence,
                AuthorizedEffectRecovery::Observed(receipt),
                observed_at_ms,
            )
            .await
            .map_err(|error| {
                AgentdError::Protocol(format!("settle observed PoN delivery: {error}"))
            })? {
            AuthorizedEffectRecoveryResult::Observed(receipt) => Some(receipt),
            AuthorizedEffectRecoveryResult::ProvenAbsent => {
                return Err(invalid("PoN local observation cannot prove global absence"));
            }
        };
    }
    Ok((historical_delivery, settlement))
}
