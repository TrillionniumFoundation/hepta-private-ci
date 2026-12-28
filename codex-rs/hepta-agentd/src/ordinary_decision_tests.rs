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
use crate::ordinary_decision::retain_terminal;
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

/// Exercise the installed journal through the actual queue. No manual retention.
async fn assert_live_reservation(writable: bool) -> Result<()> {
    let mode = if writable {
        WitnessMode::Writable
    } else {
        WitnessMode::ReadOnly
    };
    let (root, issued, record, bytes, expected, original) = {
        let mut f = Fixture::journaled(mode).await?;
        let original = original(&f)?;
        let ledger = f.learning.with_writer(|w| w.ledger_binding_digest())?;
        let op = digest("shared-live");
        let dir = open_directory(f.root.path())?;
        let path = f.root.path().join("shared");
        let pin = f
            .learning
            .decision_journal()
            .ok_or("absent journal")?
            .reserve(new(&path)?, &dir, op, &original)?;
        let prefix = std::fs::metadata(&path)?.len();
        let task = f.start();
        // Readiness failure does not consume the reservation.
        assert!(matches!(
            f.handle.call(request(&original)).await,
            Err(Runtime::NotReady)
        ));
        assert_eq!(std::fs::metadata(&path)?.len(), prefix);
        f.state.mark_app_server_ready()?;
        let result = f.handle.call(request(&original)).await;
        let expected = if writable {
            let Reply::Append(receipt) = result? else {
                return Err("missing append".into());
            };
            *receipt
        } else {
            let Err(error @ Runtime::Ledger(_)) = result else {
                return Err("unexpected commit result".into());
            };
            let Some(Recovery::LedgerCommittedUnacknowledged(known)) = error.recovery() else {
                return Err("lost witness failure".into());
            };
            known
        };
        let bytes = std::fs::read(&path)?;
        let offset = usize::try_from(prefix)?;
        assert_eq!(bytes.len(), offset + 105);
        assert_eq!(bytes[offset], u8::from(writable));
        assert_eq!(
            &bytes[offset + 1..offset + 9],
            &expected.sequence.get().to_be_bytes()
        );
        assert_eq!(
            &bytes[offset + 9..offset + 41],
            expected.event_digest.as_array()
        );
        assert_eq!(
            &bytes[offset + 41..offset + 73],
            expected.chain_digest.as_array()
        );
        let record = Record::reopen(File::open(&path)?, ledger, op, pin)?;
        assert!(!record.storage_uncertain());
        if writable {
            let (i, h) = record.confirmed_for_capture(&f.handle).await?;
            assert_eq!(i, original);
            assert_eq!(h.append.chain_digest, expected.chain_digest);
            assert!(matches!(
                f.handle.call(request(&original)).await,
                Err(Runtime::LearningOwner(PolicyError::DecisionJournal))
            ));
        } else {
            assert!(record.for_capture(&f.handle).await.is_err());
        }
        f.cancellation.cancel();
        task.await??;
        (f.root, f.signing.now, record, bytes, expected, original)
    };
    let path_learning = root.path().join("learning");
    let mut cold = Fixture::recovered(&path_learning, issued, WitnessMode::Writable).await;
    cold.state.mark_app_server_ready()?;
    let task = cold.start();
    let h = record
        .inspect(&cold.handle)
        .await?
        .ok_or("missing history")?;
    assert_eq!(h.append.chain_digest, expected.chain_digest);
    assert_eq!(h.append.event_digest, expected.event_digest);
    if writable {
        assert_eq!(h.state, State::WitnessAcknowledged);
        assert_eq!(record.for_capture(&cold.handle).await?, original);
    } else {
        assert_eq!(h.state, State::LedgerCommittedUnacknowledged);
        assert!(matches!(
            record.for_capture(&cold.handle).await,
            Err(Error::Unconfirmed)
        ));
    }
    cold.cancellation.cancel();
    task.await??;
    assert_eq!(bytes, std::fs::read(root.path().join("shared"))?);
    Ok(())
}

#[tokio::test]
async fn shared_runtime_writes_the_installed_acknowledgement_once() -> Result<()> {
    assert_live_reservation(true).await
}

