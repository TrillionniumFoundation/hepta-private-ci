use super::*;
use std::sync::Mutex;

struct FaultStore {
    inner: FsOwnerDurableStoreV1,
    fail: Mutex<Option<&'static str>>,
    synced: Mutex<Vec<PathBuf>>,
}
impl FaultStore {
    fn take_fault(&self, at: &str) -> bool {
        let mut fail = self.fail.lock().fixture("fault mutex");
        if *fail == Some(at) {
            *fail = None;
            true
        } else {
            false
        }
    }
    fn arm(&self, at: &'static str) {
        *self.fail.lock().fixture("fault mutex") = Some(at);
    }
}
fn uncertainty() -> OwnerJournalError {
    OwnerJournalError::Durability(crate::HostDurabilityError::Indeterminate(
        std::io::Error::other("injected actual-store sync uncertainty"),
    ))
}
impl OwnerDurableStoreV1 for FaultStore {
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
    fn write_new(&self, path: &Path, bytes: &[u8]) -> Result<(), OwnerJournalError> {
        if path.starts_with("host/audit") && self.take_fault("before_audit") {
            return Err(uncertainty());
        }
        self.inner.write_new(path, bytes)?;
        if (path.starts_with("host/results") && self.take_fault("after_result"))
            || (path.starts_with("host/audit") && self.take_fault("after_audit"))
        {
            return Err(uncertainty());
        }
        Ok(())
    }
    fn sync_exact(&self, path: &Path, bytes: &[u8]) -> Result<(), OwnerJournalError> {
        if path.starts_with("host/results") && self.take_fault("resync_result") {
            return Err(uncertainty());
        }
        self.inner.sync_exact(path, bytes)?;
        self.synced
            .lock()
            .fixture("sync evidence")
            .push(path.to_path_buf());
        Ok(())
    }
}
fn terminal() -> OwnerStoredResultV1 {
    OwnerStoredResultV1 {
        response: b"success\n".to_vec(),
        should_shutdown: false,
        outcome: OwnerCommandOutcomeV1::Success,
    }
}

#[test]
fn maximum_terminal_response_survives_cold_journal_replay() {
    let directory = TestDir::new();
    let root =
        crate::provision_private_root_v1(directory.0.join("journal")).fixture("private journal");
    let journal = OwnerRequestJournalV1::new(Arc::new(
        FsOwnerDurableStoreV1::open(&root).fixture("real store"),
    ));
    let request = id("maximum-response");
    let client = id("operator");
    let digest = digest("signed maximum response request");
    let result = OwnerStoredResultV1 {
        response: vec![b'x'; 1024 * 1024],
        should_shutdown: false,
        outcome: OwnerCommandOutcomeV1::Success,
    };
    journal
        .prepare(&request, digest, &client, "status")
        .fixture("prepared");
    assert_eq!(
        journal
            .complete(&request, digest, &client, "status", 20, result.clone())
            .fixture("maximum response accepted"),
        result
    );
    drop(journal);

    let reopened = OwnerRequestJournalV1::new(Arc::new(
        FsOwnerDurableStoreV1::open(&root).fixture("reopened real store"),
    ));
    assert_eq!(
        reopened
            .lookup_terminal(&request, digest, &client, "status")
            .fixture("accepted completion remains readable after reopening"),
        Some(result.clone())
    );
    assert_eq!(
        reopened
            .prepare(&request, digest, &client, "status")
            .fixture("terminal retry cannot execute again"),
        OwnerRequestDispositionV1::ReturnStored(result)
    );

    let oversized = id("oversized-response");
    reopened
        .prepare(&oversized, digest, &client, "status")
        .fixture("oversized request prepared");
    assert!(matches!(
        reopened.complete(
            &oversized,
            digest,
            &client,
            "status",
            20,
            OwnerStoredResultV1 {
                response: vec![b'x'; 1024 * 1024 + 1],
                should_shutdown: false,
                outcome: OwnerCommandOutcomeV1::Success,
            },
        ),
        Err(OwnerJournalError::Capacity)
    ));
    assert!(!root.join("host/results/oversized-response.result").exists());
    assert!(!root.join("host/audit/oversized-response.audit").exists());
}

