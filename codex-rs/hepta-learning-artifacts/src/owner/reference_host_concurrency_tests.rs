use super::*;
use std::sync::Condvar;
use std::sync::Mutex;
use std::sync::mpsc;
use std::time::Duration;
use std::time::Instant;

struct PausePrepared {
    inner: FsOwnerDurableStoreV1,
    entered: Mutex<Option<mpsc::Sender<()>>>,
    released: Mutex<bool>,
    wake: Condvar,
    result_creations: AtomicU64,
}
impl OwnerDurableStoreV1 for PausePrepared {
    fn root(&self) -> &Path {
        self.inner.root()
    }
    fn ensure_directory(&self, path: &Path) -> Result<(), OwnerJournalError> {
        self.inner.ensure_directory(path)
    }
    fn read_optional(
        &self,
        path: &Path,
        maximum: usize,
    ) -> Result<Option<Vec<u8>>, OwnerJournalError> {
        self.inner.read_optional(path, maximum)
    }
    fn sync_exact(&self, path: &Path, bytes: &[u8]) -> Result<(), OwnerJournalError> {
        self.inner.sync_exact(path, bytes)
    }
    fn write_new(&self, path: &Path, bytes: &[u8]) -> Result<(), OwnerJournalError> {
        self.inner.write_new(path, bytes)?;
        if path == Path::new("host/results/concurrent-reload.result") {
            self.result_creations.fetch_add(1, Ordering::Relaxed);
        }
        if path == Path::new("host/requests/concurrent-reload.prepared") {
            if let Some(sender) = self.entered.lock().fixture("sender mutex").take() {
                sender.send(()).fixture("actual prepare entered");
            }
            let (released, _) = self
                .wake
                .wait_timeout_while(
                    self.released.lock().fixture("gate mutex"),
                    Duration::from_secs(5),
                    |released| !*released,
                )
                .fixture("bounded prepare gate");
            assert!(*released, "test did not release actual prepare gate");
        }
        Ok(())
    }
}

#[test]
fn concurrent_identical_reload_executes_once_and_returns_the_same_terminal() {
    let directory = TestDir::new();
    let bootstrap = bootstrap(&directory);
    let clock = Arc::new(Clock(AtomicU64::new(20)));
    let (sender, receiver) = mpsc::channel();
    let store = Arc::new(PausePrepared {
        inner: FsOwnerDurableStoreV1::open(&bootstrap.runtime.service.root)
            .fixture("actual journal"),
        entered: Mutex::new(Some(sender)),
        released: Mutex::new(false),
        wake: Condvar::new(),
        result_creations: AtomicU64::new(0),
    });
    let host = Arc::new(
        LearningArtifactReferenceHostV1::open_with_clock_and_store(bootstrap, clock, store.clone())
            .fixture("host"),
    );
    write_authz(&directory, 2, &grants(Some(operator_grant())));
    let request = admin_request(
        "concurrent-reload",
        ArtifactOwnerActionV1::ReloadAuthz,
        20,
        1,
    );
    let first = {
        let host = host.clone();
        let request = request.clone();
        std::thread::spawn(move || host.handle(request, 20))
    };
    receiver
        .recv_timeout(Duration::from_secs(5))
        .fixture("first reached real durable prepare");
    let second = {
        let host = host.clone();
        std::thread::spawn(move || host.handle(request, 20))
    };
    let deadline = Instant::now() + Duration::from_secs(5);
    while host.metrics().requests_received != 2 {
        assert!(
            Instant::now() < deadline,
            "second request did not enter host"
        );
        std::thread::yield_now();
    }
    *store.released.lock().fixture("release gate") = true;
    store.wake.notify_all();
    let first = first
        .join()
        .fixture("first thread")
        .fixture("first terminal");
    let second = second
        .join()
        .fixture("second thread")
        .fixture("second terminal");
    assert!(!first.replayed);
    assert!(second.replayed);
    assert_eq!(first.response, second.response);
    assert_eq!(host.metrics().authz_reloads, 1);
    assert_eq!(store.result_creations.load(Ordering::Relaxed), 1);
    assert!(
        directory
            .0
            .join("store/host/audit/concurrent-reload.audit")
            .is_file()
    );
}
