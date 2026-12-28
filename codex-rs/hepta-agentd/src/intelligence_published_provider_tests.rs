//! Actual journal receipts cross the configured qualified provider boundary.
//! The existing test serving profile and synthetic qualification remain fixtures.

use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Duration;

use codex_hepta_learning_ledger::RunStartAppendDisposition;
use codex_hepta_learning_ledger::RunStartAppendReceipt;
use codex_hepta_learning_ledger::RunStartRecovery;
use pretty_assertions::assert_eq;

use super::*;
use crate::AgentdContextualPhysicalInvocationV1;
use crate::AgentdContextualQualifiedInvocationV1;
use crate::AgentdIntelligenceInvocationContextV1;
use crate::AgentdPublishedRunStartV1;

#[derive(Clone, Debug, Eq, PartialEq)]
struct PublicationFacts {
    identity: AgentdIdentity,
    record: RunStartRecordV1,
    publication: RunStartAppendReceipt,
}

impl PublicationFacts {
    fn observe(published: &AgentdPublishedRunStartV1<'_>) -> Self {
        Self {
            identity: published.identity().clone(),
            record: published.record().clone(),
            publication: published.publication().clone(),
        }
    }
}

fn original_replay(host: &Fixture, record: &RunStartRecordV1) -> RunStartAppendReceipt {
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .open(
            host.state
                .identity()
                .home_root
                .join("product-run-start.journal"),
        )
        .unwrap();
    let mut journal = DurableRunStartJournal::recover(
        file,
        Digest32::of_bytes(b"product ObjectiveStart fixture"),
        /*max_records*/ 4,
        RunStartRecovery::Unacknowledged,
    )
    .unwrap();
    let publication = journal
        .append(journal.head_digest(), record.clone())
        .unwrap();
    assert_eq!(
        publication.disposition,
        RunStartAppendDisposition::IdempotentReplay
    );
    publication
}

struct PublishedProductProvider {
    expected: PublicationFacts,
    product: Mutex<Option<AgentdProductQualifiedInvocationV1>>,
    calls: AtomicUsize,
}

impl AgentdIntelligenceInvocationProviderV1 for PublishedProductProvider {
    fn build(
        &self,
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        panic!("typed qualified publication must not call legacy build");
    }

    fn build_product_qualified_in_context(
        &self,
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
        _context: &AgentdIntelligenceInvocationContextV1,
    ) -> Result<AgentdContextualQualifiedInvocationV1, AgentdError> {
        panic!("configured publication must reach the typed provider override");
    }

