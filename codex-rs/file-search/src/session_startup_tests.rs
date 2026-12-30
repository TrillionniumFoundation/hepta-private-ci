use super::FileSearchOptions;
use super::FileSearchSnapshot;
use super::SessionReporter;
use super::WorkSignal;
use super::create_session_with_walker;
use crossbeam_channel::Receiver;
use crossbeam_channel::RecvTimeoutError;
use crossbeam_channel::Sender;
use crossbeam_channel::TryRecvError;
use crossbeam_channel::bounded;
use pretty_assertions::assert_eq;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::thread;
use std::time::Duration;

struct StartupReporter {
    initial_sent: AtomicBool,
    initial: Sender<(thread::ThreadId, FileSearchSnapshot)>,
    release_initial: Receiver<()>,
    callback_returned: Arc<AtomicBool>,
    complete: Sender<()>,
}

impl SessionReporter for StartupReporter {
    fn on_update(&self, snapshot: &FileSearchSnapshot) {
        if !self.initial_sent.swap(/*val*/ true, Ordering::AcqRel) {
            self.initial
                .send((thread::current().id(), snapshot.clone()))
                .expect("initial snapshot receiver");
            self.release_initial
                .recv_timeout(Duration::from_secs(/*secs*/ 5))
                .expect("release initial callback");
            self.callback_returned
                .store(/*val*/ true, Ordering::Release);
        }
    }

    fn on_complete(&self) {
        let _ = self.complete.send(());
    }
}

#[test]
fn initial_snapshot_precedes_walk_and_waits_for_the_first_query() {
    let directory = tempfile::tempdir().expect("search directory");
    let (initial_tx, initial_rx) = bounded(/*cap*/ 1);
    let (release_initial_tx, release_initial_rx) = bounded(/*cap*/ 1);
    let (walk_started_tx, walk_started_rx) = bounded(/*cap*/ 1);
    let (complete_tx, complete_rx) = bounded(/*cap*/ 1);
    let callback_returned = Arc::new(AtomicBool::new(/*v*/ false));
    let reporter = Arc::new(StartupReporter {
        initial_sent: AtomicBool::new(/*v*/ false),
        initial: initial_tx,
        release_initial: release_initial_rx,
        callback_returned: callback_returned.clone(),
        complete: complete_tx,
    });

    let session = create_session_with_walker(
        vec![directory.path().to_path_buf()],
        FileSearchOptions::default(),
        reporter,
        /*cancel_flag*/ None,
        move |inner, _overrides, _injector| {
            let _ = walk_started_tx.send(callback_returned.load(Ordering::Acquire));
            let _ = inner.work_tx.send(WorkSignal::WalkComplete);
        },
    )
    .expect("session creation returns while the initial callback is held");

    let (callback_thread, snapshot) = initial_rx
        .recv_timeout(Duration::from_secs(/*secs*/ 5))
        .expect("initial snapshot");
    assert_ne!(callback_thread, thread::current().id());
    assert_eq!(snapshot, FileSearchSnapshot::default());
    assert!(matches!(
        walk_started_rx.try_recv(),
        Err(TryRecvError::Empty)
    ));

    release_initial_tx.send(()).expect("release callback");
    assert!(
        walk_started_rx
            .recv_timeout(Duration::from_secs(/*secs*/ 5))
            .expect("walker starts after the initial callback returns")
    );
    assert!(matches!(
        complete_rx.recv_timeout(Duration::from_millis(/*millis*/ 100)),
        Err(RecvTimeoutError::Timeout)
    ));

    session.update_query("missing");
    complete_rx
        .recv_timeout(Duration::from_secs(/*secs*/ 5))
        .expect("the explicit query completes even when there are no indexed files");
}