#[tokio::test]
async fn shared_runtime_keeps_the_actual_failed_witness_receipt() -> Result<()> {
    assert_live_reservation(false).await
}

#[tokio::test]
async fn torn_private_file_preserves_both_terminal_error_kinds() -> Result<()> {
    for writable in [true, false] {
        let mode = if writable {
            WitnessMode::Writable
        } else {
            WitnessMode::ReadOnly
        };
        let mut f = Fixture::new(mode).await;
        f.state.mark_app_server_ready()?;
        let task = f.start();
        let original = original(&f)?;
        let ledger = f.learning.with_writer(|w| w.ledger_binding_digest())?;
        let book = Book::new(ledger, 1)?;
        let op = digest("terminal-torn");
        let path = f.root.path().join("torn");
        let pin = book.reserve(new(&path)?, &open_directory(f.root.path())?, op, &original)?;
        let mut active = start(
            Some(&book),
            original.predecessor,
            Some(&original.decision),
            Some(&original.evidence),
        )?;
        let result = match f.handle.call(request(&original)).await {
            Ok(Reply::Append(receipt)) => Ok(*receipt),
            Ok(_) => return Err("unexpected reply".into()),
            Err(error) => Err(error),
        };
        let known = match &result {
            Ok(receipt) if writable => receipt.clone(),
            Err(error) if !writable => {
                let Some(Recovery::LedgerCommittedUnacknowledged(r)) = error.recovery() else {
                    return Err("missing witness loss".into());
                };
                r
            }
            _ => return Err("wrong mode".into()),
        };
        active.as_mut().ok_or("missing slot")?.partial_reply()?;
        let Err(error) = retain_terminal(active, result) else {
            return Err("lost local suffix error".into());
        };
        let after = match (&error, error.recovery()) {
            (
                Runtime::LearningOwner(PolicyError::DecisionJournalAfterCommit { .. }),
                Some(Recovery::LedgerAcknowledged(r)),
            ) if writable => r,
            (Runtime::Ledger(_), Some(Recovery::LedgerCommittedUnacknowledged(r))) if !writable => {
                r
            }
            _ => return Err("incorrect recovery class".into()),
        };
        assert_eq!(known.sequence, after.sequence);
        assert_eq!(known.event_digest, after.event_digest);
        assert_eq!(known.chain_digest, after.chain_digest);
        let record = Record::reopen(File::open(path)?, ledger, op, pin)?;
        assert!(record.storage_uncertain());
        if writable {
            assert_eq!(record.for_capture(&f.handle).await?, original);
        } else {
            assert!(record.for_capture(&f.handle).await.is_err());
        }
        f.cancellation.cancel();
        task.await??;
    }
    Ok(())
}

#[tokio::test]
async fn reserved_ticket_is_bound_to_the_exact_slot_and_journal() -> Result<()> {
    let mut f = Fixture::journaled(WitnessMode::Writable).await?;
    let i = original(&f)?;
    let ledger = f.learning.with_writer(|w| w.ledger_binding_digest())?;
    let op = digest("reserved-ticket");
    let dir = open_directory(f.root.path())?;
    f.state.mark_app_server_ready()?;
    let task = f.start();
    let book = f.learning.decision_journal().ok_or("missing journal")?;
    let other = Book::new(ledger, 1)?;
    let file = |name: &str| new(&f.root.path().join(name));
    let wrong = other.reserve_once(file("other")?, &dir, op, &i)?;
    let first = book.reserve_once(file("first")?, &dir, op, &i)?;
    assert_eq!(wrong.intent_digest(), first.intent_digest());
    let pin = first.intent_digest();
    assert!(book.cancel(&i.decision.record_id, pin).is_err());
    assert!(matches!(
        f.handle
            .call(Request::ReservedDecision(Box::new(wrong)))
            .await,
        Err(Runtime::LearningOwner(PolicyError::DecisionJournal))
    ));
    assert!(matches!(
        f.handle.call(request(&i)).await,
        Err(Runtime::LearningOwner(PolicyError::DecisionJournal))
    ));
    drop(first);
    let record = Record::reopen(File::open(f.root.path().join("first"))?, ledger, op, pin)?;
    assert!(record.inspect(&f.handle).await?.is_none());
    let next = book.reserve_once(file("next")?, &dir, op, &i)?;
    assert_eq!(pin, next.intent_digest());
    let Reply::Append(receipt) = f
        .handle
        .call(Request::ReservedDecision(Box::new(next)))
        .await?
    else {
        return Err("ticket append failed".into());
    };
    let record = Record::reopen(File::open(f.root.path().join("next"))?, ledger, op, pin)?;
    let (original, history) = record.confirmed_for_capture(&f.handle).await?;
    assert_eq!(original, i);
    assert_eq!(receipt.event_digest, history.append.event_digest);
    f.cancellation.cancel();
    task.await??;
    Ok(())
}

