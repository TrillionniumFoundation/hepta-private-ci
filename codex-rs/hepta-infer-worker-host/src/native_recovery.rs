//! Recovery-only compatibility ports for existing trusted-host dispatches.
//!
//! New production plans keep the independently signed recovery actor. These
//! ports refuse plan-bound/protected/retired records and cannot reserve, start,
//! re-authorize, or upgrade an operation. Current normalization and retained turn
//! material remain owned by their existing journal paths.

use super::*;
use crate::provider_receipt::ProviderReceiptResolution;
use crate::provider_receipt::VerifiedProviderTerminalReceipt;
use codex_hepta_infer_core::durable_control::native::NativeReservationState;

impl AppServerModelDriver {
    /// Inspect exact original App Server history, including after the original
    /// dispatch deadline. This never submits a new admission or turn/start.
    pub async fn resolve_indeterminate(
        &self,
        control: &mut DurableInferenceControl,
        request_id: &str,
        expected_prompt: &str,
    ) -> Result<NativeRunOutput> {
        let attempt = crate::native_observability::ReconciliationAttempt::begin();
        if expected_prompt.is_empty() || expected_prompt.len() > MAX_PROMPT_BYTES {
            return Err("prompt must contain 1..32768 bytes".into());
        }
        let record = compatibility_record(self, control, request_id)?;
        require_original_prompt(&record, expected_prompt)?;
        let record = self
            .finish_terminal_publication(&mut NativeRunControl::Direct(control), request_id)
            .await?;
        if let Some(output) = record
            .observation
            .as_ref()
            .filter(|output| output.terminal_observed && output.observed_output_tokens.is_some())
        {
            super::terminal_publication::ensure_returnable(&record)?;
            self.capture_material_after_settle(&mut NativeRunControl::Direct(control), request_id)?;
            attempt.complete(request_id, output, /*provider_receipt*/ false);
            return Ok(output.clone());
        }
        if let Some(observed) = self.reconcile_existing(&record, expected_prompt).await? {
            control.settle_native(request_id, observed)?;
            let settled = self
                .finish_terminal_publication(&mut NativeRunControl::Direct(control), request_id)
                .await?;
            let output =
                super::control::normalized_live_output(settled, /*transient_plaintext*/ None)?;
            self.capture_material_after_settle(&mut NativeRunControl::Direct(control), request_id)?;
            attempt.complete(request_id, &output, /*provider_receipt*/ false);
            return Ok(output);
        }
        if record.observation.is_some() {
            let output =
                super::control::normalized_live_output(record, /*transient_plaintext*/ None)?;
            crate::native_observability::record_output(request_id, &output);
            return Ok(output);
        }
        let dispatch = record
            .dispatch
            .ok_or("recovery requires durable dispatch")?;
        let unknown = NativeRunOutput {
            thread_id: dispatch.thread_id,
            turn_id: record.turn_id.unwrap_or_default(),
            model: record.request.model,
            model_provider: dispatch.model_provider,
            status: NativeRunStatus::Indeterminate,
            boundary_status: NativeBoundaryStatus::Indeterminate,
            output: String::new(),
            observed_output_tokens: None,
            terminal_observed: false,
            owner_authority: NativeOwnerAuthority::Unverified,
            stop_reason: Some(
                "exact history found no terminal evidence; reservation held, no replay".to_string(),
            ),
            codex_terminal_correlation_digest: None,
        };
        control.settle_native(request_id, unknown)?;
        let settled = self
            .finish_terminal_publication(&mut NativeRunControl::Direct(control), request_id)
            .await?;
        let output =
            super::control::normalized_live_output(settled, /*transient_plaintext*/ None)?;
        crate::native_observability::record_output(request_id, &output);
        Ok(output)
    }

    /// Apply the historical signed provider format only to an existing
    /// trusted-host dispatch. The signed window is rechecked at mutation time.
    /// No current production execution or output policy can use this port.
    pub fn resolve_with_provider_receipt(
        &self,
        control: &mut DurableInferenceControl,
        request_id: &str,
        receipt: &VerifiedProviderTerminalReceipt,
    ) -> Result<ProviderReceiptResolution> {
        let attempt = crate::native_observability::ReconciliationAttempt::begin();
        let record = compatibility_record(self, control, request_id)?;
        receipt.assert_current(unix_time_ms()?)?;
        let mut resolution = receipt.resolve(&record)?;
        let settled = control.settle_native(request_id, resolution.output)?;
        // This synchronous compatibility port cannot publish an owner RPC.
        // Preserve the durable observation and require asynchronous outbox
        // reconciliation before returning or capturing a positive outcome.
        resolution.output =
            super::control::normalized_live_output(settled, /*transient_plaintext*/ None)?;
        self.capture_material_after_settle(&mut NativeRunControl::Direct(control), request_id)?;
        attempt.complete(
            request_id,
            &resolution.output,
            /*provider_receipt*/ true,
        );
        Ok(resolution)
    }
}

