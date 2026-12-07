use super::*;
use crate::FleetEffectKindV1;
use crate::FleetEffectRequestV1;
use crate::FleetFinalUseError;
use crate::binding_for_fleet_effect;
use crate::dispatch_final_use_with_revocation;
use crate::revocation_snapshot::tests::Fixture;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_contracts::authority_lease::AuthorityLease;
use codex_hepta_contracts::authority_lease::AuthorityLeaseFrontier;
use codex_hepta_contracts::authority_lease::AuthorityLeaseRegistry;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::time::Duration;

thread_local! {
    static BEFORE_CLAIM: std::cell::RefCell<Option<Box<dyn FnOnce()>>> = const { std::cell::RefCell::new(None) };
    static AFTER_OWNER_RELOAD: std::cell::RefCell<Option<Box<dyn FnOnce()>>> = const { std::cell::RefCell::new(None) };
}

pub(super) fn before_claim() {
    let action = BEFORE_CLAIM.with(|requested| requested.borrow_mut().take());
    if let Some(action) = action {
        action();
    }
}

pub(super) fn after_owner_reload() {
    let action = AFTER_OWNER_RELOAD.with(|requested| requested.borrow_mut().take());
    if let Some(action) = action {
        action();
    }
}

struct EffectFixture {
    _directory: tempfile::TempDir,
    trust: Fixture,
    owner: DurableFleetOwner,
    authority: FinalUseAuthority,
    signed: SignedFinalUseGrant,
    request: FleetEffectRequestV1,
}

impl EffectFixture {
    fn new(epoch: u64, revoked: &[&str]) -> Self {
        Self::configured(epoch, revoked, true)
    }

    fn configured(epoch: u64, revoked: &[&str], install_frontier: bool) -> Self {
        let trust = Fixture::new();
        let directory = tempfile::tempdir().expect("private fixture root");
        let root = index_tests::state_root(&directory);
        let mut owner = DurableFleetOwner::create_supervisor_state_root(&root, trust.clock.clone())
            .expect("create fleet");
        owner
            .refresh_capacity("capacity", &index_tests::FixedObserver)
            .expect("real capacity");
        let allocation = index_tests::grant();
        let issue_root = directory.path().join("issue-authority");
        crate::registry::create_private_directory(&issue_root).expect("private fixture issuer");
        let registry = AuthorityLeaseRegistry::open_state_dir_with_clock(
            &issue_root,
            "fixture-allocation-authority".into(),
            AuthorityLeaseFrontier::for_empty_epoch(7).expect("initial allocation epoch"),
            trust.clock.clone(),
        )
        .expect("fixture generic authority");
        registry
            .put_lease(
                AuthorityLease {
                    schema_version: 1,
                    lease_id: "fixture-allocation-lease".into(),
                    authority_epoch: 7,
                    revision: 1,
                    binding: FleetAuthorityPort::binding_for_durable_issue(&allocation)
                        .expect("actual v2 allocation binding"),
                    issued_at_unix_ms: 1_000,
                    expires_at_unix_ms: 8_000,
                },
                0,
            )
            .expect("real authority lease");
        let port = FleetAuthorityPort::new(registry.verifier());
        owner
            .issue_with_authority(
                "allocation",
                &port,
                "fixture-allocation-lease",
                1,
                allocation.clone(),
            )
            .expect("durable allocation under live issue guard");
        let mut snapshot = trust.snapshot(epoch, 1, revoked, 1_000, 5_000);
        trust.acknowledge(&mut snapshot, 1_500);
        if install_frontier {
            owner
                .persist_revocation_snapshot("frontier", snapshot.clone(), &trust.trust)
                .expect("signed durable frontier");
        }
        let issuer = SigningKey::from_bytes(&[41; 32]);
        let authority_root = directory.path().join("final-use-authority");
        crate::registry::create_private_directory(&authority_root)
            .expect("private fixture consumer");
        let authority = FinalUseAuthority::open_state_dir_with_clock(
            &authority_root,
            "fixture-effect-issuer".into(),
            issuer.verifying_key().to_bytes(),
            snapshot.current_update.expect("snapshot head").update.head,
            trust.clock.clone(),
        )
        .expect("actual fixture final-use authority");
        let request = FleetEffectRequestV1 {
            kind: FleetEffectKindV1::AgentSpawn,
            node_id: "fixture-node".into(),
            agent_id: allocation.principal_id.clone(),
            agent_generation: 1,
            allocation_id: allocation.allocation_id.clone(),
            lease_generation: allocation.lease_generation,
            host_id: allocation.host_id.clone(),
            host_generation: allocation.host_generation,
            semantic_digest: allocation.semantic_digest.clone(),
            effect_sha256: Sha256::digest(b"actual physical fixture spawn spec").into(),
        };
        let grant = FinalUseGrant {
            schema_version: 1,
            signer_id: "fixture-effect-issuer".into(),
            authority_epoch: 7,
            grant_id: "signed-effect-one".into(),
            nonce: [45; 32],
            binding: binding_for_fleet_effect(&allocation, &request)
                .expect("exact physical binding"),
            not_before_unix_ms: 1_000,
            expires_at_unix_ms: 4_000,
        };
        let signature = issuer
            .sign(
                &grant
                    .signing_bytes()
                    .expect("independent signed effect proposal"),
            )
            .to_bytes()
            .to_vec();
        Self {
            _directory: directory,
            trust,
            owner,
            authority,
            signed: SignedFinalUseGrant { grant, signature },
            request,
        }
    }
}

