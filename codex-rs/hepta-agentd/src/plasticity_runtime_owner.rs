//! Serialized blocking execution and fair dequeue for governed proposal requests.

use super::*;

impl PlasticityRuntimeOwnerV1 {
    pub(crate) async fn run(
        mut self,
        state: Arc<AgentdState>,
        cancellation: CancellationToken,
        process_writer_lock: Arc<std::fs::File>,
    ) -> Result<(), AgentdError> {
        self.run_commands(
            state,
            RuntimeExecutionLifetimeV1 {
                cancellation,
                service_clock: RuntimeServiceClockV1::Native,
                _process_writer_lock: Some(process_writer_lock),
            },
        )
        .await
    }

    pub(super) async fn run_commands(
        &mut self,
        state: Arc<AgentdState>,
        lifetime: RuntimeExecutionLifetimeV1,
    ) -> Result<(), AgentdError> {
        loop {
            let command = tokio::select! {
                biased;
                _ = lifetime.cancellation.cancelled() => return Ok(()),
                command = self.next_command() => command,
            };
            let Some(command) = command else {
                lifetime.cancellation.cancelled().await;
                return Ok(());
            };
            let ready = state.plasticity_admission_ready()?;
            match command {
                PlasticityRuntimeCommandV1::Parameter(command) => {
                    self.execute_parameter(command, ready, Arc::clone(&state), lifetime.clone())
                        .await;
                }
                PlasticityRuntimeCommandV1::Topology(command) => {
                    self.execute_topology(command, ready, Arc::clone(&state), lifetime.clone())
                        .await;
                }
            }
        }
    }

    pub(super) async fn next_command(&mut self) -> Option<PlasticityRuntimeCommandV1> {
        loop {
            // Only Disconnected proves this receiver is drained. Empty can
            // race with the final send/drop, and a closed receiver can still
            // have outstanding permits that will deliver their last messages.
            let parameter_open;
            let topology_open;
            if self.prefer_parameter {
                parameter_open = match self.parameter_receiver.try_recv() {
                    Ok(command) => {
                        self.prefer_parameter = false;
                        return Some(PlasticityRuntimeCommandV1::Parameter(command));
                    }
                    Err(mpsc::error::TryRecvError::Empty) => true,
                    Err(mpsc::error::TryRecvError::Disconnected) => false,
                };
                topology_open = match self.topology_receiver.try_recv() {
                    Ok(command) => {
                        self.prefer_parameter = true;
                        return Some(PlasticityRuntimeCommandV1::Topology(command));
                    }
                    Err(mpsc::error::TryRecvError::Empty) => true,
                    Err(mpsc::error::TryRecvError::Disconnected) => false,
                };
            } else {
                topology_open = match self.topology_receiver.try_recv() {
                    Ok(command) => {
                        self.prefer_parameter = true;
                        return Some(PlasticityRuntimeCommandV1::Topology(command));
                    }
                    Err(mpsc::error::TryRecvError::Empty) => true,
                    Err(mpsc::error::TryRecvError::Disconnected) => false,
                };
                parameter_open = match self.parameter_receiver.try_recv() {
                    Ok(command) => {
                        self.prefer_parameter = false;
                        return Some(PlasticityRuntimeCommandV1::Parameter(command));
                    }
                    Err(mpsc::error::TryRecvError::Empty) => true,
                    Err(mpsc::error::TryRecvError::Disconnected) => false,
                };
            }
            if !parameter_open && !topology_open {
                return None;
            }
            if self.prefer_parameter {
                tokio::select! {
                    command = self.parameter_receiver.recv(), if parameter_open => {
                        if let Some(command) = command {
                            self.prefer_parameter = false;
                            return Some(PlasticityRuntimeCommandV1::Parameter(command));
                        }
                    }
                    command = self.topology_receiver.recv(), if topology_open => {
                        if let Some(command) = command {
                            self.prefer_parameter = true;
                            return Some(PlasticityRuntimeCommandV1::Topology(command));
                        }
                    }
                }
            } else {
                tokio::select! {
                    command = self.topology_receiver.recv(), if topology_open => {
                        if let Some(command) = command {
                            self.prefer_parameter = true;
                            return Some(PlasticityRuntimeCommandV1::Topology(command));
                        }
                    }
                    command = self.parameter_receiver.recv(), if parameter_open => {
                        if let Some(command) = command {
                            self.prefer_parameter = false;
                            return Some(PlasticityRuntimeCommandV1::Parameter(command));
                        }
                    }
                }
            }
        }
    }

