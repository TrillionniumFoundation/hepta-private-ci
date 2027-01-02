//! Real writer-owner checks after the existing whole-operation semaphore wait.
//! These are fixture clocks, not a claim of trusted deployment time.

use std::future::Future;
use std::pin::Pin;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::task::Poll;

use anyhow::Result;
use codex_hepta_cognitive_store::ProductionWriterError;
use codex_hepta_compact_engine::durable_v2::CompactionCoordinatorErrorV2;
use codex_hepta_compact_engine::durable_v2::DurableCompactionError;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_types::Digest32;

use super::compaction_recovery_test_support::FixtureClock;
use super::compaction_recovery_test_support::REVOKED;
use super::compaction_recovery_test_support::RuntimeFixture;
use crate::AgentdError;

struct ObservedClock<'a> {
    inner: &'a FixtureClock,
    samples: AtomicUsize,
}

impl AuthorityClock for ObservedClock<'_> {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        self.samples.fetch_add(1, Ordering::SeqCst);
        self.inner.now_unix_ms()
    }
}

async fn poll_once<F: Future>(future: Pin<&mut F>) -> Poll<F::Output> {
    let mut future = future;
    std::future::poll_fn(|context| Poll::Ready(future.as_mut().poll(context))).await
}

#[tokio::test]
async fn whole_operation_wait_retains_the_same_clock_and_rejects_millisecond_rollback() -> Result<()>
{
    let fixture = RuntimeFixture::new().await?;
    let start_ms = fixture.clock.0.load(Ordering::SeqCst) + 500;
    fixture.clock.0.store(start_ms, Ordering::SeqCst);
    let before = fixture.writer.writer().recovery_anchor().await?;
    let held = fixture
        .compaction
        .hold_mutation_operation_for_test()
        .await?;
    let clock = ObservedClock {
        inner: fixture.clock.as_ref(),
        samples: AtomicUsize::new(0),
    };
    let operation = fixture
        .compaction
        .release_source_retention_with_clock(Digest32::of_bytes(b"no checkpoint admitted"), &clock);
    tokio::pin!(operation);
    assert!(poll_once(operation.as_mut()).await.is_pending());
    assert_eq!(clock.samples.load(Ordering::SeqCst), 1);
    assert!(poll_once(operation.as_mut()).await.is_pending());
    assert_eq!(clock.samples.load(Ordering::SeqCst), 1);
    fixture.clock.0.store(start_ms - 1, Ordering::SeqCst);
    drop(held);
    let error = operation
        .await
        .expect_err("same-operation millisecond rollback");
    let expected = AgentdError::from(CompactionCoordinatorErrorV2::Durable(
        DurableCompactionError::ClockUnavailable,
    ));
    assert_eq!(error.to_string(), expected.to_string());
    assert!(clock.samples.load(Ordering::SeqCst) > 1);
    assert_eq!(fixture.writer.writer().recovery_anchor().await?, before);
    Ok(())
}

#[tokio::test]
async fn whole_operation_wait_rechecks_the_retained_live_writer_before_mutating() -> Result<()> {
    let fixture = RuntimeFixture::new().await?;
    let before = fixture.writer.writer().recovery_anchor().await?;
    let held = fixture
        .compaction
        .hold_mutation_operation_for_test()
        .await?;
    let clock = ObservedClock {
        inner: fixture.clock.as_ref(),
        samples: AtomicUsize::new(0),
    };
    let operation = fixture
        .compaction
        .release_source_retention_with_clock(Digest32::of_bytes(b"no checkpoint admitted"), &clock);
    tokio::pin!(operation);
    assert!(poll_once(operation.as_mut()).await.is_pending());
    assert_eq!(clock.samples.load(Ordering::SeqCst), 1);
    assert!(poll_once(operation.as_mut()).await.is_pending());
    fixture.live.store(false, Ordering::SeqCst);
    drop(held);
    let rejected = operation.await;
    assert!(matches!(rejected, Err(AgentdError::ProductionWriter(
        ProductionWriterError::AuthorityRejected(reason))) if reason == REVOKED));
    assert_eq!(
        clock.samples.load(Ordering::SeqCst),
        1,
        "revoked writer must reject before calling the compact coordinator"
    );
    assert_eq!(fixture.writer.writer().recovery_anchor().await?, before);
    Ok(())
}

#[tokio::test]
async fn whole_operation_wait_does_not_restart_the_original_compact_lease() -> Result<()> {
    let fixture = RuntimeFixture::new().await?;
    let initial = fixture.clock.0.load(Ordering::SeqCst);
    let original_endpoint = initial + 120_000;
    let before = fixture.writer.writer().recovery_anchor().await?;
    let held = fixture
        .compaction
        .hold_mutation_operation_for_test()
        .await?;
    let clock = ObservedClock {
        inner: fixture.clock.as_ref(),
        samples: AtomicUsize::new(0),
    };
    let operation = fixture
        .compaction
        .release_source_retention_with_clock(Digest32::of_bytes(b"no checkpoint admitted"), &clock);
    tokio::pin!(operation);
    assert!(poll_once(operation.as_mut()).await.is_pending());
    assert_eq!(clock.samples.load(Ordering::SeqCst), 1);
    assert!(poll_once(operation.as_mut()).await.is_pending());
    fixture.clock.0.store(original_endpoint, Ordering::SeqCst);
    drop(held);
    let error = operation
        .await
        .expect_err("original compact lease equality");
    let expected = AgentdError::from(CompactionCoordinatorErrorV2::Durable(
        DurableCompactionError::Conflict(
            "durable operation lost its owner lease or active manifest".to_string(),
        ),
    ));
    assert_eq!(error.to_string(), expected.to_string());
    assert!(clock.samples.load(Ordering::SeqCst) > 1);
    assert_eq!(fixture.writer.writer().recovery_anchor().await?, before);
    Ok(())
}
