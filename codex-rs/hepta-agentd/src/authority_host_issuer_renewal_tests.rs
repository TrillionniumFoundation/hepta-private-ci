//! Isolated original-registry tests, not actual Root or production qualification.
use super::*;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_contracts::FinalUseBinding;
use pretty_assertions::assert_eq;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

struct Clock(AtomicU64);
impl AuthorityClock for Clock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        Ok(self.0.load(Ordering::SeqCst))
    }
}

type FixtureResult<T> = Result<T, Box<dyn std::error::Error>>;

struct Fixture {
    _root: tempfile::TempDir,
    clock: Arc<Clock>,
    leases: AuthorityLeaseRegistry,
    config: HostAuthorityServiceConfig,
    issuer: DeploymentFinalUseIssuer,
    issuer_path: std::path::PathBuf,
}

impl Fixture {
    fn new() -> FixtureResult<Self> {
        let root = tempfile::tempdir()?;
        let clock = Arc::new(Clock(AtomicU64::new(/*v*/ 10_000)));
        let leases = AuthorityLeaseRegistry::open_state_dir_with_clock(
            &root.path().join("leases"),
            "issuer-renewal-test".into(),
            AuthorityLeaseFrontier::for_empty_epoch(/*authority_epoch*/ 1)?,
            clock.clone(),
        )?;
        let old = AuthorityLease {
            schema_version: 1,
            lease_id: "original-issuer".into(),
            authority_epoch: 1,
            revision: 1,
            binding: AuthorityLeaseBinding {
                principal_id: "agent.local".into(),
                operation_class: "runtime.agentd.production_operation".into(),
                destination_id: "notes.local".into(),
                scope_sha256: [1; 32],
                payload_sha256: [2; 32],
            },
            issued_at_unix_ms: 10_000,
            expires_at_unix_ms: 20_000,
        };
        leases.put_lease(old, /*expected_revision*/ 0)?;
        let issuer_path = root.path().join("issuer");
        let issuer = DeploymentFinalUseIssuer::create(
            &issuer_path,
            "original-issuer-key".into(),
            vec![DeploymentGrantPolicy {
                subject_id: "agent.local".into(),
                destination_id: "notes.local".into(),
                scope_sha256: [1; 32],
                lifetime_ms: 10_000,
            }],
            clock.clone(),
        )?;
        let key = issuer.trust_key()?;
        let path = root.path().to_path_buf();
        let config = HostAuthorityServiceConfig {
            schema_version: 1,
            state_dir: path.clone(),
            required_bind: HostAuthorityBindIdentity {
                mountpoint: path.clone(),
                source_path: path.clone(),
                device: 0,
                inode: 0,
            },
            signer_id: key.key_id,
            expected_verifying_key: key.verifying_key,
            lease_id: "original-issuer".into(),
            lease_revision: 1,
            writer: None,
            checkpoint_state_dir: None,
            consumers: None,
            sockets: crate::HostAuthoritySocketPaths {
                observation: path.join("observation"),
                issuer: path.join("issuer-socket"),
                checkpoint: path.join("checkpoint"),
                device_frontier: None,
                notes_frontier: None,
            },
            peer_uid: 1000,
            peer_gid: 1000,
            timeout_ms: 1000,
            lifetime_ms: 30_000,
            issuer_record_profile: crate::HostIssuerRecordProfile::Standard,
        };
        Ok(Self {
            _root: root,
            clock,
            leases,
            config,
            issuer,
            issuer_path,
        })
    }

    fn plan(&self) -> io::Result<HostIssuerLeaseRenewalPlan> {
        self.clock.0.store(/*val*/ 21_000, Ordering::SeqCst);
        prepare_existing(
            &self.config,
            &self.leases,
            /*now*/ 21_000,
            /*lifetime_ms*/ 30_000,
        )
    }

    fn no_commit(&self, plan: &HostIssuerLeaseRenewalPlan, now: u64) -> FixtureResult<()> {
        let before = self.leases.frontier()?;
        assert!(commit_existing(&self.config, &self.leases, plan, now).is_err());
        assert_eq!(self.leases.frontier()?, before);
        Ok(())
    }
}

fn use_binding() -> FinalUseBinding {
    FinalUseBinding {
        subject_id: "agent.local".into(),
        destination_id: "notes.local".into(),
        scope_sha256: [1; 32],
        payload_sha256: [2; 32],
        request_sha256: [3; 32],
    }
}

