use std::collections::BTreeMap;
use std::fs::File;
use std::os::unix::fs::PermissionsExt;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use codex_hepta_authbus::IssuerSpec;
use codex_hepta_authbus::PolicyEffect;
use codex_hepta_authbus::PolicySpec;
use codex_hepta_authbus::QuotaReservation;
use codex_hepta_authbus::QuotaSpec;
use codex_hepta_authbus::ReservationRequest;
use codex_hepta_authbus::ReservationState;
use codex_hepta_authbus::TrustedTimeAttestationClaims;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Digest32;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use tokio::sync::Mutex;
use tokio::sync::mpsc;

use super::*;
use crate::AgentdAuthBusMaintenanceStatus;
use crate::AgentdConfig;
use crate::AgentdMethod;
use crate::AgentdPayload;
use crate::ReadinessSnapshot;

fn id(value: impl Into<String>) -> StableId {
    StableId::new(value).expect("valid test identity")
}

fn signed(
    key: &SigningKey,
    issuer: &str,
    wall_time_ms: u64,
    source_revision: u64,
) -> SignedTrustedTimeAttestation {
    let claims = TrustedTimeAttestationClaims {
        issuer_id: id(issuer),
        key_epoch: Generation::new(/*value*/ 1).expect("epoch"),
        wall_time_ms,
        source_revision,
        source_digest: Digest32::of_bytes(
            format!("agentd-maintenance:{wall_time_ms}:{source_revision}").as_bytes(),
        ),
    };
    SignedTrustedTimeAttestation {
        signature: key.sign(&claims.signing_bytes()).to_bytes(),
        claims,
    }
}

struct ChannelTimeSource {
    replies: Mutex<mpsc::Receiver<SignedTrustedTimeAttestation>>,
    started: AtomicUsize,
    active: Arc<AtomicUsize>,
}

struct ActiveRequest(Arc<AtomicUsize>);

impl Drop for ActiveRequest {
    fn drop(&mut self) {
        self.0.fetch_sub(1, Ordering::SeqCst);
    }
}

impl AgentdAuthBusTimeSource for ChannelTimeSource {
    fn attestation<'a>(
        &'a self,
        _identity: &'a AgentdIdentity,
    ) -> Pin<Box<dyn Future<Output = Result<SignedTrustedTimeAttestation, AgentdError>> + Send + 'a>>
    {
        Box::pin(async move {
            self.started.fetch_add(1, Ordering::SeqCst);
            self.active.fetch_add(1, Ordering::SeqCst);
            let _active = ActiveRequest(Arc::clone(&self.active));
            self.replies
                .lock()
                .await
                .recv()
                .await
                .ok_or_else(|| AgentdError::Protocol("test time source closed".to_owned()))
        })
    }
}

struct Running {
    cancellation: CancellationToken,
    join: Option<tokio::task::JoinHandle<Result<(), AgentdError>>>,
}

enum Completion {
    Cancel,
    RequiredFailure,
}

impl Running {
    async fn finish(mut self, completion: Completion) -> Result<(), AgentdError> {
        if matches!(completion, Completion::Cancel) {
            self.cancellation.cancel();
        }
        let outcome = timeout(Duration::from_secs(10), self.join.as_mut().unwrap())
            .await
            .expect("required host completes within the test bound")
            .expect("required host does not panic");
        self.join.take();
        outcome
    }
}

impl Drop for Running {
    fn drop(&mut self) {
        self.cancellation.cancel();
        if let Some(join) = &self.join {
            // Only this fixture's task host is aborted on assertion unwinding;
            // its JoinSet owns every child and cannot detach the worker.
            join.abort();
        }
    }
}

struct Fixture {
    state: Arc<AgentdState>,
    authority: Arc<AuthBusAuthorityHost>,
    registry: FleetRegistry,
    prepared: Option<AuthorityMaintenanceTask>,
    key: SigningKey,
    source: Arc<ChannelTimeSource>,
    replies: mpsc::Sender<SignedTrustedTimeAttestation>,
    metrics: Arc<AgentdAuthBusMaintenanceMetrics>,
    _writer: File,
    _root: tempfile::TempDir,
}

