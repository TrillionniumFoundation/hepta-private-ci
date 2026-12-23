use super::*;
use pretty_assertions::assert_eq;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::sync::mpsc;
use tokio::sync::oneshot;

struct ReadGate {
    entered: Mutex<Option<oneshot::Sender<(std::thread::ThreadId, StableId)>>>,
    release: Mutex<mpsc::Receiver<()>>,
}

struct GatedOracle {
    inner: FileBackedFreshnessOracleV1,
    gate: Option<Arc<ReadGate>>,
}

impl CanonicalFreshnessOracleV1 for GatedOracle {
    fn current(
        &mut self,
        owner: &StableId,
    ) -> Result<CurrentOwnerStateV1, CanonicalIntelligenceError> {
        if let Some(gate) = self.gate.take() {
            if let Some(entered) = gate.entered.lock().unwrap().take() {
                let _ = entered.send((std::thread::current().id(), owner.clone()));
            }
            // Bound the test fixture itself, including a regression that runs
            // this synchronous read on the single async thread.
            gate.release
                .lock()
                .unwrap()
                .recv_timeout(Duration::from_secs(10))
                .map_err(|_| CanonicalIntelligenceError::FreshnessUnavailable(owner.clone()))?;
        }
        self.inner.current(owner)
    }
}

#[derive(Clone)]
struct OracleFactory {
    path: PathBuf,
    blocked_instance: usize,
    instances: Arc<AtomicUsize>,
    gate: Arc<ReadGate>,
}

impl OracleFactory {
    fn make(&self) -> GatedOracle {
        let index = self.instances.fetch_add(1, Ordering::SeqCst);
        GatedOracle {
            inner: FileBackedFreshnessOracleV1::new(self.path.clone(), authority_verifier()),
            gate: (index == self.blocked_instance).then(|| Arc::clone(&self.gate)),
        }
    }
}

async fn require_released(runner: &AgentdIntelligenceProductRunnerV1) {
    timeout(Duration::from_secs(5), async {
        while runner.worker_slots.available_permits() != MAX_CANONICAL_OWNER_WORKERS {
            tokio::task::yield_now().await;
        }
    })
    .await
    .expect("real read worker finished and released its slot");
}

#[tokio::test(flavor = "current_thread")]
async fn initial_and_final_freshness_reads_timeout_without_releasing_live_slots() {
    for blocked_instance in [0, 1] {
        let (value, trust) = signed::signed_fixture();
        let directory = tempfile::tempdir().expect("authority directory");
        let path = directory.path().join("authority.json");
        write_authority_file(
            &path,
            &value.owners,
            value.request.snapshot.revocation_frontier_digest(),
        );
        let runner = Arc::new(
            AgentdIntelligenceProductRunnerV1::new(path.clone(), authority_verifier())
                .expect("runner")
                .with_evaluation_trust(trust)
                .expect("host trust"),
        );
        let (entered_tx, entered_rx) = oneshot::channel();
        let (release_tx, release_rx) = mpsc::sync_channel(/*bound*/ 1);
        let factory = OracleFactory {
            path,
            blocked_instance,
            instances: Arc::new(AtomicUsize::default()),
            gate: Arc::new(ReadGate {
                entered: Mutex::new(Some(entered_tx)),
                release: Mutex::new(release_rx),
            }),
        };
        let instances = Arc::clone(&factory.instances);
        let active = Arc::clone(&runner);
        let deadline =
            AgentdInvocationDeadlineV1::for_budget(2_000_000).expect("absolute deadline");
        let task = tokio::spawn(async move {
            active
                .prepare_with_oracles(
                    value.request,
                    value.inputs,
                    /*generation*/ 1,
                    digest("freshness-test-fence").to_string(),
                    deadline,
                    move || factory.make(),
                )
                .await
        });
        let (thread, owner) = timeout(Duration::from_secs(5), entered_rx)
            .await
            .expect("read entered")
            .expect("worker signal");
        assert_ne!(thread, std::thread::current().id());
        assert_eq!(
            owner,
            id(if blocked_instance == 0 {
                "learning.eval"
            } else {
                "objective.compiler"
            })
        );
        let outcome = timeout(Duration::from_secs(3), task)
            .await
            .expect("caller remains responsive")
            .expect("prepare task");
        assert!(
            matches!(outcome, Err(AgentdIntelligenceProductError::TimedOut)),
            "late currentness cannot publish Ready: {outcome:?}"
        );
        assert_eq!(
            runner.worker_slots.available_permits(),
            MAX_CANONICAL_OWNER_WORKERS - 1
        );
        assert_eq!(instances.load(Ordering::SeqCst), blocked_instance + 1);
        release_tx.send(()).expect("release the still-running read");
        require_released(&runner).await;
    }
}

#[tokio::test(flavor = "current_thread")]
async fn final_worker_rechecks_currentness_after_owner_preparation() {
    let (value, trust) = signed::signed_fixture();
    let directory = tempfile::tempdir().expect("authority directory");
    let path = directory.path().join("authority.json");
    write_authority_file(
        &path,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let owners = value.owners.clone();
    let runner = Arc::new(
        AgentdIntelligenceProductRunnerV1::new(path.clone(), authority_verifier())
            .expect("runner")
            .with_evaluation_trust(trust)
            .expect("host trust"),
    );
    let (entered_tx, entered_rx) = oneshot::channel();
    let (release_tx, release_rx) = mpsc::sync_channel(/*bound*/ 1);
    let factory = OracleFactory {
        path: path.clone(),
        blocked_instance: 1,
        instances: Arc::new(AtomicUsize::default()),
        gate: Arc::new(ReadGate {
            entered: Mutex::new(Some(entered_tx)),
            release: Mutex::new(release_rx),
        }),
    };
    let instances = Arc::clone(&factory.instances);
    let active = Arc::clone(&runner);
    let deadline = AgentdInvocationDeadlineV1::for_budget(10_000_000).expect("absolute deadline");
    let task = tokio::spawn(async move {
        active
            .prepare_with_oracles(
                value.request,
                value.inputs,
                /*generation*/ 1,
                digest("freshness-test-fence").to_string(),
                deadline,
                move || factory.make(),
            )
            .await
    });
    let (thread, owner) = timeout(Duration::from_secs(5), entered_rx)
        .await
        .expect("post-await read entered")
        .expect("worker signal");
    assert_ne!(thread, std::thread::current().id());
    assert_eq!(owner, id("objective.compiler"));
    assert_eq!(instances.load(Ordering::SeqCst), 2);
    // This is a new correctly signed currentness state, not a disabled verifier.
    write_authority_file(&path, &owners, digest("revoked-after-preparation"));
    release_tx.send(()).expect("allow final signed read");
    let outcome = timeout(Duration::from_secs(5), task)
        .await
        .expect("bounded completion")
        .expect("prepare task");
    assert!(
        matches!(outcome, Err(AgentdIntelligenceProductError::Canonical(
        CanonicalIntelligenceError::RevocationFrontierDrift(ref owner)
    )) if owner == &id("objective.compiler")),
        "stale Ready rejected: {outcome:?}"
    );
    require_released(&runner).await;
}
