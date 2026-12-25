//! Actual signed ingress exercises blocking-provider admission and late refusal.
use super::*;
use pretty_assertions::assert_eq;
use std::sync::mpsc;
use std::time::Instant;
use tokio::sync::mpsc::UnboundedSender;

struct HeldProvider {
    entered: UnboundedSender<Instant>,
    release: Mutex<mpsc::Receiver<()>>,
}
impl AgentdIntelligenceInvocationProviderV1 for HeldProvider {
    fn build(
        &self,
        _: &AgentdIdentity,
        _: &AgentdAuthenticatedObjectiveHandoffV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        panic!("the host must pass the original deadline");
    }
    fn build_before(
        &self,
        _: &AgentdIdentity,
        _: &AgentdAuthenticatedObjectiveHandoffV1<'_>,
        deadline: Instant,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        self.entered.send(deadline).unwrap();
        // Dropping the test sender also releases the worker after test failure.
        let _ = self.release.lock().unwrap().recv();
        Err(AgentdError::Invalid(STOP_BEFORE_OTHER_OWNERS.to_string()))
    }
}

fn install(fixture: &Fixture, provider: Arc<dyn AgentdIntelligenceInvocationProviderV1>) {
    let runner = AgentdIntelligenceProductRunnerV1::new(
        fixture
            .state
            .identity()
            .home_root
            .join("unconfigured-authority.json"),
        IntelligenceAuthorityVerifierV1 {
            signer_id: "unconfigured.owner".to_string(),
            verifying_key: fixture.key.verifying_key().to_bytes(),
        },
    )
    .unwrap();
    assert!(
        fixture
            .state
            .intelligence_product
            .set(Arc::new(runner))
            .is_ok()
    );
    assert!(fixture.state.intelligence_invocation.set(provider).is_ok());
}

fn input_owner(fixture: &Fixture) -> Arc<AgentdObjectiveInputOwnerV1> {
    Arc::new(
        AgentdObjectiveInputOwnerV1::new(
            fixture.state.identity().agent_id.clone(),
            1,
            ObjectiveInputCapacityV1 {
                maximum_records: 8,
                maximum_objective_bytes: 1_048_576,
            },
        )
        .unwrap(),
    )
}

fn assert_rejected(error: AgentdError, source: AgentdError) {
    let AgentdError::Protocol(message) = error else {
        panic!("unexpected error: {error}");
    };
    assert_eq!(
        message,
        format!("agentd rejected request (request_rejected): {source}")
    );
}

#[tokio::test]
async fn blocking_build_times_out_without_releasing_its_real_worker_slot() {
    let fixture = Fixture::with_profile(ServingProfile::Development).await;
    let (entered, mut arrivals) = tokio::sync::mpsc::unbounded_channel();
    let (release, receiver) = mpsc::channel();
    install(
        &fixture,
        Arc::new(HeldProvider {
            entered,
            release: Mutex::new(receiver),
        }),
    );
    let (client, cancellation, server) = attach(&fixture, input_owner(&fixture)).await;
    let mut requests = Vec::new();
    for sequence in 1..=4 {
        let mut signed = request(&fixture, sequence, &["read"]);
        signed.expires_at_ms = now_ms().unwrap() + 2_000;
        sign_request(&fixture, &mut signed);
        let identity = fixture.state.identity();
        let client = crate::AgentdClient::new(
            identity.control_socket.clone(),
            identity.agent_id.clone(),
            1,
        )
        .unwrap();
        requests.push(tokio::spawn(
            async move { client.objective_start(signed).await },
        ));
        let cutoff = tokio::time::timeout(Duration::from_secs(3), arrivals.recv())
            .await
            .unwrap()
            .unwrap();
        assert!(cutoff <= Instant::now() + Duration::from_secs(2));
    }
    for pending in requests {
        let error = tokio::time::timeout(Duration::from_secs(4), pending)
            .await
            .unwrap()
            .unwrap()
            .unwrap_err();
        assert_rejected(
            error,
            AgentdError::Protocol("canonical intelligence invocation failed: TimedOut".to_string()),
        );
    }
    // Four abandoned builds still hold all four original runner permits.
    let error = client
        .objective_start(request(&fixture, 5, &["read"]))
        .await
        .unwrap_err();
    assert_rejected(
        error,
        AgentdError::Protocol("canonical intelligence invocation failed: Busy".to_string()),
    );
    assert!(arrivals.try_recv().is_err());
    for _ in 0..4 {
        release.send(()).unwrap();
    }
    drop(release);
    assert_eq!(
        fixture
            .state
            .run_state_snapshot("run.capture.1")
            .unwrap()
            .active_run_count,
        0
    );
    cancellation.cancel();
    server.await.unwrap().unwrap();
}

