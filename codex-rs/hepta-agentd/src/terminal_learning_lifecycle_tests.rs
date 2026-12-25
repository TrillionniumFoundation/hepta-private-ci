//! These use the original Memory/ledger fixtures and real native fit. The test
//! gate only controls when the authorized blocking worker may enter that fit.

use std::future::Future;
use std::future::poll_fn;
use std::pin::Pin;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::task::Poll;
use std::time::Duration;

use codex_hepta_types::AuthorityPosture;
use pretty_assertions::assert_eq;
use tokio::time::timeout;
use tokio_util::sync::CancellationToken;

use super::FixtureOwners;
use crate::RuntimeTasks;
use crate::TerminalLearningErrorV1;
use crate::terminal_learning::test_support::NativeFitGate;
use crate::terminal_learning_channel_v1;

#[tokio::test]
async fn cancellation_waits_for_the_real_native_fit_before_owner_completion() -> anyhow::Result<()>
{
    let fixtures = FixtureOwners::new().await?;
    let before = fixtures.ledger.lock().unwrap().witness_frontier().unwrap();
    let mut owner = fixtures.native_owner()?;
    let gate = NativeFitGate::install(&mut owner);
    let (handle, bootstrap) = terminal_learning_channel_v1(
        fixtures.daemon.identity.agent_id.clone(),
        /*spawn_generation*/ 1,
        owner,
        /*capacity*/ 2,
    )?;
    let cancellation = CancellationToken::new();
    let mut worker = tokio::spawn(bootstrap.run_with_clock(
        fixtures.daemon.state(),
        cancellation.clone(),
        || Ok(50),
    ));
    let request = fixtures.request.clone();
    let client = handle.clone();
    let submit = tokio::spawn(async move { client.submit(request).await });
    timeout(Duration::from_secs(/*secs*/ 5), gate.entered()).await?;

    cancellation.cancel();
    assert_eq!(
        submit.await?.unwrap_err(),
        TerminalLearningErrorV1::CommitUncertain
    );
    poll_fn(|context| {
        assert!(Pin::new(&mut worker).poll(context).is_pending());
        Poll::Ready(())
    })
    .await;
    assert_eq!(
        handle.readback(fixtures.request.clone()).await.unwrap_err(),
        TerminalLearningErrorV1::Unavailable
    );

    gate.release();
    timeout(Duration::from_secs(/*secs*/ 5), worker).await???;
    let receipt = gate.completed().await.unwrap();
    assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
    assert_eq!((receipt.source_records, receipt.training_samples), (4, 2));
    assert_eq!(
        receipt.candidate.dataset().snapshot.dataset_digest,
        fixtures.request.expected_dataset_digest
    );
    assert_eq!(
        fixtures.ledger.lock().unwrap().witness_frontier().unwrap(),
        before
    );
    Ok(())
}

#[tokio::test]
async fn timed_out_request_keeps_its_native_join_until_shutdown() -> anyhow::Result<()> {
    let fixtures = FixtureOwners::new().await?;
    let mut owner = fixtures.native_owner()?;
    let gate = NativeFitGate::install(&mut owner);
    let (handle, bootstrap) = terminal_learning_channel_v1(
        fixtures.daemon.identity.agent_id.clone(),
        /*spawn_generation*/ 1,
        owner,
        /*capacity*/ 2,
    )?;
    let cancellation = CancellationToken::new();
    let mut worker = tokio::spawn(bootstrap.run_with_clock(
        fixtures.daemon.state(),
        cancellation.clone(),
        || Ok(50),
    ));
    let mut request = fixtures.request.clone();
    request.budget.maximum_wall_milliseconds = 1_000;
    let submit = tokio::spawn(async move { handle.submit(request).await });
    timeout(Duration::from_secs(/*secs*/ 5), gate.entered()).await?;
    assert_eq!(
        timeout(Duration::from_secs(/*secs*/ 5), submit)
            .await??
            .unwrap_err(),
        TerminalLearningErrorV1::CommitUncertain
    );

    cancellation.cancel();
    poll_fn(|context| {
        assert!(Pin::new(&mut worker).poll(context).is_pending());
        Poll::Ready(())
    })
    .await;
    gate.release();
    timeout(Duration::from_secs(/*secs*/ 5), worker).await???;
    // The caller's timeout starts before the native work budget. Its unknown
    // reply must be retained whether the real fit still met its own budget or
    // refused it; neither outcome permits an early owner completion.
    match gate.completed().await {
        Ok(receipt) => {
            assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
            assert_eq!((receipt.source_records, receipt.training_samples), (4, 2));
        }
        Err(error) => assert_eq!(error, TerminalLearningErrorV1::DeadlineExceeded),
    }
    Ok(())
}