fn compatibility_record(
    driver: &AppServerModelDriver,
    control: &DurableInferenceControl,
    request_id: &str,
) -> Result<NativeRunRecord> {
    let record = control
        .native_record(request_id)
        .ok_or("native request not found")?;
    if record.request.principal_id != driver.config.agent_id.to_string()
        || record.request.worker_generation != driver.config.generation
        || record.request.model != driver.config.model
    {
        return Err("durable native request no longer matches configured Agent/model".into());
    }
    if record.execution_binding.is_some()
        || record.protected_output.is_some()
        || record.reconciliation.is_some()
        || record.retirement.is_some()
    {
        return Err("current governed recovery entrypoint required".into());
    }
    if record.state == NativeReservationState::Reserved
        || record.dispatch.is_none()
        || record.pre_dispatch_stop.is_some()
        || record.dispatch_rejection.is_some()
    {
        return Err("native request has no reconcile-only provider dispatch".into());
    }
    Ok(record.clone())
}

fn require_original_prompt(record: &NativeRunRecord, prompt: &str) -> Result<()> {
    let dispatch = record.dispatch.as_ref().ok_or("missing durable dispatch")?;
    let (
        Some(payload_digest),
        Some(expected_request_digest),
        Some(app_server_version),
        Some(protocol_id),
        Some(source_admission_digest),
        Some(home_digest),
        Some(connection_id),
        Some(session_id),
        Some(deadline_ms),
        Some(_authority_witness),
    ) = (
        dispatch.codex_payload_digest.as_deref(),
        dispatch.codex_request_digest.as_deref(),
        dispatch.app_server_version.as_deref(),
        dispatch.protocol_id.as_deref(),
        dispatch.codex_source_admission_digest.as_deref(),
        dispatch.codex_home_digest.as_deref(),
        dispatch.codex_connection_id,
        dispatch.codex_session_id.as_deref(),
        dispatch.codex_deadline_ms,
        dispatch.codex_authority_witness_sha256.as_deref(),
    )
    else {
        return Err("history lacks the exact original runtime.codex recovery binding".into());
    };
    if protocol_id != APP_SERVER_V2_PROTOCOL_ID
        || source_admission_digest != record.request.payload_digest
    {
        return Err("durable runtime.codex protocol or source binding drifted".into());
    }
    let expected_input = vec![UserInput::Text {
        text: prompt.to_string(),
        text_elements: Vec::new(),
    }];
    let payload_digest: Digest32 = payload_digest.parse()?;
    let intent = CodexOperationIntent {
        operation_id: StableId::new(format!(
            "native:{}",
            Digest32::of_bytes(record.request.request_id.as_bytes())
        ))?,
        thread_id: StableId::new(dispatch.thread_id.clone())?,
        method_id: StableId::new(TURN_START_METHOD_ID)?,
        payload_digest,
        lease_payload_digest: payload_digest,
        deadline_ms,
        app_server_binding: Some(AppServerRequestBinding {
            source_admission_digest: source_admission_digest.parse()?,
            agent_generation: Generation::new(record.request.worker_generation)?,
            session_id: StableId::new(session_id.to_string())?,
            client_user_message_id: StableId::new(record.request.request_id.clone())?,
            user_input_digest: Digest32::of_bytes(&serde_json::to_vec(&expected_input)?),
            protocol_id: StableId::new(protocol_id.to_string())?,
            app_server_version: app_server_version.to_string(),
            codex_home_digest: home_digest.parse()?,
            connection_id,
        }),
    };
    if codex_request_digest(&intent).to_string() != expected_request_digest {
        return Err("durable runtime.codex original prompt/request digest mismatch".into());
    }
    Ok(())
}

#[cfg(test)]
#[path = "native_recovery_tests.rs"]
mod tests;
