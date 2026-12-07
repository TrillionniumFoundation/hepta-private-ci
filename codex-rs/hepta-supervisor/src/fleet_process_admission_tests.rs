//! Fixture-only clocks/keys qualify adapter wiring, not a production host oracle.
use super::*;
use crate::fleet_admission_profile::tests::fixture as profile_fixture;
use crate::fleet_process_test_fixtures as specs;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocationAck;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_contracts::SignedFinalUseRevocationAck;
use codex_hepta_contracts::authority_lease::AuthorityLease;
use codex_hepta_contracts::authority_lease::AuthorityLeaseFrontier;
use codex_hepta_contracts::authority_lease::AuthorityLeaseRegistry;
use codex_hepta_fleet::AllocationGrant;
use codex_hepta_fleet::CapacityObservationError;
use codex_hepta_fleet::FleetAuthorityPort;
use codex_hepta_fleet::FleetCapacityObserverV1;
use codex_hepta_fleet::FleetClockError;
use codex_hepta_fleet::FleetRevocationTrustV1;
use codex_hepta_fleet::ResourceVectorV1;
use codex_hepta_fleet::TrustedCapacityObservationV1;
use codex_hepta_fleet::binding_for_fleet_effect;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::os::unix::fs::PermissionsExt;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

#[derive(Debug)]
struct Clock(AtomicU64);
impl FleetClock for Clock {
    fn now_unix_ms(&self) -> Result<u64, FleetClockError> {
        Ok(self.0.load(Ordering::SeqCst))
    }
}
impl AuthorityClock for Clock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        Ok(self.0.load(Ordering::SeqCst))
    }
}
#[derive(Debug)]
struct Observer;
impl FleetCapacityObserverV1 for Observer {
    fn observe(&self, now: u64) -> Result<TrustedCapacityObservationV1, CapacityObservationError> {
        Ok(TrustedCapacityObservationV1 {
            schema_version: 1,
            observer_id: "fixture-observer".into(),
            host_id: "host-one".into(),
            failure_domain_id: "rack-one".into(),
            host_generation: 1,
            observed_at_ms: now,
            valid_until_ms: 10_000,
            memory_pressure_basis_points: 0,
            capacity: ResourceVectorV1::physical(1000, 1 << 20, 0),
        })
    }
}
fn private_directory(path: &Path) {
    std::fs::create_dir(path).expect("fixture directory");
    std::fs::set_permissions(path, std::fs::Permissions::from_mode(0o700))
        .expect("private directory");
}

