//! Private composition of the current direct owner and the signed actor port.
//! Existing direct callers retain capture; signed execution uses authorized operations.

use super::NativeBoundaryStatus;
use super::NativeRunOutput;
use super::Result;
use super::unix_time_ms;
use crate::control_port::NativeControlPort;
use crate::output_protection::NativeOutputProtector;
use codex_hepta_infer_core::control_contracts::OutputStorageMode;
use codex_hepta_infer_core::control_contracts::VerifiedExecutionPlan;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::native::NativeDispatch;
use codex_hepta_infer_core::durable_control::native::NativeDispatchRejection;
use codex_hepta_infer_core::durable_control::native::NativeOwnerBinding;
use codex_hepta_infer_core::durable_control::native::NativePreEffectAbortToken;
use codex_hepta_infer_core::durable_control::native::NativeRequest;
use codex_hepta_infer_core::durable_control::native::NativeRunRecord;
use codex_hepta_infer_core::durable_control::native::NativeTerminalOwnerBinding;
use codex_hepta_infer_core::durable_control::native::NativeTerminalStateWinner;

#[derive(Clone, Copy)]
pub(super) struct NativeExecutionAuthority<'a> {
    pub(super) plan: &'a VerifiedExecutionPlan,
    pub(super) output_protector: Option<&'a dyn NativeOutputProtector>,
}

pub(super) enum NativeRunControl<'a> {
    Direct(&'a mut DurableInferenceControl),
    Authorized {
        control: &'a mut dyn NativeControlPort,
        authority: NativeExecutionAuthority<'a>,
    },
}

