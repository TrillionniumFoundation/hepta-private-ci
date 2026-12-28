//! Live readback through the same bounded owner. All credentials are fixtures.
use std::fs::File;
use std::fs::OpenOptions;
use std::path::Path;

use codex_hepta_learning_ledger::HistoricalAppendStateV1 as State;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1 as Role;
use codex_hepta_learning_ledger::decision_signing_payload_v2;
use codex_hepta_types::Digest32;

use super::support::Fixture;
use super::support::WitnessMode;
use super::support::decision;
use super::support::digest;
use super::support::open_directory;
use crate::AgentdIntuitionPolicyError as PolicyError;
use crate::NativeTerminalDecisionV1 as Intent;
use crate::OrdinaryDecisionErrorV1 as Error;
use crate::OrdinaryDecisionFileV1 as Record;
use crate::OrdinaryDecisionJournalV1 as Book;
use crate::SharedTerminalRuntimeErrorV1 as Runtime;
use crate::SharedTerminalRuntimeRecoveryV1 as Recovery;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use crate::ordinary_decision::retain;
use crate::ordinary_decision::start;

type Result<T> = std::result::Result<T, Box<dyn std::error::Error + Send + Sync>>;

fn new(path: &Path) -> Result<File> {
    Ok(OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .open(path)?)
}

fn original(f: &Fixture) -> Result<Intent> {
    let decision = decision("journal-lookup");
    let evidence = f
        .signing
        .sign(Role::Generator, &decision_signing_payload_v2(&decision)?);
    Ok(Intent {
        decision,
        evidence,
        predecessor: Digest32::ZERO,
    })
}

fn request(i: &Intent) -> Request {
    Request::Decision {
        predecessor: i.predecessor,
        decision: Box::new(i.decision.clone()),
        evidence: Box::new(i.evidence.clone()),
    }
}

#[tokio::test]
async fn requires_the_same_live_ledger_and_observed_witness() -> Result<()> {
    let mut f = Fixture::new(WitnessMode::Writable).await;
    let ledger = f.learning.with_writer(|w| w.ledger_binding_digest())?;
    let original = original(&f)?;
    let op = digest("ordinary-attempt-1");
    let folder = f.root.path();
    let path = folder.join("ordinary.once");
    let dir = open_directory(folder)?;
    assert!(Book::new(ledger, 0).is_err());
    assert!(Book::new(ledger, 65).is_err());
    let b = Book::new(ledger, 1)?;
    assert!(
        b.reserve(new(&folder.join("bad"))?, &dir, Digest32::ZERO, &original)
            .is_err()
    );
    let pin = b.reserve(new(&path)?, &dir, op, &original)?;
    b.cancel(&original.decision.record_id, pin)?;
    let pending = Record::reopen(File::open(&path)?, ledger, op, pin)?;
    let other = digest("different.ledger");
    let wrong_path = folder.join("other");
    let wrong_book = Book::new(other, 1)?;
    let wrong_id = wrong_book.reserve(new(&wrong_path)?, &dir, op, &original)?;
    drop(wrong_book);
    let wrong = Record::reopen(File::open(wrong_path)?, other, op, wrong_id)?;
    let task = f.start();
    assert!(matches!(
        pending.inspect(&f.handle).await,
        Err(Error::Runtime(Runtime::NotReady))
    ));
    f.state.mark_app_server_ready()?;
    assert!(matches!(
        wrong.inspect(&f.handle).await,
        Err(Error::Runtime(Runtime::Binding(_)))
    ));
    assert!(pending.inspect(&f.handle).await?.is_none());
    assert!(matches!(
        pending.for_capture(&f.handle).await,
        Err(Error::Unconfirmed)
    ));
    let Reply::Append(receipt) = f.handle.call(request(&original)).await? else {
        return Err("expected real Decision append".into());
    };
    assert_eq!(pending.for_capture(&f.handle).await?, original);
    let history = pending.inspect(&f.handle).await?.ok_or("missing")?;
    assert_eq!(history.state, State::WitnessAcknowledged);
    assert_eq!(history.append.event_digest, receipt.event_digest);
    assert_eq!(history.append.chain_digest, receipt.chain_digest);
    f.cancellation.cancel();
    task.await??;
    Ok(())
}