#[test]
fn visible_terminal_requires_resync_and_missing_audit_is_repaired_without_execute() {
    for cut in ["after_result", "before_audit", "after_audit"] {
        let directory = TestDir::new();
        let root = crate::provision_private_root_v1(directory.0.join("journal"))
            .fixture("private journal");
        let store = Arc::new(FaultStore {
            inner: FsOwnerDurableStoreV1::open(&root).fixture("real store"),
            fail: Mutex::new(None),
            synced: Mutex::new(Vec::new()),
        });
        let journal = OwnerRequestJournalV1::new(store.clone());
        let request = id("cut");
        let client = id("operator");
        let digest = digest("signed request");
        assert_eq!(
            journal
                .prepare(&request, digest, &client, "status")
                .fixture("prepared"),
            OwnerRequestDispositionV1::Execute
        );
        store.arm(cut);
        assert!(
            journal
                .complete(&request, digest, &client, "status", 20, terminal())
                .is_err()
        );
        let result_bytes =
            fs::read(root.join("host/results/cut.result")).fixture("visible immutable result");
        store.arm("resync_result");
        assert!(
            journal
                .prepare(&request, digest, &client, "status")
                .is_err(),
            "visible bytes alone cannot close uncertainty"
        );
        assert_eq!(
            journal
                .prepare(&request, digest, &client, "status")
                .fixture("exact repair"),
            OwnerRequestDispositionV1::ReturnStored(terminal())
        );
        assert_eq!(
            fs::read(root.join("host/results/cut.result")).fixture("result unchanged"),
            result_bytes
        );
        assert!(root.join("host/audit/cut.audit").is_file());
        assert!(
            store
                .synced
                .lock()
                .fixture("sync evidence")
                .contains(&PathBuf::from("host/results/cut.result"))
        );
        if cut == "after_audit" {
            assert!(
                store
                    .synced
                    .lock()
                    .fixture("audit resync evidence")
                    .contains(&PathBuf::from("host/audit/cut.audit"))
            );
        }
    }
}

#[test]
fn same_length_valid_hex_response_corruption_is_never_a_terminal_receipt() {
    let directory = TestDir::new();
    let root =
        crate::provision_private_root_v1(directory.0.join("journal")).fixture("private journal");
    let journal = OwnerRequestJournalV1::new(Arc::new(
        FsOwnerDurableStoreV1::open(&root).fixture("real store"),
    ));
    let request = id("corrupt");
    let client = id("operator");
    let digest = digest("signed request");
    journal
        .prepare(&request, digest, &client, "status")
        .fixture("prepared");
    journal
        .complete(&request, digest, &client, "status", 20, terminal())
        .fixture("complete");
    let path = root.join("host/results/corrupt.result");
    let text = fs::read_to_string(&path).fixture("canonical terminal");
    let mut lines: Vec<_> = text.lines().map(str::to_owned).collect();
    let mut hex = lines[10].as_bytes().to_vec();
    hex[0] = if hex[0] == b'0' { b'1' } else { b'0' };
    lines[10] = String::from_utf8(hex).fixture("still valid hex");
    let altered = format!("{}\n", lines.join("\n"));
    assert_eq!(altered.len(), text.len());
    fs::write(&path, &altered).fixture("same-length corruption");
    fs::remove_file(root.join("host/audit/corrupt.audit")).fixture("audit-loss boundary");
    assert!(
        journal
            .prepare(&request, digest, &client, "status")
            .is_err()
    );
    assert_eq!(
        fs::read(&path).fixture("never rewritten"),
        altered.as_bytes()
    );
    assert!(!root.join("host/audit/corrupt.audit").exists());
}

#[test]
fn replay_shutdown_decision_comes_from_typed_terminal_not_response_substrings() {
    let directory = TestDir::new();
    let host = LearningArtifactReferenceHostV1::open_with_clock(
        bootstrap(&directory),
        Arc::new(Clock(AtomicU64::new(20))),
    )
    .fixture("host");
    let request = request(
        "typed-status",
        ArtifactOwnerActionV1::Status,
        Vec::new(),
        20,
        1,
    );
    let journal = OwnerRequestJournalV1::new(Arc::new(
        FsOwnerDurableStoreV1::open(directory.0.join("store")).fixture("same protected journal"),
    ));
    journal
        .prepare(
            &request.request_id,
            request.request_digest(),
            &request.client_id,
            "status",
        )
        .fixture("fixture prepare");
    let response = OwnerStoredResultV1 {
        response: b"{\"schema\":\"hepta.learning-artifactd.shutdown.v1\",\"accepted\":true}\n"
            .to_vec(),
        should_shutdown: false,
        outcome: OwnerCommandOutcomeV1::Success,
    };
    journal
        .complete(
            &request.request_id,
            request.request_digest(),
            &request.client_id,
            "status",
            20,
            response,
        )
        .fixture("typed non-shutdown terminal");
    let result = host.handle(request, 20).fixture("exact terminal replay");
    assert!(result.replayed);
    assert!(!result.should_shutdown);
    assert!(!host.shutdown_requested());
}