#[tokio::test]
async fn forced_host_stop_cannot_certify_a_still_running_native_owner() -> anyhow::Result<()> {
    let fixtures = FixtureOwners::new().await?;
    let mut owner = fixtures.native_owner()?;
    let gate = NativeFitGate::install(&mut owner);
    let (handle, bootstrap) = terminal_learning_channel_v1(
        fixtures.daemon.identity.agent_id.clone(),
        /*spawn_generation*/ 1,
        owner,
        /*capacity*/ 2,
    )?;
    let cancellation = CancellationToken::new();
    let mut tasks = RuntimeTasks::new(cancellation.clone(), Duration::from_millis(/*millis*/ 50))?;
    tasks.spawn_required_with_drain(
        "terminal-learning-owner",
        bootstrap.run_with_clock(fixtures.daemon.state(), cancellation, || Ok(50)),
    )?;
    let request = fixtures.request.clone();
    let submit = tokio::spawn(async move { handle.submit(request).await });
    timeout(Duration::from_secs(/*secs*/ 5), gate.entered()).await?;

    assert!(tasks.run_until(async { Ok(()) }).await.is_err());
    assert_eq!(tasks.active_count(), 0);
    assert_eq!(tasks.failures().len(), 1);
    assert_eq!(tasks.failures()[0].name, "terminal-learning-owner");
    assert_eq!(
        submit.await?.unwrap_err(),
        TerminalLearningErrorV1::CommitUncertain
    );
    let completion = gate.completed();
    tokio::pin!(completion);
    poll_fn(|context| {
        assert!(completion.as_mut().poll(context).is_pending());
        Poll::Ready(())
    })
    .await;

    gate.release();
    let receipt = timeout(Duration::from_secs(/*secs*/ 5), completion)
        .await?
        .unwrap();
    assert_eq!((receipt.source_records, receipt.training_samples), (4, 2));
    // A late real fit result is not a successful host shutdown or handoff.
    assert!(tasks.run_until(async { Ok(()) }).await.is_err());
    assert_eq!(tasks.failures().len(), 1);
    Ok(())
}

#[tokio::test]
async fn retirement_acknowledgement_waits_for_the_real_native_fit() -> anyhow::Result<()> {
    let fixtures = FixtureOwners::new().await?;
    let mut owner = fixtures.native_owner()?;
    let gate = NativeFitGate::install(&mut owner);
    let (handle, bootstrap) = terminal_learning_channel_v1(
        fixtures.daemon.identity.agent_id.clone(),
        /*spawn_generation*/ 1,
        owner,
        /*capacity*/ 2,
    )?;
    let mut tasks = RuntimeTasks::new(
        CancellationToken::new(),
        Duration::from_millis(/*millis*/ 50),
    )?;
    let acknowledgements = Arc::new(AtomicUsize::default());
    let observed = Arc::clone(&acknowledgements);
    let state = fixtures.daemon.state();
    tasks.spawn_optional_service(
        "terminal-learning-owner",
        move |stop| bootstrap.run_with_clock(state, stop, || Ok(50)),
        || Ok(()),
        move || {
            observed.fetch_add(/*val*/ 1, Ordering::SeqCst);
            Ok(())
        },
    )?;
    let request = fixtures.request.clone();
    let submit = tokio::spawn(async move { handle.submit(request).await });
    timeout(Duration::from_secs(/*secs*/ 5), gate.entered()).await?;

    assert!(
        tasks
            .retire_optional("terminal-learning-owner")
            .await
            .is_err()
    );
    assert_eq!(tasks.active_count(), 1);
    assert_eq!(acknowledgements.load(Ordering::SeqCst), 0);
    assert_eq!(
        submit.await?.unwrap_err(),
        TerminalLearningErrorV1::CommitUncertain
    );
    gate.release();
    let receipt = timeout(Duration::from_secs(/*secs*/ 5), gate.completed())
        .await?
        .unwrap();
    timeout(Duration::from_secs(/*secs*/ 5), tasks.observe_next()).await??;
    tasks.retire_optional("terminal-learning-owner").await?;
    assert_eq!((receipt.source_records, receipt.training_samples), (4, 2));
    assert_eq!(acknowledgements.load(Ordering::SeqCst), 1);
    assert_eq!(tasks.active_count(), 0);
    tasks.run_until(async { Ok(()) }).await?;
    assert!(tasks.failures().is_empty());
    Ok(())
}
