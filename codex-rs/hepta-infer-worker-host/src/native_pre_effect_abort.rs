//! Durable paired compensation before physical effect entry. Recovery can only
//! finish an already committed abort intent, never recreate a live token.

use codex_hepta_agentd::AgentCancellationDisposition;
use codex_hepta_agentd::AgentRunPhase;
use codex_hepta_agentd::AgentRunReceipt;
use codex_hepta_agentd::AgentdClient;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::native::NativeAbortOwnerAttempt;
use codex_hepta_infer_core::durable_control::native::NativeCancelledOwnerPredecessor;
use codex_hepta_infer_core::durable_control::native::NativeOwnerDispatchBinding;
use codex_hepta_infer_core::durable_control::native::NativePreEffectAbortToken;
use codex_hepta_infer_core::durable_control::native::NativePreparedAbortProof;
use codex_hepta_infer_core::durable_control::native::NativeRunRecord;

use super::AppServerModelDriver;
use super::NativeIntelligenceRunBinding;
use super::Result;
use super::truncate_utf8;

pub(super) struct BoundOwnerDispatchCommit {
    pub(super) receipt: AgentRunReceipt,
    pub(super) reconciled_after_transport_error: bool,
}

pub(super) async fn commit_bound_owner_dispatch(
    owner: &AgentdClient,
    binding: &NativeIntelligenceRunBinding,
    dispatch_binding_digest: &str,
    pre_effect_abort_digest: &str,
    generation: u64,
) -> Result<BoundOwnerDispatchCommit> {
    let first = owner
        .run_mark_dispatched_bound(
            binding.run_id.clone(),
            binding.expected_revision,
            dispatch_binding_digest.to_string(),
            pre_effect_abort_digest.to_string(),
        )
        .await;
    match first {
        Ok(receipt) => {
            validate_bound_owner_dispatch_receipt(
                &receipt,
                binding,
                dispatch_binding_digest,
                pre_effect_abort_digest,
                generation,
            )?;
            Ok(BoundOwnerDispatchCommit {
                receipt,
                reconciled_after_transport_error: false,
            })
        }
        Err(first_error) => {
            // The state transition is owner-local and idempotent for this
            // exact binding. Retrying once is reconciliation of the same
            // operation, not a second provider effect.
            let second = owner
                .run_mark_dispatched_bound(
                    binding.run_id.clone(),
                    binding.expected_revision,
                    dispatch_binding_digest.to_string(),
                    pre_effect_abort_digest.to_string(),
                )
                .await;
            let second_error = match second {
                Ok(receipt) => {
                    validate_bound_owner_dispatch_receipt(
                        &receipt,
                        binding,
                        dispatch_binding_digest,
                        pre_effect_abort_digest,
                        generation,
                    )?;
                    return Ok(BoundOwnerDispatchCommit {
                        receipt,
                        reconciled_after_transport_error: true,
                    });
                }
                Err(error) => error,
            };
            if let Ok(Some(receipt)) = owner.run_status(binding.run_id.clone()).await
                && validate_bound_owner_dispatch_receipt(
                    &receipt,
                    binding,
                    dispatch_binding_digest,
                    pre_effect_abort_digest,
                    generation,
                )
                .is_ok()
            {
                return Ok(BoundOwnerDispatchCommit {
                    receipt,
                    reconciled_after_transport_error: true,
                });
            }
            Err(format!(
                "exact Agentd dispatch remained unresolved after retry/status: first={first_error}; second={second_error}"
            )
            .into())
        }
    }
}

fn validate_bound_owner_dispatch_receipt(
    receipt: &AgentRunReceipt,
    binding: &NativeIntelligenceRunBinding,
    dispatch_binding_digest: &str,
    pre_effect_abort_digest: &str,
    generation: u64,
) -> Result<()> {
    if receipt.run_id != binding.run_id
        || Some(receipt.revision) != binding.expected_revision.checked_add(1)
        || receipt.phase != AgentRunPhase::Dispatched
        || receipt.generation != generation
        || receipt.terminal_observed
        || receipt.pre_effect_aborted
        || receipt.context_digest.as_deref() != Some(binding.context_digest.as_str())
        || receipt.compilation_receipt_digest.as_deref() != Some(binding.envelope_digest.as_str())
        || receipt.dispatch_binding_digest.as_deref() != Some(dispatch_binding_digest)
        || receipt.pre_effect_abort_digest.as_deref() != Some(pre_effect_abort_digest)
    {
        return Err("Agentd did not bind the exact runtime.codex dispatch".into());
    }
    Ok(())
}

pub(super) struct BoundOwnerDispatch<'a> {
    pub(super) owner: &'a AgentdClient,
    pub(super) binding: Option<&'a NativeOwnerDispatchBinding>,
}

