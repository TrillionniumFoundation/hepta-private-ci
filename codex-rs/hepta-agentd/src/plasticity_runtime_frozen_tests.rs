use super::super::PlasticityRuntimeCallErrorV1;
use super::*;
use crate::SelfIterationPlasticityTerminalV1;
use crate::SelfIterationTerminalAppendDispositionV1;
use crate::SelfIterationTerminalJournalV1;
use std::error::Error as StdError;
use std::time::Duration;

#[path = "plasticity_runtime_frozen_fixture.rs"]
mod fixture;
use fixture::FirstResolutionGate;
use fixture::FrozenFixture;

#[tokio::test]
async fn unavailable_terminal_journal_rejects_before_any_proposal_or_anchor_write()
-> Result<(), Box<dyn StdError>> {
    let mut fixture = FrozenFixture::new(
        /*with_journal*/ false, /*gate*/ None, /*maximum_terminal_records*/ 32,
    )?;
    let before = fixture.proposal_bytes()?;
    let task = fixture.start();
    let parameter = fixture
        .handle
        .propose_self_iteration_parameter(
            fixture.parameter.clone(),
            /*now*/ 50,
            CancellationToken::new(),
        )
        .await;
    let topology = fixture
        .handle
        .propose_self_iteration_topology(
            fixture.topology.clone(),
            /*now*/ 50,
            CancellationToken::new(),
        )
        .await;
    fixture.cancellation.cancel();
    task.await??;
    assert!(matches!(
        parameter,
        Err(PlasticityRuntimeCallErrorV1::Unavailable)
    ));
    assert!(matches!(
        topology,
        Err(PlasticityRuntimeCallErrorV1::Unavailable)
    ));
    assert_eq!(fixture.proposal_bytes()?, before);
    assert_eq!(
        fixture
            .core
            .lock()
            .map_err(|_| "poisoned core")?
            .parameter_writer
            .record_count()?,
        0
    );
    Ok(())
}

#[tokio::test]
async fn frozen_parameter_and_topology_return_only_durable_replayable_terminals()
-> Result<(), Box<dyn StdError>> {
    let mut fixture = FrozenFixture::new(
        /*with_journal*/ true, /*gate*/ None, /*maximum_terminal_records*/ 32,
    )?;
    let task = fixture.start();
    let parameter = fixture
        .handle
        .propose_self_iteration_parameter(
            fixture.parameter.clone(),
            /*now*/ 50,
            CancellationToken::new(),
        )
        .await?;
    let topology = fixture
        .handle
        .propose_self_iteration_topology(
            fixture.topology.clone(),
            /*now*/ 50,
            CancellationToken::new(),
        )
        .await?;
    let replay = fixture
        .handle
        .propose_self_iteration_parameter(
            fixture.parameter.clone(),
            /*now*/ 50,
            CancellationToken::new(),
        )
        .await?;
    fixture.cancellation.cancel();
    task.await??;
    assert_eq!(
        parameter.terminal,
        SelfIterationPlasticityTerminalV1::NoAdmissibleParameterUpdate
    );
    assert_eq!(
        topology.terminal,
        SelfIterationPlasticityTerminalV1::TopologyCandidatesAppended
    );
    assert_eq!(parameter, replay);
    let anchor = {
        let mut core = fixture.core.lock().map_err(|_| "poisoned core")?;
        let journal = core.terminal_journal.take().ok_or("journal missing")?;
        assert_eq!(journal.record_count(), 2);
        journal.current_anchor().ok_or("anchor missing")?
    };
    let mut reopened = SelfIterationTerminalJournalV1::open_for_agent(
        fixture.state.identity(),
        /*maximum_records*/ 32,
    )?;
    assert_eq!(reopened.current_anchor(), Some(anchor));
    assert_eq!(reopened.record_count(), 2);
    assert_eq!(
        reopened.append_parameter(parameter)?.disposition,
        SelfIterationTerminalAppendDispositionV1::Unchanged
    );
    assert_eq!(
        reopened.append_topology(topology)?.disposition,
        SelfIterationTerminalAppendDispositionV1::Unchanged
    );
    Ok(())
}