impl Fixture {
    async fn new() -> Self {
        let root = tempfile::tempdir().expect("private runtime fixture");
        let home = root.path().canonicalize().expect("canonical fixture");
        std::fs::set_permissions(&home, std::fs::Permissions::from_mode(0o700)).unwrap();
        let fleet = HeptaFleetRoot::parse(home.join("fleet")).unwrap();
        let registry = FleetRegistry::initialize(fleet.clone()).unwrap();
        let workspace = home.join("workspace");
        std::fs::create_dir(&workspace).unwrap();
        let agent = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").unwrap();
        let record = registry
            .register(
                AgentManifest::new(
                    agent.clone(),
                    WorkspaceBinding::new(&workspace, &fleet).unwrap(),
                    ResourceBudget::local_default(),
                )
                .unwrap(),
            )
            .unwrap();
        registry
            .compare_and_transition(
                &agent,
                /*expected_generation*/ 0,
                AgentLifecycle::Starting,
            )
            .unwrap();
        let config = AgentdConfig::load(
            fleet.as_path().to_path_buf(),
            agent,
            /*spawn_generation*/ 1,
            record.layout.home_root().to_path_buf(),
            record.layout.run_root().to_path_buf(),
            record.layout.home_root().to_path_buf(),
            workspace,
        )
        .expect("real identity and writer-lock composition");
        let (replies, receiver) = mpsc::channel(4);
        let source = Arc::new(ChannelTimeSource {
            replies: Mutex::new(receiver),
            started: AtomicUsize::new(0),
            active: Arc::new(AtomicUsize::new(0)),
        });
        let maintenance = AgentdAuthBusMaintenanceConfig::new(
            config.identity(),
            id("issuer:agentd-time"),
            Generation::new(/*value*/ 1).unwrap(),
            source.clone(),
            AuthorityMaintenanceConfig {
                sweep_limit: 1,
                terminal_compaction_limit: 1,
                terminal_compaction_before_ms: 1,
                active_reservation_warning: 1,
                expired_reservation_warning: 1,
                indeterminate_reservation_warning: 1,
            },
        )
        .unwrap()
        .with_interval(Duration::from_secs(5))
        .unwrap();
        let metrics = maintenance.metrics();
        let mut config = config.with_authbus_maintenance(maintenance).unwrap();
        let maintenance = config
            .take_authbus_maintenance()
            .expect("configuration is consumed once");
        assert!(config.take_authbus_maintenance().is_none());
        let (identity, registry, writer) = config.into_parts();
        let state =
            Arc::new(AgentdState::new(identity, registry.clone(), /*event_capacity*/ 16).unwrap());
        state.refresh_generation().unwrap();
        let authority = crate::authbus_trust::shared_authority(state.identity())
            .await
            .unwrap();
        let key = SigningKey::from_bytes(&[82; 32]);
        authority
            .enroll_issuer(
                IssuerPurpose::TrustedTime,
                IssuerSpec {
                    issuer_id: id("issuer:agentd-time"),
                    key_epoch: Generation::new(/*value*/ 1).unwrap(),
                    verifying_key: key.verifying_key(),
                },
            )
            .await
            .unwrap();
        let prepared = prepare(Arc::clone(&state), maintenance).await.unwrap();
        let cognitive =
            codex_hepta_cognitive_store::DurableCognitiveStore::open(&state.identity().layout)
                .await
                .unwrap();
        state.attach_cognitive_store(Arc::new(cognitive)).unwrap();
        state.mark_runtime_prerequisites_ready().unwrap();
        state.mark_app_server_ready().unwrap();
        registry
            .compare_and_transition(
                &state.identity().agent_id,
                /*expected_generation*/ 1,
                AgentLifecycle::Running,
            )
            .unwrap();
        state.refresh_generation().unwrap();
        Self {
            state,
            authority,
            registry,
            prepared: Some(prepared),
            key,
            source,
            replies,
            metrics,
            _writer: writer,
            _root: root,
        }
    }

