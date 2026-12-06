//! Borrowed packet authority reaches the last native-process entry boundary.
use super::pon_executable;
use super::pon_execution::ProviderDispatchBudget;
use super::pon_execution::ProviderDispatchOwner;
use super::pon_process;
use super::pon_provider::AgentdProviderEffectAdapter;
use super::pon_provider::MAX_PON_PACKET_BYTES;
use super::pon_provider::MAX_PON_PROCESS_OUTPUT_BYTES;
use super::pon_provider::PonInvocation;
use super::pon_provider::PonLocalProviderEffectAdapter;
use codex_hepta_automation::AuthorizedEffectDriverError;
use codex_hepta_contracts::ProviderEffectDispatch;
use codex_hepta_contracts::ProviderEffectIntent;
use codex_hepta_contracts::Sha256Digest;
use std::time::Duration;
use std::time::Instant;

pub(super) struct ProviderContactGuard<'a> {
    owner: ProviderDispatchOwner<'a>,
    budget: ProviderDispatchBudget,
    timeout: Duration,
    #[cfg(test)]
    spawn_gate: Option<&'a super::pon_execution::ProviderEntryGate>,
}

impl ProviderContactGuard<'_> {
    pub(super) async fn call_with_current_owner<T>(
        self,
        call: impl FnOnce() -> T,
    ) -> Result<T, AuthorizedEffectDriverError> {
        #[cfg(test)]
        if let Some(gate) = self.spawn_gate
            && !gate.wait_for_release()
        {
            return Err(AuthorizedEffectDriverError::BeforeProviderContact);
        }
        self.owner.require_current_entry().await?;
        // No awaited work separates this final budget/owner check from the
        // synchronous call. This does not claim an atomic fence against a
        // concurrent owner transition after the verified read.
        self.budget.require_timeout(self.timeout)?;
        Ok(call())
    }
}

impl AgentdProviderEffectAdapter {
    pub(super) async fn dispatch_packet_with_guard(
        &self,
        intent: &ProviderEffectIntent,
        wire_payload: &[u8],
        owner: ProviderDispatchOwner<'_>,
        budget: ProviderDispatchBudget,
        #[cfg(test)] spawn_gate: Option<&super::pon_execution::ProviderEntryGate>,
    ) -> ProviderEffectDispatch {
        let Self::Pon(adapter) = self else {
            return ProviderEffectDispatch::NotDispatched {
                reason_code: "pon_packet_provider_required".to_string(),
            };
        };
        if Sha256Digest::for_bytes(wire_payload) != intent.payload_sha256 {
            return ProviderEffectDispatch::NotDispatched {
                reason_code: "pon_packet_payload_binding_invalid".to_string(),
            };
        }
        let guard = ProviderContactGuard {
            owner,
            budget,
            timeout: adapter.timeout,
            #[cfg(test)]
            spawn_gate,
        };
        let invocation = adapter
            .invoke_guarded("submit", wire_payload, Some(guard))
            .await;
        PonLocalProviderEffectAdapter::dispatch_result(intent.clone(), invocation)
    }
}

impl PonLocalProviderEffectAdapter {
    pub(super) async fn invoke_guarded(
        &self,
        operation: &str,
        wire_payload: &[u8],
        guard: Option<ProviderContactGuard<'_>>,
    ) -> PonInvocation {
        let Some(deadline) = Instant::now().checked_add(self.timeout) else {
            return PonInvocation::BeforeStart;
        };
        if wire_payload.is_empty()
            || wire_payload.len() > MAX_PON_PACKET_BYTES
            || self.validate_paths().is_err()
        {
            return PonInvocation::BeforeStart;
        }
        // Packet calls already run on their scoped provider worker. Preparing
        // here avoids another 'static blocking-pool handoff, preserving the
        // borrowed owner through potentially slow path/hash verification.
        let Ok(executable) = pon_executable::PinnedExecutable::prepare(
            &self.binary,
            self.binary_sha256.as_str(),
            deadline,
        ) else {
            return PonInvocation::BeforeStart;
        };
        // Filesystem stalls are not preemptible; the original operation deadline
        // and packet owner are checked again after preparation, before spawn.
        let outcome = if guard.is_some() {
            pon_process::run_guarded(
                self.command(operation, executable.path()),
                wire_payload,
                deadline,
                MAX_PON_PROCESS_OUTPUT_BYTES,
                guard,
            )
            .await
        } else {
            pon_process::run(
                self.command(operation, executable.path()),
                wire_payload,
                deadline,
                MAX_PON_PROCESS_OUTPUT_BYTES,
            )
            .await
        };
        match outcome {
            pon_process::Outcome::BeforeStart => PonInvocation::BeforeStart,
            pon_process::Outcome::Unknown => PonInvocation::Unknown,
            pon_process::Outcome::Complete(stdout) => match serde_json::from_slice(&stdout) {
                Ok(value) => PonInvocation::Value(value),
                Err(_) => PonInvocation::Unknown,
            },
        }
    }
}

#[cfg(all(test, unix))]
#[path = "automation_effect_host_pon_contact_owner_tests.rs"]
mod owner_tests;
