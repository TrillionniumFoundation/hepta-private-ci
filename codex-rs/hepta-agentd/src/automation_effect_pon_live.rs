//! Explicit one-shot packet delivery and fresh queries against a pinned live
//! native owner. No cold namespace, redispatch or new FinalUse is created here.

mod config;
mod pins;
mod process;
mod response;

#[cfg(test)]
mod test_support;

pub(crate) use config::LiveNativeProfile;
pub(crate) use config::PonLiveHostFileV3;

use std::sync::Arc;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_agent_protocol::MAX_PON_NATIVE_LIVE_PACKET_BYTES;
use codex_hepta_agent_protocol::PonLiveProfileV1;
use codex_hepta_agent_protocol::PonLiveReconcileSnapshotV1;
use codex_hepta_agent_protocol::PonLocalCurrentStateV1;
use codex_hepta_automation::AsyncAuthorizedEffectDriver;
use codex_hepta_automation::AuthorizedEffectDriverError;
use codex_hepta_automation::AuthorizedEffectFuture;
use codex_hepta_automation::AuthorizedEffectIntent;
use codex_hepta_automation::AuthorizedEffectOutcome;
use codex_hepta_automation::AuthorizedEffectPending;
use codex_hepta_automation::AuthorizedEffectProviderReceipt;
use codex_hepta_automation::AuthorizedProviderEffectRequest;
use codex_hepta_automation::AutomationStore;
use codex_hepta_automation::PonPacketRecoveryV1;
use codex_hepta_automation::TaskFlowStepReceipt;
use codex_hepta_contracts::Sha256Digest;

use crate::AgentdError;
use crate::automation_effect_pon::PacketIdentity;
use crate::automation_effect_pon::PonReconcileAuthority;
use crate::automation_effect_pon::effect_key;
use crate::automation_effect_pon::packet_identity;
use crate::automation_effect_pon::reconcile_delivery_after_observation;
use config::Operation;

pub(crate) struct LiveAuthorizedEffectDriver {
    profile: Arc<LiveNativeProfile>,
    deadline: Instant,
}

impl LiveAuthorizedEffectDriver {
    pub(crate) fn bind_lease_deadline(
        &mut self,
        invocation_started: Instant,
        invocation_now_ms: u64,
        lease_expires_at_ms: u64,
    ) -> Result<(), AgentdError> {
        let duration = lease_expires_at_ms
            .checked_sub(invocation_now_ms)
            .ok_or_else(|| invalid("PoN live owner lease already expired"))?;
        let lease_deadline = invocation_started
            .checked_add(Duration::from_millis(duration))
            .ok_or_else(|| invalid("PoN live owner lease deadline overflow"))?;
        self.deadline = self.deadline.min(lease_deadline);
        if Instant::now() >= self.deadline {
            return Err(invalid("PoN live owner lease or native budget expired"));
        }
        Ok(())
    }
}

#[derive(Clone, Debug)]
pub(crate) struct PonLiveReconcileOutcome {
    pub(crate) historical_delivery: Option<Box<TaskFlowStepReceipt>>,
    pub(crate) current: PonLiveReconcileSnapshotV1,
}

impl AsyncAuthorizedEffectDriver for LiveAuthorizedEffectDriver {
    fn pon_packet_recovery(
        &self,
        intent: &AuthorizedEffectIntent,
        wire_payload: &[u8],
    ) -> Result<Option<PonPacketRecoveryV1>, AuthorizedEffectDriverError> {
        if intent.destination_id != self.profile.destination_id
            || intent.final_use_scope_digest != self.profile.contract_digest
            || Instant::now() >= self.deadline
            || effect_key(&intent.destination_id, &intent.run_id, &intent.step_id).is_none()
            || self.profile.identity(wire_payload).is_none()
            || self.profile.check_identity().is_err()
        {
            return Err(AuthorizedEffectDriverError::BeforeProviderContact);
        }
        let original = PonPacketRecoveryV1::from_wire_packet(wire_payload)
            .map_err(|_| AuthorizedEffectDriverError::BeforeProviderContact)?;
        if Instant::now() >= self.deadline {
            return Err(AuthorizedEffectDriverError::BeforeProviderContact);
        }
        Ok(Some(original))
    }

    fn dispatch<'a>(
        &'a mut self,
        request: AuthorizedProviderEffectRequest<'a>,
    ) -> AuthorizedEffectFuture<'a> {
        Box::pin(async move {
            let expected = effect_key(
                &self.profile.destination_id,
                &request.intent.run_id,
                &request.intent.step_id,
            );
            let identity = self.profile.identity(request.wire_payload);
            if expected.as_ref() != Some(&request.provider_intent.key)
                || identity
                    .as_ref()
                    .is_none_or(|value| value.packet_sha256 != request.intent.payload_digest)
            {
                return Err(AuthorizedEffectDriverError::BeforeProviderContact);
            }
            let Some(identity) = identity else {
                return Err(AuthorizedEffectDriverError::BeforeProviderContact);
            };
            if Instant::now() >= self.deadline {
                return Ok(delivery_receipt(
                    &self.profile,
                    &identity,
                    AuthorizedEffectOutcome::Indeterminate,
                    b"native-live-lease-or-budget-expired-before-push",
                ));
            }
            let output = process::invoke_before(
                Arc::clone(&self.profile),
                Operation::Submit,
                request.wire_payload.to_vec(),
                self.deadline,
            )
            .await;
            let accepted = output.as_ref().is_some_and(|value| {
                value.success
                    && response::accepted(&value.stdout, &identity, &self.profile.configuration)
            });
            Ok(delivery_receipt(
                &self.profile,
                &identity,
                if accepted {
                    AuthorizedEffectOutcome::Succeeded
                } else {
                    AuthorizedEffectOutcome::Indeterminate
                },
                output
                    .as_ref()
                    .map(|value| value.stdout.as_slice())
                    .unwrap_or(b"native-live-unavailable"),
            ))
        })
    }
}