    pub(super) async fn execute_parameter(
        &self,
        command: ParameterCommandV1,
        ready: bool,
        state: Arc<AgentdState>,
        lifetime: RuntimeExecutionLifetimeV1,
    ) {
        self.metrics
            .observe_queue_wait(command.enqueued_at.elapsed());
        if command.response.is_closed() || lifetime.cancellation.is_cancelled() {
            self.metrics
                .cancelled_before_start
                .fetch_add(1, Ordering::Relaxed);
            let _ = command
                .response
                .send(Err(PlasticityRuntimeCallErrorV1::Closed));
            return;
        }
        if Instant::now() >= command.deadline {
            self.metrics
                .deadline_rejected
                .fetch_add(1, Ordering::Relaxed);
            let _ = command
                .response
                .send(Err(PlasticityRuntimeCallErrorV1::DeadlineExceeded));
            return;
        }
        if !ready {
            self.metrics.unavailable.fetch_add(1, Ordering::Relaxed);
            let _ = command
                .response
                .send(Err(PlasticityRuntimeCallErrorV1::Unavailable));
            return;
        }
        let service_started = Instant::now();
        let stores = Arc::clone(&self.stores);
        let metrics = Arc::clone(&self.metrics);
        let cancellation = lifetime.cancellation.clone();
        let service_clock = lifetime.service_clock.clone();
        let result = run_reserved_blocking(command._permits, lifetime, move || {
            // Work can wait in Tokio's blocking queue after dequeue. Recheck the
            // live generation, response and monotonic deadline at actual start.
            if command.response.is_closed() || cancellation.is_cancelled() {
                metrics
                    .cancelled_before_start
                    .fetch_add(1, Ordering::Relaxed);
                return (command.response, Err(PlasticityRuntimeCallErrorV1::Closed));
            }
            if Instant::now() >= command.deadline {
                metrics.deadline_rejected.fetch_add(1, Ordering::Relaxed);
                return (
                    command.response,
                    Err(PlasticityRuntimeCallErrorV1::DeadlineExceeded),
                );
            }
            let ready = match state.plasticity_admission_ready() {
                Ok(ready) => ready,
                Err(error) => {
                    return (
                        command.response,
                        Err(PlasticityRuntimeCallErrorV1::Lifecycle(error)),
                    );
                }
            };
            if !ready {
                metrics.unavailable.fetch_add(1, Ordering::Relaxed);
                return (
                    command.response,
                    Err(PlasticityRuntimeCallErrorV1::Unavailable),
                );
            }
            let product = match stores.lock() {
                Ok(mut stores) => {
                    // Lock waits do not retain admission authority. These
                    // checks return before any owner or registry mutation.
                    if command.response.is_closed() || cancellation.is_cancelled() {
                        metrics
                            .cancelled_before_start
                            .fetch_add(1, Ordering::Relaxed);
                        return (command.response, Err(PlasticityRuntimeCallErrorV1::Closed));
                    }
                    let ready = match state.plasticity_admission_ready() {
                        Ok(ready) => ready,
                        Err(error) => {
                            return (
                                command.response,
                                Err(PlasticityRuntimeCallErrorV1::Lifecycle(error)),
                            );
                        }
                    };
                    if !ready {
                        metrics.unavailable.fetch_add(1, Ordering::Relaxed);
                        return (
                            command.response,
                            Err(PlasticityRuntimeCallErrorV1::Unavailable),
                        );
                    }
                    // Generation refresh can itself perform I/O. Sample the
                    // owner's time afterwards and retain both original deadlines.
                    let now = match service_clock.admission_time(
                        command.now,
                        command.deadline_unix_seconds,
                        command.deadline,
                    ) {
                        Ok(now) => now,
                        Err(error) => {
                            if matches!(error, PlasticityRuntimeCallErrorV1::DeadlineExceeded) {
                                metrics.deadline_rejected.fetch_add(1, Ordering::Relaxed);
                            }
                            return (command.response, Err(error));
                        }
                    };
                    if command.response.is_closed() || cancellation.is_cancelled() {
                        metrics
                            .cancelled_before_start
                            .fetch_add(1, Ordering::Relaxed);
                        return (command.response, Err(PlasticityRuntimeCallErrorV1::Closed));
                    }
                    let PlasticityRuntimeStoresV1 {
                        artifacts,
                        ledger,
                        owner_evidence_resolver,
                        owner_evidence_policy,
                        verifier,
                        parameter_writer,
                        parameter_anchor_store,
                        ..
                    } = &mut *stores;
                    propose_agentd_plasticity_v1(
                        *command.request,
                        AgentdPlasticityOwnersV1 {
                            artifacts,
                            ledger,
                            owner_evidence_resolver: owner_evidence_resolver.as_ref(),
                            owner_evidence_policy,
                        },
                        verifier,
                        parameter_writer,
                        parameter_anchor_store,
                        now,
                    )
                    .map_err(PlasticityRuntimeCallErrorV1::Parameter)
                }
                Err(_) => Err(PlasticityRuntimeCallErrorV1::OwnerPoisoned),
            };
            (command.response, product)
        })
        .await;
        self.metrics.observe_service(service_started.elapsed());
        match result {
            Ok((response, product)) => {
                if product.is_ok() {
                    self.metrics.completed.fetch_add(1, Ordering::Relaxed);
                } else {
                    self.metrics.failed.fetch_add(1, Ordering::Relaxed);
                }
                let _ = response.send(product);
            }
            Err(_) => {
                self.metrics.unavailable.fetch_add(1, Ordering::Relaxed);
            }
        }
    }