    fn start(&mut self) -> Running {
        let cancellation = CancellationToken::new();
        let mut tasks = RuntimeTasks::new(cancellation.clone(), Duration::from_secs(3)).unwrap();
        self.prepared
            .take()
            .expect("one required service")
            .spawn(&mut tasks, cancellation.clone())
            .unwrap();
        assert_eq!(tasks.active_count(), 1);
        let join = tokio::spawn(async move {
            let result = tasks.run_until(std::future::pending()).await;
            assert_eq!(tasks.active_count(), 0, "all owned tasks are joined");
            result
        });
        Running {
            cancellation,
            join: Some(join),
        }
    }

    async fn send(&self, wall_time_ms: u64, revision: u64) {
        self.replies
            .send(signed(
                &self.key,
                "issuer:agentd-time",
                wall_time_ms,
                revision,
            ))
            .await
            .unwrap();
    }

    async fn status_after(&self, count: u64) -> AgentdAuthBusMaintenanceStatus {
        timeout(Duration::from_secs(10), async {
            loop {
                let status = self.metrics.snapshot().unwrap();
                if status.successful_ticks >= count && status.available {
                    return status;
                }
                assert_eq!(
                    status.failed_ticks, 0,
                    "worker failed before the expected observation"
                );
                tokio::time::sleep(Duration::from_millis(10)).await;
            }
        })
        .await
        .expect("real maintenance observation")
    }

    async fn readiness(&self) -> ReadinessSnapshot {
        let response = self
            .state
            .response(
                /*request_id*/ 1,
                /*spawn_generation*/ 1,
                AgentdMethod::Readiness,
            )
            .await
            .unwrap();
        let AgentdPayload::Readiness(readiness) = response.payload else {
            panic!("real readiness response");
        };
        readiness
    }

    async fn reservations(&self) -> Vec<QuotaReservation> {
        let time = self
            .authority
            .observe_trusted_time_attestation(&signed(
                &self.key,
                "issuer:agentd-time",
                /*wall_time_ms*/ 1_000,
                /*source_revision*/ 1,
            ))
            .await
            .unwrap();
        let policy = self
            .authority
            .create_policy(
                PolicySpec {
                    policy_id: id("policy:agentd-maintenance"),
                    principal: id("principal:agentd-maintenance"),
                    action: id("action:agentd-maintenance"),
                    scope_digest: Digest32::of_bytes(b"agentd-maintenance-scope"),
                    effect: PolicyEffect::Allow,
                    not_before_ms: 1,
                    expires_at_ms: 20_000,
                },
                time.clone(),
            )
            .await
            .unwrap();
        let decision = self
            .authority
            .authorize(
                &policy.principal,
                &policy.action,
                policy.scope_digest,
                policy.revision,
                time.clone(),
            )
            .await
            .unwrap();
        let quota = self
            .authority
            .create_quota(
                QuotaSpec {
                    quota_key: id("quota:agentd-maintenance"),
                    principal: policy.principal,
                    scope_digest: policy.scope_digest,
                    unit: id("unit:request"),
                    period_id: id("period:agentd-maintenance"),
                    limit: 3,
                },
                time.clone(),
            )
            .await
            .unwrap();
        let mut reservations = Vec::new();
        for index in 0..3 {
            let current = self
                .authority
                .quota_snapshot(&quota.quota_key)
                .await
                .unwrap();
            let mut reservation = self
                .authority
                .reserve(
                    &decision,
                    ReservationRequest {
                        quota_key: quota.quota_key.clone(),
                        operation_id: id(format!("operation:agentd-maintenance:{index}")),
                        amount: 1,
                        effect_digest: Digest32::of_bytes(
                            format!("agentd-effect:{index}").as_bytes(),
                        ),
                        expected_quota_revision: current.revision,
                        expires_at_ms: if index == 2 { 10_000 } else { 2_000 },
                    },
                    time.clone(),
                )
                .await
                .unwrap();
            if index == 2 {
                reservation = self
                    .authority
                    .mark_dispatch_attempted(
                        &reservation.reservation_id,
                        reservation.revision,
                        reservation.effect_digest,
                        time.clone(),
                    )
                    .await
                    .unwrap();
            }
            reservations.push(reservation);
        }
        reservations
    }
}