#[tokio::test]
async fn reserved_ticket_requires_an_installed_owner_even_with_valid_generator_evidence()
-> Result<()> {
    let mut f = Fixture::new(WitnessMode::Writable).await;
    let original = original(&f)?;
    let ledger = f.learning.with_writer(|w| w.ledger_binding_digest())?;
    let book = Book::new(ledger, 1)?;
    let dir = open_directory(f.root.path())?;
    let path = f.root.path().join("uninstalled");
    let op = digest("reserved-foreign");
    let ticket = book.reserve_once(new(&path)?, &dir, op, &original)?;
    let pin = ticket.intent_digest();
    f.state.mark_app_server_ready()?;
    let task = f.start();
    assert!(matches!(
        f.handle
            .call(Request::ReservedDecision(Box::new(ticket)))
            .await,
        Err(Runtime::LearningOwner(PolicyError::DecisionJournal))
    ));
    let record = Record::reopen(File::open(path)?, ledger, op, pin)?;
    assert!(record.inspect(&f.handle).await?.is_none());
    f.cancellation.cancel();
    task.await??;
    Ok(())
}

#[tokio::test]
async fn dropped_ticket_waiter_reopens_only_the_owners_observed_result() -> Result<()> {
    use std::task::Context;
    use std::task::Waker;
    use std::time::Duration;
    for mode in [WitnessMode::Writable, WitnessMode::ReadOnly] {
        let writable = matches!(mode, WitnessMode::Writable);
        let mut f = Fixture::journaled(mode).await?;
        let original = original(&f)?;
        let ledger = f.learning.with_writer(|w| w.ledger_binding_digest())?;
        let op = digest("reserved-no-reply");
        let dir = open_directory(f.root.path())?;
        let path = f.root.path().join("lost");
        let ticket = f
            .learning
            .decision_journal()
            .ok_or("absent journal")?
            .reserve_once(new(&path)?, &dir, op, &original)?;
        let pin = ticket.intent_digest();
        f.state.mark_app_server_ready()?;
        let mut waiting = Box::pin(f.handle.call(Request::ReservedDecision(Box::new(ticket))));
        assert!(
            waiting
                .as_mut()
                .poll(&mut Context::from_waker(Waker::noop()))
                .is_pending()
        );
        drop(waiting);
        assert!(matches!(
            f.handle.call(Request::Snapshot).await,
            Err(Runtime::Busy)
        ));
        // The owner is not yet running. Keep the file locked until the selected
        // request has completed or the queue itself has been discarded.
        assert!(Record::reopen(File::open(&path)?, ledger, op, pin).is_err());
        let task = f.start();
        let snapshot = tokio::time::timeout(Duration::from_secs(5), async {
            loop {
                match f.handle.call(Request::Snapshot).await {
                    Err(Runtime::Busy) => tokio::task::yield_now().await,
                    Ok(Reply::Snapshot(snapshot)) => break Ok(snapshot),
                    Err(e) => break Err(e),
                    Ok(_) => break Err(Runtime::Binding("unexpected snapshot response")),
                }
            }
        })
        .await??;
        assert_eq!(snapshot.records().len(), 1);
        let record = Record::reopen(File::open(&path)?, ledger, op, pin)?;
        assert_eq!(record.has_local_acknowledgement(), writable);
        if writable {
            let h = record.inspect(&f.handle).await?.ok_or("witnessed result")?;
            assert_eq!(h.state, State::WitnessAcknowledged);
            assert_eq!(h.append.event_digest, snapshot.records()[0].event_digest);
        } else {
            use codex_hepta_learning_ledger::DurableLedgerError;
            use codex_hepta_learning_ledger::ProductionLedgerError;
            // The live witness which failed the write has no readable
            // frontier. A snapshot can show the durable event but cannot
            // grant an acknowledgement, even on a historical query.
            assert!(matches!(
                record.inspect(&f.handle).await,
                Err(Error::Runtime(Runtime::Ledger(
                    ProductionLedgerError::Durable(DurableLedgerError::Poisoned)
                )))
            ));
        }
        assert_eq!(record.for_capture(&f.handle).await.is_ok(), writable);
        let issued = f.signing.now;
        f.cancellation.cancel();
        task.await??;
        let root = f.root;
        drop(f.handle);
        drop(f.learning);
        drop(f.state);
        drop(f.config);
        let mut cold =
            Fixture::recovered(&root.path().join("learning"), issued, WitnessMode::Writable).await;
        cold.state.mark_app_server_ready()?;
        let task = cold.start();
        let h = record.inspect(&cold.handle).await?.ok_or("cold receipt")?;
        assert_eq!(h.append.event_digest, snapshot.records()[0].event_digest);
        assert_eq!(h.append.chain_digest, snapshot.records()[0].chain_digest);
        let state = if writable {
            State::WitnessAcknowledged
        } else {
            State::LedgerCommittedUnacknowledged
        };
        assert_eq!(h.state, state);
        assert_eq!(record.for_capture(&cold.handle).await.is_ok(), writable);
        cold.cancellation.cancel();
        task.await??;
    }
    Ok(())
}

