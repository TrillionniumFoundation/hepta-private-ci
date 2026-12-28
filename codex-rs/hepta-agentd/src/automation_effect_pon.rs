//! Opt-in delivery to an existing, closed native development namespace.
//!
//! A successful effect means durable acceptance of the original packet only.
//! It is not active membership, confirmation, finality, training, or execution.
//! Reconciliation always reads the committed v23 packet and never submits it.

mod config;
mod observation;
mod process;
mod projection;
mod submit;

pub(crate) use config::NativeProfile;
pub(crate) use config::PonHostFileV2;

pub(crate) use config::DEVELOPMENT_GENESIS;
pub(crate) use config::DEVELOPMENT_NETWORK;
pub(crate) use config::DEVELOPMENT_PARAMETERS;
pub(crate) use observation::PacketIdentity;
pub(crate) use observation::digest_hex;
pub(crate) use observation::hex;
pub(crate) use observation::packet_identity;
pub(crate) use observation::validate_observation;
pub(crate) use process::Capture as NativeCapture;
pub(crate) use process::run as run_native_process;
pub(crate) use projection::reconcile_delivery_after_observation;

use std::sync::Arc;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_agent_protocol::MAX_PON_CLOSED_LOCAL_PACKET_BYTES;
use codex_hepta_agent_protocol::PonLocalCurrentStateV1;
use codex_hepta_agent_protocol::PonLocalProfileV1;
use codex_hepta_agent_protocol::PonLocalReconcileSnapshotV1;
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
use codex_hepta_automation::TaskFlowFence;
use codex_hepta_automation::TaskFlowStepReceipt;
use codex_hepta_contracts::ProviderEffectKey;
use codex_hepta_contracts::Sha256Digest;

use crate::AgentdError;
use observation::parse_observation;

#[derive(Clone)]
pub(crate) struct PonAuthorizedEffectDriver {
    profile: Arc<NativeProfile>,
    deadline: Instant,
}

impl PonAuthorizedEffectDriver {
    /// Constrain all later owner/database waits and native work to the original
    /// lease clock. This can shorten the existing native budget, never renew it.
    pub(crate) fn bind_lease_deadline(
        &mut self,
        invocation_started: Instant,
        invocation_now_ms: u64,
        lease_expires_at_ms: u64,
    ) -> Result<(), AgentdError> {
        let lease_duration_ms = lease_expires_at_ms
            .checked_sub(invocation_now_ms)
            .ok_or_else(|| invalid("PoN owner lease already expired"))?;
        let lease_deadline = invocation_started
            .checked_add(Duration::from_millis(lease_duration_ms))
            .ok_or_else(|| invalid("PoN owner lease deadline overflow"))?;
        self.deadline = self.deadline.min(lease_deadline);
        if Instant::now() >= self.deadline {
            return Err(invalid("PoN owner lease or native budget expired"));
        }
        Ok(())
    }
}

#[derive(Clone, Debug)]
pub(crate) struct PonReconcileOutcome {
    pub(crate) historical_delivery: Option<Box<TaskFlowStepReceipt>>,
    pub(crate) current: PonLocalReconcileSnapshotV1,
}

#[derive(Clone, Copy)]
pub(crate) enum PonReconcileAuthority<'a> {
    ObservationOnly,
    CurrentFence(&'a TaskFlowFence),
}

