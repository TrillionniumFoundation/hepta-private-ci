//! Common original-owner authorization checks around explicit native adapters.
//! The chosen startup backend fixes transport; no call falls back between them.

use std::time::Instant;

use codex_hepta_automation::AsyncAuthorizedEffectDriver;
use codex_hepta_automation::AuthorizedEffectFuture;
use codex_hepta_automation::AuthorizedProviderEffectRequest;
use codex_hepta_automation::PonPacketRecoveryV1;
use codex_hepta_automation::TaskFlowRun;

use super::*;
use crate::automation_effect_pon::PonAuthorizedEffectDriver;
use crate::automation_effect_pon::PonReconcileAuthority;
use crate::automation_effect_pon::now_after;
use crate::automation_effect_pon_live::LiveAuthorizedEffectDriver;

enum NativeTransport {
    Closed(PonAuthorizedEffectDriver),
    Live(LiveAuthorizedEffectDriver),
}

pub(super) struct NativeDriver<'host> {
    host: &'host AgentdAutomationEffectHost,
    transport: NativeTransport,
}

impl NativeDriver<'_> {
    pub(super) fn bind_lease_deadline(
        &mut self,
        started: Instant,
        now_ms: u64,
        expires: u64,
    ) -> Result<(), AgentdError> {
        match &mut self.transport {
            NativeTransport::Closed(driver) => driver.bind_lease_deadline(started, now_ms, expires),
            NativeTransport::Live(driver) => driver.bind_lease_deadline(started, now_ms, expires),
        }
    }
}

impl AsyncAuthorizedEffectDriver for NativeDriver<'_> {
    fn pon_packet_recovery(
        &self,
        intent: &AuthorizedEffectIntent,
        packet: &[u8],
    ) -> Result<Option<PonPacketRecoveryV1>, AuthorizedEffectDriverError> {
        // This runs after the automation owner's two reads and before claim.
        // The file supplies a bounded snapshot, not a second authority: claim
        // still linearizes against the original owner's actual committed head.
        let refreshed = self.host.refresh_revocations();
        pon_qualification_phase!(
            "host.native.preclaim.revocations.checked ok={}",
            refreshed.is_ok()
        );
        refreshed.map_err(|_| AuthorizedEffectDriverError::BeforeProviderContact)?;
        match &self.transport {
            NativeTransport::Closed(driver) => driver.pon_packet_recovery(intent, packet),
            NativeTransport::Live(driver) => driver.pon_packet_recovery(intent, packet),
        }
    }

    fn dispatch<'a>(
        &'a mut self,
        request: AuthorizedProviderEffectRequest<'a>,
    ) -> AuthorizedEffectFuture<'a> {
        Box::pin(async move {
            // The original owner has entered its active-effect guard after
            // the durable attempt write. A changed file must fail closed here:
            // update_revocations returns DispatchInProgress, so this check
            // cannot silently commit a new head across that existing cutoff.
            // No transport has been contacted; the owner's normal no-contact
            // path retains the burned nonce and original recovery material.
            let refreshed = self.host.refresh_revocations();
            pon_qualification_phase!(
                "host.native.entered.revocations.checked ok={}",
                refreshed.is_ok()
            );
            refreshed.map_err(|_| AuthorizedEffectDriverError::BeforeProviderContact)?;
            match &mut self.transport {
                NativeTransport::Closed(driver) => driver.dispatch(request).await,
                NativeTransport::Live(driver) => driver.dispatch(request).await,
            }
        })
    }
}

