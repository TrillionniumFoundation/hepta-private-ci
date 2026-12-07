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