fn metric_values(text: &str) -> BTreeMap<&str, u64> {
    let mut types = BTreeMap::new();
    let mut values = BTreeMap::new();
    for line in text.lines() {
        let fields = line.split_whitespace().collect::<Vec<_>>();
        if fields.first() == Some(&"#") {
            assert_eq!(fields.len(), 4);
            assert_eq!(fields[1], "TYPE");
            assert!(matches!(fields[3], "counter" | "gauge"));
            assert!(types.insert(fields[2], fields[3]).is_none());
        } else {
            assert_eq!(fields.len(), 2);
            assert!(!fields[0].contains('{') && !fields[0].contains('}'));
            assert!(
                values
                    .insert(fields[0], fields[1].parse::<u64>().unwrap())
                    .is_none()
            );
        }
    }
    assert_eq!(types.len(), values.len());
    for name in values.keys() {
        assert_eq!(
            types[name],
            if name.ends_with("_total") {
                "counter"
            } else {
                "gauge"
            }
        );
    }
    assert!(values.len() <= 13);
    values
}

#[tokio::test]
async fn required_maintenance_publishes_real_readiness_metrics_and_drains_on_cancel() {
    let mut fixture = Fixture::new().await;
    let initial = fixture.readiness().await;
    assert!(initial.critical_stores_ready && initial.required_ports_ready);
    assert!(!initial.revocation_ready && !initial.admission_open);
    assert_eq!(
        fixture.metrics.snapshot().unwrap(),
        AgentdAuthBusMaintenanceStatus::default()
    );
    let empty_text = fixture.metrics.prometheus_text().unwrap();
    let empty = metric_values(&empty_text);
    assert_eq!(empty.len(), 4);
    assert_eq!(empty["authbus_maintenance_available"], 0);
    assert!(!empty.contains_key("authbus_checkpoint_generation"));
    fixture.send(/*wall_time_ms*/ 1_000, /*revision*/ 1).await;
    let running = fixture.start();
    let first = fixture.status_after(/*count*/ 1).await;
    let ready = fixture.readiness().await;
    assert!(ready.revocation_ready && ready.admission_open);
    let observation = first.latest.as_ref().unwrap();
    assert_eq!(
        observation.report.snapshot,
        fixture
            .authority
            .operational_snapshot(/*now_ms*/ 1_000)
            .await
            .unwrap()
    );
    let text = fixture.metrics.prometheus_text().unwrap();
    let metrics = metric_values(&text);
    assert_eq!(metrics["authbus_maintenance_ready"], 1);
    assert_eq!(metrics["authbus_maintenance_ticks_total"], 1);
    assert_eq!(
        metrics["authbus_checkpoint_generation"],
        observation.report.snapshot.checkpoint.generation
    );
    assert_eq!(metrics["authbus_maintenance_trusted_time_ms"], 1_000);
    assert!(!text.contains("issuer:agentd-time"));
    assert!(!text.contains(fixture.state.identity().agent_id.as_str()));
    fixture.state.mark_draining().unwrap();
    fixture.send(/*wall_time_ms*/ 2_000, /*revision*/ 2).await;
    let latest = fixture.status_after(/*count*/ 2).await;
    assert!(
        !fixture.readiness().await.admission_open,
        "maintenance cannot reopen a draining host"
    );
    running.finish(Completion::Cancel).await.unwrap();
    let stopped = fixture.metrics.snapshot().unwrap();
    assert!(!stopped.available);
    assert_eq!(stopped.latest, latest.latest);
    assert_eq!((stopped.successful_ticks, stopped.failed_ticks), (2, 0));
    let readiness = fixture.readiness().await;
    assert!(!readiness.revocation_ready && !readiness.admission_open);
    assert_eq!(fixture.source.active.load(Ordering::SeqCst), 0);
    let text = fixture.metrics.prometheus_text().unwrap();
    assert_eq!(metric_values(&text)["authbus_maintenance_ready"], 0);
}