impl NativeRunControl<'_> {
    pub(super) async fn reconcile_native_terminal_state_winner(
        &mut self,
        request_id: &str,
        publication_digest: &str,
        winner: NativeTerminalStateWinner,
    ) -> Result<NativeRunRecord> {
        match self {
            Self::Direct(control) => Ok(control.reconcile_native_terminal_state_winner(
                request_id,
                publication_digest,
                winner,
            )?),
            Self::Authorized { control, .. } => Ok(control
                .reconcile_native_terminal_state_winner(request_id, publication_digest, winner)
                .await?),
        }
    }

    pub(super) async fn bind_native_terminal_owner(
        &mut self,
        request_id: &str,
        binding: NativeTerminalOwnerBinding,
    ) -> Result<NativeRunRecord> {
        match self {
            Self::Direct(control) => Ok(control.bind_native_terminal_owner(request_id, binding)?),
            Self::Authorized { control, .. } => Ok(control
                .bind_native_terminal_owner(request_id, binding)
                .await?),
        }
    }

    pub(super) async fn record_native_terminal_publication_failure(
        &mut self,
        request_id: &str,
        publication_digest: &str,
        error_digest: &str,
    ) -> Result<NativeRunRecord> {
        match self {
            Self::Direct(control) => Ok(control.record_native_terminal_publication_failure(
                request_id,
                publication_digest,
                error_digest,
            )?),
            Self::Authorized { control, .. } => Ok(control
                .record_native_terminal_publication_failure(
                    request_id,
                    publication_digest,
                    error_digest,
                )
                .await?),
        }
    }

    pub(super) async fn acknowledge_native_terminal_publication(
        &mut self,
        request_id: &str,
        publication_digest: &str,
        owner_revision: u64,
    ) -> Result<NativeRunRecord> {
        match self {
            Self::Direct(control) => Ok(control.acknowledge_native_terminal_publication(
                request_id,
                publication_digest,
                owner_revision,
            )?),
            Self::Authorized { control, .. } => Ok(control
                .acknowledge_native_terminal_publication(
                    request_id,
                    publication_digest,
                    owner_revision,
                )
                .await?),
        }
    }

    pub(super) async fn bind_native_owner(
        &mut self,
        request_id: &str,
        binding: NativeOwnerBinding,
    ) -> Result<NativeRunRecord> {
        match self {
            Self::Direct(control) => Ok(control.bind_native_owner(request_id, binding)?),
            Self::Authorized { control, .. } => {
                Ok(control.bind_native_owner(request_id, binding).await?)
            }
        }
    }

    pub(super) async fn stop_native_with_owner(
        &mut self,
        request_id: &str,
        binding: NativeOwnerBinding,
        reason: String,
    ) -> Result<NativeRunRecord> {
        match self {
            Self::Direct(control) => {
                Ok(control.stop_native_with_owner(request_id, binding, reason)?)
            }
            Self::Authorized { control, .. } => Ok(control
                .stop_native_with_owner(request_id, binding, reason)
                .await?),
        }
    }

    pub(super) async fn acknowledge_native_owner_abort(
        &mut self,
        request_id: &str,
        binding: NativeOwnerBinding,
        reason: String,
        owner_revision: u64,
    ) -> Result<NativeRunRecord> {
        match self {
            Self::Direct(control) => Ok(control.acknowledge_native_owner_abort(
                request_id,
                binding,
                reason,
                owner_revision,
            )?),
            Self::Authorized { control, .. } => Ok(control
                .acknowledge_native_owner_abort(request_id, binding, reason, owner_revision)
                .await?),
        }
    }

    pub(super) fn is_authorized(&self) -> bool {
        matches!(self, Self::Authorized { .. })
    }
    pub(super) fn transient_output(&self, plaintext: &str) -> Option<(String, u64)> {
        match self {
            Self::Direct(_) => None,
            Self::Authorized { authority, .. } => Some((
                plaintext.to_string(),
                authority.plan.output_policy().delete_after_unix_ms,
            )),
        }
    }

    pub(super) fn execution_deadline_ms(&self, configured_deadline_ms: u64) -> u64 {
        match self {
            Self::Direct(_) => configured_deadline_ms,
            Self::Authorized { authority, .. } => {
                configured_deadline_ms.min(authority.plan.valid_until_unix_ms())
            }
        }
    }
    pub(super) fn assert_execution_live(&self) -> Result<()> {
        if let Self::Authorized { authority, .. } = self {
            authority.plan.assert_valid_at(unix_time_ms()?)?;
        }
        Ok(())
    }
    pub(super) async fn reserve_native(
        &mut self,
        request: NativeRequest,
        maximum_in_flight: usize,
    ) -> Result<NativeRunRecord> {
        match self {
            Self::Direct(control) => Ok(control.reserve_native(request, maximum_in_flight)?),
            Self::Authorized { control, authority } => {
                let plan = authority.plan;
                plan.assert_valid_at(unix_time_ms()?)?;
                if request.request_id != plan.request_id()
                    || request.principal_id != plan.principal_id()
                    || request.worker_generation != plan.resource_lease().worker_generation
                    || request.model != plan.manifest().model_id
                    || request.payload_digest != plan.manifest().payload_digest
                {
                    return Err(
                        "signed execution plan does not match the exact native request".into(),
                    );
                }
                if plan.output_policy().storage_mode == OutputStorageMode::ExternalEncrypted
                    && authority.output_protector.is_none()
                {
                    return Err(
                        "external-encrypted output policy requires a host output protector".into(),
                    );
                }
                Ok(control.reserve_native(request, maximum_in_flight).await?)
            }
        }
    }
    pub(super) async fn bind_execution(
        &mut self,
        record: NativeRunRecord,
    ) -> Result<NativeRunRecord> {
        match self {
            Self::Direct(_) => Ok(record),
            Self::Authorized { control, authority } => Ok(control
                .bind_native_execution(&record.request.request_id, authority.plan, unix_time_ms()?)
                .await?),
        }
    }
    pub(super) async fn native_record(&self, request_id: &str) -> Result<Option<NativeRunRecord>> {
        match self {
            Self::Direct(control) => Ok(control.native_record(request_id).cloned()),
            Self::Authorized { control, .. } => Ok(control.native_record(request_id).await?),
        }
    }
    pub(super) async fn dispatch_native_with_pre_effect_abort(
        &mut self,
        request_id: &str,
        dispatch: NativeDispatch,
    ) -> Result<(NativeRunRecord, NativePreEffectAbortToken)> {
        match self {
            Self::Direct(control) => {
                Ok(control.dispatch_native_with_pre_effect_abort(request_id, dispatch)?)
            }
            Self::Authorized { control, authority } => Ok(control
                .dispatch_native_authorized_with_pre_effect_abort(
                    request_id,
                    dispatch,
                    authority.plan,
                    unix_time_ms()?,
                )
                .await?),
        }
    }
    pub(super) async fn verify_dispatch(
        &self,
        request_id: &str,
        expected: &NativeDispatch,
    ) -> Result<()> {
        match self {
            Self::Direct(control) => {
                super::verify_persisted_dispatch_binding(control, request_id, expected)
            }
            Self::Authorized { control, .. } => {
                let record = control
                    .native_record(request_id)
                    .await?
                    .ok_or("runtime.codex dispatch binding was not durably published")?;
                let dispatch = record
                    .dispatch
                    .as_ref()
                    .ok_or("runtime.codex dispatch binding was not durably published")?;
                if dispatch != expected {
                    return Err(
                        "durable runtime.codex dispatch binding changed before physical send"
                            .into(),
                    );
                }
                Ok(())
            }
        }
    }
    pub(super) async fn abort_native_before_effect(
        &mut self,
        token: NativePreEffectAbortToken,
        reason: String,
    ) -> Result<NativeRunRecord> {
        match self {
            Self::Direct(control) => Ok(control.abort_native_before_effect(token, reason)?),
            Self::Authorized { control, .. } => {
                Ok(control.abort_native_before_effect(token, reason).await?)
            }
        }
    }
    pub(super) async fn native_started(
        &mut self,
        request_id: &str,
        turn_id: String,
    ) -> Result<NativeRunRecord> {
        match self {
            Self::Direct(control) => Ok(control.native_started(request_id, turn_id)?),
            Self::Authorized { control, .. } => {
                Ok(control.native_started(request_id, turn_id).await?)
            }
        }
    }
    pub(super) async fn reject_native_before_start(
        &mut self,
        request_id: &str,
        rejection: NativeDispatchRejection,
    ) -> Result<NativeRunRecord> {
        match self {
            Self::Direct(control) => Ok(control.reject_native_before_start(request_id, rejection)?),
            Self::Authorized { control, .. } => Ok(control
                .reject_native_before_start(request_id, rejection)
                .await?),
        }
    }
    pub(super) async fn cancel_native(&mut self, request_id: &str) -> Result<NativeRunRecord> {
        match self {
            Self::Direct(control) => Ok(control.cancel_native(request_id)?),
            Self::Authorized { control, .. } => Ok(control.cancel_native(request_id).await?),
        }
    }
    pub(super) async fn stop_native_before_dispatch(
        &mut self,
        request_id: &str,
        reason: String,
    ) -> Result<NativeRunRecord> {
        match self {
            Self::Direct(control) => Ok(control.stop_native_before_dispatch(request_id, reason)?),
            Self::Authorized { control, .. } => Ok(control
                .stop_native_before_dispatch(request_id, reason)
                .await?),
        }
    }
    /// Retain sticky owner loss before interruption without persisting plaintext.
    pub(super) async fn settle_owner_loss(
        &mut self,
        request_id: &str,
        mut output: NativeRunOutput,
    ) -> Result<NativeRunRecord> {
        match self {
            Self::Direct(control) => Ok(control.settle_native(request_id, output)?),
            Self::Authorized { control, authority } => {
                output.output.clear();
                Ok(control
                    .settle_native_authorized(
                        request_id,
                        authority.plan,
                        unix_time_ms()?,
                        output,
                        /*protected_output*/ None,
                    )
                    .await?)
            }
        }
    }
    pub(super) async fn settle_native(
        &mut self,
        request_id: &str,
        mut output: NativeRunOutput,
    ) -> Result<NativeRunRecord> {
        match self {
            Self::Direct(control) => Ok(control.settle_native(request_id, output)?),
            Self::Authorized { control, authority } => {
                let observed_at = unix_time_ms()?;
                if authority.plan.output_policy().delete_after_unix_ms <= observed_at {
                    output.output.clear();
                    return Ok(control
                        .settle_native_authorized(
                            request_id,
                            authority.plan,
                            observed_at,
                            output,
                            /*protected_output*/ None,
                        )
                        .await?);
                }
                let mut protected_output = if !output.output.is_empty()
                    && authority.plan.output_policy().storage_mode
                        == OutputStorageMode::ExternalEncrypted
                {
                    let protector = authority
                        .output_protector
                        .ok_or("missing native output protector")?;
                    match protector
                        .protect(authority.plan, output.output.as_bytes(), unix_time_ms()?)
                        .await
                    {
                        Ok(protected) => Some(protected),
                        Err(_) => {
                            let quarantine = quarantine_output_protection_failure(output);
                            control
                                .settle_native_authorized(
                                    request_id,
                                    authority.plan,
                                    unix_time_ms()?,
                                    quarantine,
                                    /*protected_output*/ None,
                                )
                                .await?;
                            return Err(OUTPUT_PROTECTION_FAILURE.into());
                        }
                    }
                } else {
                    None
                };
                let settled_at = unix_time_ms()?;
                if authority.plan.output_policy().delete_after_unix_ms <= settled_at {
                    output.output.clear();
                    protected_output = None;
                }
                Ok(control
                    .settle_native_authorized(
                        request_id,
                        authority.plan,
                        settled_at,
                        output,
                        protected_output,
                    )
                    .await?)
            }
        }
    }
}

const OUTPUT_PROTECTION_FAILURE: &str =
    "output protection failed after effect; execution quarantined";

fn quarantine_output_protection_failure(mut output: NativeRunOutput) -> NativeRunOutput {
    output.output.clear();
    output.boundary_status = NativeBoundaryStatus::Quarantined;
    // Both a protector error and the previous provider reason may echo data.
    // Keep only a stable local classification; Core protects this metadata at
    // the authorized persistence boundary without changing the typed facts.
    output.stop_reason = Some(OUTPUT_PROTECTION_FAILURE.to_string());
    output
}

#[cfg(test)]
#[path = "native_control_backend_tests.rs"]
mod tests;