    fn build_published_product_qualified_in_context(
        &self,
        published: &AgentdPublishedRunStartV1<'_>,
        context: &AgentdIntelligenceInvocationContextV1,
    ) -> Result<AgentdContextualQualifiedInvocationV1, AgentdError> {
        context.require_record(published.record())?;
        assert_eq!(PublicationFacts::observe(published), self.expected);
        self.calls.fetch_add(/*val*/ 1, Ordering::SeqCst);
        Ok(AgentdContextualQualifiedInvocationV1::without_semantics(
            self.product.lock().unwrap().take().unwrap(),
        ))
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn configured_qualified_provider_receives_original_publication_and_reaches_admission() {
    let (host, product, record) = configured_fixture().await;
    let publication = original_replay(&host, &record);
    let published = AgentdPublishedRunStartV1::from_fixture_publication(
        host.state.identity(),
        &record,
        &publication,
    )
    .unwrap();
    let provider = Arc::new(PublishedProductProvider {
        expected: PublicationFacts::observe(&published),
        product: Mutex::new(Some(product)),
        calls: AtomicUsize::new(/*v*/ 0),
    });
    assert!(
        host.state
            .intelligence_invocation
            .set(provider.clone())
            .is_ok()
    );
    let admission = host
        .state
        .start_canonical_intelligence(&published)
        .await
        .unwrap()
        .unwrap();
    assert_eq!(admission.disposition(), "canonical_ready");
    assert_eq!(provider.calls.load(Ordering::SeqCst), 1);
    assert_eq!(host.state.active_run_count().unwrap(), 1);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn published_default_preserves_existing_product_qualification() {
    let (host, product, record) = configured_fixture().await;
    let publication = original_replay(&host, &record);
    let published = AgentdPublishedRunStartV1::from_fixture_publication(
        host.state.identity(),
        &record,
        &publication,
    )
    .unwrap();
    assert!(
        host.state
            .intelligence_invocation
            .set(Arc::new(ProductProvider(Mutex::new(Some(product))),))
            .is_ok()
    );
    let admission = host
        .state
        .start_canonical_intelligence(&published)
        .await
        .unwrap()
        .unwrap();
    assert_eq!(admission.disposition(), "canonical_ready");
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn published_default_refuses_a_legacy_only_provider() {
    let (host, _product, record) = configured_fixture().await;
    let publication = original_replay(&host, &record);
    let published = AgentdPublishedRunStartV1::from_fixture_publication(
        host.state.identity(),
        &record,
        &publication,
    )
    .unwrap();
    assert!(
        host.state
            .intelligence_invocation
            .set(Arc::new(LegacyOnlyProvider))
            .is_ok()
    );
    assert!(matches!(
        host.state.start_canonical_intelligence(&published).await,
        Err(AgentdError::Invalid(code))
            if code == "agentd.intelligence.product_qualification_required"
    ));
    assert_eq!(host.state.active_run_count().unwrap(), 0);
}

struct PhysicalProviderWait {
    entered: tokio::sync::oneshot::Sender<()>,
    release: std::sync::mpsc::Receiver<()>,
}

struct BlockingPhysicalProvider {
    expected: PublicationFacts,
    wait: Mutex<Option<PhysicalProviderWait>>,
    finished: Arc<AtomicBool>,
}

impl AgentdIntelligenceInvocationProviderV1 for BlockingPhysicalProvider {
    fn build(
        &self,
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        panic!("physical publication must not call legacy build");
    }

    fn build_physical_product_qualified_in_context(
        &self,
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
        _context: &AgentdIntelligenceInvocationContextV1,
    ) -> Result<AgentdContextualPhysicalInvocationV1, AgentdError> {
        panic!("physical publication must reach its typed provider override");
    }

    fn build_published_physical_product_qualified_in_context(
        &self,
        published: &AgentdPublishedRunStartV1<'_>,
        context: &AgentdIntelligenceInvocationContextV1,
    ) -> Result<AgentdContextualPhysicalInvocationV1, AgentdError> {
        context.require_record(published.record())?;
        context.require_writer()?;
        assert_eq!(PublicationFacts::observe(published), self.expected);
        let deadline = context.deadline();
        let wait = self.wait.lock().unwrap().take().unwrap();
        wait.entered.send(()).unwrap();
        wait.release
            .recv_timeout(Duration::from_secs(/*secs*/ 3))
            .unwrap();
        context.require_record(published.record())?;
        assert_eq!(context.deadline(), deadline);
        assert_eq!(PublicationFacts::observe(published), self.expected);
        self.finished.store(true, Ordering::SeqCst);
        Err(AgentdError::Invalid(
            "observed original physical publication".into(),
        ))
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn published_physical_provider_retains_original_facts_and_writer_after_cancellation() {
    let (host, _product, record) = configured_fixture().await;
    let publication = original_replay(&host, &record);
    let identity = host.state.identity().clone();
    let writer_path = identity.home_root.join("published-provider-writer");
    let writer = Arc::new(
        OpenOptions::new()
            .read(true)
            .write(true)
            .create_new(true)
            .open(&writer_path)
            .unwrap(),
    );
    writer.try_lock().unwrap();
    let weak = Arc::downgrade(&writer);
    let contender = OpenOptions::new()
        .read(true)
        .write(true)
        .open(&writer_path)
        .unwrap();
    let (entered, reached) = tokio::sync::oneshot::channel();
    let (release, blocked) = std::sync::mpsc::channel();
    let finished = Arc::new(AtomicBool::new(/*v*/ false));
    let provider: Arc<dyn AgentdIntelligenceInvocationProviderV1> =
        Arc::new(BlockingPhysicalProvider {
            expected: PublicationFacts {
                identity: identity.clone(),
                record: record.clone(),
                publication: publication.clone(),
            },
            wait: Mutex::new(Some(PhysicalProviderWait {
                entered,
                release: blocked,
            })),
            finished: Arc::clone(&finished),
        });
    let runner = Arc::clone(host.state.intelligence_product.get().unwrap());
    let task = tokio::spawn(async move {
        let published =
            AgentdPublishedRunStartV1::from_fixture_publication(&identity, &record, &publication)
                .unwrap();
        runner
            .build_host_published_contextual_physical_invocation(provider, &published, writer)
            .await
    });
    tokio::time::timeout(Duration::from_secs(/*secs*/ 3), reached)
        .await
        .unwrap()
        .unwrap();
    task.abort();
    assert!(matches!(task.await, Err(error) if error.is_cancelled()));
    assert!(weak.upgrade().is_some());
    assert!(matches!(
        contender.try_lock(),
        Err(std::fs::TryLockError::WouldBlock)
    ));
    release.send(()).unwrap();
    tokio::time::timeout(Duration::from_secs(/*secs*/ 3), async {
        while weak.upgrade().is_some() {
            tokio::task::yield_now().await;
        }
        // The strong count reaches zero before File::drop closes the
        // descriptor. Observe the lock itself within the same deadline.
        loop {
            match contender.try_lock() {
                Ok(()) => break,
                Err(std::fs::TryLockError::WouldBlock) => tokio::task::yield_now().await,
                Err(error) => panic!("writer release failed: {error}"),
            }
        }
    })
    .await
    .unwrap();
    assert!(finished.load(Ordering::SeqCst));
    contender.unlock().unwrap();
}