struct Fixture {
    _directory: tempfile::TempDir,
    admission: FleetProcessAdmissionV2,
    profile: FleetProcessAdmissionProfileV2,
    clock: Arc<Clock>,
    spawn: SpawnSpec,
    adopt: AdoptSpec,
    matrix_spawn: MatrixSpawnSpec,
    matrix_adopt: MatrixAdoptSpec,
}
impl Fixture {
    fn new() -> Self {
        let directory = tempfile::tempdir().expect("fixture root");
        let root = directory
            .path()
            .canonicalize()
            .expect("physical fixture root");
        let state_root = root.join("state");
        private_directory(&state_root);
        let clock = Arc::new(Clock(AtomicU64::new(2_000)));
        let mut owner = DurableFleetOwner::create_supervisor_state_root(&state_root, clock.clone())
            .expect("actual fleet owner");
        owner
            .refresh_capacity("capacity", &Observer)
            .expect("capacity");
        let mut profile = profile_fixture();
        let base = profile.assignments[0].clone();
        let allocation = AllocationGrant {
            allocation_id: base.allocation_id.clone(),
            request_id: "fixture-request".into(),
            principal_id: base.agent_id.to_string(),
            host_id: base.host_id.clone(),
            failure_domain_id: "rack-one".into(),
            host_generation: 1,
            authority_epoch: 7,
            lease_generation: 1,
            expires_at_ms: 9_000,
            resources: ResourceVectorV1::physical(100, 1024, 0),
            semantic_digest: base.semantic_digest.clone(),
            revoked: false,
        };
        let issue_root = root.join("issue-authority");
        private_directory(&issue_root);
        let registry = AuthorityLeaseRegistry::open_state_dir_with_clock(
            &issue_root,
            "fixture-allocation-authority".into(),
            AuthorityLeaseFrontier::for_empty_epoch(7).expect("epoch"),
            clock.clone(),
        )
        .expect("actual fixture issue registry");
        registry
            .put_lease(
                AuthorityLease {
                    schema_version: 1,
                    lease_id: "fixture-issue".into(),
                    authority_epoch: 7,
                    revision: 1,
                    binding: FleetAuthorityPort::binding_for_durable_issue(&allocation)
                        .expect("actual v2 binding"),
                    issued_at_unix_ms: 1_000,
                    expires_at_unix_ms: 8_000,
                },
                0,
            )
            .expect("actual lease");
        owner
            .issue_with_authority(
                "issued",
                &FleetAuthorityPort::new(registry.verifier()),
                "fixture-issue",
                1,
                allocation.clone(),
            )
            .expect("actual guarded durable issue");
        let consumer_root = root.join("effect-authority");
        private_directory(&consumer_root);
        let issuer = SigningKey::from_bytes(&[41; 32]);
        let update = profile
            .revocation_snapshot
            .current_update
            .as_ref()
            .expect("signed update");
        // Deliberately a fixture constructor, never used by production open().
        let authority = FinalUseAuthority::open_state_dir_with_clock(
            &consumer_root,
            profile.trust.signer_id.clone(),
            issuer.verifying_key().to_bytes(),
            update.update.head.clone(),
            clock.clone(),
        )
        .expect("actual fixture final-use authority");
        let feed = profile.trust.feed().expect("pinned fixture feed");
        let receipt = feed
            .refresh_authority_from_feed(&authority, update, 2_000)
            .expect("real applied update");
        let ack = FinalUseRevocationAck::for_applied_update(
            profile.trust.node_id.clone(),
            update,
            &receipt,
            1_500,
        )
        .expect("real node receipt binding");
        let signature = SigningKey::from_bytes(&[43; 32])
            .sign(&ack.signing_bytes().expect("ack bytes"))
            .to_bytes()
            .to_vec();
        profile
            .revocation_snapshot
            .acknowledgements
            .push(SignedFinalUseRevocationAck { ack, signature });
        let trust = FleetRevocationTrustV1::new(
            feed,
            profile.trust.convergence().expect("node trust"),
            clock.clone(),
            500,
        )
        .expect("fixture trust");
        let mut spawn = specs::spawn();
        spawn.fleet_root = root.clone();
        let mut adopt = specs::adopt();
        adopt.registry_generation = spawn.generation;
        let mut matrix_spawn = specs::matrix_spawn();
        matrix_spawn.fleet_root = root.clone();
        let matrix_adopt = specs::matrix_adopt();
        profile.assignments.clear();
        for (index, (kind, digest)) in [
            (
                FleetEffectKindV1::AgentSpawn,
                fleet_spawn_spec_sha256(&spawn).expect("spawn"),
            ),
            (
                FleetEffectKindV1::AgentAdopt,
                fleet_adopt_spec_sha256(&adopt).expect("adopt"),
            ),
            (
                FleetEffectKindV1::MatrixSpawn,
                fleet_matrix_spawn_spec_sha256(&matrix_spawn).expect("matrix spawn"),
            ),
            (
                FleetEffectKindV1::MatrixAdopt,
                fleet_matrix_adopt_spec_sha256(&matrix_adopt).expect("matrix adopt"),
            ),
        ]
        .into_iter()
        .enumerate()
        {
            let request = FleetEffectRequestV1 {
                kind,
                node_id: profile.trust.node_id.clone(),
                agent_id: base.agent_id.to_string(),
                agent_generation: base.agent_generation,
                allocation_id: base.allocation_id.clone(),
                lease_generation: 1,
                host_id: base.host_id.clone(),
                host_generation: 1,
                semantic_digest: base.semantic_digest.clone(),
                effect_sha256: digest,
            };
            let grant = FinalUseGrant {
                schema_version: 1,
                signer_id: profile.trust.signer_id.clone(),
                authority_epoch: 7,
                grant_id: format!("actual-effect-{index}"),
                nonce: [index as u8 + 1; 32],
                binding: binding_for_fleet_effect(&allocation, &request)
                    .expect("actual physical binding"),
                not_before_unix_ms: 1_000,
                expires_at_unix_ms: 4_000,
            };
            let signature = issuer
                .sign(&grant.signing_bytes().expect("canonical effect grant"))
                .to_bytes()
                .to_vec();
            let mut assignment = base.clone();
            assignment.kind = kind;
            assignment.signed_final_use_grant = SignedFinalUseGrant { grant, signature };
            profile.assignments.push(assignment);
        }
        let configured = ConfiguredFleetAuthority {
            authority,
            revocation: trust,
            fleet_clock: clock.clone(),
            trust_sha256: profile.trust.digest().expect("fixed trust"),
        };
        let admission = FleetProcessAdmissionV2 {
            fleet_root: root.clone(),
            state_root,
            profile_path: Some(root.join("profile.json")),
            configured: Some(configured),
            clock: clock.clone(),
        };
        let fixture = Self {
            _directory: directory,
            admission,
            profile,
            clock,
            spawn,
            adopt,
            matrix_spawn,
            matrix_adopt,
        };
        fixture.publish();
        fixture
    }
    fn publish(&self) {
        let path = self.admission.profile_path.as_ref().expect("profile path");
        std::fs::write(
            path,
            serde_json::to_vec(&self.profile).expect("exact signed profile"),
        )
        .expect("publish fixture profile");
        std::fs::set_permissions(path, std::fs::Permissions::from_mode(0o600))
            .expect("private profile");
    }
}