impl BoundOwnerDispatch<'_> {
    pub(super) async fn abort_before_effect(
        &self,
        control: &mut DurableInferenceControl,
        pre_effect_abort: NativePreEffectAbortToken,
        reason: String,
    ) -> Result<()> {
        let reason = truncate_utf8(&reason, /*maximum_bytes*/ 512).to_string();
        if reason.trim().is_empty() {
            return Err("pre-effect abort reason is empty".into());
        }
        let prepared = control.prepare_native_abort_before_effect(pre_effect_abort, reason)?;
        if prepared.owner_dispatch.as_ref() != self.binding {
            return Err("durable pre-effect abort owner binding mismatched".into());
        }
        finish_pending_abort(self.owner, control, &prepared).await
    }
}

impl AppServerModelDriver {
    pub(super) async fn reconcile_pending_pre_effect_abort(
        &self,
        control: &mut DurableInferenceControl,
        record: &NativeRunRecord,
    ) -> Result<()> {
        if !record.pre_effect_abort_pending {
            return Ok(());
        }
        let owner = AgentdClient::new(
            self.config.agentd_socket.clone(),
            self.config.agent_id.clone(),
            self.config.generation,
        )?;
        finish_pending_abort(&owner, control, record).await
    }
}

async fn finish_pending_abort(
    owner: &AgentdClient,
    control: &mut DurableInferenceControl,
    record: &NativeRunRecord,
) -> Result<()> {
    if !record.pre_effect_abort_pending
        || control.native_record(&record.request.request_id) != Some(record)
    {
        return Err("pending pre-effect abort record is stale or missing".into());
    }
    let mut prepared = record.clone();
    let reason = record
        .pre_dispatch_stop
        .as_deref()
        .ok_or("pending pre-effect abort omitted its reason")?;
    let proof = record
        .pre_effect_abort_proof
        .as_ref()
        .ok_or("pending pre-effect abort omitted its spent proof")?;
    let Some(binding) = &record.owner_dispatch else {
        control.complete_native_abort_before_effect(&record.request.request_id)?;
        return Ok(());
    };
    let mut last_abort_error = None;
    // A lifecycle transition may win between status and abort. Reconcile the
    // same consumed proof once; this never retries a physical provider effect.
    for _ in 0..2 {
        let current = match owner.run_status(binding.run_id.clone()).await {
            Ok(Some(current)) => current,
            Ok(None) => return Err("pending abort owner run is missing".into()),
            Err(error) => {
                return Err(format!(
                    "pending abort owner status unavailable: {error}; prior abort: {last_abort_error:?}"
                ).into());
            }
        };
        validate_owner_identity(&current, binding)?;
        if current.phase == AgentRunPhase::Cancelled {
            if !current.pre_effect_aborted {
                if Some(current.revision) != binding.pre_dispatch_revision.checked_add(1)
                    || !current.terminal_observed
                    || current.dispatch_binding_digest.is_some()
                    || current.pre_effect_abort_digest.is_some()
                    || current.cancel_ack_deadline_ms.is_some()
                {
                    return Err("cancelled owner is not the exact undispatched predecessor".into());
                }
                let predecessor = NativeCancelledOwnerPredecessor {
                    revision: current.revision,
                    cancel_reason: current
                        .cancel_reason
                        .clone()
                        .ok_or("cancelled owner predecessor omitted its reason")?,
                };
                control.complete_native_abort_before_owner_dispatch(
                    &record.request.request_id,
                    predecessor,
                )?;
                return Ok(());
            }
            let attempt = prepared
                .pre_effect_abort_owner
                .as_ref()
                .ok_or("cancelled owner lacks a durable local abort RPC binding")?;
            validate_abort_receipt(&current, binding, proof, attempt)?;
            control.complete_native_abort_before_effect(&record.request.request_id)?;
            return Ok(());
        }
        let owner_reason = match current.phase {
            AgentRunPhase::ContextAttached => {
                if current.revision != binding.pre_dispatch_revision
                    || current.terminal_observed
                    || current.pre_effect_aborted
                    || current.dispatch_binding_digest.is_some()
                    || current.pre_effect_abort_digest.is_some()
                    || current.cancel_reason.is_some()
                    || current.cancel_ack_deadline_ms.is_some()
                {
                    return Err("pending abort predecessor is stale or mixed".into());
                }
                reason.to_string()
            }
            AgentRunPhase::Dispatched
            | AgentRunPhase::Cancelling
            | AgentRunPhase::Indeterminate => {
                let expected_revision = match current.phase {
                    AgentRunPhase::Dispatched => binding.pre_dispatch_revision.checked_add(1),
                    AgentRunPhase::Cancelling => binding.pre_dispatch_revision.checked_add(2),
                    AgentRunPhase::Indeterminate => binding.pre_dispatch_revision.checked_add(3),
                    AgentRunPhase::Admitted
                    | AgentRunPhase::ContextAttached
                    | AgentRunPhase::Cancelled
                    | AgentRunPhase::Succeeded
                    | AgentRunPhase::Failed => {
                        return Err("pending abort owner phase changed during validation".into());
                    }
                };
                if Some(current.revision) != expected_revision
                    || current.terminal_observed
                    || current.pre_effect_aborted
                    || current.dispatch_binding_digest.as_deref()
                        != Some(binding.dispatch_digest.as_str())
                    || current.pre_effect_abort_digest.as_deref()
                        != Some(proof.proof_digest().as_str())
                {
                    return Err(
                        "pending abort dispatch belongs to a different owner attempt".into(),
                    );
                }
                if current.phase != AgentRunPhase::Dispatched {
                    if (current.phase == AgentRunPhase::Cancelling)
                        != current.cancel_ack_deadline_ms.is_some()
                    {
                        return Err(
                            "cancelling owner has inconsistent acknowledgement metadata".into()
                        );
                    }
                    let owner_reason = current
                        .cancel_reason
                        .clone()
                        .ok_or("cancelling owner omitted its original reason")?;
                    if prepared
                        .pre_effect_abort_owner
                        .as_ref()
                        .is_some_and(|attempt| {
                            Some(attempt.expected_revision)
                                == binding.pre_dispatch_revision.checked_add(2)
                                && attempt.cancel_reason != owner_reason
                        })
                    {
                        return Err("expired owner cancellation changed its original reason".into());
                    }
                    // Indeterminate is only a candidate for compensation here.
                    // Agentd must prove its own cancel-ack expiry provenance and
                    // acknowledge the exact spent nonce before capacity releases.
                    owner_reason
                } else {
                    if current.cancel_reason.is_some() || current.cancel_ack_deadline_ms.is_some() {
                        return Err("dispatched owner carries mixed cancellation metadata".into());
                    }
                    reason.to_string()
                }
            }
            AgentRunPhase::Admitted
            | AgentRunPhase::Cancelled
            | AgentRunPhase::Succeeded
            | AgentRunPhase::Failed => {
                return Err("pending abort owner is no longer at the pre-effect boundary".into());
            }
        };
        let attempt = NativeAbortOwnerAttempt {
            expected_revision: current.revision,
            cancel_reason: owner_reason,
        };
        prepared = control.bind_native_abort_owner(&record.request.request_id, attempt.clone())?;
        let cancellation = owner
            .run_abort_before_effect(
                binding.run_id.clone(),
                attempt.expected_revision,
                binding.dispatch_digest.clone(),
                proof.proof_nonce_hex(),
                attempt.cancel_reason.clone(),
            )
            .await;
        match cancellation {
            Ok(cancellation) => {
                if cancellation.disposition != AgentCancellationDisposition::CancelledBeforeEffect {
                    return Err("Agentd did not acknowledge pre-effect cancellation".into());
                }
                validate_abort_receipt(&cancellation.receipt, binding, proof, &attempt)?;
                control.complete_native_abort_before_effect(&record.request.request_id)?;
                return Ok(());
            }
            Err(error) => last_abort_error = Some(error),
        }
    }
    Err(last_abort_error
        .ok_or("missing pre-effect abort outcome")?
        .into())
}

