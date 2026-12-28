//! Actual SQLite commits, owner-mutex ordering, cancellation and failed COMMIT
//! readback. The local-renewal fixture represents an existing accounting hold;
//! it does not claim native process launch or process-exit evidence.

use std::future::Future;
use std::sync::Mutex;
use std::sync::mpsc;
use std::task::Poll;
use std::time::Duration;

use codex_hepta_contracts::VerifiedUseBoundaryV1;
use codex_hepta_contracts::authority_lease::AuthorityLeaseError;
use pretty_assertions::assert_eq;

use super::*;
use crate::DurableFleetAuthorityErrorV2;
use crate::FleetExecutionContextV1;
use crate::FleetMutationKindV1;
use crate::FleetOperationReceiptV1;
use crate::durable_local_renewal::LocalRenewalRequestV1;
use crate::durable_rows::encode_json;
use crate::durable_rows::operation_id;

#[path = "durable_replay_binding_tests.rs"]
mod replay_binding;

struct Gate {
    remaining_samples: usize,
    entered: tokio::sync::oneshot::Sender<()>,
    release: mpsc::Receiver<()>,
}

struct GatedClock {
    now: AtomicU64,
    gate: Mutex<Option<Gate>>,
}

struct ClockPause {
    entered: Option<tokio::sync::oneshot::Receiver<()>>,
    release: mpsc::SyncSender<()>,
}

impl ClockPause {
    async fn entered(&mut self) -> Result<(), Box<dyn std::error::Error>> {
        tokio::time::timeout(
            Duration::from_secs(5),
            self.entered.take().ok_or("clock pause already observed")?,
        )
        .await??;
        Ok(())
    }
}

impl Drop for ClockPause {
    fn drop(&mut self) {
        let _ = self.release.try_send(());
    }
}

impl GatedClock {
    fn pause_after(&self, remaining_samples: usize) -> Result<ClockPause, AuthorityTrustError> {
        let (entered_tx, entered_rx) = tokio::sync::oneshot::channel();
        let (release_tx, release_rx) = mpsc::sync_channel(/*bound*/ 1);
        let mut gate = self
            .gate
            .lock()
            .map_err(|_| AuthorityTrustError::Unavailable)?;
        assert!(gate.is_none());
        *gate = Some(Gate {
            remaining_samples,
            entered: entered_tx,
            release: release_rx,
        });
        Ok(ClockPause {
            entered: Some(entered_rx),
            release: release_tx,
        })
    }
}

impl AuthorityClock for GatedClock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        let gate = {
            let mut slot = self
                .gate
                .lock()
                .map_err(|_| AuthorityTrustError::Unavailable)?;
            match slot.as_mut() {
                Some(gate) if gate.remaining_samples > 0 => {
                    gate.remaining_samples -= 1;
                    None
                }
                Some(_) => slot.take(),
                None => None,
            }
        };
        if let Some(gate) = gate {
            gate.entered
                .send(())
                .map_err(|_| AuthorityTrustError::Unavailable)?;
            gate.release
                .recv_timeout(Duration::from_secs(5))
                .map_err(|_| AuthorityTrustError::Unavailable)?;
        }
        Ok(self.now.load(Ordering::SeqCst))
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum Mutation {
    Issue,
    Renew,
    Revoke,
    LocalRenew,
}

const MUTATIONS: [Mutation; 4] = [
    Mutation::Issue,
    Mutation::Renew,
    Mutation::Revoke,
    Mutation::LocalRenew,
];

struct Fixture {
    _directory: tempfile::TempDir,
    store: DurableFleetStore,
    registry: Arc<AuthorityLeaseRegistry>,
    authority: FleetAuthorityPort,
    clock: Arc<GatedClock>,
    grant: AllocationGrant,
    mutation: Mutation,
    operation_id: String,
}

