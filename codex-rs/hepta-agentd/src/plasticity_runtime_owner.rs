use super::*;

impl PlasticityRuntimeOwnerV1 {
    pub(crate) async fn run(
        mut self,
        state: Arc<AgentdState>,
        cancellation: CancellationToken,
    ) -> Result<(), AgentdError> {
        let mut prefer_parameter = true;
        loop {
            let command = if prefer_parameter {
                tokio::select! {
                    biased;
                    _ = cancellation.cancelled() => return Ok(()),
                    Some(command) = self.parameter_receiver.recv() => RuntimeCommandV1::Parameter(command),
                    Some(command) = self.topology_receiver.recv() => RuntimeCommandV1::Topology(command),
                    else => {
                        cancellation.cancelled().await;
                        return Ok(());
                    }
                }
            } else {
                tokio::select! {
                    biased;
                    _ = cancellation.cancelled() => return Ok(()),
                    Some(command) = self.topology_receiver.recv() => RuntimeCommandV1::Topology(command),
                    Some(command) = self.parameter_receiver.recv() => RuntimeCommandV1::Parameter(command),
                    else => {
                        cancellation.cancelled().await;
                        return Ok(());
                    }
                }
            };
            prefer_parameter = matches!(command, RuntimeCommandV1::Topology(_));
            let ready = state.plasticity_admission_ready()?;
            match command {
                RuntimeCommandV1::Parameter(command) => {
                    self.execute_parameter(Arc::clone(&state), command, ready)
                        .await;
                }
                RuntimeCommandV1::Topology(command) => {
                    self.execute_topology(Arc::clone(&state), command, ready)
                        .await;
                }
            }
        }
    }

    async fn execute_parameter(
        &self,
        state: Arc<AgentdState>,
        command: ParameterRuntimeCommandV1,
        ready: bool,
    ) {
        match command {
            ParameterRuntimeCommandV1::Product {
                request,
                now,
                control,
                response,
            } => {
                self.execute(state, control, response, ready, move |core| {
                    let PlasticityRuntimeCoreV1 {
                        artifacts,
                        ledger,
                        owner_evidence_resolver,
                        owner_evidence_policy,
                        verifier,
                        parameter_writer,
                        parameter_anchor_store,
                        ..
                    } = core;
                    propose_agentd_plasticity_v1(
                        *request,
                        artifacts,
                        ledger,
                        owner_evidence_resolver.as_ref(),
                        owner_evidence_policy,
                        verifier,
                        parameter_writer,
                        parameter_anchor_store,
                        now,
                    )
                    .map_err(PlasticityRuntimeCallErrorV1::Parameter)
                })
                .await;
            }
            ParameterRuntimeCommandV1::SelfIteration {
                submission,
                now,
                control,
                response,
            } => {
                let metrics = Arc::clone(&self.metrics);
                self.execute(state, control, response, ready, move |core| {
                    require_terminal_journal(core)?;
                    let envelope_digest =
                        authenticate_self_iteration_parameter_v1(&submission, &core.verifier, now)
                            .map_err(PlasticityRuntimeCallErrorV1::SelfIteration)?;
                    core.terminal_journal
                        .as_ref()
                        .ok_or(PlasticityRuntimeCallErrorV1::Unavailable)?
                        .preflight_parameter(envelope_digest, &submission.request.proposal_id)
                        .map_err(PlasticityRuntimeCallErrorV1::TerminalJournal)?;
                    let product = {
                        let PlasticityRuntimeCoreV1 {
                            artifacts,
                            ledger,
                            owner_evidence_resolver,
                            owner_evidence_policy,
                            verifier,
                            parameter_writer,
                            parameter_anchor_store,
                            ..
                        } = &mut *core;
                        propose_agentd_plasticity_v1(
                            submission.request.clone(),
                            artifacts,
                            ledger,
                            owner_evidence_resolver.as_ref(),
                            owner_evidence_policy,
                            verifier,
                            parameter_writer,
                            parameter_anchor_store,
                            now,
                        )
                        .map_err(PlasticityRuntimeCallErrorV1::Parameter)?
                    };
                    let terminal =
                        finalize_self_iteration_parameter_receipt_v1(&submission, &product)
                            .map_err(PlasticityRuntimeCallErrorV1::SelfIteration)?;
                    let started = Instant::now();
                    core.terminal_journal
                        .as_mut()
                        .ok_or(PlasticityRuntimeCallErrorV1::Unavailable)?
                        .append_parameter(terminal.clone())
                        .map_err(PlasticityRuntimeCallErrorV1::TerminalJournal)?;
                    metrics
                        .terminal_commit_micros
                        .fetch_add(duration_micros(started.elapsed()), Ordering::Relaxed);
                    Ok(terminal)
                })
                .await;
            }
        }
    }