#[tokio::test]
async fn committed_decision_without_witness_never_opens_capture() -> Result<()> {
    let (root, record, committed, issued) = {
        let mut f = Fixture::new(WitnessMode::ReadOnly).await;
        f.state.mark_app_server_ready()?;
        let task = f.start();
        let ledger = f.learning.with_writer(|w| w.ledger_binding_digest())?;
        let op = digest("ordinary-attempt-2");
        let path = f.root.path().join("unwitnessed");
        let original = original(&f)?;
        let book = Book::new(ledger, 1)?;
        let pin = book.reserve(new(&path)?, &open_directory(f.root.path())?, op, &original)?;
        let active = start(
            Some(&book),
            original.predecessor,
            Some(&original.decision),
            Some(&original.evidence),
        )?;
        let Err(error) = f.handle.call(request(&original)).await else {
            return Err("unexpected witness acknowledgement".into());
        };
        let Some(Recovery::LedgerCommittedUnacknowledged(receipt)) = error.recovery() else {
            return Err("missing known commitment".into());
        };
        let digest = receipt.chain_digest;
        assert!(matches!(
            retain(
                active,
                Err(PolicyError::IndeterminateAfterLedgerCommit { receipt })
            ),
            Err(PolicyError::IndeterminateAfterLedgerCommit { .. })
        ));
        let record = Record::reopen(File::open(path)?, ledger, op, pin)?;
        // The failed witness poisoned this owner. Do not weaken its read barrier.
        assert!(matches!(
            record.inspect(&f.handle).await,
            Err(Error::Runtime(Runtime::Ledger(_)))
        ));
        assert!(record.for_capture(&f.handle).await.is_err());
        f.cancellation.cancel();
        task.await??;
        (f.root, record, digest, f.signing.now)
    };
    let path = root.path().join("learning");
    let prior = std::fs::read(path.join("witness"))?;
    let mut f = Fixture::recovered(&path, issued, WitnessMode::Writable).await;
    f.state.mark_app_server_ready()?;
    let task = f.start();
    let found = record.inspect(&f.handle).await?.ok_or("no history")?;
    assert_eq!(found.append.chain_digest, committed);
    assert_eq!(found.state, State::LedgerCommittedUnacknowledged);
    assert!(matches!(
        record.for_capture(&f.handle).await,
        Err(Error::Unconfirmed)
    ));
    f.cancellation.cancel();
    task.await??;
    drop(f);
    assert_eq!(std::fs::read(path.join("witness"))?, prior);
    Ok(())
}

#[tokio::test]
async fn local_suffix_error_preserves_the_acknowledged_owner_receipt() -> Result<()> {
    let mut f = Fixture::new(WitnessMode::Writable).await;
    f.state.mark_app_server_ready()?;
    let task = f.start();
    let ledger = f.learning.with_writer(|w| w.ledger_binding_digest())?;
    let op = digest("ordinary-attempt-3");
    let path = f.root.path().join("torn");
    let book = Book::new(ledger, 1)?;
    let original = original(&f)?;
    let pin = book.reserve(new(&path)?, &open_directory(f.root.path())?, op, &original)?;
    let active = start(
        Some(&book),
        original.predecessor,
        Some(&original.decision),
        Some(&original.evidence),
    )?;
    assert!(book.cancel(&original.decision.record_id, pin).is_err());
    assert!(
        start(
            Some(&book),
            original.predecessor,
            Some(&original.decision),
            Some(&original.evidence)
        )
        .is_err()
    );
    let Reply::Append(receipt) = f.handle.call(request(&original)).await? else {
        return Err("expected acknowledged owner".into());
    };
    // Inject the first bytes of a partial suffix only in this private fixture.
    let mut active = active;
    active
        .as_mut()
        .ok_or("missing reservation")?
        .partial_reply()?;
    let result = retain(
        active,
        Ok((Some(original.decision.record_id.clone()), Some(*receipt))),
    );
    let Err(error @ PolicyError::DecisionJournalAfterCommit { .. }) = result else {
        return Err("expected local uncertainty".into());
    };
    let Some(Recovery::LedgerAcknowledged(known)) = Runtime::LearningOwner(error).recovery() else {
        return Err("lost known acknowledgement".into());
    };
    let prior = std::fs::read(&path)?;
    let journal = Record::reopen(File::open(&path)?, ledger, op, pin)?;
    assert!(journal.storage_uncertain());
    let owner = journal.inspect(&f.handle).await?.ok_or("missing receipt")?;
    assert_eq!(owner.append.chain_digest, known.chain_digest);
    assert_eq!(owner.append.event_digest, known.event_digest);
    assert_eq!(journal.for_capture(&f.handle).await?, original);
    assert_eq!(prior, std::fs::read(path)?);
    f.cancellation.cancel();
    task.await??;
    Ok(())
}