    pub(super) async fn execute_topology(
        &self,
        command: TopologyCommandV1,
        ready: bool,
        state: Arc<AgentdState>,
        lifetime: RuntimeExecutionLifetimeV1,
    ) {
        self.metrics
            .observe_queue_wait(command.enqueued_at.elapsed());
        if command.response.is_closed() || lifetime.cancellation.is_cancelled() {
            self.metrics
                .cancelled_before_start
                .fetch_add(1, Ordering::Relaxed);
            let _ = command
                .response
                .send(Err(PlasticityRuntimeCallErrorV1::Closed));
            return;
        }
        if Instant::now() >= command.deadline {
            self.metrics
                .deadline_rejected
                .fetch_add(1, Ordering::Relaxed);
            let _ = command
                .response
                .send(Err(PlasticityRuntimeCallErrorV1::DeadlineExceeded));
            return;
        }
        if !ready {
            self.metrics.unavailable.fetch_add(1, Ordering::Relaxed);
            let _ = command
                .response
                .send(Err(PlasticityRuntimeCallErrorV1::Unavailable));
            return;
        }
        let service_started = Instant::now();
        let stores = Arc::clone(&self.stores);
        let metrics = Arc::clone(&self.metrics);
        let cancellation = lifetime.cancellation.clone();
        let service_clock = lifetime.service_clock.clone();
        let result = run_reserved_blocking(command._permits, lifetime, move || {
            // Work can wait in Tokio's blocking queue after dequeue. Recheck the
            // live generation, response and monotonic deadline at actual start.
            if command.response.is_closed() || cancellation.is_cancelled() {
                metrics
                    .cancelled_before_start
                    .fetch_add(1, Ordering::Relaxed);
                return (command.response, Err(PlasticityRuntimeCallErrorV1::Closed));
            }
            if Instant::now() >= command.deadline {
                metrics.deadline_rejected.fetch_add(1, Ordering::Relaxed);
                return (
                    command.response,
                    Err(PlasticityRuntimeCallErrorV1::DeadlineExceeded),
                );
            }
            let ready = match state.plasticity_admission_ready() {
                Ok(ready) => ready,
                Err(error) => {
                    return (
                        command.response,
                        Err(PlasticityRuntimeCallErrorV1::Lifecycle(error)),
                    );
                }
            };
            if !ready {
                metrics.unavailable.fetch_add(1, Ordering::Relaxed);
                return (
                    command.response,
                    Err(PlasticityRuntimeCallErrorV1::Unavailable),
                );
            }
            let product = match stores.lock() {
                Ok(mut stores) => {
                    // Lock waits do not retain admission authority. These
                    // checks return before any owner or registry mutation.
                    if command.response.is_closed() || cancellation.is_cancelled() {
                        metrics
                            .cancelled_before_start
                            .fetch_add(1, Ordering::Relaxed);
                        return (command.response, Err(PlasticityRuntimeCallErrorV1::Closed));
                    }
                    let ready = match state.plasticity_admission_ready() {
                        Ok(ready) => ready,
                        Err(error) => {
                            return (
                                command.response,
                                Err(PlasticityRuntimeCallErrorV1::Lifecycle(error)),
                            );
                        }
                    };
                    if !ready {
                        metrics.unavailable.fetch_add(1, Ordering::Relaxed);
                        return (
                            command.response,
                            Err(PlasticityRuntimeCallErrorV1::Unavailable),
                        );
                    }
                    // Generation refresh can itself perform I/O. Sample the
                    // owner's time afterwards and retain both original deadlines.
                    let now = match service_clock.admission_time(
                        command.now,
                        command.deadline_unix_seconds,
                        command.deadline,
                    ) {
                        Ok(now) => now,
                        Err(error) => {
                            if matches!(error, PlasticityRuntimeCallErrorV1::DeadlineExceeded) {
                                metrics.deadline_rejected.fetch_add(1, Ordering::Relaxed);
                            }
                            return (command.response, Err(error));
                        }
                    };
                    if command.response.is_closed() || cancellation.is_cancelled() {
                        metrics
                            .cancelled_before_start
                            .fetch_add(1, Ordering::Relaxed);
                        return (command.response, Err(PlasticityRuntimeCallErrorV1::Closed));
                    }
                    let PlasticityRuntimeStoresV1 {
                        artifacts,
                        ledger,
                        verifier,
                        topology_writer,
                        topology_anchor_store,
                        ..
                    } = &mut *stores;
                    propose_agentd_topology_plasticity_v1(
                        *command.request,
                        artifacts,
                        ledger,
                        verifier,
                        topology_writer,
                        topology_anchor_store,
                        now,
                    )
                    .map_err(PlasticityRuntimeCallErrorV1::Topology)
                }
                Err(_) => Err(PlasticityRuntimeCallErrorV1::OwnerPoisoned),
            };
            (command.response, product)
        })
        .await;
        self.metrics.observe_service(service_started.elapsed());
        match result {
            Ok((response, product)) => {
                if product.is_ok() {
                    self.metrics.completed.fetch_add(1, Ordering::Relaxed);
                } else {
                    self.metrics.failed.fetch_add(1, Ordering::Relaxed);
                }
                let _ = response.send(product);
            }
            Err(_) => {
                self.metrics.unavailable.fetch_add(1, Ordering::Relaxed);
            }
        }
    }
}