#[test]
fn expired_original_preparation_is_read_only_and_preserves_identity() {
    let fixture = Fixture::new().unwrap();
    let before = fixture.leases.frontier().unwrap();
    let plan = fixture.plan().unwrap();
    assert_eq!(fixture.leases.frontier().unwrap(), before);
    assert_eq!(plan.renewed_lease.revision, 2);
    assert_eq!(plan.renewed_lease.issued_at_unix_ms, 21_000);
    assert_eq!(plan.renewed_lease.expires_at_unix_ms, 51_000);
    assert_eq!(plan.previous_lease.binding, plan.renewed_lease.binding);
    assert_eq!(plan.previous_lease.lease_id, plan.renewed_lease.lease_id);
    assert_eq!(
        plan.previous_lease.authority_epoch,
        plan.renewed_lease.authority_epoch
    );
    assert_eq!(
        plan.verifying_key,
        fixture.issuer.trust_key().unwrap().verifying_key
    );
}

#[test]
fn exact_postimage_retry_does_not_advance_frontier_or_extend_deadline() {
    let fixture = Fixture::new().unwrap();
    let first_grant = fixture.issuer.issue(&use_binding()).unwrap().unwrap();
    let plan = fixture.plan().unwrap();
    let before = fixture.leases.frontier().unwrap();
    let renewed = commit_existing(&fixture.config, &fixture.leases, &plan, /*now*/ 21_000).unwrap();
    let committed = fixture.leases.frontier().unwrap();
    assert_eq!(committed.store_revision, before.store_revision + 1);
    assert_eq!(renewed, plan.renewed_lease);
    assert_eq!(
        commit_existing(&fixture.config, &fixture.leases, &plan, /*now*/ 22_000).unwrap(),
        renewed
    );
    assert_eq!(fixture.leases.frontier().unwrap(), committed);
    let verifier = fixture.leases.verifier();
    assert!(
        verifier
            .verify_use(
                &renewed.lease_id,
                /*expected_revision*/ 1,
                &renewed.binding
            )
            .is_err()
    );
    assert!(
        verifier
            .verify_use(
                &renewed.lease_id,
                /*expected_revision*/ 2,
                &renewed.binding
            )
            .is_ok()
    );
    let reopened =
        DeploymentFinalUseIssuer::open(&fixture.issuer_path, fixture.clock.clone()).unwrap();
    assert_eq!(
        reopened.trust_key().unwrap().key_id,
        fixture.issuer.trust_key().unwrap().key_id
    );
    assert_eq!(
        reopened.trust_key().unwrap().verifying_key,
        fixture.issuer.trust_key().unwrap().verifying_key
    );
    let second_grant = reopened.issue(&use_binding()).unwrap().unwrap();
    assert_eq!(first_grant.grant.grant_id, "original-issuer-key:1:1");
    assert_eq!(second_grant.grant.grant_id, "original-issuer-key:1:2");
    fixture.no_commit(&plan, /*now*/ 51_000).unwrap();
}

#[test]
fn changed_plan_fields_never_mutate_the_original_registry() {
    let fixture = Fixture::new().unwrap();
    let plan = fixture.plan().unwrap();
    let mut cases = Vec::new();
    let mut bad = plan.clone();
    bad.schema_version = 2;
    cases.push(bad);
    let mut bad = plan.clone();
    bad.signer_id.push_str("-other");
    cases.push(bad);
    let mut bad = plan.clone();
    bad.verifying_key[0] ^= 1;
    cases.push(bad);
    let mut bad = plan.clone();
    bad.renewed_lease.lease_id.push_str("-other");
    cases.push(bad);
    let mut bad = plan.clone();
    bad.renewed_lease.authority_epoch += 1;
    cases.push(bad);
    let mut bad = plan.clone();
    bad.renewed_lease.binding.payload_sha256 = [9; 32];
    cases.push(bad);
    let mut bad = plan.clone();
    bad.renewed_lease.revision += 1;
    cases.push(bad);
    let mut bad = plan.clone();
    bad.renewed_lease.expires_at_unix_ms = 321_001;
    cases.push(bad);
    let mut bad = plan.clone();
    bad.previous_lease.binding.scope_sha256 = [9; 32];
    bad.renewed_lease.binding.scope_sha256 = [9; 32];
    cases.push(bad);
    for bad in cases {
        fixture.no_commit(&bad, /*now*/ 21_000).unwrap();
    }
    fixture.no_commit(&plan, /*now*/ 20_999).unwrap();
}