#[tokio::test]
async fn foreign_registered_time_issuer_is_rejected_before_owner_mutation() {
    let mut fixture = Fixture::new().await;
    let foreign = SigningKey::from_bytes(&[83; 32]);
    fixture
        .authority
        .enroll_issuer(
            IssuerPurpose::TrustedTime,
            IssuerSpec {
                issuer_id: id("issuer:foreign-time"),
                key_epoch: Generation::new(/*value*/ 1).unwrap(),
                verifying_key: foreign.verifying_key(),
            },
        )
        .await
        .unwrap();
    let before = fixture
        .authority
        .operational_snapshot(/*now_ms*/ 1_000)
        .await
        .unwrap();
    fixture
        .replies
        .send(signed(
            &foreign,
            "issuer:foreign-time",
            /*wall_time_ms*/ 1_000,
            /*source_revision*/ 1,
        ))
        .await
        .unwrap();
    let running = fixture.start();
    let error = running
        .finish(Completion::RequiredFailure)
        .await
        .expect_err("configured issuer route is enforced");
    assert!(error.to_string().contains("configured issuer route"));
    assert_eq!(
        fixture
            .authority
            .operational_snapshot(/*now_ms*/ 1_000)
            .await
            .unwrap(),
        before
    );
    let status = fixture.metrics.snapshot().unwrap();
    assert_eq!(
        (
            status.available,
            status.successful_ticks,
            status.failed_ticks
        ),
        (false, 0, 1)
    );
    assert!(status.latest.is_none());
    assert!(!fixture.readiness().await.admission_open);
}

#[tokio::test]
async fn repeated_time_receipt_stops_required_service_without_refreshing_telemetry() {
    let mut fixture = Fixture::new().await;
    fixture.send(/*wall_time_ms*/ 1_000, /*revision*/ 1).await;
    let running = fixture.start();
    let first = fixture.status_after(/*count*/ 1).await;
    let before = fixture
        .authority
        .operational_snapshot(/*now_ms*/ 1_000)
        .await
        .unwrap();
    fixture.send(/*wall_time_ms*/ 1_000, /*revision*/ 1).await;
    let error = running
        .finish(Completion::RequiredFailure)
        .await
        .expect_err("replayed receipt is not a fresh tick");
    assert!(error.to_string().contains("fresh monotone"));
    assert_eq!(
        fixture
            .authority
            .operational_snapshot(/*now_ms*/ 1_000)
            .await
            .unwrap(),
        before
    );
    let status = fixture.metrics.snapshot().unwrap();
    assert_eq!(
        (
            status.available,
            status.successful_ticks,
            status.failed_ticks
        ),
        (false, 1, 1)
    );
    assert_eq!(status.latest, first.latest);
    let ready = fixture.readiness().await;
    assert!(!ready.revocation_ready && !ready.admission_open);
}

#[tokio::test]
async fn current_time_issuer_revocation_stops_the_next_signed_maintenance_tick() {
    let mut fixture = Fixture::new().await;
    fixture.send(/*wall_time_ms*/ 1_000, /*revision*/ 1).await;
    let running = fixture.start();
    let first = fixture.status_after(/*count*/ 1).await;
    fixture
        .authority
        .revoke_issuer(
            IssuerPurpose::TrustedTime,
            &id("issuer:agentd-time"),
            Generation::new(/*value*/ 1).unwrap(),
            /*expected_revision*/ 1,
        )
        .await
        .unwrap();
    let before = fixture
        .authority
        .operational_snapshot(/*now_ms*/ 2_000)
        .await
        .unwrap();
    fixture.send(/*wall_time_ms*/ 2_000, /*revision*/ 2).await;
    running
        .finish(Completion::RequiredFailure)
        .await
        .expect_err("each tick re-verifies the durable issuer");
    assert_eq!(
        fixture
            .authority
            .operational_snapshot(/*now_ms*/ 2_000)
            .await
            .unwrap(),
        before
    );
    let status = fixture.metrics.snapshot().unwrap();
    assert_eq!(
        (
            status.available,
            status.successful_ticks,
            status.failed_ticks
        ),
        (false, 1, 1)
    );
    assert_eq!(status.latest, first.latest);
    assert!(!fixture.readiness().await.admission_open);
}