#[test]
fn actual_signed_profile_admits_each_exact_physical_effect_once() {
    let fixture = Fixture::new();
    let calls = AtomicU64::new(0);
    let effect = || Ok(calls.fetch_add(1, Ordering::SeqCst));
    assert_eq!(
        fixture
            .admission
            .dispatch_spawn(&fixture.spawn, effect)
            .expect("actual spawn grant"),
        0
    );
    assert_eq!(
        fixture
            .admission
            .dispatch_adopt(&fixture.adopt, effect)
            .expect("actual adoption grant"),
        1
    );
    assert_eq!(
        fixture
            .admission
            .dispatch_matrix_spawn(&fixture.matrix_spawn, effect)
            .expect("actual matrix spawn grant"),
        2
    );
    assert_eq!(
        fixture
            .admission
            .dispatch_matrix_adopt(&fixture.matrix_adopt, effect)
            .expect("actual matrix adoption grant"),
        3
    );
    assert!(
        fixture
            .admission
            .dispatch_spawn(&fixture.spawn, effect)
            .is_err()
    );
    assert_eq!(
        calls.load(Ordering::SeqCst),
        4,
        "a claimed nonce cannot repeat a physical effect"
    );
}

#[test]
fn changed_actual_spec_and_missing_matrix_grant_cannot_use_another_authorization() {
    let mut fixture = Fixture::new();
    let calls = AtomicU64::new(0);
    let mut changed = fixture.spawn.clone();
    changed.command.args.push("--unapproved".into());
    assert!(
        fixture
            .admission
            .dispatch_spawn(&changed, || Ok(calls.fetch_add(1, Ordering::SeqCst)))
            .is_err()
    );
    fixture
        .profile
        .assignments
        .retain(|entry| entry.kind != FleetEffectKindV1::MatrixSpawn);
    fixture.publish();
    assert!(
        fixture
            .admission
            .dispatch_matrix_spawn(&fixture.matrix_spawn, || Ok(
                calls.fetch_add(1, Ordering::SeqCst)
            ))
            .is_err()
    );
    assert_eq!(calls.load(Ordering::SeqCst), 0);
}

#[test]
fn profile_refresh_cannot_replace_trust_or_extend_an_expired_effect() {
    for change in ["trust", "expiry", "missing"] {
        let mut fixture = Fixture::new();
        match change {
            "trust" => {
                fixture.profile.trust.clock_owner_id = "replacement-clock".into();
                fixture.publish();
            }
            "expiry" => {
                fixture.clock.0.store(4_000, Ordering::SeqCst);
            }
            "missing" => {
                std::fs::remove_file(fixture.admission.profile_path.as_ref().expect("path"))
                    .expect("fixture missing profile");
            }
            _ => unreachable!(),
        }
        let calls = AtomicU64::new(0);
        assert!(
            fixture
                .admission
                .dispatch_spawn(&fixture.spawn, || Ok(calls.fetch_add(1, Ordering::SeqCst)))
                .is_err(),
            "{change}"
        );
        assert_eq!(calls.load(Ordering::SeqCst), 0);
    }
}

#[test]
fn periodic_frontier_refresh_does_not_report_an_expired_receipt_as_fresh() {
    let fixture = Fixture::new();
    let mut owner = fixture.admission.open_owner().expect("strict owner");
    fixture
        .admission
        .refresh_frontier(&mut owner)
        .expect("fresh actual publication");
    let before = serde_json::to_vec(owner.state()).expect("complete accepted state");
    fixture.clock.0.store(5_000, Ordering::SeqCst);
    assert!(fixture.admission.refresh_frontier(&mut owner).is_err());
    assert_eq!(
        serde_json::to_vec(owner.state()).expect("complete state after rejection"),
        before
    );
}