    async fn execute_topology(
        &self,
        state: Arc<AgentdState>,
        command: TopologyRuntimeCommandV1,
        ready: bool,
    ) {
        match command {
            TopologyRuntimeCommandV1::Product {
                request,
                now,
                control,
                response,
            } => {
                self.execute(state, control, response, ready, move |core| {
                    let PlasticityRuntimeCoreV1 {
                        artifacts,
                        ledger,
                        verifier,
                        topology_writer,
                        topology_anchor_store,
                        ..
                    } = core;
                    propose_agentd_topology_plasticity_v1(
                        *request,
                        artifacts,
                        ledger,
                        verifier,
                        topology_writer,
                        topology_anchor_store,
                        now,
                    )
                    .map_err(PlasticityRuntimeCallErrorV1::Topology)
                })
                .await;
            }
            TopologyRuntimeCommandV1::SelfIteration {
                submission,
                now,
                control,
                response,
            } => {
                let metrics = Arc::clone(&self.metrics);
                self.execute(state, control, response, ready, move |core| {
                    require_terminal_journal(core)?;
                    let envelope_digest =
                        validate_self_iteration_topology_bindings_v1(&submission, now)
                            .map_err(PlasticityRuntimeCallErrorV1::SelfIteration)?;
                    core.terminal_journal
                        .as_ref()
                        .ok_or(PlasticityRuntimeCallErrorV1::Unavailable)?
                        .preflight_topology(envelope_digest, &submission.request.proposal_id)
                        .map_err(PlasticityRuntimeCallErrorV1::TerminalJournal)?;
                    let product = {
                        let PlasticityRuntimeCoreV1 {
                            artifacts,
                            ledger,
                            verifier,
                            topology_writer,
                            topology_anchor_store,
                            ..
                        } = &mut *core;
                        propose_agentd_topology_plasticity_v1(
                            submission.request.clone(),
                            artifacts,
                            ledger,
                            verifier,
                            topology_writer,
                            topology_anchor_store,
                            now,
                        )
                        .map_err(PlasticityRuntimeCallErrorV1::Topology)?
                    };
                    let terminal =
                        finalize_self_iteration_topology_receipt_v1(&submission, &product)
                            .map_err(PlasticityRuntimeCallErrorV1::SelfIteration)?;
                    let started = Instant::now();
                    core.terminal_journal
                        .as_mut()
                        .ok_or(PlasticityRuntimeCallErrorV1::Unavailable)?
                        .append_topology(terminal.clone())
                        .map_err(PlasticityRuntimeCallErrorV1::TerminalJournal)?;
                    metrics
                        .terminal_commit_micros
                        .fetch_add(duration_micros(started.elapsed()), Ordering::Relaxed);
                    Ok(terminal)
                })
                .await;
            }
        }
    }

    async fn execute<T, F>(
        &self,
        state: Arc<AgentdState>,
        control: RuntimeRequestControlV1,
        response: oneshot::Sender<Result<T, PlasticityRuntimeCallErrorV1>>,
        ready: bool,
        operation: F,
    ) where
        T: Send + 'static,
        F: FnOnce(&mut PlasticityRuntimeCoreV1) -> Result<T, PlasticityRuntimeCallErrorV1>
            + Send
            + 'static,
    {
        self.metrics
            .dequeued_commands
            .fetch_add(/*val*/ 1, Ordering::Relaxed);
        self.metrics.queue_wait_micros.fetch_add(
            duration_micros(control.enqueued_at.elapsed()),
            Ordering::Relaxed,
        );
        if let Err(error) = check_execution(&control, response.is_closed(), ready) {
            self.metrics.record_rejection(&error);
            let _ = response.send(Err(error));
            return;
        }
        let core = Arc::clone(&self.core);
        let metrics = Arc::clone(&self.metrics);
        // The blocking closure owns the only mutable core until the entire
        // append/anchor/terminal sequence finishes. Caller cancellation cannot
        // unlock it or publish another owner.
        let _ = tokio::task::spawn_blocking(move || {
            let result = (|| {
                let mut core = core
                    .lock()
                    .map_err(|_| PlasticityRuntimeCallErrorV1::Unavailable)?;
                let ready = state
                    .plasticity_admission_ready()
                    .map_err(|_| PlasticityRuntimeCallErrorV1::Unavailable)?;
                check_execution(&control, response.is_closed(), ready)?;
                let started = Instant::now();
                let result = operation(&mut core);
                metrics
                    .execution_micros
                    .fetch_add(duration_micros(started.elapsed()), Ordering::Relaxed);
                result
            })();
            if let Err(error) = &result {
                metrics.record_rejection(error);
            }
            let _ = response.send(result);
        })
        .await;
    }
}

fn check_execution(
    control: &RuntimeRequestControlV1,
    response_closed: bool,
    ready: bool,
) -> Result<(), PlasticityRuntimeCallErrorV1> {
    if response_closed {
        return Err(PlasticityRuntimeCallErrorV1::Cancelled);
    }
    control.check()?;
    if !ready {
        return Err(PlasticityRuntimeCallErrorV1::Unavailable);
    }
    Ok(())
}

fn require_terminal_journal(
    core: &PlasticityRuntimeCoreV1,
) -> Result<(), PlasticityRuntimeCallErrorV1> {
    if core.terminal_journal.is_some() {
        return Ok(());
    }
    #[cfg(unix)]
    return Err(PlasticityRuntimeCallErrorV1::Unavailable);
    #[cfg(not(unix))]
    return Err(PlasticityRuntimeCallErrorV1::UnsupportedDurablePlatform);
}

impl PlasticityRuntimeMetricsV1 {
    fn record_rejection(&self, error: &PlasticityRuntimeCallErrorV1) {
        match error {
            PlasticityRuntimeCallErrorV1::Cancelled => &self.cancelled_before_execution,
            PlasticityRuntimeCallErrorV1::Unavailable => &self.unavailable_rejections,
            PlasticityRuntimeCallErrorV1::DeadlineExceeded => &self.deadline_rejections,
            PlasticityRuntimeCallErrorV1::BudgetExceeded => &self.budget_rejections,
            _ => return,
        }
        .fetch_add(/*val*/ 1, Ordering::Relaxed);
    }
}
