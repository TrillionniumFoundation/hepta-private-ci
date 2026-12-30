use std::future::Future;
use std::future::poll_fn;
use std::os::unix::fs::PermissionsExt;
use std::sync::Arc;
use std::task::Poll;
use std::time::Duration;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use tempfile::TempDir;
use tokio::sync::oneshot;

use super::*;
use crate::PolicyEffect;

pub(super) const OWNER: &str = "owner:host-regression";

pub(super) type FixtureResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

pub(super) struct Fixture {
    _root: TempDir,
    pub(super) database: PathBuf,
    pub(super) checkpoint: PathBuf,
    pub(super) initial: AuthorityCheckpoint,
}

impl Fixture {
    pub(super) async fn new() -> FixtureResult<Self> {
        let root = TempDir::new()?;
        let base = root.path().canonicalize()?;
        let db_dir = base.join("database");
        let witness_dir = base.join("witness");
        std::fs::create_dir(&db_dir)?;
        std::fs::create_dir(&witness_dir)?;
        std::fs::set_permissions(
            &witness_dir,
            std::fs::Permissions::from_mode(/*mode*/ 0o700),
        )?;
        let database = db_dir.join("authbus.sqlite");
        let checkpoint = witness_dir.join("checkpoint.json");
        let store = AuthBusAuthorityStore::open(&database).await?;
        let initial = AuthorityCheckpoint {
            generation: 1,
            digest: store.authority_frontier_digest().await?,
        };
        store.pool.close().await;
        write_private_atomic(&checkpoint, OWNER, initial, &FileCheckpointBarrier)?;
        Ok(Self {
            _root: root,
            database,
            checkpoint,
            initial,
        })
    }

    pub(super) async fn open(&self) -> Result<AuthBusAuthorityHost, AuthBusAuthorityError> {
        AuthBusAuthorityHost::open(&self.database, self.checkpoint.clone(), OWNER).await
    }
}

pub(super) fn policy(name: &str) -> FixtureResult<PolicySpec> {
    Ok(PolicySpec {
        policy_id: StableId::new(format!("policy:{name}"))?,
        principal: StableId::new(format!("principal:{name}"))?,
        action: StableId::new("action:host-regression")?,
        scope_digest: Digest32::of_bytes(name.as_bytes()),
        effect: PolicyEffect::Allow,
        not_before_ms: 1,
        expires_at_ms: 10_000,
    })
}

pub(super) fn time(revision: u64) -> FixtureResult<TrustedTimeSample> {
    Ok(TrustedTimeSample::new(
        /*wall_time_ms*/ revision + 100,
        revision,
        Digest32::of_bytes(format!("host-time:{revision}").as_bytes()),
    )?)
}

pub(super) async fn bounded<T>(
    future: impl Future<Output = T>,
) -> Result<T, tokio::time::error::Elapsed> {
    tokio::time::timeout(Duration::from_secs(/*secs*/ 15), future).await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn concurrent_host_mutations_wait_for_the_complete_owner_sequence() {
    let fixture = Fixture::new().await.unwrap();
    let host = Arc::new(fixture.open().await.unwrap());
    let first_host = Arc::clone(&host);
    let (committed_tx, committed_rx) = oneshot::channel();
    let (release_tx, release_rx) = oneshot::channel();
    let first = tokio::spawn(async move {
        first_host
            .mutate(async {
                let value = first_host
                    .store
                    .create_policy(policy("first").unwrap(), time(/*revision*/ 1).unwrap())
                    .await?;
                committed_tx.send(()).unwrap();
                bounded(release_rx).await.unwrap().unwrap();
                Ok(value)
            })
            .await
    });
    bounded(committed_rx).await.unwrap().unwrap();
    assert!(host.mutation.try_acquire().is_err());
    assert_eq!(host.checkpoint.read().unwrap(), fixture.initial);

    {
        let mut second = std::pin::pin!(
            host.create_policy(policy("second").unwrap(), time(/*revision*/ 2).unwrap())
        );
        assert!(
            poll_fn(|cx| Poll::Ready(second.as_mut().poll(cx)))
                .await
                .is_pending()
        );
        let count: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM authbus_policy")
            .fetch_one(&host.store.pool)
            .await
            .unwrap();
        assert_eq!(count, 1);
        release_tx.send(()).unwrap();
        bounded(first).await.unwrap().unwrap().unwrap();
        bounded(second).await.unwrap().unwrap();
    }
    let snapshot = host
        .operational_snapshot(/*expiry_cutoff_ms*/ 0)
        .await
        .unwrap();
    assert!(!snapshot.checkpoint_dirty);
    assert_eq!(snapshot.frontier_digest, snapshot.checkpoint.digest);
    assert_eq!(host.checkpoint.read().unwrap(), snapshot.checkpoint);
    host.store.pool.close().await;
    drop(host);
    let reopened = fixture.open().await.unwrap();
    assert_eq!(
        reopened
            .operational_snapshot(/*expiry_cutoff_ms*/ 0)
            .await
            .unwrap(),
        snapshot
    );
}

#[tokio::test]
async fn next_mutation_finishes_a_published_frontier_before_changing_it() {
    let fixture = Fixture::new().await.unwrap();
    let host = fixture.open().await.unwrap();
    {
        let _owner = host.mutation.acquire().await.unwrap();
        host.store
            .create_policy(policy("first").unwrap(), time(/*revision*/ 1).unwrap())
            .await
            .unwrap();
        let next = host
            .store
            .reconcile_authority_checkpoint(fixture.initial)
            .await
            .unwrap()
            .unwrap();
        host.checkpoint.replace(fixture.initial, next).unwrap();
        // A cancellation here leaves the witness one step ahead of SQLite.
        assert_eq!(
            host.store.authority_checkpoint().await.unwrap(),
            Some(fixture.initial)
        );
    }
    host.create_policy(policy("second").unwrap(), time(/*revision*/ 2).unwrap())
        .await
        .unwrap();
    let snapshot = host
        .operational_snapshot(/*expiry_cutoff_ms*/ 0)
        .await
        .unwrap();
    assert!(!snapshot.checkpoint_dirty);
    assert_eq!(snapshot.checkpoint.generation, 3);
    assert_eq!(snapshot.frontier_digest, snapshot.checkpoint.digest);
    assert_eq!(host.checkpoint.read().unwrap(), snapshot.checkpoint);
}

#[tokio::test]
async fn mutation_and_checkpoint_errors_both_survive() {
    let fixture = Fixture::new().await.unwrap();
    let host = fixture.open().await.unwrap();
    host.create_policy(policy("duplicate").unwrap(), time(/*revision*/ 1).unwrap())
        .await
        .unwrap();
    let error = host
        .mutate(async {
            let result = host
                .store
                .create_policy(policy("duplicate").unwrap(), time(/*revision*/ 2).unwrap())
                .await;
            // Only this fixture's witness is removed, after the actual body error.
            std::fs::remove_file(&fixture.checkpoint).unwrap();
            result
        })
        .await
        .unwrap_err();
    let AuthBusAuthorityError::MutationAndCheckpoint {
        primary,
        checkpoint,
    } = error
    else {
        panic!("expected the original mutation error plus the checkpoint error");
    };
    assert!(matches!(*primary, AuthBusAuthorityError::AlreadyExists));
    assert!(matches!(*checkpoint, AuthBusAuthorityError::Storage(_)));
    assert_eq!(
        host.store.last_trusted_time().await.unwrap(),
        Some(time(/*revision*/ 2).unwrap())
    );
}