impl AsyncAuthorizedEffectDriver for PonAuthorizedEffectDriver {
    fn pon_packet_recovery(
        &self,
        intent: &AuthorizedEffectIntent,
        wire_payload: &[u8],
    ) -> Result<Option<PonPacketRecoveryV1>, AuthorizedEffectDriverError> {
        pon_qualification_phase!("native.recovery_hook.enter");
        if intent.destination_id != self.profile.destination_id
            || Instant::now() >= self.deadline
            || intent.final_use_scope_digest != self.profile.contract_digest
            || effect_key(&intent.destination_id, &intent.run_id, &intent.step_id).is_none()
            || self.profile.identity(wire_payload).is_none()
            || self.profile.check_closed().is_err()
        {
            return Err(AuthorizedEffectDriverError::BeforeProviderContact);
        }
        let recovery = PonPacketRecoveryV1::from_wire_packet(wire_payload)
            .map_err(|_| AuthorizedEffectDriverError::BeforeProviderContact)?;
        // Filesystem checks and the bounded packet copy are synchronous. Test
        // the same deadline again at the last provider hook before nonce claim.
        if Instant::now() >= self.deadline {
            return Err(AuthorizedEffectDriverError::BeforeProviderContact);
        }
        pon_qualification_phase!("native.recovery_hook.ready before_nonce_claim");
        Ok(Some(recovery))
    }

    fn dispatch<'a>(
        &'a mut self,
        request: AuthorizedProviderEffectRequest<'a>,
    ) -> AuthorizedEffectFuture<'a> {
        Box::pin(async move {
            pon_qualification_phase!("native.dispatch.enter after_nonce_and_attempt");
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
                pon_qualification_phase!("native.dispatch.expired_without_submit");
                // The nonce/durable attempt may already exist. Preserve the
                // conservative unresolved-delivery semantics; an expired local
                // budget is never global provider-absence or redispatch proof.
                return Ok(delivery_receipt(
                    &self.profile,
                    &identity,
                    AuthorizedEffectOutcome::Indeterminate,
                    b"native-lease-or-budget-expired-before-submit",
                ));
            }
            let output = process::invoke_before(
                Arc::clone(&self.profile),
                "submit",
                request.wire_payload.to_vec(),
                self.deadline,
            )
            .await;
            let accepted = output.as_ref().is_some_and(|value| {
                value.success
                    && submit::accepted(&value.stdout, &identity, &self.profile.configuration)
            });
            pon_qualification_phase!(
                "native.dispatch.complete capture={} accepted={accepted}",
                output.is_some()
            );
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
                    .unwrap_or(b"native-unavailable"),
            ))
        })
    }
}

impl NativeProfile {
    fn identity(&self, packet: &[u8]) -> Option<PacketIdentity> {
        packet_identity(
            packet,
            &self.configuration.network,
            &self.configuration.parameters,
            MAX_PON_CLOSED_LOCAL_PACKET_BYTES,
        )
    }