impl AgentdAutomationEffectHost {
    pub(super) async fn prepare_native(
        &self,
        packet: &[u8],
    ) -> Result<NativeDriver<'_>, AgentdError> {
        let transport = match &self.backend {
            EffectBackend::Pon(profile) => {
                NativeTransport::Closed(profile.prepare_dispatch(packet).await?)
            }
            EffectBackend::PonLive(profile) => {
                NativeTransport::Live(profile.prepare_dispatch(packet).await?)
            }
            EffectBackend::Http(_) => {
                return Err(AgentdError::Invalid(
                    "HTTP cannot enter a native adapter".to_string(),
                ));
            }
        };
        Ok(NativeDriver {
            host: self,
            transport,
        })
    }

    pub(super) async fn execute_native(
        &self,
        store: &AutomationStore,
        intent: &AuthorizedEffectIntent,
        packet: &[u8],
        signed_grant: &SignedFinalUseGrant,
        command_id: &str,
        now_ms: u64,
        invocation_started: Instant,
    ) -> Result<TaskFlowStepReceipt, AgentdError> {
        pon_qualification_phase!("host.execute.preflight.begin");
        let mut driver = self.prepare_native(packet).await?;
        pon_qualification_phase!("host.execute.preflight.end");
        let current_run = store
            .taskflow_run(&intent.run_id)
            .await
            .map_err(|error| AgentdError::Protocol(format!("reread PoN TaskFlow run: {error}")))?
            .ok_or_else(|| AgentdError::Invalid("PoN TaskFlow run no longer exists".to_string()))?;
        pon_qualification_phase!("host.execute.run_reread.end");
        self.refresh_revocations()?;
        let current_now_ms = now_after(now_ms, invocation_started)?;
        let current_fence = self
            .current_fence(&current_run, current_now_ms)
            .map_err(|error| {
                AgentdError::GenerationFenced(format!(
                    "PoN authority after native context preflight: {error}"
                ))
            })?;
        let lease_expires_at_ms = current_run.lease_expires_at_ms.ok_or_else(|| {
            AgentdError::GenerationFenced("PoN owner lease is missing".to_string())
        })?;
        driver.bind_lease_deadline(invocation_started, now_ms, lease_expires_at_ms)?;
        let binding = intent
            .final_use_binding()
            .map_err(|error| AgentdError::Invalid(error.to_string()))?;
        pon_qualification_phase!("host.execute.current_fence.ready owner.begin");
        let result = store
            .execute_authorized_taskflow_effect_async(
                &self.authority,
                &mut driver,
                intent,
                packet,
                &current_fence,
                signed_grant,
                &binding,
                command_id,
                current_now_ms,
            )
            .await;
        pon_qualification_phase!("host.execute.owner.end ok={}", result.is_ok());
        result.map_err(|error| {
            AgentdError::Protocol(format!("automation authorized effect dispatch: {error}"))
        })
    }

    pub(super) async fn reconcile_native(
        &self,
        store: &AutomationStore,
        pending: &AuthorizedEffectPending,
        run: &TaskFlowRun,
        now_ms: u64,
        invocation_started: Instant,
    ) -> Result<AgentdAutomationEffectReconcileOutcome, AgentdError> {
        pon_qualification_phase!("host.reconcile.run_read.end");
        if run.owner_agent_id != self.agent_id {
            return Err(AgentdError::GenerationFenced(
                "PoN observation belongs to another Agent".to_string(),
            ));
        }
        let now_ms = now_after(now_ms, invocation_started)?;
        let fence = if run
            .lease_expires_at_ms
            .is_some_and(|expiry| expiry > now_ms)
        {
            Some(self.current_fence(run, now_ms)?)
        } else {
            None
        };
        let authority = match &fence {
            Some(fence) => PonReconcileAuthority::CurrentFence(fence),
            None => PonReconcileAuthority::ObservationOnly,
        };
        match &self.backend {
            EffectBackend::Pon(profile) => profile
                .reconcile(store, pending, authority, now_ms)
                .await
                .map(|value| AgentdAutomationEffectReconcileOutcome::PonLocal(Box::new(value))),
            EffectBackend::PonLive(profile) => profile
                .reconcile(store, pending, authority, now_ms)
                .await
                .map(|value| AgentdAutomationEffectReconcileOutcome::PonLive(Box::new(value))),
            EffectBackend::Http(_) => Err(AgentdError::Invalid(
                "HTTP cannot enter native reconciliation".to_string(),
            )),
        }
    }
}
