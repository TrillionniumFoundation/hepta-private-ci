//! The original Source pre-SQL wait scenario, separate from the Current final-check rendezvous.

use super::*;
use pretty_assertions::assert_eq;

struct RetirementVerifier {
    revoked: AtomicBool,
    checks: AtomicUsize,
    checked: Mutex<Option<oneshot::Sender<()>>>,
    resume: Mutex<mpsc::Receiver<()>>,
}

impl ProductionAuthorityVerifier for RetirementVerifier {
    fn verify(
        &self,
        _authority: &ProductionAuthorityLease,
        _owner: &AgentId,
    ) -> Result<(), String> {
        if self.revoked.load(Ordering::SeqCst) {
            return Err("original issuer revoked the source lease".to_string());
        }
        if self.checks.fetch_add(1, Ordering::SeqCst) == 0 {
            self.checked
                .lock()
                .map_err(|error| error.to_string())?
                .take()
                .ok_or_else(|| "missing authority-check notification".to_string())?
                .send(())
                .map_err(|_| "authority-check observer closed".to_string())?;
            // Pause the first pre-SQLite issuer observation. The final check
            // after the held prefix transaction must see later revocation.
            tokio::task::block_in_place(|| {
                self.resume
                    .lock()
                    .map_err(|error| error.to_string())?
                    .recv_timeout(Duration::from_secs(5))
                    .map_err(|error| error.to_string())
            })?;
        }
        Ok(())
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn retirement_rechecks_original_live_authority_after_sqlite_awaits() -> TestResult {
    let directory = tempfile::tempdir()?;
    let mut fixture = Fixture::open(directory.path()).await?;
    let queued = fixture.prepare(OPERATION, /*sequence*/ 1).await?;
    let (binding, signed) = fixture.signed(&queued, /*nonce*/ 41).await?;
    fixture
        .dispatcher
        .dispatch(&fixture.writer, &signed, &binding, queued)
        .await?;
    let (checked_tx, checked_rx) = oneshot::channel();
    let (resume_tx, resume_rx) = mpsc::sync_channel(1);
    let verifier = Arc::new(RetirementVerifier {
        revoked: AtomicBool::new(false),
        checks: AtomicUsize::new(0),
        checked: Mutex::new(Some(checked_tx)),
        resume: Mutex::new(resume_rx),
    });
    Arc::get_mut(&mut fixture.writer)
        .ok_or("fixture writer unexpectedly shared")?
        .live_verifier = Some(verifier.clone());
    let through = fixture.request(/*sequence*/ 1)?.delivery;
    let writer = fixture.writer.clone();
    let target = fixture.target.clone();
    let mut retirement =
        tokio::spawn(async move { writer.retire_hos2_through(&target, &through).await });
    tokio::time::timeout(Duration::from_secs(5), checked_rx).await??;
    // The first issuer observation is paused before any SQLite checkout.
    assert!(
        !retirement.is_finished(),
        "retirement crossed the paused issuer check before revocation"
    );
    // Exhaust this writer's actual owning pool so the following SQLite await
    // cannot complete before revocation. The held connections are the fence.
    let mut held = Vec::new();
    for _ in 0..fixture.writer.store.pool.options().get_max_connections() {
        held.push(
            tokio::time::timeout(Duration::from_secs(5), fixture.writer.store.pool.acquire())
                .await??,
        );
    }
    resume_tx.send(())?;
    let blocked = tokio::time::timeout(Duration::from_millis(20), &mut retirement).await;
    assert!(
        blocked.is_err(),
        "retirement must await held SQLite connections; observed {blocked:?}"
    );
    verifier.revoked.store(true, Ordering::SeqCst);
    drop(held);
    let result = tokio::time::timeout(Duration::from_secs(5), retirement).await??;
    assert!(matches!(
        result,
        Err(ProductionWriterError::AuthorityRejected(_))
    ));
    assert_eq!(fixture.device.retire_calls.load(Ordering::SeqCst), 0);
    Ok(())
}