#[test]
fn missing_durable_frontier_denies_the_actual_effect_entry() {
    let mut fixture = EffectFixture::configured(7, &[], false);
    let calls = AtomicU64::new(0);
    assert!(matches!(
        dispatch_final_use_with_revocation(
            &mut fixture.owner,
            &fixture.authority,
            &fixture.trust.trust,
            &fixture.signed,
            &fixture.request,
            |_| calls.fetch_add(1, Ordering::SeqCst)
        ),
        Err(FleetFinalUseError::RevocationSnapshotMissing)
    ));
    assert_eq!(calls.load(Ordering::SeqCst), 0);
}

#[test]
fn signed_effect_cannot_be_reused_for_a_changed_process_spec() {
    for change in [
        "kind",
        "matrix-spawn",
        "matrix-adopt",
        "generation",
        "payload",
    ] {
        let mut fixture = EffectFixture::new(7, &[]);
        match change {
            "kind" => fixture.request.kind = FleetEffectKindV1::AgentAdopt,
            "matrix-spawn" => fixture.request.kind = FleetEffectKindV1::MatrixSpawn,
            "matrix-adopt" => fixture.request.kind = FleetEffectKindV1::MatrixAdopt,
            "generation" => fixture.request.agent_generation += 1,
            "payload" => {
                fixture.request.effect_sha256 =
                    Sha256::digest(b"different executable or physical paths").into()
            }
            _ => unreachable!(),
        }
        let calls = AtomicU64::new(0);
        assert!(
            dispatch_final_use_with_revocation(
                &mut fixture.owner,
                &fixture.authority,
                &fixture.trust.trust,
                &fixture.signed,
                &fixture.request,
                |_| calls.fetch_add(1, Ordering::SeqCst)
            )
            .is_err(),
            "{change}"
        );
        assert_eq!(calls.load(Ordering::SeqCst), 0);
    }
}

#[test]
fn protected_time_is_sampled_again_after_owner_recovery_before_the_effect() {
    let mut fixture = EffectFixture::new(7, &[]);
    let clock = fixture.trust.clock.clone();
    AFTER_OWNER_RELOAD.with(|requested| {
        *requested.borrow_mut() = Some(Box::new(move || {
            clock.0.store(4_000, Ordering::SeqCst);
        }))
    });
    let calls = AtomicU64::new(0);
    assert!(matches!(
        dispatch_final_use_with_revocation(
            &mut fixture.owner,
            &fixture.authority,
            &fixture.trust.trust,
            &fixture.signed,
            &fixture.request,
            |_| calls.fetch_add(1, Ordering::SeqCst)
        ),
        Err(FleetFinalUseError::BindingMismatch)
    ));
    assert_eq!(
        calls.load(Ordering::SeqCst),
        0,
        "pre-I/O dispatch time cannot extend grant expiry"
    );
}

#[test]
fn live_effect_holds_owner_and_uses_the_actual_signed_grant_identity() {
    let mut fixture = EffectFixture::new(7, &["allocation-one"]);
    let mut contender = DurableFleetOwner::open_supervisor_state_root(
        fixture.owner.supervisor_state_root.clone(),
        fixture.trust.clock.clone(),
    )
    .expect("independent owner handle");
    let calls = AtomicU64::new(0);
    let (_, witness) = dispatch_final_use_with_revocation(
        &mut fixture.owner,
        &fixture.authority,
        &fixture.trust.trust,
        &fixture.signed,
        &fixture.request,
        |witness| {
            assert_eq!(witness.grant.allocation_id, "allocation-one");
            assert_eq!(witness.signed_final_use_grant_id, "signed-effect-one");
            assert!(matches!(
                contender.try_lock_and_recover(),
                Err(DurableFleetError::OwnerBusy)
            ));
            calls.fetch_add(1, Ordering::SeqCst);
        },
    )
    .expect("the signed grant ID is distinct from the allocation ID");
    assert_eq!(witness.revocation_authority_epoch, 7);
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    assert!(
        dispatch_final_use_with_revocation(
            &mut fixture.owner,
            &fixture.authority,
            &fixture.trust.trust,
            &fixture.signed,
            &fixture.request,
            |_| calls.fetch_add(1, Ordering::SeqCst)
        )
        .is_err()
    );
    assert_eq!(
        calls.load(Ordering::SeqCst),
        1,
        "durable nonce claim prevents a second physical effect"
    );
}

