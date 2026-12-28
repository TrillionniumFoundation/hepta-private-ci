//! Real owner/files with test-only evidence. Never recover a write capability.
use std::fs::OpenOptions;
use std::future::Future;
use std::path::Path;
use std::task::Context;
use std::task::Waker;

use codex_hepta_learning_ledger::HistoricalAppendStateV1 as State;
use codex_hepta_types::Digest32;

use super::super::support::open_directory;
use super::Fixture;
use super::Intent;
use super::WitnessMode;
use super::digest;
use super::prepare;
use super::snapshot;
use crate::SharedTerminalCreditJournalErrorV1 as Error;
use crate::SharedTerminalCreditJournalV1 as Journal;

type TestResult = Result<(), Box<dyn std::error::Error + Send + Sync>>;

fn reopen(path: &Path, operation: Digest32, id: Digest32) -> Result<Journal, Error> {
    let file = OpenOptions::new().read(true).write(true).open(path)?;
    Journal::reopen(file, operation, id)
}

fn new(path: &Path, intent: Intent) -> Result<Journal, Error> {
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .open(path)?;
    let parent = path.parent().ok_or(Error::Malformed)?;
    Journal::prepare(
        file,
        &open_directory(parent)?,
        digest("private.attempt"),
        intent,
    )
}

#[tokio::test]
async fn cancellation_restarts_with_only_external_identity_and_file() -> TestResult {
    let (root, issued, id, committed) = {
        let mut f = Fixture::new(WitnessMode::Writable).await;
        f.state.mark_app_server_ready()?;
        let task = f.start();
        let path = f.root.path().join("credit.once");
        let mut j = new(&path, prepare(&f).await)?;
        let id = j.intent_digest();
        assert!(matches!(j.persist_receipt(), Err(Error::NoReceipt)));
        let mut call = Box::pin(j.submit(&f.handle));
        assert!(
            call.as_mut()
                .poll(&mut Context::from_waker(Waker::noop()))
                .is_pending()
        );
        drop(call);
        assert!(matches!(
            j.submit(&f.handle).await,
            Err(Error::HistoricalOnly)
        ));
        drop(j);
        let committed = snapshot(&f).await;
        assert_eq!(committed.records().len(), 3);
        f.cancellation.cancel();
        task.await??;
        (f.root, f.signing.now, id, committed)
    };
    let path = root.path().join("credit.once");
    let before = std::fs::read(&path)?;
    let mut second =
        Fixture::recovered(&root.path().join("learning"), issued, WitnessMode::Writable).await;
    let task = second.start();
    let mut query = reopen(&path, digest("private.attempt"), id)?;
    assert!(matches!(
        query.submit(&second.handle).await,
        Err(Error::HistoricalOnly)
    ));
    assert!(matches!(
        query.inspect(&second.handle).await,
        Err(Error::Runtime(_))
    ));
    second.state.mark_app_server_ready()?;
    let history = query
        .inspect(&second.handle)
        .await?
        .ok_or("original append")?;
    assert_eq!(history.state, State::WitnessAcknowledged);
    assert_eq!(
        history.append.chain_digest,
        committed.records()[2].chain_digest
    );
    query.persist_receipt()?;
    query.persist_receipt()?;
    drop(query);
    let ack = std::fs::read(&path)?;
    assert!(ack.starts_with(&before) && ack.len() > before.len());
    let mut cold = reopen(&path, digest("private.attempt"), id)?;
    assert!(matches!(cold.persist_receipt(), Err(Error::NoReceipt)));
    assert_eq!(cold.inspect(&second.handle).await?, Some(history));
    cold.persist_receipt()?;
    drop(cold);
    assert_eq!(std::fs::read(&path)?, ack);
    assert_eq!(snapshot(&second).await, committed);
    second.cancellation.cancel();
    task.await??;
    Ok(())
}

