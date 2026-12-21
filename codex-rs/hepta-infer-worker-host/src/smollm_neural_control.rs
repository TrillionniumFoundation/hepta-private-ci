//! Original durable admission, final-use entry and terminal settlement.
use super::*;

static REQUEST_SEQUENCE: AtomicU64 = AtomicU64::new(1);

pub(super) struct ControlContext {
    pub(super) control: Arc<Mutex<DurableInferenceControl>>,
    pub(super) authorizer: Arc<dyn TurnStartAuthorizer>,
    pub(super) runtime: tokio::runtime::Handle,
    pub(super) owner_id: AgentId,
    pub(super) body_generation: u64,
    pub(super) worker_id: String,
    pub(super) grant: ResourceGrant,
    pub(super) model_digest: String,
}

pub(super) struct Admitted {
    pub(super) request_id: String,
    pub(super) reservation_id: String,
    pub(super) payload_digest: String,
    pub(super) deadline_ms: u64,
    pub(super) revision: u64,
}

impl ControlContext {
    pub(super) fn admit(&self, payload: Digest32, timeout_ms: u64) -> Result<Admitted, String> {
        let now = now_ms()?;
        let request_id = format!(
            "neural-{now}-{}",
            REQUEST_SEQUENCE.fetch_add(1, Ordering::Relaxed)
        );
        let reservation_id = format!("reservation-{request_id}");
        let deadline_ms = now
            .checked_add(timeout_ms)
            .ok_or("neural deadline overflow")?;
        if deadline_ms > self.grant.expires_at_ms {
            return Err("neural resource grant expires before the operation".to_owned());
        }
        let payload_digest = payload.to_string();
        let mut control = self
            .control
            .lock()
            .map_err(|_| "original inference control poisoned")?;
        let submitted = control
            .submit(
                now,
                InferenceRequest {
                    request_id: request_id.clone(),
                    principal_id: self.owner_id.as_str().to_owned(),
                    model_digest: self.model_digest.clone(),
                    payload_digest: payload_digest.clone(),
                    maximum_tokens: 1,
                    deadline_ms,
                    semantic_digest: self.grant.semantic_digest.clone(),
                },
            )
            .map_err(|error| error.to_string())?;
        // A reused or recovered dispatch is never replayed by this adapter.
        if submitted.idempotent {
            return Err("neural request already exists; owner reconciliation required".to_owned());
        }
        let reserved = control
            .reserve(
                now,
                &request_id,
                submitted.revision,
                Reservation {
                    reservation_id: reservation_id.clone(),
                    quota_units: 1,
                    maximum_tokens: 1,
                    authority_epoch: self.grant.authority_epoch,
                    valid_until_ms: deadline_ms,
                },
            )
            .map_err(|error| error.to_string())?;
        let assigned = control
            .assign(
                &request_id,
                reserved.revision,
                Assignment {
                    worker_id: self.worker_id.clone(),
                    worker_generation: self.grant.generation,
                    assignment_digest: Digest32::of_parts(&[
                        b"hepta.smollm-assignment.v1\0",
                        payload.as_array(),
                        request_id.as_bytes(),
                    ])
                    .to_string(),
                },
            )
            .map_err(|error| error.to_string())?;
        Ok(Admitted {
            request_id,
            reservation_id,
            payload_digest,
            deadline_ms,
            revision: assigned.revision,
        })
    }

    pub(super) fn enter(
        &self,
        admitted: &Admitted,
        scope: Digest32,
        execution: &codex_hepta_agentd::NeuralCognitiveExecutionV1,
    ) -> Result<codex_hepta_contracts::EnteredUseToken, String> {
        execution.check()?;
        let resource_scope = serde_json::to_vec(&(
            "hepta.smollm-final-use-resource.v1",
            scope.to_string(),
            self.owner_id.as_str(),
            self.body_generation,
            &self.grant.grant_id,
            self.grant.authority_epoch,
            self.grant.generation,
            self.grant.expires_at_ms,
            self.grant.revoked,
            self.grant.maximum_models,
            self.grant.maximum_active_requests,
            self.grant.maximum_memory_bytes,
            &self.grant.semantic_digest,
        ))
        .map_err(|error| error.to_string())?;
        let binding = FinalUseBinding {
            subject_id: self.owner_id.as_str().to_owned(),
            destination_id: self.worker_id.clone(),
            request_sha256: Digest32::of_parts(&[
                b"hepta.smollm-final-use.v1\0",
                admitted.request_id.as_bytes(),
                self.model_digest.as_bytes(),
                admitted.payload_digest.as_bytes(),
            ])
            .into_array(),
            scope_sha256: Digest32::of_bytes(&resource_scope).into_array(),
            payload_sha256: admitted
                .payload_digest
                .parse::<Digest32>()
                .map_err(|error| error.to_string())?
                .into_array(),
        };
        execution.check()?;
        let claim_deadline = execution
            .deadline()
            .min(std::time::Instant::now() + Duration::from_millis(250));
        let token = self.runtime.block_on(async {
            tokio::select! {
                biased;
                _ = execution.cancelled() => Err("neural read execution cancelled before final-use entry".to_owned()),
                result = tokio::time::timeout_at(
                    tokio::time::Instant::from_std(claim_deadline), self.authorizer.claim(binding.clone()),
                ) => result.map_err(|_| "original final-use claim timed out".to_owned())?
                    .map_err(|error| error.to_string()),
            }
        })?;
        // A successful claim still consumes its original nonce when cancellation
        // wins here. Never refund it or enter the effect after caller expiry.
        execution.check()?;
        token.enter(&binding).map_err(|error| error.to_string())
    }

    pub(super) fn settle_load(
        &self,
        admitted: &Admitted,
        observed: Digest32,
        execution: &codex_hepta_agentd::NeuralCognitiveExecutionV1,
    ) -> Result<(), String> {
        self.settle(admitted, Some(observed), true, 0)?;
        // Durable control may wait. Reject late delivery without rewriting the
        // real completion or refunding its already consumed FinalUse nonce.
        execution.check()
    }

    pub(super) fn settle(
        &self,
        admitted: &Admitted,
        output: Option<Digest32>,
        terminal: bool,
        tokens: u32,
    ) -> Result<(), String> {
        let status = if terminal {
            Some(if output.is_some() {
                RequestState::Completed
            } else {
                RequestState::Failed
            })
        } else {
            None
        };
        let evidence = Digest32::of_parts(&[
            b"hepta.smollm-observation.v1\0",
            admitted.request_id.as_bytes(),
            output.unwrap_or(Digest32::ZERO).as_array(),
            &[u8::from(terminal)],
            &tokens.to_be_bytes(),
        ]);
        self.control
            .lock()
            .map_err(|_| "original inference control poisoned")?
            .settle(
                &admitted.request_id,
                admitted.revision,
                evidence.to_string(),
                TerminalObservation {
                    request_id: admitted.request_id.clone(),
                    reservation_id: admitted.reservation_id.clone(),
                    worker_id: self.worker_id.clone(),
                    worker_generation: self.grant.generation,
                    model_digest: self.model_digest.clone(),
                    payload_digest: admitted.payload_digest.clone(),
                    terminal_observed: terminal,
                    terminal_status: status,
                    output_digest: output.map(|value| value.to_string()),
                    consumed_tokens: tokens,
                    usage_units: u64::from(tokens),
                },
            )
            .map_err(|error| error.to_string())?;
        Ok(())
    }
}