impl Fixture {
    async fn open(mutation: Mutation) -> Result<Self, Box<dyn std::error::Error>> {
        let directory = tempfile::tempdir()?;
        let clock = Arc::new(GatedClock {
            now: AtomicU64::new(2_000),
            gate: Mutex::new(None),
        });
        let store = DurableFleetStore::open_with_clock(
            &directory.path().join("fleet.sqlite3"),
            clock.clone(),
        )
        .await?;
        store
            .observe_host(
                &host(/*generation*/ 1, /*observed_at_ms*/ 1_500),
                "test-observer",
            )
            .await?;
        let registry = Arc::new(authority_registry(
            &directory.path().join("authority"),
            Arc::new(ManualClock::new(/*now_ms*/ 2_000)),
        )?);
        let authority = FleetAuthorityPort::new(registry.verifier());
        let grant = grant("boundary-allocation", /*expires_at_ms*/ 7_000);
        if mutation != Mutation::Issue {
            put_lease(
                &registry,
                "initial",
                FleetAuthorityPort::binding_for_issue(&grant)?,
            )?;
            store
                .issue_authorized(
                    &authority,
                    "initial",
                    /*expected_authority_revision*/ 1,
                    grant.clone(),
                )
                .await?;
        }
        if mutation == Mutation::LocalRenew {
            let context = FleetExecutionContextV1 {
                execution_id: "execution".into(),
                allocation_id: grant.allocation_id.clone(),
                principal_id: grant.principal_id.clone(),
                host_id: grant.host_id.clone(),
                host_generation: grant.host_generation,
                lease_generation: grant.lease_generation,
                manifest_digest: grant.semantic_digest.clone(),
                resources: grant.resources,
                containment: "fixture-existing-accounting-hold".into(),
            };
            sqlx::query("INSERT INTO fleet_execution_holds(execution_id, allocation_id, host_id, boot_identity, context_json, state, prepared_at_ms, containment_dev, containment_ino) VALUES('execution', ?, ?, 'fixture-boot', ?, 'running', 2000, 0, 0)")
                .bind(&grant.allocation_id).bind(&grant.host_id).bind(encode_json(&context)?)
                .execute(&store.pool).await?;
        }
        let (operation, generation, binding) = match mutation {
            Mutation::Issue => ("issue", 1, FleetAuthorityPort::binding_for_issue(&grant)?),
            Mutation::Renew => (
                "renew",
                2,
                FleetAuthorityPort::binding_for_renew(&grant, /*expires_at_ms*/ 7_500)?,
            ),
            Mutation::Revoke => ("revoke", 2, FleetAuthorityPort::binding_for_revoke(&grant)?),
            Mutation::LocalRenew => (
                "local_renew",
                2,
                FleetAuthorityPort::binding_for_renew(&grant, /*expires_at_ms*/ 7_500)?,
            ),
        };
        put_lease(&registry, "boundary", binding)?;
        let operation_id = operation_id(operation, &grant.allocation_id, generation);
        Ok(Self {
            _directory: directory,
            store,
            registry,
            authority,
            clock,
            grant,
            mutation,
            operation_id,
        })
    }

    fn start(&self) -> tokio::task::JoinHandle<Result<FleetOperationReceiptV1, DurableFleetError>> {
        tokio::spawn(self.mutation())
    }

    fn mutation(
        &self,
    ) -> impl Future<Output = Result<FleetOperationReceiptV1, DurableFleetError>> + Send + 'static
    {
        self.mutation_with_authority_revision(/*expected_authority_revision*/ 1)
    }

    fn mutation_with_authority_revision(
        &self,
        expected_authority_revision: u64,
    ) -> impl Future<Output = Result<FleetOperationReceiptV1, DurableFleetError>> + Send + 'static
    {
        let (store, authority, grant, mutation) = (
            self.store.clone(),
            self.authority.clone(),
            self.grant.clone(),
            self.mutation,
        );
        async move {
            match mutation {
                Mutation::Issue => store
                    .issue_authorized(&authority, "boundary", expected_authority_revision, grant)
                    .await
                    .map(|receipt| receipt.operation),
                Mutation::Renew | Mutation::Revoke => {
                    let disposition = if mutation == Mutation::Renew {
                        DurableLeaseDispositionV1::Renew {
                            expires_at_ms: 7_500,
                        }
                    } else {
                        DurableLeaseDispositionV1::Revoke
                    };
                    store
                        .mutate_lease_authorized(
                            &authority,
                            "boundary",
                            expected_authority_revision,
                            &grant,
                            disposition,
                        )
                        .await
                }
                Mutation::LocalRenew => {
                    store
                        .stage_local_renewal_authorized(
                            &authority,
                            "boundary",
                            expected_authority_revision,
                            "execution",
                            LocalRenewalRequestV1 {
                                expected_grant: &grant,
                                expires_at_ms: 7_500,
                                observed_pending: None,
                            },
                        )
                        .await
                }
            }
        }
    }