#[tokio::test]
async fn cancellation_drops_pending_time_request_without_a_sample_or_detached_work() {
    let mut fixture = Fixture::new().await;
    let before = fixture
        .authority
        .operational_snapshot(/*now_ms*/ 1_000)
        .await
        .unwrap();
    let running = fixture.start();
    timeout(Duration::from_secs(10), async {
        while fixture.source.active.load(Ordering::SeqCst) != 1 {
            tokio::task::yield_now().await;
        }
    })
    .await
    .expect("time request reached its actual pending receive");
    running.finish(Completion::Cancel).await.unwrap();
    assert_eq!(fixture.source.active.load(Ordering::SeqCst), 0);
    assert_eq!(fixture.source.started.load(Ordering::SeqCst), 1);
    assert!(
        fixture.source.replies.try_lock().is_ok(),
        "pending request released its guard"
    );
    assert_eq!(
        fixture.metrics.snapshot().unwrap(),
        AgentdAuthBusMaintenanceStatus::default()
    );
    assert_eq!(
        fixture
            .authority
            .operational_snapshot(/*now_ms*/ 1_000)
            .await
            .unwrap(),
        before
    );
    let readiness = fixture.readiness().await;
    assert!(!readiness.revocation_ready && !readiness.admission_open);
}

#[tokio::test]
async fn bounded_backlog_gates_admission_without_reclassifying_live_dispatch() {
    let mut fixture = Fixture::new().await;
    let reservations = fixture.reservations().await;
    let live = &reservations[2];
    fixture.send(/*wall_time_ms*/ 3_000, /*revision*/ 2).await;
    let running = fixture.start();
    let first = fixture.status_after(/*count*/ 1).await;
    let report = &first.latest.as_ref().unwrap().report;
    assert_eq!(
        (
            report.sweep.scanned,
            report.sweep.expired,
            report.sweep.remaining
        ),
        (1, 1, true)
    );
    assert_eq!(report.snapshot.expired_active_reservations, 1);
    assert!(!fixture.readiness().await.admission_open);
    assert_eq!(
        fixture
            .authority
            .reservation(&live.reservation_id)
            .await
            .unwrap(),
        *live
    );
    let text = fixture.metrics.prometheus_text().unwrap();
    let metrics = metric_values(&text);
    assert_eq!(metrics["authbus_expired_active_reservations"], 1);
    assert_eq!(metrics["authbus_oldest_expired_reservation_age_ms"], 1_000);
    assert_eq!(metrics["authbus_maintenance_ready"], 0);
    fixture.send(/*wall_time_ms*/ 4_000, /*revision*/ 3).await;
    let second = fixture.status_after(/*count*/ 2).await;
    let report = &second.latest.as_ref().unwrap().report;
    assert_eq!(
        (
            report.sweep.scanned,
            report.sweep.expired,
            report.sweep.remaining
        ),
        (1, 1, false)
    );
    assert_eq!(report.snapshot.expired_active_reservations, 0);
    assert!(fixture.readiness().await.admission_open);
    assert_eq!(
        fixture
            .authority
            .reservation(&live.reservation_id)
            .await
            .unwrap(),
        *live
    );
    assert_eq!(live.state, ReservationState::DispatchAttempted);
    let quota = fixture
        .authority
        .quota_snapshot(&live.quota_key)
        .await
        .unwrap();
    assert_eq!(
        (quota.limit, quota.available, quota.reserved, quota.consumed),
        (3, 2, 1, 0)
    );
    running.finish(Completion::Cancel).await.unwrap();
}