impl LiveNativeProfile {
    fn identity(&self, packet: &[u8]) -> Option<PacketIdentity> {
        packet_identity(
            packet,
            &self.configuration.network,
            &self.configuration.parameters,
            MAX_PON_NATIVE_LIVE_PACKET_BYTES,
        )
    }

    pub(crate) async fn prepare_dispatch(
        self: &Arc<Self>,
        packet: &[u8],
    ) -> Result<LiveAuthorizedEffectDriver, AgentdError> {
        let deadline = Instant::now()
            .checked_add(self.timeout())
            .ok_or_else(|| invalid("PoN live dispatch deadline overflow"))?;
        let identity = self
            .identity(packet)
            .ok_or_else(|| invalid("PoN packet is outside the configured live context"))?;
        let output = process::invoke_before(
            Arc::clone(self),
            Operation::Status,
            packet.to_vec(),
            deadline,
        )
        .await;
        let observation = output
            .as_ref()
            .filter(|value| value.success)
            .and_then(|value| response::observation(&value.stdout, &identity, &self.configuration));
        pon_qualification_phase!(
            "native.live.preflight.return capture={} context={} expired={}",
            output.is_some(),
            observation.is_some(),
            Instant::now() >= deadline
        );
        if observation.is_none() || Instant::now() >= deadline {
            return Err(invalid(
                "PoN live endpoint context could not be verified before FinalUse",
            ));
        }
        Ok(LiveAuthorizedEffectDriver {
            profile: Arc::clone(self),
            deadline,
        })
    }

    pub(crate) async fn reconcile(
        self: &Arc<Self>,
        store: &AutomationStore,
        pending: &AuthorizedEffectPending,
        authority: PonReconcileAuthority<'_>,
        now_ms: u64,
    ) -> Result<PonLiveReconcileOutcome, AgentdError> {
        let observation_started = Instant::now();
        let expected = effect_key(&self.destination_id, &pending.run_id, &pending.step_id)
            .ok_or_else(|| invalid("PoN live pending provider key is outside the profile"))?;
        if pending.destination_id != self.destination_id
            || pending.provider_effect_key.as_ref() != Some(&expected)
            || !pending.pon_packet_recovery_bytes_v1.is_some_and(|length| {
                (49_508..=MAX_PON_NATIVE_LIVE_PACKET_BYTES as u32).contains(&length)
            })
        {
            return Err(invalid(
                "PoN live recovery requires its exact provider and bounded v23 packet",
            ));
        }
        let original = store
            .authorized_pon_packet_recovery(pending)
            .await
            .map_err(|error| {
                AgentdError::Protocol(format!("read original live PoN packet: {error}"))
            })?
            .ok_or_else(|| {
                invalid("PoN live original packet is absent from its durable attempt")
            })?;
        let identity = self.identity(original.as_bytes()).ok_or_else(|| {
            invalid("PoN live original packet differs from its configured context")
        })?;
        let deadline = Instant::now()
            .checked_add(self.timeout())
            .ok_or_else(|| invalid("PoN live observation deadline overflow"))?;
        let output = process::invoke_before(
            Arc::clone(self),
            Operation::Status,
            original.as_bytes().to_vec(),
            deadline,
        )
        .await;
        let observation = output
            .as_ref()
            .filter(|value| value.success)
            .and_then(|value| response::observation(&value.stdout, &identity, &self.configuration));
        let observed_delivery = observation
            .as_ref()
            .filter(|value| value.stored_exact)
            .map(|_| {
                delivery_receipt(
                    self,
                    &identity,
                    AuthorizedEffectOutcome::Succeeded,
                    output
                        .as_ref()
                        .map(|value| value.stdout.as_slice())
                        .unwrap_or_default(),
                )
            });
        let (historical_delivery, settlement) = reconcile_delivery_after_observation(
            store,
            pending,
            authority,
            now_ms,
            observation_started,
            observed_delivery,
        )
        .await?;
        Ok(PonLiveReconcileOutcome {
            historical_delivery,
            current: PonLiveReconcileSnapshotV1 {
                schema_version: 1,
                profile: PonLiveProfileV1::NativeLiveOwner,
                provider_contract_sha256: self.contract_digest.clone(),
                packet_sha256: identity.packet_sha256,
                endpoint: self.endpoint(),
                query_started_at_unix_ms: now_ms,
                settlement,
                current: if observation.is_some() {
                    PonLocalCurrentStateV1::Current
                } else {
                    PonLocalCurrentStateV1::Unknown
                },
                verified_transport_response: observation.is_some(),
                observation,
            },
        })
    }
}

fn delivery_receipt(
    profile: &LiveNativeProfile,
    identity: &PacketIdentity,
    outcome: AuthorizedEffectOutcome,
    native_output: &[u8],
) -> AuthorizedEffectProviderReceipt {
    let mut material = b"hepta.agentd.pon-native-live.delivery-only.v1\0".to_vec();
    material.extend_from_slice(profile.contract_digest.as_str().as_bytes());
    material.extend_from_slice(identity.packet_sha256.as_str().as_bytes());
    material.extend_from_slice(identity.block.as_str().as_bytes());
    material.push(u8::from(outcome == AuthorizedEffectOutcome::Succeeded));
    material.extend_from_slice(Sha256Digest::for_bytes(native_output).as_str().as_bytes());
    AuthorizedEffectProviderReceipt {
        outcome,
        receipt_digest: Sha256Digest::for_bytes(&material),
    }
}

fn invalid(message: &str) -> AgentdError {
    AgentdError::Invalid(message.to_string())
}