#[tokio::test]
async fn caller_cancellation_keeps_running_owner_exclusive_and_drops_full_queue_waiter()
-> Result<(), Box<dyn StdError>> {
    let (entered, entered_receive) = tokio::sync::oneshot::channel();
    let (release, release_receive) = std::sync::mpsc::channel();
    let mut fixture = FrozenFixture::new(
        /*with_journal*/ true,
        Some(FirstResolutionGate {
            entered,
            release: release_receive,
        }),
        /*maximum_terminal_records*/ 32,
    )?;
    let owner_task = fixture.start();
    let first_cancellation = CancellationToken::new();
    let handle = fixture.handle.clone();
    let submission = fixture.parameter.clone();
    let token = first_cancellation.clone();
    let first = tokio::spawn(async move {
        handle
            .propose_self_iteration_parameter(submission, /*now*/ 50, token)
            .await
    });
    tokio::time::timeout(Duration::from_secs(/*secs*/ 2), entered_receive).await??;
    first_cancellation.cancel();
    assert!(matches!(
        tokio::time::timeout(Duration::from_secs(/*secs*/ 2), first).await??,
        Err(PlasticityRuntimeCallErrorV1::Cancelled)
    ));
    assert!(matches!(
        fixture.core.try_lock(),
        Err(std::sync::TryLockError::WouldBlock)
    ));

    let handle = fixture.handle.clone();
    let submission = fixture.parameter.clone();
    let second = tokio::spawn(async move {
        handle
            .propose_self_iteration_parameter(submission, /*now*/ 50, CancellationToken::new())
            .await
    });
    tokio::time::timeout(Duration::from_secs(/*secs*/ 2), async {
        while fixture.handle.parameter_sender.capacity() != 0 {
            tokio::task::yield_now().await;
        }
    })
    .await?;
    let third_cancellation = CancellationToken::new();
    let token = third_cancellation.clone();
    let handle = fixture.handle.clone();
    let submission = fixture.parameter.clone();
    let mut third = tokio::spawn(async move {
        handle
            .propose_self_iteration_parameter(submission, /*now*/ 50, token)
            .await
    });
    assert!(
        tokio::time::timeout(Duration::from_millis(/*millis*/ 30), &mut third)
            .await
            .is_err()
    );
    third_cancellation.cancel();
    assert!(matches!(
        tokio::time::timeout(Duration::from_secs(/*secs*/ 2), third).await??,
        Err(PlasticityRuntimeCallErrorV1::Cancelled)
    ));
    assert_eq!(fixture.handle.metrics_snapshot().dequeued_commands, 1);
    assert!(matches!(
        fixture.core.try_lock(),
        Err(std::sync::TryLockError::WouldBlock)
    ));
    release.send(())?;
    let terminal = tokio::time::timeout(Duration::from_secs(/*secs*/ 5), second).await???;
    fixture.cancellation.cancel();
    owner_task.await??;
    assert_eq!(terminal.registry_sequence, 1);
    assert_eq!(fixture.handle.metrics_snapshot().dequeued_commands, 2);
    let core = fixture.core.lock().map_err(|_| "poisoned core")?;
    assert_eq!(core.parameter_writer.record_count()?, 1);
    assert_eq!(
        core.terminal_journal
            .as_ref()
            .ok_or("journal missing")?
            .record_count(),
        1
    );
    Ok(())
}

#[tokio::test]
async fn full_terminal_journal_blocks_new_topology_before_write_but_allows_exact_parameter_retry()
-> Result<(), Box<dyn StdError>> {
    let mut fixture = FrozenFixture::new(
        /*with_journal*/ true, /*gate*/ None, /*maximum_terminal_records*/ 1,
    )?;
    let task = fixture.start();
    let first = fixture
        .handle
        .propose_self_iteration_parameter(
            fixture.parameter.clone(),
            /*now*/ 50,
            CancellationToken::new(),
        )
        .await?;
    let before = fixture.proposal_bytes()?;
    let rejected = fixture
        .handle
        .propose_self_iteration_topology(
            fixture.topology.clone(),
            /*now*/ 50,
            CancellationToken::new(),
        )
        .await;
    let replay = fixture
        .handle
        .propose_self_iteration_parameter(
            fixture.parameter.clone(),
            /*now*/ 50,
            CancellationToken::new(),
        )
        .await?;
    fixture.cancellation.cancel();
    task.await??;
    assert!(matches!(
        rejected,
        Err(PlasticityRuntimeCallErrorV1::TerminalJournal(
            crate::SelfIterationTerminalJournalErrorV1::Capacity,
        ))
    ));
    assert_eq!(fixture.proposal_bytes()?, before);
    assert_eq!(first, replay);
    assert_eq!(
        fixture
            .core
            .lock()
            .map_err(|_| "poisoned core")?
            .terminal_journal
            .as_ref()
            .ok_or("journal missing")?
            .record_count(),
        1
    );
    Ok(())
}
