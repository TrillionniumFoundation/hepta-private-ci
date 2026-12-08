use super::*;
use crate::DurableFleetError;
use crate::DurableFleetOwner;
use crate::FleetClock;
use crate::FleetClockError;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseRevocationAck;
use codex_hepta_contracts::FinalUseRevocationNodeTrust;
use codex_hepta_contracts::FinalUseRevocationUpdate;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::FinalUseTrustKey;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

#[derive(Debug)]
pub(crate) struct Clock(pub(crate) AtomicU64);
impl AuthorityClock for Clock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        Ok(self.0.load(Ordering::SeqCst))
    }
}
impl FleetClock for Clock {
    fn now_unix_ms(&self) -> Result<u64, FleetClockError> {
        Ok(self.0.load(Ordering::SeqCst))
    }
}

pub(crate) struct Fixture {
    pub(crate) clock: Arc<Clock>,
    distributor: SigningKey,
    node: SigningKey,
    pub(crate) trust: FleetRevocationTrustV1,
}

impl Fixture {
    pub(crate) fn new() -> Self {
        let clock = Arc::new(Clock(AtomicU64::new(2_000)));
        let distributor = SigningKey::from_bytes(&[31; 32]);
        let node = SigningKey::from_bytes(&[32; 32]);
        let feed = FinalUseRevocationFeedVerifier::new(
            "fixture-distributor".into(),
            distributor.verifying_key().to_bytes(),
        )
        .expect("pinned fixture feed");
        let convergence =
            FinalUseRevocationConvergenceVerifier::new([FinalUseRevocationNodeTrust {
                node_id: "fixture-node".into(),
                keys: vec![FinalUseTrustKey {
                    key_id: "fixture-node-key".into(),
                    verifying_key: node.verifying_key().to_bytes(),
                    not_before_authority_epoch: 1,
                    not_after_authority_epoch: u64::MAX,
                }],
            }])
            .expect("pinned fixture node");
        let trust = FleetRevocationTrustV1::new(feed, convergence, clock.clone(), 500)
            .expect("independent fixture trust");
        Self {
            clock,
            distributor,
            node,
            trust,
        }
    }

    pub(crate) fn snapshot(
        &self,
        epoch: u64,
        revision: u64,
        revoked: &[&str],
        issued: u64,
        expires: u64,
    ) -> FleetRevocationSnapshotV1 {
        let update = FinalUseRevocationUpdate::new(
            "fixture-distributor".into(),
            FinalUseRevocations {
                authority_epoch: epoch,
                revision,
                revoked_grant_ids: revoked.iter().map(|id| (*id).to_owned()).collect(),
            },
            issued,
            expires,
        );
        let signature = self
            .distributor
            .sign(&update.signing_bytes().expect("fixture canonical update"))
            .to_bytes()
            .to_vec();
        FleetRevocationSnapshotV1 {
            schema_version: 1,
            convergence_sla_ms: 500,
            current_update: Some(SignedFinalUseRevocationUpdate { update, signature }),
            acknowledgements: Vec::new(),
        }
    }

    #[cfg(unix)]
    pub(crate) fn acknowledge(&self, snapshot: &mut FleetRevocationSnapshotV1, applied_at: u64) {
        let directory = tempfile::tempdir().expect("fixture authority root");
        let update = snapshot.current_update.as_ref().expect("fixture update");
        let issuer = SigningKey::from_bytes(&[33; 32]);
        // This is explicitly a test clock/no-frontier fixture; production
        // composition must inject its existing protected owner and frontier.
        let authority = FinalUseAuthority::open_state_dir_with_clock(
            directory.path(),
            "fixture-issuer".into(),
            issuer.verifying_key().to_bytes(),
            update.update.head.clone(),
            self.clock.clone(),
        )
        .expect("fixture authority");
        let feed = FinalUseRevocationFeedVerifier::new(
            "fixture-distributor".into(),
            self.distributor.verifying_key().to_bytes(),
        )
        .expect("same pinned feed");
        let receipt = feed
            .refresh_authority_from_feed(&authority, update, self.clock.0.load(Ordering::SeqCst))
            .expect("actually authenticated authority head");
        let ack = FinalUseRevocationAck::for_applied_update(
            "fixture-node".into(),
            update,
            &receipt,
            applied_at,
        )
        .expect("actual applied-update binding");
        let signature = self
            .node
            .sign(&ack.signing_bytes().expect("canonical ack"))
            .to_bytes()
            .to_vec();
        snapshot
            .acknowledgements
            .push(SignedFinalUseRevocationAck { ack, signature });
    }
}

#[test]
fn durable_transition_rejects_rollback_and_revocation_removal_after_reopen() {
    let fixture = Fixture::new();
    let directory = tempfile::tempdir().expect("private fleet state");
    let mut owner =
        DurableFleetOwner::create_supervisor_state_root(directory.path(), fixture.clock.clone())
            .expect("create");
    let current = fixture.snapshot(7, 3, &["actual-final-use-grant"], 1_000, 5_000);
    owner
        .persist_revocation_snapshot("current", current, &fixture.trust)
        .expect("authenticated durable frontier");
    drop(owner);
    let mut owner =
        DurableFleetOwner::open_supervisor_state_root(directory.path(), fixture.clock.clone())
            .expect("reopen");
    let before = serde_json::to_value(owner.state()).expect("entire state");
    for (operation, proposed) in [
        (
            "lower-epoch",
            fixture.snapshot(6, 9, &["actual-final-use-grant"], 1_000, 5_000),
        ),
        (
            "lower-revision",
            fixture.snapshot(7, 2, &["actual-final-use-grant"], 1_000, 5_000),
        ),
        (
            "removed-revocation",
            fixture.snapshot(7, 4, &[], 1_000, 5_000),
        ),
        (
            "same-revision-drift",
            fixture.snapshot(7, 3, &["actual-final-use-grant"], 1_100, 5_000),
        ),
    ] {
        assert!(
            matches!(
                owner.persist_revocation_snapshot(operation, proposed, &fixture.trust),
                Err(DurableFleetError::Revocation(_))
            ),
            "{operation}"
        );
        assert_eq!(
            serde_json::to_value(owner.state()).expect("whole rejected state"),
            before
        );
    }
}