#[tokio::test]
async fn generation_change_during_time_request_fences_before_durable_mutation() {
    let mut fixture = Fixture::new().await;
    let before = fixture
        .authority
        .operational_snapshot(/*now_ms*/ 1_000)
        .await
        .unwrap();
    let running = fixture.start();
    timeout(Duration::from_secs(10), async {
        while fixture.source.active.load(Ordering::SeqCst) != 1 {
            tokio::task::yield_now().await;
        }
    })
    .await
    .unwrap();
    fixture
        .registry
        .compare_and_transition(
            &fixture.state.identity().agent_id,
            /*expected_generation*/ 2,
            AgentLifecycle::Draining,
        )
        .unwrap();
    fixture
        .registry
        .compare_and_transition(
            &fixture.state.identity().agent_id,
            /*expected_generation*/ 3,
            AgentLifecycle::Stopped,
        )
        .unwrap();
    fixture.send(/*wall_time_ms*/ 1_000, /*revision*/ 1).await;
    assert!(matches!(
        running.finish(Completion::RequiredFailure).await,
        Err(AgentdError::GenerationFenced(_))
    ));
    assert_eq!(
        fixture
            .authority
            .operational_snapshot(/*now_ms*/ 1_000)
            .await
            .unwrap(),
        before
    );
    let status = fixture.metrics.snapshot().unwrap();
    assert_eq!(
        (
            status.available,
            status.successful_ticks,
            status.failed_ticks
        ),
        (false, 0, 1)
    );
    assert!(status.latest.is_none());
    assert!(matches!(
        fixture
            .state
            .response(
                /*request_id*/ 1,
                /*spawn_generation*/ 1,
                AgentdMethod::Readiness
            )
            .await,
        Err(AgentdError::GenerationFenced(_))
    ));
}