#[tokio::test]
async fn pending_without_dispatch_is_read_only_and_not_an_acknowledgement() -> TestResult {
    let mut f = Fixture::new(WitnessMode::Writable).await;
    f.state.mark_app_server_ready()?;
    let task = f.start();
    let path = f.root.path().join("credit.unsubmitted");
    let request = prepare(&f).await;
    let mut wrong = request.clone();
    wrong.evidence.role = codex_hepta_learning_ledger::LearningEvidenceRoleV1::Observer;
    assert!(matches!(
        new(&f.root.path().join("bad"), wrong),
        Err(Error::Malformed)
    ));
    let journal = new(&path, request.clone())?;
    let id = journal.intent_digest();
    assert!(reopen(&path, digest("private.attempt"), id).is_err());
    drop(journal);
    let before = std::fs::read(&path)?;
    assert!(reopen(&path, digest("another.run"), id).is_err());
    assert!(reopen(&path, digest("private.attempt"), digest("unrelated.id")).is_err());
    let file = OpenOptions::new().read(true).write(true).open(&path)?;
    assert!(
        Journal::prepare(
            file,
            &open_directory(f.root.path())?,
            digest("private.attempt"),
            request
        )
        .is_err()
    );
    let mut query = reopen(&path, digest("private.attempt"), id)?;
    assert_eq!(query.inspect(&f.handle).await?, None);
    assert!(matches!(
        query.submit(&f.handle).await,
        Err(Error::HistoricalOnly)
    ));
    assert!(matches!(query.persist_receipt(), Err(Error::NoReceipt)));
    drop(query);
    assert_eq!(std::fs::read(&path)?, before);
    let mut changed = before.clone();
    let n = changed.len() - 1;
    changed[n] ^= 1;
    std::fs::write(&path, &changed)?;
    assert!(reopen(&path, digest("private.attempt"), id).is_err());
    std::fs::write(&path, &before[..n])?;
    assert!(reopen(&path, digest("private.attempt"), id).is_err());
    assert_eq!(snapshot(&f).await.records().len(), 2);
    f.cancellation.cancel();
    task.await??;
    Ok(())
}

#[tokio::test]
async fn retained_unwitnessed_commit_does_not_become_an_acknowledgement() -> TestResult {
    let (root, issued, mut fresh, learning) = {
        let mut f = Fixture::new(WitnessMode::Writable).await;
        f.state.mark_app_server_ready()?;
        let task = f.start();
        let j = new(&f.root.path().join("credit.witness"), prepare(&f).await)?;
        f.cancellation.cancel();
        task.await??;
        let path = f.root.path().join("learning");
        let issued = f.signing.now;
        let root = f.root;
        // The fresh intent has not yet been dispatched.
        (root, issued, j, path)
    };
    let id = fresh.intent_digest();
    let path = root.path().join("credit.witness");
    let witness = std::fs::read(learning.join("witness"))?;
    {
        let mut f = Fixture::recovered(&learning, issued, WitnessMode::ReadOnly).await;
        f.state.mark_app_server_ready()?;
        let task = f.start();
        let Err(Error::Runtime(error)) = fresh.submit(&f.handle).await else {
            return Err("expected a witness failure".into());
        };
        assert!(matches!(
            error.recovery(),
            Some(super::Recovery::LedgerCommittedUnacknowledged(_))
        ));
        fresh.persist_receipt()?;
        f.cancellation.cancel();
        task.await??;
    }
    drop(fresh);
    let mut f = Fixture::recovered(&learning, issued, WitnessMode::Writable).await;
    f.state.mark_app_server_ready()?;
    let task = f.start();
    let mut journal = reopen(&path, digest("private.attempt"), id)?;
    let fact = journal
        .inspect(&f.handle)
        .await?
        .ok_or("missing historical record")?;
    assert_eq!(fact.state, State::LedgerCommittedUnacknowledged);
    journal.persist_receipt()?;
    f.cancellation.cancel();
    task.await??;
    drop(f);
    assert_eq!(std::fs::read(learning.join("witness"))?, witness);
    Ok(())
}

#[tokio::test]
async fn torn_receipt_keeps_the_intent_and_forbids_repair_by_another_append() -> TestResult {
    let mut f = Fixture::new(WitnessMode::Writable).await;
    f.state.mark_app_server_ready()?;
    let task = f.start();
    let path = f.root.path().join("credit.cut");
    let mut j = new(&path, prepare(&f).await)?;
    let id = j.intent_digest();
    let receipt = j.submit(&f.handle).await?;
    j.persist_receipt()?;
    drop(j);
    let mut raw = std::fs::read(&path)?;
    let last = raw.len() - 1;
    raw[last] ^= 1;
    std::fs::write(&path, &raw)?;
    assert!(reopen(&path, digest("private.attempt"), id).is_err());
    for cut in [1, 32, 72, 104] {
        let torn = &raw[..raw.len() - cut];
        std::fs::write(&path, torn)?;
        let mut q = reopen(&path, digest("private.attempt"), id)?;
        assert!(q.storage_uncertain());
        assert!(matches!(
            q.submit(&f.handle).await,
            Err(Error::HistoricalOnly)
        ));
        let observed = q.inspect(&f.handle).await?.ok_or("original receipt")?;
        assert_eq!(observed.append.chain_digest, receipt.chain_digest);
        assert!(matches!(q.persist_receipt(), Err(Error::StorageUncertain)));
        drop(q);
        assert_eq!(std::fs::read(&path)?, torn);
    }
    assert_eq!(snapshot(&f).await.records().len(), 3);
    f.cancellation.cancel();
    task.await??;
    Ok(())
}