#[tokio::test]
async fn rejected_ticket_releases_only_its_reservation_without_writing_a_suffix() -> Result<()> {
    use std::task::Context;
    use std::task::Waker;
    let mut f = Fixture::journaled(WitnessMode::Writable).await?;
    let i = original(&f)?;
    let ledger = f.learning.with_writer(|w| w.ledger_binding_digest())?;
    let op = digest("ticket-rejected");
    let dir = open_directory(f.root.path())?;
    let path = f.root.path().join("busy");
    let book = f.learning.decision_journal().ok_or("absent book")?;
    let mut queue = Box::pin(f.handle.call(Request::Snapshot));
    assert!(
        queue
            .as_mut()
            .poll(&mut Context::from_waker(Waker::noop()))
            .is_pending()
    );
    let ticket = book.reserve_once(new(&path)?, &dir, op, &i)?;
    let pin = ticket.intent_digest();
    let body = std::fs::metadata(&path)?.len();
    assert!(matches!(
        f.handle
            .call(Request::ReservedDecision(Box::new(ticket)))
            .await,
        Err(Runtime::Busy)
    ));
    drop(queue);
    let first = Record::reopen(File::open(&path)?, ledger, op, pin)?;
    assert!(!first.has_local_acknowledgement());
    assert_eq!(std::fs::metadata(&path)?.len(), body);
    let path = f.root.path().join("not-ready");
    let ticket = book.reserve_once(new(&path)?, &dir, op, &i)?;
    let task = f.start();
    tokio::time::timeout(std::time::Duration::from_secs(5), async {
        loop {
            match f.handle.call(Request::Snapshot).await {
                Err(Runtime::Busy) => tokio::task::yield_now().await,
                Err(Runtime::NotReady) => break Ok(()),
                _ => break Err("expected admission refusal"),
            }
        }
    })
    .await??;
    let request = Request::ReservedDecision(Box::new(ticket));
    assert!(matches!(
        f.handle.call(request).await,
        Err(Runtime::NotReady)
    ));
    let other = Record::reopen(File::open(&path)?, ledger, op, pin)?;
    assert!(!other.has_local_acknowledgement());
    f.state.mark_app_server_ready()?;
    assert!(other.inspect(&f.handle).await?.is_none());
    f.cancellation.cancel();
    task.await??;
    Ok(())
}