#[tokio::test]
async fn restarted_required_service_rejects_the_last_durable_receipt_before_readiness() {
    let mut fixture = Fixture::new().await;
    let reservations = fixture.reservations().await;
    fixture.send(/*wall_time_ms*/ 1_500, /*revision*/ 2).await;
    let first_running = fixture.start();
    let first = fixture.status_after(/*count*/ 1).await;
    assert!(fixture.readiness().await.admission_open);
    first_running.finish(Completion::Cancel).await.unwrap();
    assert_eq!(fixture.source.active.load(Ordering::SeqCst), 0);
    let previous_identity = fixture.state.identity().clone();
    let previous_metrics = Arc::clone(&fixture.metrics);
    let stopped = previous_metrics.snapshot().unwrap();
    assert_eq!(
        (
            stopped.available,
            stopped.successful_ticks,
            stopped.failed_ticks
        ),
        (false, 1, 0)
    );
    assert_eq!(stopped.latest, first.latest);
    let before = fixture
        .authority
        .operational_snapshot(/*now_ms*/ 1_500)
        .await
        .unwrap();
    let quota = fixture
        .authority
        .quota_snapshot(&id("quota:agentd-maintenance"))
        .await
        .unwrap();

    let previous_readiness = fixture.readiness().await;
    assert!(!previous_readiness.revocation_ready && !previous_readiness.admission_open);
    let previous_state = Arc::downgrade(&fixture.state);
    let previous_prompt_owner = Arc::downgrade(&fixture.state.prompt_pipeline);
    let previous_prompt_runtime = Arc::downgrade(&fixture.state.prompt_pipeline.runtime_owner());
    // The joined service no longer owns the state. Release its prompt-registry,
    // prompt-runtime and attached cognitive owners before reopening these exact
    // durable directories; the detached metrics remain observable.
    drop(fixture.state);
    assert!(
        previous_state.upgrade().is_none(),
        "previous state fully released"
    );
    assert!(
        previous_prompt_owner.upgrade().is_none(),
        "previous prompt registry owner released"
    );
    assert!(
        previous_prompt_runtime.upgrade().is_none(),
        "previous prompt runtime owner released"
    );

    // Restart the actual required service with a new AgentdState, new metrics,
    // and a new RuntimeTasks host. The durable authority owner is retained.
    // The companion AuthBus test closes and reopens the owner itself.
    let state = Arc::new(
        AgentdState::new(
            previous_identity,
            fixture.registry.clone(),
            /*event_capacity*/ 16,
        )
        .unwrap(),
    );
    state.refresh_generation().unwrap();
    let maintenance = AgentdAuthBusMaintenanceConfig::new(
        state.identity(),
        id("issuer:agentd-time"),
        Generation::new(/*value*/ 1).unwrap(),
        fixture.source.clone(),
        AuthorityMaintenanceConfig {
            sweep_limit: 1,
            terminal_compaction_limit: 1,
            terminal_compaction_before_ms: 1,
            active_reservation_warning: 1,
            expired_reservation_warning: 1,
            indeterminate_reservation_warning: 1,
        },
    )
    .unwrap()
    .with_interval(Duration::from_secs(5))
    .unwrap();
    let metrics = maintenance.metrics();
    let prepared = prepare(Arc::clone(&state), maintenance).await.unwrap();
    let cognitive =
        codex_hepta_cognitive_store::DurableCognitiveStore::open(&state.identity().layout)
            .await
            .unwrap();
    state.attach_cognitive_store(Arc::new(cognitive)).unwrap();
    state.mark_runtime_prerequisites_ready().unwrap();
    state.mark_app_server_ready().unwrap();
    state.refresh_generation().unwrap();
    fixture.state = state;
    fixture.metrics = metrics;
    fixture.prepared = Some(prepared);
    assert_eq!(
        fixture.metrics.snapshot().unwrap(),
        AgentdAuthBusMaintenanceStatus::default()
    );
    let readiness = fixture.readiness().await;
    assert!(readiness.critical_stores_ready && readiness.required_ports_ready);
    assert!(!readiness.revocation_ready && !readiness.admission_open);
    let prior_requests = fixture.source.started.load(Ordering::SeqCst);
    fixture.send(/*wall_time_ms*/ 1_500, /*revision*/ 2).await;
    let restarted = fixture.start();
    let error = restarted
        .finish(Completion::RequiredFailure)
        .await
        .expect_err("the restarted first tick must advance durable trusted time");
    assert!(error.to_string().contains("fresh monotone durable time"));
    assert_eq!(
        fixture.source.started.load(Ordering::SeqCst),
        prior_requests + 1
    );
    assert_eq!(fixture.source.active.load(Ordering::SeqCst), 0);
    assert_eq!(
        fixture
            .authority
            .operational_snapshot(/*now_ms*/ 1_500)
            .await
            .unwrap(),
        before
    );
    assert_eq!(
        fixture
            .authority
            .quota_snapshot(&quota.quota_key)
            .await
            .unwrap(),
        quota
    );
    for reservation in reservations {
        assert_eq!(
            fixture
                .authority
                .reservation(&reservation.reservation_id)
                .await
                .unwrap(),
            reservation
        );
    }
    let failed = fixture.metrics.snapshot().unwrap();
    assert_eq!(
        (
            failed.available,
            failed.successful_ticks,
            failed.failed_ticks
        ),
        (false, 0, 1)
    );
    assert!(failed.latest.is_none());
    let ready = fixture.readiness().await;
    assert!(!ready.revocation_ready && !ready.admission_open);
    let text = fixture.metrics.prometheus_text().unwrap();
    let values = metric_values(&text);
    assert_eq!(values["authbus_maintenance_available"], 0);
    assert_eq!(values["authbus_maintenance_ready"], 0);
    assert!(!values.contains_key("authbus_maintenance_trusted_time_ms"));
    assert_eq!(previous_metrics.snapshot().unwrap(), stopped);
    assert!(
        previous_state.upgrade().is_none(),
        "restarting does not resurrect the old state"
    );
    assert!(previous_prompt_owner.upgrade().is_none());
    assert!(previous_prompt_runtime.upgrade().is_none());
}