#[test]
fn revoked_predecessor_or_committed_postimage_cannot_be_renewed() {
    let fixture = Fixture::new().unwrap();
    let plan = fixture.plan().unwrap();
    fixture
        .leases
        .revoke(
            &plan.previous_lease.lease_id,
            /*expected_revision*/ 1,
            /*reason_sha256*/ [7; 32],
        )
        .unwrap();
    let before = fixture.leases.frontier().unwrap();
    assert!(
        prepare_existing(
            &fixture.config,
            &fixture.leases,
            /*now*/ 21_000,
            /*lifetime_ms*/ 30_000
        )
        .is_err()
    );
    fixture.no_commit(&plan, /*now*/ 21_000).unwrap();
    assert_eq!(fixture.leases.frontier().unwrap(), before);

    let fixture = Fixture::new().unwrap();
    let plan = fixture.plan().unwrap();
    commit_existing(&fixture.config, &fixture.leases, &plan, /*now*/ 21_000).unwrap();
    fixture
        .leases
        .revoke(
            &plan.renewed_lease.lease_id,
            /*expected_revision*/ 2,
            /*reason_sha256*/ [8; 32],
        )
        .unwrap();
    fixture.no_commit(&plan, /*now*/ 22_000).unwrap();
}

#[test]
fn concurrent_canonical_revision_or_epoch_change_is_not_overwritten() {
    let fixture = Fixture::new().unwrap();
    let plan = fixture.plan().unwrap();
    let mut concurrent = plan.renewed_lease.clone();
    concurrent.expires_at_unix_ms += 1;
    fixture
        .leases
        .put_lease(concurrent, /*expected_revision*/ 1)
        .unwrap();
    fixture.no_commit(&plan, /*now*/ 21_000).unwrap();

    let fixture = Fixture::new().unwrap();
    let plan = fixture.plan().unwrap();
    let frontier = fixture.leases.frontier().unwrap();
    fixture
        .leases
        .advance_epoch(frontier.store_revision, /*new_authority_epoch*/ 2)
        .unwrap();
    fixture.no_commit(&plan, /*now*/ 21_000).unwrap();
    assert!(
        fixture
            .leases
            .read_lease(&plan.previous_lease.lease_id)
            .unwrap()
            .is_none()
    );
}

#[test]
fn pruned_original_cannot_be_recreated_from_the_plan() {
    let fixture = Fixture::new().unwrap();
    let plan = fixture.plan().unwrap();
    assert_eq!(
        fixture
            .leases
            .prune_expired_leases(/*max_to_prune*/ 1)
            .unwrap(),
        1
    );
    fixture.no_commit(&plan, /*now*/ 21_000).unwrap();
}

#[test]
fn preparation_rejects_invalid_lifetime_revision_and_time() {
    let fixture = Fixture::new().unwrap();
    let before = fixture.leases.frontier().unwrap();
    for lifetime in [0, 300_001] {
        assert!(
            prepare_existing(
                &fixture.config,
                &fixture.leases,
                /*now*/ 21_000,
                /*lifetime_ms*/ lifetime
            )
            .is_err()
        );
    }
    assert!(
        prepare_existing(
            &fixture.config,
            &fixture.leases,
            /*now*/ u64::MAX,
            /*lifetime_ms*/ 30_000
        )
        .is_err()
    );
    assert!(
        prepare_existing(
            &fixture.config,
            &fixture.leases,
            /*now*/ 9_999,
            /*lifetime_ms*/ 30_000
        )
        .is_err()
    );
    let mut wrong = fixture.config.clone();
    wrong.lease_revision = 2;
    assert!(
        prepare_existing(
            &wrong,
            &fixture.leases,
            /*now*/ 21_000,
            /*lifetime_ms*/ 30_000
        )
        .is_err()
    );
    assert_eq!(fixture.leases.frontier().unwrap(), before);
}

#[test]
fn unknown_plan_fields_are_rejected() {
    let fixture = Fixture::new().unwrap();
    let mut value = serde_json::to_value(fixture.plan().unwrap()).unwrap();
    value["peer_authorized"] = serde_json::json!(true);
    assert!(serde_json::from_value::<HostIssuerLeaseRenewalPlan>(value).is_err());
}