    /// Validate the existing namespace through its bounded read-only native
    /// observer before the durable owner claims FinalUse. A complete local
    /// absence is sufficient for context verification, never retry authority.
    /// Namespace changes after this read remain possible and fail closed.
    pub(crate) async fn prepare_dispatch(
        self: &Arc<Self>,
        packet: &[u8],
    ) -> Result<PonAuthorizedEffectDriver, AgentdError> {
        pon_qualification_phase!("native.preflight.enter");
        let deadline = Instant::now()
            .checked_add(self.timeout())
            .ok_or_else(|| invalid("PoN dispatch deadline overflow"))?;
        let identity = self
            .identity(packet)
            .ok_or_else(|| invalid("PoN packet is outside the configured native context"))?;
        let output =
            process::invoke_before(Arc::clone(self), "packet-status", packet.to_vec(), deadline)
                .await;
        let context = output
            .as_ref()
            .filter(|value| value.success)
            .and_then(|value| parse_observation(&value.stdout, &identity));
        pon_qualification_phase!(
            "native.preflight.return capture={} context={} expired={}",
            output.is_some(),
            context.is_some(),
            Instant::now() >= deadline
        );
        if context.is_none() || Instant::now() >= deadline {
            return Err(invalid(
                "PoN original namespace context could not be verified before FinalUse",
            ));
        }
        Ok(PonAuthorizedEffectDriver {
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
    ) -> Result<PonReconcileOutcome, AgentdError> {
        pon_qualification_phase!("native.reconcile.enter");
        let observation_started = Instant::now();
        let expected = effect_key(&self.destination_id, &pending.run_id, &pending.step_id)
            .ok_or_else(|| invalid("PoN pending provider key is outside the profile"))?;
        if pending.destination_id != self.destination_id
            || pending.provider_effect_key.as_ref() != Some(&expected)
            || !pending.pon_packet_recovery_bytes_v1.is_some_and(|length| {
                (49_508..=MAX_PON_CLOSED_LOCAL_PACKET_BYTES as u32).contains(&length)
            })
        {
            return Err(invalid(
                "PoN recovery requires the exact pinned provider and bounded v23 packet",
            ));
        }
        let original = store
            .authorized_pon_packet_recovery(pending)
            .await
            .map_err(|error| {
                AgentdError::Protocol(format!("read original PoN recovery packet: {error}"))
            })?
            .ok_or_else(|| invalid("PoN original packet is not present in the durable attempt"))?;
        pon_qualification_phase!("native.reconcile.original_packet_read.end");
        let identity = self.identity(original.as_bytes()).ok_or_else(|| {
            invalid("PoN original packet is outside the configured native context")
        })?;
        let output = process::invoke(
            Arc::clone(self),
            "packet-status",
            original.as_bytes().to_vec(),
        )
        .await;
        let observation = output
            .as_ref()
            .filter(|value| value.success)
            .and_then(|value| parse_observation(&value.stdout, &identity));
        pon_qualification_phase!(
            "native.reconcile.query.end capture={} observation={}",
            output.is_some(),
            observation.is_some()
        );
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
        pon_qualification_phase!("native.reconcile.complete");
        Ok(PonReconcileOutcome {
            historical_delivery,
            current: PonLocalReconcileSnapshotV1 {
                schema_version: 1,
                profile: PonLocalProfileV1::ClosedLocalOwner,
                provider_contract_sha256: self.contract_digest.clone(),
                packet_sha256: identity.packet_sha256,
                query_started_at_unix_ms: now_ms,
                settlement,
                current: if observation.is_some() {
                    PonLocalCurrentStateV1::Current
                } else {
                    PonLocalCurrentStateV1::Unknown
                },
                observation,
            },
        })
    }
}

pub(crate) fn now_after(now_ms: u64, started: Instant) -> Result<u64, AgentdError> {
    let elapsed = u64::try_from(started.elapsed().as_millis())
        .map_err(|_| invalid("PoN elapsed time overflow"))?;
    now_ms
        .checked_add(elapsed)
        .ok_or_else(|| invalid("PoN current time overflow"))
}

pub(crate) fn effect_key(destination: &str, run: &str, step: &str) -> Option<ProviderEffectKey> {
    // The existing async owner uses a colon-separated logical-effect identifier.
    // This fresh profile excludes ':' in the two components so that derivation
    // is injective; the ordinary HTTP/provider contracts remain unchanged.
    if run.contains(':') || step.contains(':') {
        return None;
    }
    ProviderEffectKey::for_logical_effect(destination, &format!("taskflow:{run}:{step}")).ok()
}

fn delivery_receipt(
    profile: &NativeProfile,
    identity: &PacketIdentity,
    outcome: AuthorizedEffectOutcome,
    native_output: &[u8],
) -> AuthorizedEffectProviderReceipt {
    let mut material = b"hepta.agentd.pon-closed-local.delivery-only.v1\0".to_vec();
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

#[cfg(all(test, feature = "qualification-pon-native-cli"))]
pub(crate) fn qualification_command(
    command: std::process::Command,
    packet: &[u8],
) -> std::io::Result<(bool, Vec<u8>)> {
    let output = process::run(
        command,
        packet,
        std::time::Instant::now() + std::time::Duration::from_secs(10),
        &std::sync::atomic::AtomicBool::new(false),
    )?;
    Ok((output.success, output.stdout))
}