    async fn assert_original_state(&self) -> Result<(), Box<dyn std::error::Error>> {
        assert_eq!(
            self.store.operation_receipt(&self.operation_id).await?,
            None
        );
        assert_eq!(
            self.store
                .allocation_grant(&self.grant.allocation_id)
                .await?,
            (self.mutation != Mutation::Issue).then(|| self.grant.clone())
        );
        if self.mutation == Mutation::LocalRenew {
            assert_eq!(self.store.pending_local_renewal("execution").await?, None);
        }
        Ok(())
    }

    async fn assert_committed(
        &self,
        receipt: &FleetOperationReceiptV1,
    ) -> Result<(), Box<dyn std::error::Error>> {
        assert_eq!(
            self.store.operation_receipt(&self.operation_id).await?,
            Some(receipt.clone())
        );
        assert_eq!(receipt.operation_id, self.operation_id);
        assert_eq!(receipt.subject_id, self.grant.allocation_id);
        assert_eq!(receipt.semantic_digest, self.grant.semantic_digest);
        assert_eq!(
            receipt
                .authority_witness
                .as_ref()
                .ok_or("missing original authority witness")?
                .boundary,
            VerifiedUseBoundaryV1::DispatchEntry
        );
        let mut expected = self.grant.clone();
        let kind = match self.mutation {
            Mutation::Issue => FleetMutationKindV1::Issue,
            Mutation::Renew | Mutation::LocalRenew => {
                expected.lease_generation = 2;
                expected.expires_at_ms = 7_500;
                FleetMutationKindV1::Renew
            }
            Mutation::Revoke => FleetMutationKindV1::Revoke,
        };
        assert_eq!(receipt.kind, kind);
        assert_eq!(
            self.store
                .allocation_grant(&self.grant.allocation_id)
                .await?,
            (self.mutation != Mutation::Revoke).then_some(expected)
        );
        if self.mutation == Mutation::LocalRenew {
            assert_eq!(
                self.store.pending_local_renewal("execution").await?,
                Some(receipt.clone())
            );
        }
        Ok(())
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn caller_cancellation_keeps_each_real_commit_inside_the_original_revoke_mutex()
-> Result<(), Box<dyn std::error::Error>> {
    for mutation in MUTATIONS {
        let fixture = Fixture::open(mutation).await?;
        let mut pause = fixture.clock.pause_after(/*remaining_samples*/ 1)?;
        let caller = fixture.start();
        pause.entered().await?;
        caller.abort();
        assert!(
            caller
                .await
                .expect_err("caller was cancelled")
                .is_cancelled()
        );
        assert_eq!(
            fixture
                .registry
                .verifier()
                .without_owner_waiting()
                .frontier(),
            Err(AuthorityLeaseError::Unavailable)
        );
        fixture.assert_original_state().await?;
        let registry = Arc::clone(&fixture.registry);
        let (started_tx, started_rx) = tokio::sync::oneshot::channel();
        let revoke = tokio::task::spawn_blocking(move || {
            let _ = started_tx.send(());
            registry.revoke("boundary", /*expected_revision*/ 1, [9; 32])
        });
        tokio::time::timeout(Duration::from_secs(5), started_rx).await??;
        assert!(
            !revoke.is_finished(),
            "revocation crossed an unfinished {mutation:?} commit"
        );
        drop(pause);
        tokio::time::timeout(Duration::from_secs(5), revoke).await???;
        let receipt = fixture
            .store
            .operation_receipt(&fixture.operation_id)
            .await?
            .ok_or("revocation completed before the actual SQL commit")?;
        fixture.assert_committed(&receipt).await?;
        fixture.store.close().await;
    }
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn every_actual_commit_rechecks_owner_time_after_preparation()
-> Result<(), Box<dyn std::error::Error>> {
    for mutation in MUTATIONS {
        let fixture = Fixture::open(mutation).await?;
        let mut pause = fixture.clock.pause_after(/*remaining_samples*/ 1)?;
        let caller = fixture.start();
        pause.entered().await?;
        fixture.clock.now.store(/*val*/ 11_000, Ordering::SeqCst);
        drop(pause);
        assert_eq!(
            tokio::time::timeout(Duration::from_secs(5), caller).await??,
            Err(DurableFleetError::Stale)
        );
        fixture.assert_original_state().await?;
        fixture.store.close().await;
    }
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn revocation_while_waiting_for_sql_writer_denies_every_actual_mutation()
-> Result<(), Box<dyn std::error::Error>> {
    for mutation in MUTATIONS {
        let fixture = Fixture::open(mutation).await?;
        let held = fixture.store.pool.begin_with("BEGIN IMMEDIATE").await?;
        let mut caller = Box::pin(fixture.mutation());
        std::future::poll_fn(|context| {
            assert!(
                caller.as_mut().poll(context).is_pending(),
                "mutation must wait for the held writer lock"
            );
            Poll::Ready(())
        })
        .await;
        let revocation = fixture
            .registry
            .revoke("boundary", /*expected_revision*/ 1, [7; 32])?;
        assert_eq!(revocation.previous_lease_revision, 1);
        assert_eq!(revocation.lease_revision, 2);
        let retained = fixture
            .registry
            .read_revocation("boundary")?
            .ok_or("successful revoke must retain its original tombstone")?;
        assert_eq!(
            retained.revocation.lease_revision,
            revocation.lease_revision
        );
        assert_eq!(retained.revocation.reason_sha256, [7; 32]);
        held.rollback().await?;
        // The original request still names revision 1. Revoke durably advances
        // it to 2, and the existing contract checks revision before tombstones.
        assert_eq!(
            tokio::time::timeout(Duration::from_secs(5), caller).await?,
            Err(DurableFleetError::Authority(
                DurableFleetAuthorityErrorV2::Authority(AuthorityLeaseError::RevisionMismatch)
            ))
        );
        fixture.assert_original_state().await?;
        // A request that names the actual new revision must also be refused.
        // Exercise the same real mutation path, so a stale-revision denial
        // cannot stand in for a functioning revocation gate.
        assert_eq!(
            tokio::time::timeout(
                Duration::from_secs(5),
                fixture.mutation_with_authority_revision(revocation.lease_revision),
            )
            .await?,
            Err(DurableFleetError::Authority(
                DurableFleetAuthorityErrorV2::Authority(AuthorityLeaseError::Revoked)
            ))
        );
        fixture.assert_original_state().await?;
        fixture.store.close().await;
    }
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_deferred_sqlite_commit_failure_requires_original_operation_readback()
-> Result<(), Box<dyn std::error::Error>> {
    for mutation in MUTATIONS {
        let fixture = Fixture::open(mutation).await?;
        sqlx::query("CREATE TABLE fence_commit_parent(id INTEGER PRIMARY KEY)")
            .execute(&fixture.store.pool)
            .await?;
        sqlx::query("CREATE TABLE fence_commit_child(id INTEGER PRIMARY KEY, parent_id INTEGER NOT NULL REFERENCES fence_commit_parent(id) DEFERRABLE INITIALLY DEFERRED)").execute(&fixture.store.pool).await?;
        let trigger = match mutation {
            Mutation::Issue => {
                "CREATE TRIGGER fail_fleet_commit AFTER INSERT ON fleet_grants BEGIN INSERT INTO fence_commit_child VALUES(1, 99); END"
            }
            Mutation::Renew | Mutation::LocalRenew => {
                "CREATE TRIGGER fail_fleet_commit AFTER UPDATE ON fleet_grants BEGIN INSERT INTO fence_commit_child VALUES(1, 99); END"
            }
            Mutation::Revoke => {
                "CREATE TRIGGER fail_fleet_commit AFTER DELETE ON fleet_grants BEGIN INSERT INTO fence_commit_child VALUES(1, 99); END"
            }
        };
        sqlx::query(trigger).execute(&fixture.store.pool).await?;
        assert_eq!(
            tokio::time::timeout(Duration::from_secs(5), fixture.start()).await??,
            Err(DurableFleetError::IndeterminateCommit {
                operation_id: fixture.operation_id.clone(),
                subject_id: fixture.grant.allocation_id.clone()
            })
        );
        fixture.assert_original_state().await?;
        sqlx::query("DROP TRIGGER fail_fleet_commit")
            .execute(&fixture.store.pool)
            .await?;
        let original = tokio::time::timeout(Duration::from_secs(5), fixture.start()).await???;
        fixture.assert_committed(&original).await?;
        fixture.store.close().await;
    }
    Ok(())
}