#[test]
fn forged_stale_empty_and_changed_sla_snapshots_preserve_the_owner() {
    let fixture = Fixture::new();
    let directory = tempfile::tempdir().expect("private fleet state");
    let mut owner =
        DurableFleetOwner::create_supervisor_state_root(directory.path(), fixture.clock.clone())
            .expect("create");
    owner
        .persist_revocation_snapshot(
            "initial",
            fixture.snapshot(7, 1, &[], 1_000, 5_000),
            &fixture.trust,
        )
        .expect("initial frontier");
    let mut forged = fixture.snapshot(7, 2, &[], 1_000, 5_000);
    forged
        .current_update
        .as_mut()
        .expect("signed fixture")
        .signature[0] ^= 1;
    let mut changed_sla = fixture.snapshot(7, 2, &[], 1_000, 5_000);
    changed_sla.convergence_sla_ms = 1_000;
    let before = serde_json::to_value(owner.state()).expect("whole state");
    for (operation, proposed) in [
        ("forged", forged),
        ("stale", fixture.snapshot(7, 2, &[], 1_000, 1_999)),
        ("empty", FleetRevocationSnapshotV1::empty(500)),
        ("changed-sla", changed_sla),
    ] {
        assert!(
            owner
                .persist_revocation_snapshot(operation, proposed, &fixture.trust)
                .is_err(),
            "{operation}"
        );
        assert_eq!(
            serde_json::to_value(owner.state()).expect("whole rejected state"),
            before
        );
    }
}

#[cfg(unix)]
#[test]
fn same_head_preserves_exact_accepted_node_acknowledgements() {
    let fixture = Fixture::new();
    let directory = tempfile::tempdir().expect("private fleet state");
    let mut owner =
        DurableFleetOwner::create_supervisor_state_root(directory.path(), fixture.clock.clone())
            .expect("create");
    let mut current = fixture.snapshot(7, 1, &[], 1_000, 5_000);
    fixture.acknowledge(&mut current, 1_500);
    let original = owner
        .persist_revocation_snapshot("acked", current.clone(), &fixture.trust)
        .expect("signed node evidence");
    assert_eq!(
        owner
            .persist_revocation_snapshot("acked", current.clone(), &fixture.trust)
            .expect("exact receipt replay"),
        original
    );
    let before = serde_json::to_value(owner.state()).expect("whole state");
    let mut removed = current.clone();
    removed.acknowledgements.clear();
    let mut replaced = removed.clone();
    fixture.acknowledge(&mut replaced, 1_600);
    for (operation, proposed) in [("removed-ack", removed), ("replaced-ack", replaced)] {
        assert!(
            owner
                .persist_revocation_snapshot(operation, proposed, &fixture.trust)
                .is_err()
        );
        assert_eq!(
            serde_json::to_value(owner.state()).expect("ack evidence conserved"),
            before
        );
    }
}

#[test]
fn expired_old_head_can_advance_but_cannot_be_reaccepted_as_fresh() {
    let fixture = Fixture::new();
    let directory = tempfile::tempdir().expect("private fleet state");
    let mut owner =
        DurableFleetOwner::create_supervisor_state_root(directory.path(), fixture.clock.clone())
            .expect("create");
    let old = fixture.snapshot(7, 1, &["actual-final-use-grant"], 1_000, 3_000);
    let original = owner
        .persist_revocation_snapshot("old", old.clone(), &fixture.trust)
        .expect("fresh original");
    fixture.clock.0.store(6_000, Ordering::SeqCst);
    drop(owner);
    let mut owner =
        DurableFleetOwner::open_supervisor_state_root(directory.path(), fixture.clock.clone())
            .expect("structural reopen");
    assert_eq!(
        owner
            .persist_revocation_snapshot("old", old.clone(), &fixture.trust)
            .expect("historical receipt only"),
        original
    );
    assert!(
        owner
            .persist_revocation_snapshot("new-id-old-head", old, &fixture.trust)
            .is_err()
    );
    owner
        .persist_revocation_snapshot(
            "new-head",
            fixture.snapshot(7, 2, &["actual-final-use-grant"], 5_000, 9_000),
            &fixture.trust,
        )
        .expect("authenticate old history, independently authenticate fresh successor");
    assert_eq!(owner.state().generation, 2);
    assert_eq!(owner.state().time_floor_ms, 6_000);
    assert_eq!(
        owner
            .state()
            .fleet_revocation_frontier
            .as_ref()
            .expect("current frontier")
            .current_update
            .as_ref()
            .expect("current signed update")
            .update
            .head
            .revision,
        2
    );
}
