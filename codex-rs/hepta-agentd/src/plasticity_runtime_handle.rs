use super::*;

impl PlasticityRuntimeHandleV1 {
    /// The supplied timestamp belongs to signed evidence. A legacy call has one
    /// monotonic default budget and does not reinterpret that timestamp as now.
    pub async fn propose_parameter(
        &self,
        request: ParameterPlasticityProductRequestV1,
        now: u64,
    ) -> Result<ParameterPlasticityProductReceiptV1, PlasticityRuntimeCallErrorV1> {
        let (bytes, work) = estimate_parameter_request(&request)?;
        let control = RuntimeRequestControlV1::legacy(CancellationToken::new(), bytes, work)?;
        self.parameter_with_control(request, now, control).await
    }

    pub async fn propose_parameter_controlled(
        &self,
        request: ParameterPlasticityProductRequestV1,
        now: u64,
        deadline_unix_seconds: u64,
        cancellation: CancellationToken,
    ) -> Result<ParameterPlasticityProductReceiptV1, PlasticityRuntimeCallErrorV1> {
        let (bytes, work) = estimate_parameter_request(&request)?;
        let control =
            RuntimeRequestControlV1::absolute(deadline_unix_seconds, cancellation, bytes, work)?;
        self.parameter_with_control(request, now, control).await
    }

    async fn parameter_with_control(
        &self,
        request: ParameterPlasticityProductRequestV1,
        now: u64,
        control: RuntimeRequestControlV1,
    ) -> Result<ParameterPlasticityProductReceiptV1, PlasticityRuntimeCallErrorV1> {
        let (response, receive) = oneshot::channel();
        send_and_receive(
            &self.parameter_sender,
            ParameterRuntimeCommandV1::Product {
                request: Box::new(request),
                now,
                control: control.clone(),
                response,
            },
            receive,
            &control,
        )
        .await
    }

    pub async fn propose_topology(
        &self,
        request: TopologyPlasticityProductRequestV1,
        now: u64,
    ) -> Result<TopologyPlasticityProductReceiptV1, PlasticityRuntimeCallErrorV1> {
        let (bytes, work) = estimate_topology_request(&request)?;
        let control = RuntimeRequestControlV1::legacy(CancellationToken::new(), bytes, work)?;
        self.topology_with_control(request, now, control).await
    }

    pub async fn propose_topology_controlled(
        &self,
        request: TopologyPlasticityProductRequestV1,
        now: u64,
        deadline_unix_seconds: u64,
        cancellation: CancellationToken,
    ) -> Result<TopologyPlasticityProductReceiptV1, PlasticityRuntimeCallErrorV1> {
        let (bytes, work) = estimate_topology_request(&request)?;
        let control =
            RuntimeRequestControlV1::absolute(deadline_unix_seconds, cancellation, bytes, work)?;
        self.topology_with_control(request, now, control).await
    }

    async fn topology_with_control(
        &self,
        request: TopologyPlasticityProductRequestV1,
        now: u64,
        control: RuntimeRequestControlV1,
    ) -> Result<TopologyPlasticityProductReceiptV1, PlasticityRuntimeCallErrorV1> {
        let (response, receive) = oneshot::channel();
        send_and_receive(
            &self.topology_sender,
            TopologyRuntimeCommandV1::Product {
                request: Box::new(request),
                now,
                control: control.clone(),
                response,
            },
            receive,
            &control,
        )
        .await
    }

    pub async fn propose_self_iteration_parameter(
        &self,
        submission: SelfIterationParameterSubmissionV1,
        now: u64,
        cancellation: CancellationToken,
    ) -> Result<SelfIterationParameterReceiptV1, PlasticityRuntimeCallErrorV1> {
        let (base_bytes, base_work) = estimate_parameter_request(&submission.request)?;
        let gaps = submission.request.coverage.gaps.len();
        let control = RuntimeRequestControlV1::absolute(
            submission.deadline_unix_seconds,
            cancellation,
            base_bytes
                .checked_add(gaps.saturating_mul(/*rhs*/ 128))
                .ok_or(PlasticityRuntimeCallErrorV1::BudgetExceeded)?,
            base_work
                .checked_add(gaps)
                .ok_or(PlasticityRuntimeCallErrorV1::BudgetExceeded)?,
        )?;
        let (response, receive) = oneshot::channel();
        send_and_receive(
            &self.parameter_sender,
            ParameterRuntimeCommandV1::SelfIteration {
                submission: Box::new(submission),
                now,
                control: control.clone(),
                response,
            },
            receive,
            &control,
        )
        .await
    }

    pub async fn propose_self_iteration_topology(
        &self,
        submission: SelfIterationTopologySubmissionV1,
        now: u64,
        cancellation: CancellationToken,
    ) -> Result<SelfIterationTopologyReceiptV1, PlasticityRuntimeCallErrorV1> {
        let (bytes, work) = estimate_topology_request(&submission.request)?;
        let control = RuntimeRequestControlV1::absolute(
            submission.deadline_unix_seconds,
            cancellation,
            bytes,
            work,
        )?;
        let (response, receive) = oneshot::channel();
        send_and_receive(
            &self.topology_sender,
            TopologyRuntimeCommandV1::SelfIteration {
                submission: Box::new(submission),
                now,
                control: control.clone(),
                response,
            },
            receive,
            &control,
        )
        .await
    }

    #[must_use]
    pub fn metrics_snapshot(&self) -> PlasticityRuntimeMetricsSnapshotV1 {
        self.metrics.snapshot()
    }
}