#[test]
fn ordinary_process_is_rejected_before_opening_config() {
    // SAFETY: actual credential observation without mutation.
    if unsafe { libc::getuid() } == 0 && unsafe { libc::geteuid() } == 0 {
        return;
    }
    let fixture = Fixture::new().unwrap();
    let missing = fixture._root.path().join("does-not-exist");
    assert_eq!(
        prepare_host_issuer_lease_renewal(&missing, /*lifetime_ms*/ 30_000)
            .unwrap_err()
            .kind(),
        io::ErrorKind::PermissionDenied
    );
    assert_eq!(
        commit_host_issuer_lease_renewal(&missing, &fixture.plan().unwrap())
            .unwrap_err()
            .kind(),
        io::ErrorKind::PermissionDenied
    );
    assert!(!missing.exists());
}

type AfterExistingRead = Box<dyn FnOnce(&AuthorityLease) -> io::Result<()>>;

thread_local! {
    static AFTER_EXISTING_READ: std::cell::RefCell<Option<AfterExistingRead>> =
        const { std::cell::RefCell::new(/*value*/ None) };
}

pub(super) fn after_existing_read(current: &AuthorityLease) -> io::Result<()> {
    let hook = AFTER_EXISTING_READ.with(|slot| slot.borrow_mut().take());
    match hook {
        Some(hook) => hook(current),
        None => Ok(()),
    }
}

#[test]
fn prune_after_existing_read_cannot_recreate_the_original_during_renewal() -> FixtureResult<()> {
    use codex_hepta_contracts::authority_lease::AuthorityLeaseError;
    use std::sync::mpsc;
    use std::time::Duration;

    let fixture = Fixture::new()?;
    let plan = fixture.plan()?;
    let expected = plan.previous_lease.clone();
    let (read_tx, read_rx) = mpsc::sync_channel(/*bound*/ 1);
    let (resume_tx, resume_rx) = mpsc::sync_channel(/*bound*/ 1);
    std::thread::scope(|scope| -> FixtureResult<()> {
        let commit = scope.spawn(|| {
            AFTER_EXISTING_READ.with(|slot| {
                assert!(
                    slot.borrow_mut()
                        .replace(Box::new(move |current| {
                            assert_eq!(current, &expected);
                            read_tx.send(()).map_err(io::Error::other)?;
                            resume_rx
                                .recv_timeout(Duration::from_secs(/*secs*/ 5))
                                .map_err(io::Error::other)
                        }))
                        .is_none()
                );
            });
            commit_existing(&fixture.config, &fixture.leases, &plan, /*now*/ 21_000)
        });
        // Pause the actual commit after its exact predecessor read, then
        // prune through the same real Registry before releasing its CAS.
        let mutation = (|| -> FixtureResult<_> {
            read_rx.recv_timeout(Duration::from_secs(/*secs*/ 5))?;
            let count = fixture.leases.prune_expired_leases(/*max_to_prune*/ 1)?;
            Ok((count, fixture.leases.frontier()?))
        })();
        let released = resume_tx.send(());
        let observed = commit
            .join()
            .map_err(|_| io::Error::other("original registry renewal thread panicked"))?;
        // Both success and failure paths above release and join the worker
        // before propagating fixture errors.
        let (pruned, after_prune) = mutation?;
        released?;
        assert_eq!(pruned, 1);
        assert!(matches!(
            observed
                .as_ref()
                .err()
                .and_then(io::Error::get_ref)
                .and_then(|error| error.downcast_ref::<AuthorityLeaseError>()),
            Some(AuthorityLeaseError::LeaseNotFound)
        ));
        assert!(
            fixture
                .leases
                .read_lease(&plan.previous_lease.lease_id)?
                .is_none()
        );
        assert_eq!(fixture.leases.frontier()?, after_prune);
        assert_eq!(fixture.leases.capacity()?.retired_lease_ids, 1);

        // The existing generic administrative put remains intentionally
        // capable of advancing a retained retired revision.
        let generic = fixture
            .leases
            .put_lease(plan.renewed_lease.clone(), plan.previous_lease.revision)?;
        assert_eq!(generic.lease, plan.renewed_lease);
        assert_eq!(generic.store_revision, after_prune.store_revision + 1);
        Ok(())
    })
}
