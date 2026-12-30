//! Inspection-only recovery of an existing local assignment.
//!
//! This path never submits, reserves, assigns or invokes a new execution. The
//! original wall deadline remains in all durable identities, but does not bar
//! inspection after it expires. The grant must still be live. Unknown outcomes
//! keep the current generation's resource charge and fencing behavior.

use super::*;

impl LocalModelWorker {
    /// Inspect the exact original assignment without extending its deadline or
    /// replaying its effect. The input and every durable identity must match.
    pub async fn resolve_indeterminate(
        &self,
        model_id: &str,
        request: LocalRunRequest,
        input: VerifiedInput,
    ) -> Result<LocalExecutionResult, LocalModelError> {
        self.validate_grant_now()?;
        validate_run_request(&request, &self.grant, &input)?;
        validate_identity(model_id, "model")?;
        let handle = self
            .models
            .lock()
            .await
            .get(model_id)
            .cloned()
            .ok_or(LocalModelError::ModelNotLoaded)?;
        if handle.manifest().manifest().model_id != model_id {
            return Err(LocalModelError::ModelBindingMismatch);
        }
        let retained = {
            let control = self.control.lock().await;
            self.validate_grant_now()?;
            let record = control.get(&request.request_id).ok_or_else(|| {
                LocalModelError::Control("no existing local assignment to inspect".to_string())
            })?;
            require_recovery_identity(self, &request, &input, &handle, record)?;
            if is_terminal(record.state) {
                let result = result_from_record(record);
                if result.terminal_observed {
                    self.resources.release_run(
                        &request.request_id,
                        result.state != LocalExecutionState::UsagePending,
                    )?;
                }
                return Ok(result);
            }
            if !matches!(
                record.state,
                RequestState::Assigned | RequestState::Cancelling
            ) {
                return Err(LocalModelError::Control(
                    "local request has no durable assignment to inspect".to_string(),
                ));
            }
            self.resources.retain_inspection(
                model_id,
                handle.load_instance,
                &request.request_id,
                request.maximum_transient_memory_bytes,
            )?
        };
        let inspected = self.driver.inspect(&request.request_id).await?;
        self.validate_grant_now()?;
        let result = self
            .finish_reconciliation(&request, &handle, inspected)
            .await?;
        if result.terminal_observed {
            retained.release(result.state != LocalExecutionState::UsagePending)?;
        }
        Ok(result)
    }
}

fn require_recovery_identity(
    worker: &LocalModelWorker,
    request: &LocalRunRequest,
    input: &VerifiedInput,
    handle: &AttestedModelHandle,
    record: &RequestRecord,
) -> Result<(), LocalModelError> {
    let payload_digest = local_payload_digest(request, input, handle);
    let expected_request = ControlRequest {
        request_id: request.request_id.clone(),
        principal_id: worker.worker_id.clone(),
        model_digest: handle.manifest().manifest().model_digest.clone(),
        payload_digest: payload_digest.clone(),
        maximum_tokens: request.maximum_tokens,
        deadline_ms: request.deadline_ms,
        semantic_digest: local_semantic_digest(request, &worker.grant, handle),
    };
    let expected_reservation = ControlReservation {
        reservation_id: format!(
            "local-reservation:{}",
            &digest(request.request_id.as_bytes())[..32]
        ),
        quota_units: request.maximum_usage_units,
        maximum_tokens: request.maximum_tokens,
        authority_epoch: worker.grant.claims().authority_epoch,
        valid_until_ms: request.deadline_ms.min(worker.grant.claims().expires_at_ms),
    };
    let expected_assignment = ControlAssignment {
        worker_id: worker.worker_id.clone(),
        worker_generation: worker.generation,
        assignment_digest: local_assignment_digest(
            &worker.grant,
            handle,
            &request.request_id,
            &payload_digest,
        ),
    };
    if record.request != expected_request
        || record.reservation.as_ref() != Some(&expected_reservation)
        || record.assignment.as_ref() != Some(&expected_assignment)
    {
        return Err(LocalModelError::Control(
            "local recovery request, reservation or assignment identity conflict".to_string(),
        ));
    }
    Ok(())
}

impl ResourceManager {
    fn retain_inspection(
        &self,
        model_id: &str,
        load_instance: u64,
        operation_id: &str,
        transient_bytes: u64,
    ) -> Result<RunReservation, LocalModelError> {
        let mut state = self
            .inner
            .lock()
            .map_err(|_| LocalModelError::LockPoisoned)?;
        let model = state
            .models
            .get(model_id)
            .ok_or(LocalModelError::ModelNotLoaded)?;
        if model.load_instance != load_instance
            || !matches!(
                model.state,
                ModelResourceState::Ready | ModelResourceState::RepairRequired
            )
        {
            return Err(LocalModelError::ResourceState);
        }
        if let Some(run) = state.runs.get(operation_id) {
            if run.model_id != model_id
                || run.load_instance != load_instance
                || run.transient_bytes != transient_bytes
            {
                return Err(LocalModelError::ResourceState);
            }
        } else {
            // Reopening a journal must not make a previously assigned effect
            // disappear from this generation's bounded resource accounting.
            if transient_bytes > state.maximum_transient_memory_bytes
                || state.active_requests >= state.maximum_concurrent_requests
            {
                return Err(LocalModelError::ResourceCapacity);
            }
            let total = aggregate_bytes(&state)?
                .checked_add(transient_bytes)
                .ok_or(LocalModelError::ArithmeticOverflow)?;
            if total > state.maximum_aggregate_memory_bytes {
                return Err(LocalModelError::ResourceCapacity);
            }
            let memory = state
                .reserved_transient_bytes
                .checked_add(transient_bytes)
                .ok_or(LocalModelError::ArithmeticOverflow)?;
            let active = state
                .active_requests
                .checked_add(1)
                .ok_or(LocalModelError::ArithmeticOverflow)?;
            state.reserved_transient_bytes = memory;
            state.active_requests = active;
            state.runs.insert(
                operation_id.to_string(),
                RunResourceRecord {
                    model_id: model_id.to_string(),
                    load_instance,
                    transient_bytes,
                    charge_reserved: true,
                },
            );
        }
        drop(state);
        // Existing fences remain set. If this inspection is dropped or cannot
        // prove terminality, the original dispatched-reservation Drop retains
        // the charge and fences new work; it never returns a fresh dispatch.
        Ok(RunReservation {
            manager: self.clone(),
            operation_id: operation_id.to_string(),
            dispatched: true,
        })
    }
}
