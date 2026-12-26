//! Both HOS2 reads must recheck the actual issuer after their final SQL wait.

use super::*;
use pretty_assertions::assert_eq;
use std::sync::Mutex;
use std::sync::mpsc;
use tokio::sync::oneshot;

struct ObservationRecheckVerifier {
    revoked: AtomicBool,
    checks: AtomicUsize,
    checked: Mutex<Option<oneshot::Sender<()>>>,
    resume: Mutex<mpsc::Receiver<()>>,
}

impl ProductionAuthorityVerifier for ObservationRecheckVerifier {
    fn verify(&self, authority: &ProductionAuthorityLease, owner: &AgentId) -> Result<(), String> {
        Verifier.verify(authority, owner)?;
        if self.revoked.load(Ordering::SeqCst) {
            return Err("original HOS2 observation issuer revoked".to_string());
        }
        // The first check precedes acquisition, the second is inside the
        // original read transaction, and this third check follows rollback.
        if self.checks.fetch_add(1, Ordering::SeqCst) == 2 {
            self.checked
                .lock()
                .map_err(|error| error.to_string())?
                .take()
                .ok_or_else(|| "missing final observation-check notification".to_string())?
                .send(())
                .map_err(|_| "final observation-check receiver closed".to_string())?;
            tokio::task::block_in_place(|| {
                self.resume
                    .lock()
                    .map_err(|error| error.to_string())?
                    .recv_timeout(Duration::from_secs(/*secs*/ 5))
                    .map_err(|error| error.to_string())
            })?;
        }
        Ok(())
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn hos2_observations_recheck_issuer_after_post_rollback_sqlite_wait() -> TestResult {
    for next_sequence in [false, true] {
        let directory = tempfile::tempdir()?;
        let mut fixture = Fixture::open(directory.path()).await?;
        let queued = fixture.prepare(OPERATION, /*sequence*/ 1).await?;
        let (binding, signed) = fixture.signed(&queued, /*nonce*/ 61).await?;
        fixture
            .dispatcher
            .dispatch(&fixture.writer, &signed, &binding, queued)
            .await?;
        assert_eq!(
            fixture
                .writer
                .retained_hos2_terminal(OPERATION)
                .await?
                .state,
            LocalOutcomeState::Committed
        );
        assert_eq!(
            fixture
                .writer
                .next_hos2_delivery_sequence([1; 16], [2; 16])
                .await?,
            2
        );
        let before = fixture.writer.store.recovery_anchor().await?;
        let calls_before = (
            fixture.device.calls.load(Ordering::SeqCst),
            fixture.device.queries.load(Ordering::SeqCst),
            fixture.device.retire_calls.load(Ordering::SeqCst),
        );
        let (checked_tx, checked_rx) = oneshot::channel();
        let (resume_tx, resume_rx) = mpsc::sync_channel(/*bound*/ 1);
        let verifier = Arc::new(ObservationRecheckVerifier {
            revoked: AtomicBool::new(false),
            checks: AtomicUsize::new(0),
            checked: Mutex::new(Some(checked_tx)),
            resume: Mutex::new(resume_rx),
        });
        Arc::get_mut(&mut fixture.writer)
            .ok_or("fixture writer unexpectedly shared")?
            .live_verifier = Some(verifier.clone());
        let writer = fixture.writer.clone();
        let mut observation = tokio::spawn(async move {
            if next_sequence {
                writer
                    .next_hos2_delivery_sequence([1; 16], [2; 16])
                    .await
                    .map(|_| ())
            } else {
                writer.retained_hos2_terminal(OPERATION).await.map(|_| ())
            }
        });
        tokio::time::timeout(Duration::from_secs(/*secs*/ 5), checked_rx).await??;
        assert!(!observation.is_finished());
        assert_eq!(verifier.checks.load(Ordering::SeqCst), 3);

        // Rollback has acknowledged. Exhaust the same observation pool
        // before allowing the final verifier to return.
        let pool = fixture.writer.store.observation_pool();
        let mut held = Vec::new();
        for _ in 0..pool.options().get_max_connections() {
            held.push(
                tokio::time::timeout(Duration::from_secs(/*secs*/ 5), pool.acquire()).await??,
            );
        }
        assert_eq!(pool.num_idle(), 0);
        resume_tx.send(())?;
        let blocked =
            tokio::time::timeout(Duration::from_millis(/*millis*/ 20), &mut observation).await;
        assert!(
            blocked.is_err(),
            "observation must await held SQLite connections; observed {blocked:?}"
        );
        verifier.revoked.store(true, Ordering::SeqCst);
        drop(held);
        let result = tokio::time::timeout(Duration::from_secs(/*secs*/ 5), observation).await??;
        assert!(matches!(
            result,
            Err(ProductionWriterError::AuthorityRejected(reason))
                if reason == "original HOS2 observation issuer revoked"
        ));
        assert_eq!(fixture.writer.store.recovery_anchor().await?, before);
        assert_eq!(
            (
                fixture.device.calls.load(Ordering::SeqCst),
                fixture.device.queries.load(Ordering::SeqCst),
                fixture.device.retire_calls.load(Ordering::SeqCst),
            ),
            calls_before
        );
    }
    Ok(())
}