fn validate_owner_identity(
    receipt: &AgentRunReceipt,
    binding: &NativeOwnerDispatchBinding,
) -> Result<()> {
    if receipt.run_id != binding.run_id
        || receipt.generation != binding.generation
        || receipt.context_digest.as_deref() != Some(binding.context_digest.as_str())
        || receipt.compilation_receipt_digest.as_deref()
            != Some(binding.compilation_receipt_digest.as_str())
    {
        return Err("Agentd pre-effect compensation owner identity mismatched".into());
    }
    Ok(())
}

fn validate_abort_receipt(
    receipt: &AgentRunReceipt,
    binding: &NativeOwnerDispatchBinding,
    proof: &NativePreparedAbortProof,
    attempt: &NativeAbortOwnerAttempt,
) -> Result<()> {
    validate_owner_identity(receipt, binding)?;
    if receipt.phase != AgentRunPhase::Cancelled
        || !receipt.terminal_observed
        || !receipt.pre_effect_aborted
        || Some(receipt.revision) != attempt.expected_revision.checked_add(1)
        || receipt.cancel_reason.as_deref() != Some(attempt.cancel_reason.as_str())
        || receipt.cancel_ack_deadline_ms.is_some()
        || receipt.dispatch_binding_digest.as_deref() != Some(binding.dispatch_digest.as_str())
        || receipt.pre_effect_abort_digest.as_deref() != Some(proof.proof_digest().as_str())
    {
        return Err("Agentd returned a mismatched pre-effect compensation receipt".into());
    }
    Ok(())
}
