//! One blocking native owner; the queue transports no borrowed native object.

use std::sync::Arc;

use codex_utils_hia_native::sqlite_error_capture::BoundaryError;
use futures::channel::oneshot;

use super::ExitObserver;
use super::RetiredDatabase;
use super::Settings;
use super::cleanup::OwnerExit;
use super::cleanup::Resources;
use super::protocol::Action;
use super::protocol::BoundaryKind;
use super::protocol::LostBoundary;
use super::protocol::Reply;
use super::rendezvous::Message;
use super::rendezvous::Offer;
use super::rendezvous::deliver;

fn rejected(reason: &str) -> Arc<Reply> {
    Arc::new(Reply::Boundary(BoundaryError::Rejected(reason.to_owned())))
}

fn updated_cleanup(
    record: &Arc<LostBoundary>,
    index: usize,
    value: Arc<Reply>,
) -> Arc<LostBoundary> {
    let mut cleanup = record.cleanup.clone();
    cleanup[index] = Some(value);
    Arc::new(LostBoundary {
        kind: record.kind,
        original: Arc::clone(&record.original),
        cleanup,
        suppressed_drop_rollback: record.suppressed_drop_rollback,
    })
}

pub(super) fn run(
    settings: Settings,
    retired: RetiredDatabase,
    observer: ExitObserver,
    commands: flume::Receiver<Message>,
    ready: oneshot::Sender<Offer>,
) -> OwnerExit {
    // Loader Rc, Session and all owned Rows originate on this OS thread.
    let (mut resources, opened) = Resources::open(&settings, retired, observer);
    let opened = Arc::new(opened);
    let ready_acknowledged = deliver(ready, Arc::clone(&opened));
    if !ready_acknowledged || !opened.opened() {
        let lost = (!ready_acknowledged).then(|| {
            Arc::new(LostBoundary {
                kind: BoundaryKind::Startup,
                original: opened,
                cleanup: [None, None, None],
                suppressed_drop_rollback: false,
            })
        });
        return resources.finish(lost, [None, None]);
    }

    let mut lost: Option<Arc<LostBoundary>> = None;
    let mut suppress_drop = false;
    let mut last_drop_cleanup = [None, None];
    while let Ok(Message { action, reply }) = commands.recv() {
        resources.counts.commands = resources.counts.commands.saturating_add(/*rhs*/ 1);
        if matches!(action, Action::DropRollback) {
            if suppress_drop {
                suppress_drop = false;
                resources.counts.suppressed_drop_rollbacks = resources
                    .counts
                    .suppressed_drop_rollbacks
                    .saturating_add(/*rhs*/ 1);
                if let Some(record) = &lost {
                    lost = Some(Arc::new(LostBoundary {
                        kind: record.kind,
                        original: Arc::clone(&record.original),
                        cleanup: record.cleanup.clone(),
                        suppressed_drop_rollback: true,
                    }));
                }
                continue;
            }
            // Transaction Drop is a queued operation. It cannot release an
            // in-flight call's handle or synchronously touch SQLite itself.
            last_drop_cleanup = [None, None];
            match resources.finalize_known() {
                Ok(finalized) => last_drop_cleanup[0] = finalized,
                Err(reason) => {
                    last_drop_cleanup[0] =
                        Some(rejected(&format!("Drop cleanup not entered: {reason:?}")));
                    continue;
                }
            }
            last_drop_cleanup[1] = match resources.rollback_known() {
                Ok(rolled_back) => rolled_back,
                Err(reason) => Some(rejected(&format!("Drop rollback not entered: {reason:?}"))),
            };
            if let Some(record) = &lost {
                let mut next = Arc::clone(record);
                for (index, value) in last_drop_cleanup.iter().enumerate() {
                    if let Some(value) = value {
                        next = updated_cleanup(&next, index, Arc::clone(value));
                    }
                }
                lost = Some(next);
            }
            continue;
        }
        let Some(receiver) = reply else {
            // Only the dedicated DropRollback message is permitted no ACK.
            break;
        };
        if matches!(action, Action::TakeLost) {
            if deliver(receiver, Arc::new(Reply::Lost(lost.clone()))) {
                lost = None;
            }
            continue;
        }
        let allowed_while_lost = matches!(action, Action::Snapshot | Action::Dispose);
        if (lost.is_some() || resources.blocked()) && !allowed_while_lost {
            deliver(
                receiver,
                rejected("previous result or cleanup requires explicit observation"),
            );
            continue;
        }
        if matches!(action, Action::Dispose)
            && lost
                .as_ref()
                .is_some_and(|record| record.cleanup[2].is_some())
        {
            deliver(
                receiver,
                rejected("previous disposal already has a retained result"),
            );
            continue;
        }
        let kind = match &action {
            Action::Begin => BoundaryKind::Begin,
            Action::Commit => BoundaryKind::Commit,
            Action::Rollback => BoundaryKind::Rollback,
            Action::Prepare { .. } => BoundaryKind::Prepare,
            Action::Step => BoundaryKind::Step,
            Action::Finalize => BoundaryKind::Finalize,
            Action::Cancel => BoundaryKind::Cancel,
            Action::Snapshot => BoundaryKind::Snapshot,
            Action::Dispose => BoundaryKind::Dispose,
            Action::TakeLost | Action::DropRollback => unreachable!("handled delivery bookkeeping"),
            #[cfg(test)]
            Action::PanicAfterOpen { .. } => BoundaryKind::Snapshot,
        };
        let value = Arc::new(resources.execute(&action));
        if matches!(action, Action::Dispose)
            && let Some(record) = &lost
        {
            lost = Some(updated_cleanup(
                record,
                /*index*/ 2,
                Arc::clone(&value),
            ));
        }
        if deliver(receiver, Arc::clone(&value)) {
            continue;
        }
        // A previously retained primary must never be overwritten by losing
        // delivery of a diagnostic snapshot or physical disposal.
        if lost.is_some() {
            continue;
        }
        let mut record = LostBoundary {
            kind,
            original: Arc::clone(&value),
            cleanup: [None, None, None],
            suppressed_drop_rollback: false,
        };
        match kind {
            BoundaryKind::Begin => {
                // No Transaction was constructed, so there will be no Drop
                // rollback. Cleanup also covers an ACTIVE native state whose
                // result-copy failed; an idle failed BEGIN issues no rollback.
                let safe = match resources.rollback_known() {
                    Ok(Some(rolled_back)) => {
                        let safe = rolled_back.rolled_back();
                        record.cleanup[1] = Some(rolled_back);
                        safe
                    }
                    Ok(None) => !value.began(),
                    Err(reason) => {
                        record.cleanup[1] = Some(rejected(&format!(
                            "lost BEGIN rollback not entered: {reason:?}"
                        )));
                        false
                    }
                };
                lost = Some(Arc::new(record));
                if !safe {
                    break;
                }
                continue;
            }
            BoundaryKind::Commit if value.committed() => suppress_drop = true,
            BoundaryKind::Rollback if value.rolled_back() => suppress_drop = true,
            BoundaryKind::Prepare | BoundaryKind::Step | BoundaryKind::Finalize => {
                record.cleanup[0] = match resources.finalize_known() {
                    Ok(finalized) => finalized,
                    Err(reason) => Some(rejected(&format!(
                        "lost query cleanup not entered: {reason:?}"
                    ))),
                };
            }
            BoundaryKind::Startup
            | BoundaryKind::Commit
            | BoundaryKind::Rollback
            | BoundaryKind::Cancel
            | BoundaryKind::Snapshot
            | BoundaryKind::Dispose => {}
        }
        lost = Some(Arc::new(record));
    }
    resources.finish(lost, last_drop_cleanup)
}