#[tokio::test]
async fn owner_index_needs_request_and_ledger_and_complete_matching_files() -> Result<()> {
    let f = Fixture::new(WitnessMode::Writable).await;
    let ledger = f.learning.with_writer(|w| w.ledger_binding_digest())?;
    let book = Book::new(ledger, 1)?;
    let root = f.root.path();
    let dir = open_directory(root)?;
    let intent = original(&f)?;
    let op = digest("operation");
    let key = digest("host-request");
    let item = root.join("item");
    let index = root.join("index");
    let reserve = |path: &Path, idx: File| -> Result<_> {
        Ok(book.reserve_indexed_once(new(path)?, idx, &dir, key, op, &intent)?)
    };
    let ticket = reserve(&item, new(&index)?)?;
    let open = |source: &Path, anchor: &Path, writer, lookup| -> Result<_> {
        Ok(Record::reopen_indexed(
            File::open(source)?,
            File::open(anchor)?,
            writer,
            lookup,
        )?)
    };
    assert!(open(&item, &index, ledger, key).is_err());
    drop(ticket);
    let restored = open(&item, &index, ledger, key)?;
    assert_eq!(restored.operation_digest(), op);
    assert!(!restored.has_local_acknowledgement());
    assert!(open(&item, &index, ledger, digest("another-request")).is_err());
    assert!(open(&item, &index, digest("wrong-ledger"), key).is_err());
    let actual = std::fs::read(&index)?;
    let invalid = root.join("invalid");
    for len in 0..actual.len() {
        std::fs::write(&invalid, &actual[..len])?;
        assert!(open(&item, &invalid, ledger, key).is_err());
    }
    let mut long = actual.clone();
    long.push(0);
    std::fs::write(&invalid, long)?;
    assert!(open(&item, &invalid, ledger, key).is_err());
    for i in [0, 31, 32, 63, 64, 95] {
        let mut changed = actual.clone();
        changed[i] ^= 1;
        std::fs::write(&invalid, changed)?;
        assert!(open(&item, &invalid, ledger, key).is_err());
    }
    let other = root.join("other");
    let alternate = book.reserve_once(new(&other)?, &dir, digest("new-op"), &intent)?;
    drop(alternate);
    assert!(open(&other, &index, ledger, key).is_err());
    assert!(reserve(&root.join("unused"), File::open(&index)?).is_err());
    assert_eq!(std::fs::read(&index)?, actual);
    Ok(())
}

#[tokio::test]
async fn failed_index_after_intent_sync_releases_ticket_and_never_admits() -> Result<()> {
    let f = Fixture::new(WitnessMode::Writable).await;
    let ledger = f.learning.with_writer(|w| w.ledger_binding_digest())?;
    let book = Book::new(ledger, 1)?;
    let root = f.root.path();
    let dir = open_directory(root)?;
    let intent = original(&f)?;
    let op = digest("operation");
    let key = digest("host-request");
    let damaged = root.join("failed-index");
    let item = root.join("item");
    drop(new(&damaged)?);
    let result =
        book.reserve_indexed_once(new(&item)?, File::open(&damaged)?, &dir, key, op, &intent);
    assert!(matches!(result, Err(Error::Io(_))));
    assert!(std::fs::metadata(&item)?.len() > 0);
    assert!(
        Record::reopen_indexed(File::open(&item)?, File::open(&damaged)?, ledger, key).is_err()
    );
    let alias = new(&root.join("same-file"))?;
    assert!(
        book.reserve_indexed_once(alias.try_clone()?, alias, &dir, key, op, &intent)
            .is_err()
    );
    let next = book.reserve_indexed_once(
        new(&root.join("next"))?,
        new(&root.join("next-index"))?,
        &dir,
        key,
        op,
        &intent,
    )?;
    let original = Record::reopen(File::open(&item)?, ledger, op, next.intent_digest())?;
    assert!(!original.has_local_acknowledgement());
    drop(next);
    Ok(())
}
