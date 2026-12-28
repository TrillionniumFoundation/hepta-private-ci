//! A retained verifier gates the real sealed writer. No mutation capability is
//! fabricated, and the existing SQLite/SSE fixture supplies the physical turn.
use super::*;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::ProductionAuthorityLease;
use codex_hepta_memory::ProductionAuthorityVerifier;
use codex_hepta_memory::ProductionDurableWriter;
use pretty_assertions::assert_eq;
use std::future::Future;
use std::pin::Pin;
use std::sync::Mutex as StdMutex;
use std::sync::mpsc;
use std::task::Context;
use std::task::Waker;
use tokio::sync::oneshot;

struct VerificationGate {
    entered: oneshot::Sender<()>,
    release: mpsc::Receiver<()>,
}

struct GateVerifier {
    inner: Arc<dyn ProductionAuthorityVerifier>,
    pending: StdMutex<Option<VerificationGate>>,
}

struct ReleaseGate(Option<mpsc::SyncSender<()>>);

impl Drop for ReleaseGate {
    fn drop(&mut self) {
        if let Some(release) = self.0.take() {
            // Capacity is one and this owner sends once, including during unwind.
            let _ = release.send(());
        }
    }
}

impl GateVerifier {
    fn arm(&self) -> (oneshot::Receiver<()>, ReleaseGate) {
        let (entered, receiver) = oneshot::channel();
        let (release, wait) = mpsc::sync_channel(/*bound*/ 1);
        let mut pending = self.pending.lock().unwrap();
        assert!(pending.is_none());
        *pending = Some(VerificationGate {
            entered,
            release: wait,
        });
        (receiver, ReleaseGate(Some(release)))
    }
}

impl ProductionAuthorityVerifier for GateVerifier {
    fn verify(
        &self,
        authority: &ProductionAuthorityLease,
        expected_agent: &codex_hepta_contracts::AgentId,
    ) -> std::result::Result<(), String> {
        let pending = self
            .pending
            .lock()
            .map_err(|_| "authored verifier gate poisoned".to_owned())?
            .take();
        if let Some(pending) = pending {
            let _ = pending.entered.send(());
            pending
                .release
                .recv_timeout(Duration::from_secs(/*secs*/ 30))
                .map_err(|error| format!("authored verifier gate: {error}"))?;
        }
        self.inner.verify(authority, expected_agent)
    }
}

async fn gated_writer_fixture(
    temp: &tempfile::TempDir,
) -> Result<(WriterFixture, Arc<GateVerifier>)> {
    let WriterFixture {
        writer,
        reader,
        revoked,
        authority,
        verifier,
        fleet,
    } = writer_fixture(temp).await?;
    let gate = Arc::new(GateVerifier {
        inner: verifier,
        pending: StdMutex::new(/*t*/ None),
    });
    let owner = writer.owner_agent_id().clone();
    drop(writer);
    let store = CognitiveStore::open(&fleet.layout().agent(&owner)).await?;
    let verifier: Arc<dyn ProductionAuthorityVerifier> = gate.clone();
    let writer = Arc::new(
        ProductionDurableWriter::open_with_live_verifier(
            store,
            authority.clone(),
            Arc::clone(&verifier),
            "ordinary-bridge-lease",
            /*generation*/ 1,
        )
        .await?,
    );
    Ok((
        WriterFixture {
            writer,
            reader,
            revoked,
            authority,
            verifier,
            fleet,
        },
        gate,
    ))
}

fn assert_pending<F: Future>(future: Pin<&mut F>) {
    let mut context = Context::from_waker(Waker::noop());
    assert!(future.poll(&mut context).is_pending());
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn writer_wait_releases_selection_data_but_serializes_all_mutations() -> Result<()> {
    let temp = tempfile::TempDir::new()?;
    let (fixture, gate) = gated_writer_fixture(&temp).await?;
    let bridge = host(&fixture.writer);
    let server = start_mock_server().await;
    let policy = Policy::new();
    policy.release.add_permits(/*n*/ 1);
    let test = test_codex()
        .with_extensions(extensions(Arc::clone(&policy)))
        .build_with_auto_env(&server)
        .await?;
    let thread = test.session_configured.thread_id;
    bridge.bind_thread_manager(&test.thread_manager);
    bridge.enable(thread).await?;
    let response = mount_sse_once(
        &server,
        sse(vec![
            ev_response_created("response-serialized"),
            final_answer("final-serialized", "one physical observation"),
            ev_completed("response-serialized"),
        ]),
    )
    .await;
    test.submit_text_turn("retain this physical observation")
        .await?;
    let before = fixture.writer.recovery_anchor().await?;

    let (entered, release) = gate.arm();
    let preparing = {
        let bridge = Arc::clone(&bridge);
        tokio::spawn(async move { bridge.prepare(thread).await })
    };
    timeout(Duration::from_secs(/*secs*/ 30), entered).await??;
    {
        let selection = bridge
            .selection
            .try_lock()
            .expect("external preparation must not retain the selection data lock");
        assert!(matches!(
            &selection.as_ref().unwrap().material,
            Material::Prepared { query, .. } if query.is_none()
        ));
    }
    let mut disable = Box::pin(bridge.disable(thread));
    let mut enable = Box::pin(bridge.enable(thread));
    let mut another_prepare = Box::pin(bridge.prepare(thread));
    assert_pending(disable.as_mut());
    assert_pending(enable.as_mut());
    assert_pending(another_prepare.as_mut());
    // Cancelling queued callers cannot discard the in-flight frozen material.
    drop(disable);
    drop(enable);
    drop(another_prepare);
    drop(release);
    let query = timeout(Duration::from_secs(/*secs*/ 30), preparing).await???;
    assert_eq!(bridge.prepare(thread).await?, query);
    assert_eq!(fixture.writer.recovery_anchor().await?, before);
    assert_eq!(response.requests().len(), 1);

    let (entered, release) = gate.arm();
    let committing = {
        let bridge = Arc::clone(&bridge);
        let query = query.clone();
        tokio::spawn(async move { bridge.commit(thread, &query).await })
    };
    timeout(Duration::from_secs(/*secs*/ 30), entered).await??;
    {
        let selection = bridge
            .selection
            .try_lock()
            .expect("external commit must not retain the selection data lock");
        let Material::Submitted(submitted) = &selection.as_ref().unwrap().material else {
            panic!("commit must install Submitted before entering the real writer");
        };
        assert_eq!(submitted, &query);
    }
    let mut disable = Box::pin(bridge.disable(thread));
    let mut enable = Box::pin(bridge.enable(thread));
    let mut another_prepare = Box::pin(bridge.prepare(thread));
    let mut duplicate_commit = Box::pin(bridge.commit(thread, &query));
    assert_pending(disable.as_mut());
    assert_pending(enable.as_mut());
    assert_pending(another_prepare.as_mut());
    assert_pending(duplicate_commit.as_mut());
    drop(enable);
    drop(another_prepare);
    drop(duplicate_commit);
    drop(release);
    let acknowledgement = timeout(Duration::from_secs(/*secs*/ 30), committing).await???;
    assert_eq!(
        timeout(Duration::from_secs(/*secs*/ 30), disable).await??,
        Some(query.clone())
    );
    assert_eq!(bridge.read_commit(&query).await?, Some(acknowledgement));
    assert_eq!(response.requests().len(), 1);
    assert_eq!(policy.calls.load(Ordering::SeqCst), 1);
    Ok(())
}