#[test]
fn revoked_real_grant_and_mismatched_authority_epoch_deny_the_effect() {
    for (epoch, revoked) in [(7, vec!["signed-effect-one"]), (8, Vec::new())] {
        let mut fixture = EffectFixture::new(epoch, &revoked);
        let calls = AtomicU64::new(0);
        assert!(
            dispatch_final_use_with_revocation(
                &mut fixture.owner,
                &fixture.authority,
                &fixture.trust.trust,
                &fixture.signed,
                &fixture.request,
                |_| calls.fetch_add(1, Ordering::SeqCst)
            )
            .is_err()
        );
        assert_eq!(calls.load(Ordering::SeqCst), 0);
    }
}

#[test]
fn renewal_after_initial_observation_is_rejected_at_the_actual_effect_cut() {
    let mut fixture = EffectFixture::new(7, &[]);
    let mut contender = DurableFleetOwner::open_supervisor_state_root(
        fixture.owner.supervisor_state_root.clone(),
        fixture.trust.clock.clone(),
    )
    .expect("second owner");
    let allocation = index_tests::grant();
    BEFORE_CLAIM.with(|requested| {
        *requested.borrow_mut() = Some(Box::new(move || {
            contender
                .renew_or_revoke(
                    "renew-between-checks",
                    &allocation.allocation_id,
                    1,
                    7,
                    &allocation.semantic_digest,
                    LeaseDisposition::Renew {
                        expires_at_ms: 10_000,
                    },
                )
                .expect("real durable renewal at the released-owner cut");
        }))
    });
    let calls = AtomicU64::new(0);
    assert!(matches!(
        dispatch_final_use_with_revocation(
            &mut fixture.owner,
            &fixture.authority,
            &fixture.trust.trust,
            &fixture.signed,
            &fixture.request,
            |_| calls.fetch_add(1, Ordering::SeqCst)
        ),
        Err(FleetFinalUseError::BindingMismatch)
    ));
    assert_eq!(calls.load(Ordering::SeqCst), 0);
    assert_eq!(
        fixture.owner.state().fleet_grants.active_grants["allocation-one"].lease_generation,
        2
    );
}

#[test]
fn authority_revocation_cannot_commit_inside_the_physical_effect() {
    let mut fixture = EffectFixture::new(7, &[]);
    let updater = fixture.authority.clone();
    let mut revoked = updater.revocation_head().expect("actual initial head");
    revoked.revision += 1;
    revoked.revoked_grant_ids.insert("signed-effect-one".into());
    let (started_tx, started_rx) = std::sync::mpsc::channel();
    let (done_tx, done_rx) = std::sync::mpsc::channel();
    let mut worker = None;
    dispatch_final_use_with_revocation(
        &mut fixture.owner,
        &fixture.authority,
        &fixture.trust.trust,
        &fixture.signed,
        &fixture.request,
        |_| {
            worker = Some(std::thread::spawn(move || {
                started_tx.send(()).expect("revocation entry");
                done_tx
                    .send(updater.update_revocations(revoked))
                    .expect("revocation result");
            }));
            started_rx
                .recv_timeout(Duration::from_secs(2))
                .expect("actual concurrent updater started");
            assert!(matches!(
                done_rx.recv_timeout(Duration::from_millis(50)),
                Err(std::sync::mpsc::RecvTimeoutError::Timeout)
            ));
        },
    )
    .expect("guarded physical effect");
    done_rx
        .recv_timeout(Duration::from_secs(2))
        .expect("revocation completes after effect guard")
        .expect("actual revocation committed");
    worker
        .expect("owned updater")
        .join()
        .expect("updater exited");
    assert!(
        fixture
            .authority
            .revocation_head()
            .expect("advanced actual authority")
            .revoked_grant_ids
            .contains("signed-effect-one")
    );
}