struct DelayedReturn {
    inner: ReturningInvocationProvider,
    entered: UnboundedSender<()>,
    release: Mutex<mpsc::Receiver<()>>,
    total_micros: u64,
}
impl AgentdIntelligenceInvocationProviderV1 for DelayedReturn {
    fn build(
        &self,
        identity: &AgentdIdentity,
        objective: &AgentdAuthenticatedObjectiveHandoffV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        let mut invocation = self.inner.build(identity, objective)?;
        self.entered.send(()).unwrap();
        let _ = self.release.lock().unwrap().recv();
        invocation.request.budget = codex_hepta_intelligence::CanonicalBudgetV1 {
            total_micros: self.total_micros,
            objective_micros: self.total_micros / 7,
            utility_micros: self.total_micros / 7,
            neural_micros: self.total_micros / 7,
            prompt_micros: self.total_micros / 7,
            intuition_micros: self.total_micros / 7,
            context_micros: self.total_micros / 7,
            evaluation_micros: self.total_micros / 7,
        };
        Ok(invocation)
    }
}

#[tokio::test]
async fn completed_build_cannot_renew_total_budget_or_skip_current_trust() {
    for revoke in [false, true] {
        let fixture = Fixture::with_profile(ServingProfile::Development).await;
        let (invocation, owners) =
            crate::intelligence_product::objective_handoff_invocation_fixture();
        let (entered, mut arrivals) = tokio::sync::mpsc::unbounded_channel();
        let (release, receiver) = mpsc::channel();
        install(
            &fixture,
            Arc::new(DelayedReturn {
                inner: ReturningInvocationProvider {
                    pending: Mutex::new(VecDeque::from([(
                        ReturnedObjectiveInputs::Exact,
                        invocation,
                        owners,
                    )])),
                    returned: Mutex::new(Vec::new()),
                },
                entered,
                release: Mutex::new(receiver),
                total_micros: if revoke { 70_000_000 } else { 7_000 },
            }),
        );
        let (client, cancellation, server) = attach(&fixture, input_owner(&fixture)).await;
        let signed = request(&fixture, 1, &["read"]);
        let pending = tokio::spawn(async move { client.objective_start(signed).await });
        tokio::time::timeout(Duration::from_secs(3), arrivals.recv())
            .await
            .unwrap()
            .unwrap();
        if revoke {
            fixture.trust(/*revoked*/ true);
        } else {
            tokio::time::sleep(Duration::from_millis(20)).await;
        }
        release.send(()).unwrap();
        let error = pending.await.unwrap().unwrap_err();
        let expected = if revoke {
            AgentdError::Invalid(
                "durable run-start authentication is not current: Revoked".to_string(),
            )
        } else {
            AgentdError::Protocol("canonical intelligence invocation failed: TimedOut".to_string())
        };
        assert_rejected(error, expected);
        assert_eq!(
            fixture
                .state
                .run_state_snapshot("run.capture.1")
                .unwrap()
                .active_run_count,
            0
        );
        cancellation.cancel();
        server.await.unwrap().unwrap();
    }
}
