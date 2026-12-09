impl<'a, A, E, R> PlannerExecutionCoordinatorV1<'a, A, E, R>
where
    A: IndependentPlannerAuthorityV1,
    E: PlannerEffectExecutorV1,
    R: PlannerTerminalReconcilerV1,
{
    pub fn new(store: &'a mut PlannerStoreV1, authority: A, executor: E, reconciler: R) -> Self {
        Self {
            store,
            authority,
            executor,
            reconciler,
        }
    }

    /// Legacy time-only entry point. A clock cannot establish current owner
    /// policy, revocations or executor generation; use the context provider.
    pub fn execute_request_set(
        &mut self,
        _request_set: &GrantRequestSetV1,
        _now_micros: u64,
    ) -> Result<PlannerExecutionBatchV1, PlannerExecutionError> {
        Err(PlannerExecutionError::ExecutionContextRequired)
    }

    /// Legacy time-only entry point, retained without permission to dispatch.
    pub fn execute_request_set_with_clock<F>(
        &mut self,
        _request_set: &GrantRequestSetV1,
        _current_time: F,
    ) -> Result<PlannerExecutionBatchV1, PlannerExecutionError>
    where
        F: FnMut() -> Result<u64, PlannerExecutionError>,
    {
        Err(PlannerExecutionError::ExecutionContextRequired)
    }

    /// The trusted owner refreshes clock, policy, revocations and executor
    /// generation on every call. Re-read after authority and durable grant
    /// persistence; the executor still owns revalidation at its actual effect.
    pub fn execute_request_set_with_context<F>(
        &mut self,
        request_set: &GrantRequestSetV1,
        mut current_context: F,
    ) -> Result<PlannerExecutionBatchV1, PlannerExecutionError>
    where
        F: FnMut() -> Result<CurrentExecutionContextV1, PlannerExecutionError>,
    {
        let initial = current_context()?;
        let binding = initial.binding();
        binding.validate()?;
        let now_micros = initial.observed_at_micros;
        let mut last_time = now_micros;
        let mut checked_context = || {
            let current = current_context()?;
            current.binding().validate()?;
            if current.observed_at_micros < last_time {
                return Err(PlannerExecutionError::RequestExpired);
            }
            if current.binding() != binding {
                return Err(PlannerExecutionError::ExecutionContextChanged);
            }
            last_time = current.observed_at_micros;
            Ok(current)
        };
        if request_set.authority().grants_any() {
            return Err(PlannerExecutionError::AuthorityViolation);
        }
        if request_set.requests().is_empty() {
            return Err(PlannerExecutionError::EmptyRequestSet);
        }
        if request_set.requests().len() > MAX_EXECUTION_REQUESTS {
            return Err(PlannerExecutionError::RequestLimitExceeded);
        }
        let Some(decision) = self.store.body(request_set.plan_receipt_digest())? else {
            return Err(PlannerExecutionError::DecisionBodyMissing);
        };
        if decision.kind() != PlannerBodyKindV1::Decision {
            return Err(PlannerExecutionError::DecisionBodyMissing);
        }
        self.validate_current_decision(request_set.plan_receipt_digest())?;
        // Preflight the entire batch before any port invocation. Existing
        // durable intent means a previous process may already have dispatched;
        // it is never permission to retry the executor.
        for request in request_set.requests() {
            if request.revocation_frontier_digest != binding.revocation_frontier_digest {
                return Err(PlannerExecutionError::ExecutionContextChanged);
            }
            if now_micros >= request.expires_at_micros {
                return Err(PlannerExecutionError::RequestExpired);
            }
            let request_digest = grant_request_digest(request);
            if self.store.body(request_digest)?.is_some() {
                return Err(PlannerExecutionError::RecoveryRequired { request_digest });
            }
        }
        let mut outcomes = Vec::with_capacity(request_set.requests().len());
        let mut attempted_effects = 0_usize;
        for request in request_set.requests() {
            let now = checked_context()?.observed_at_micros;
            if now >= request.expires_at_micros {
                return Err(PlannerExecutionError::RequestExpired);
            }
            let request_body = canonical_grant_request_body(request);
            let request_digest = grant_request_digest(request);
            self.store.record_evidence(
                PlannerBodyKindV1::AuthorityRequest,
                request_digest,
                request_set.plan_receipt_digest(),
                &request_body,
            )?;
            let authority_time = checked_context()?.observed_at_micros;
            if authority_time >= request.expires_at_micros {
                return Err(PlannerExecutionError::RequestExpired);
            }
            let decision = match self
                .authority
                .authorize(request, request_digest, authority_time)
            {
                Ok(decision) => decision,
                Err(_) => {
                    // The durable request is an intent, not a fabricated
                    // signed observation. A transport error cannot prove that
                    // the authority did not process the request.
                    outcomes.push(PlannerRequestOutcomeV1::Indeterminate(
                        PlannerIndeterminateV1 {
                            stage: IndeterminateStageV1::Authority,
                            request_digest,
                            grant_digest: None,
                            execution_context: ExecutionContextEvidenceV1::LegacyUnqualified,
                            final_payload_digest: request.final_payload_digest,
                            observation_digest: request_digest,
                            expires_at_micros: request.expires_at_micros,
                        },
                    ));
                    return Ok(interrupted_batch(request_set, outcomes, attempted_effects));
                }
            };
            match decision {
                IndependentAuthorityDecisionV1::Observation(observation) => {
                    validate_authority_observation(&observation, request_digest)?;
                    self.store.record_evidence(
                        PlannerBodyKindV1::TerminalReceipt,
                        observation.observation_digest,
                        request_digest,
                        &observation.canonical_body,
                    )?;
                    match observation.disposition {
                        AuthorityDispositionV1::Denied => {
                            outcomes.push(PlannerRequestOutcomeV1::Denied {
                                request_digest,
                                terminal_digest: observation.observation_digest,
                            })
                        }
                        AuthorityDispositionV1::Indeterminate => outcomes.push(
                            PlannerRequestOutcomeV1::Indeterminate(PlannerIndeterminateV1 {
                                stage: IndeterminateStageV1::Authority,
                                request_digest,
                                grant_digest: None,
                                execution_context: ExecutionContextEvidenceV1::LegacyUnqualified,
                                final_payload_digest: request.final_payload_digest,
                                observation_digest: observation.observation_digest,
                                expires_at_micros: request.expires_at_micros,
                            }),
                        ),
                    }
                    return Ok(interrupted_batch(request_set, outcomes, attempted_effects));
                }
                IndependentAuthorityDecisionV1::Granted(grant) => {
                    validate_grant(&grant, request, request_digest, checked_context()?)?;
                    self.store.record_evidence(
                        PlannerBodyKindV1::AuthorityGrantV2,
                        grant.grant_digest,
                        request_digest,
                        &canonical_grant_record_body(&grant),
                    )?;
                    // Persistence may have consumed the remaining lease.
                    let dispatch_context = checked_context()?;
                    validate_grant(&grant, request, request_digest, dispatch_context)?;
                    let dispatch_time = dispatch_context.observed_at_micros;
                    self.validate_current_decision(request_set.plan_receipt_digest())?;
                    attempted_effects += 1;
                    let terminal = match self.executor.execute(request, &grant, dispatch_time) {
                        Ok(terminal) => terminal,
                        Err(_) => {
                            outcomes.push(PlannerRequestOutcomeV1::Indeterminate(
                                PlannerIndeterminateV1 {
                                    stage: IndeterminateStageV1::Effect,
                                    request_digest,
                                    grant_digest: Some(grant.grant_digest),
                                    execution_context: grant.execution_context,
                                    final_payload_digest: request.final_payload_digest,
                                    observation_digest: grant.grant_digest,
                                    expires_at_micros: request.expires_at_micros,
                                },
                            ));
                            return Ok(interrupted_batch(request_set, outcomes, attempted_effects));
                        }
                    };
                    validate_terminal(&terminal, request, &grant, request_digest)?;
                    self.store.record_evidence(
                        PlannerBodyKindV1::TerminalReceipt,
                        terminal.terminal_digest,
                        grant.grant_digest,
                        &terminal.canonical_body,
                    )?;
                    match terminal.disposition {
                        TerminalDispositionV1::Succeeded => {
                            outcomes.push(PlannerRequestOutcomeV1::Succeeded {
                                request_digest,
                                grant_digest: grant.grant_digest,
                                terminal_digest: terminal.terminal_digest,
                            })
                        }
                        TerminalDispositionV1::Failed => {
                            outcomes.push(PlannerRequestOutcomeV1::Failed {
                                request_digest,
                                grant_digest: grant.grant_digest,
                                terminal_digest: terminal.terminal_digest,
                            });
                            return Ok(interrupted_batch(request_set, outcomes, attempted_effects));
                        }
                        TerminalDispositionV1::Indeterminate => {
                            outcomes.push(PlannerRequestOutcomeV1::Indeterminate(
                                PlannerIndeterminateV1 {
                                    stage: IndeterminateStageV1::Effect,
                                    request_digest,
                                    grant_digest: Some(grant.grant_digest),
                                    execution_context: grant.execution_context,
                                    final_payload_digest: request.final_payload_digest,
                                    observation_digest: terminal.terminal_digest,
                                    expires_at_micros: request.expires_at_micros,
                                },
                            ));
                            return Ok(interrupted_batch(request_set, outcomes, attempted_effects));
                        }
                    }
                }
            }
        }
        Ok(PlannerExecutionBatchV1 {
            plan_receipt_digest: request_set.plan_receipt_digest(),
            request_set_digest: request_set.request_set_digest(),
            outcomes,
            complete: true,
            partial_execution: false,
        })
    }

    pub fn reconcile(
        &mut self,
        pending: &PlannerIndeterminateV1,
        now_micros: u64,
    ) -> Result<SignedReconciliationReceiptV1, PlannerExecutionError> {
        // Expiry forbids new effects, not observation of an earlier effect.
        // Validate the request and complete durable ancestry before handing
        // caller-provided pending fields to the independent read-only port.
        validate_pending(self.store, pending)?;
        let receipt = self
            .reconciler
            .reconcile(pending, now_micros)
            .map_err(|message| PlannerExecutionError::PortFailure {
                stage: "reconciler",
                message,
            })?;
        validate_reconciliation(&receipt, pending)?;
        self.store.record_evidence(
            PlannerBodyKindV1::Reconciliation,
            receipt.reconciliation_digest,
            pending.observation_digest,
            &receipt.canonical_body,
        )?;
        Ok(receipt)
    }

    /// Rebuild a bounded reconciliation inventory from durable requests after
    /// restart. This intentionally includes previously completed requests;
    /// the independent reconciler determines their terminal state. Discovery
    /// never invokes authority/executor or treats missing acknowledgement as
    /// permission to dispatch again.
    pub fn discover_reconciliation_candidates(
        &mut self,
    ) -> Result<Vec<PlannerIndeterminateV1>, PlannerExecutionError> {
        let bodies = self.store.evidence_bodies()?.collect::<Vec<_>>();
        let mut grants_by_request = std::collections::BTreeMap::new();
        for grant in &bodies {
            if grant.kind().is_grant() {
                let parent = grant
                    .parent_digest()
                    .ok_or(PlannerExecutionError::ReconciliationBindingMismatch)?;
                if grants_by_request
                    .insert(parent, grant)
                    .is_some()
                {
                    return Err(PlannerExecutionError::ReconciliationBindingMismatch);
                }
            }
        }
        let mut pending = Vec::new();
        for body in &bodies {
            if body.kind() != PlannerBodyKindV1::AuthorityRequest {
                continue;
            }
            let request = decode_grant_request_body(body.bytes())?;
            if grant_request_digest(&request) != body.semantic_digest() {
                return Err(PlannerExecutionError::ReconciliationBindingMismatch);
            }
            let grant = grants_by_request.get(&body.semantic_digest());
            let grant_digest = grant.map(|grant| grant.semantic_digest());
            let execution_context = match grant {
                Some(grant) => archived_grant_context(
                    grant.kind(),
                    grant.bytes(),
                    &request,
                    grant.semantic_digest(),
                )?,
                None => ExecutionContextEvidenceV1::LegacyUnqualified,
            };
            pending.push(PlannerIndeterminateV1 {
                stage: if grant_digest.is_some() {
                    IndeterminateStageV1::Effect
                } else {
                    IndeterminateStageV1::Authority
                },
                request_digest: body.semantic_digest(),
                grant_digest,
                execution_context,
                final_payload_digest: request.final_payload_digest,
                observation_digest: grant_digest.unwrap_or(body.semantic_digest()),
                expires_at_micros: request.expires_at_micros,
            });
        }
        Ok(pending)
    }

    pub fn into_ports(self) -> (A, E, R) {
        (self.authority, self.executor, self.reconciler)
    }

    fn validate_current_decision(
        &mut self,
        decision: Digest32,
    ) -> Result<(), PlannerExecutionError> {
        if self.store.current_records()?.iter().any(|record| {
            record.kind() == crate::PlannerStoredRecordKindV1::Revocation
                && record.target() == decision
        }) {
            return Err(PlannerExecutionError::DecisionRevoked);
        }
        Ok(())
    }
}

fn interrupted_batch(
    requests: &GrantRequestSetV1,
    outcomes: Vec<PlannerRequestOutcomeV1>,
    attempted_effects: usize,
) -> PlannerExecutionBatchV1 {
    PlannerExecutionBatchV1 {
        plan_receipt_digest: requests.plan_receipt_digest(),
        request_set_digest: requests.request_set_digest(),
        outcomes,
        complete: false,
        partial_execution: attempted_effects > 0,
    }
}
