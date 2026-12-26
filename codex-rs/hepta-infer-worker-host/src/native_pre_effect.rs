//! The negative outbox uses the existing native writer and authenticated Agentd.
//! Once Enter may have been sent, the local abort proof cannot release capacity.

use codex_hepta_agentd::AgentdClient;
use codex_hepta_agentd::CodexEffectBinding;
use codex_hepta_infer_core::durable_control::native::NativeOwnerBinding;
use codex_hepta_infer_core::durable_control::native::NativePreEffectAbortToken;
use codex_hepta_infer_core::durable_control::native::NativeRunRecord;

use super::Result;
use super::control_backend::NativeRunControl;

pub(super) async fn abort(
    control: &mut NativeRunControl<'_>,
    request_id: &str,
    owner: &AgentdClient,
    proof: Option<NativePreEffectAbortToken>,
    reason: String,
) -> Result<NativeRunRecord> {
    let proof = proof.ok_or_else(|| {
        format!("{reason}; owner Enter may be durable, reservation retained for reconciliation")
    })?;
    let current = control
        .native_record(request_id)
        .await?
        .ok_or("missing native pre-effect record")?;
    // Preserve the existing generic reason contract. The new owner wire has
    // its own smaller, byte-bounded reason field.
    let reason = if current.owner_binding.is_some() {
        bounded_reason(&reason)
    } else {
        reason
    };
    let record = control.abort_native_before_effect(proof, reason).await?;
    if record.owner_abort.is_some() {
        reconcile_abort(control, request_id, owner).await
    } else {
        Ok(record)
    }
}

pub(super) async fn stop_before_dispatch(
    control: &mut NativeRunControl<'_>,
    request_id: &str,
    owner: &AgentdClient,
    binding: NativeOwnerBinding,
    reason: &str,
) -> Result<NativeRunRecord> {
    control
        .stop_native_with_owner(request_id, binding, bounded_reason(reason))
        .await?;
    reconcile_abort(control, request_id, owner).await
}

pub(super) async fn reconcile_abort(
    control: &mut NativeRunControl<'_>,
    request_id: &str,
    owner: &AgentdClient,
) -> Result<NativeRunRecord> {
    let notice = control
        .native_record(request_id)
        .await?
        .and_then(|record| record.owner_abort)
        .ok_or("missing durable owner-abort outbox")?;
    let receipt = owner
        .run_abort_before_effect(wire_binding(&notice.binding), notice.reason.clone())
        .await?;
    // AgentdClient verifies decision, every binding field, exact reason, and
    // expected_revision + 1 before returning this authenticated observation.
    // The writer accepts only this exact pending notice or its exact replay.
    control
        .acknowledge_native_owner_abort(
            request_id,
            notice.binding,
            notice.reason,
            receipt.owner_revision,
        )
        .await
}

pub(super) fn wire_binding(value: &NativeOwnerBinding) -> CodexEffectBinding {
    CodexEffectBinding {
        run_id: value.run_id.clone(),
        generation: value.generation,
        expected_revision: value.expected_revision,
        request_digest: value.request_digest.clone(),
        context_digest: value.context_digest.clone(),
        compilation_receipt_digest: value.compilation_receipt_digest.clone(),
    }
}

pub(super) fn bounded_reason(reason: &str) -> String {
    let mut result = String::new();
    for ch in reason.chars().filter(|ch| *ch != '\0') {
        if result.len() + ch.len_utf8() > 512 {
            break;
        }
        result.push(ch);
    }
    if result.trim().is_empty() {
        "pre-effect stop".to_string()
    } else {
        result
    }
}

#[cfg(test)]
#[path = "native_pre_effect_tests.rs"]
mod tests;
