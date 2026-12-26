use super::*;
use pretty_assertions::assert_eq;

fn digest(label: &str) -> Digest32 {
    Digest32::of_bytes(label.as_bytes())
}

fn intent(operation: ControlOperationKindV1) -> ControlDispatchIntentV1 {
    ControlDispatchIntentV1 {
        dispatch_id: StableId::new("dispatch.control").expect("id"),
        cell_id: StableId::new("cell.control").expect("id"),
        generation: Generation::new(/*value*/ 3).expect("generation"),
        scope_digest: digest("scope"),
        operation,
        request_digest: digest("request"),
        route_fence_digest: digest("fence"),
        idempotency_key_digest: digest("idempotency"),
        payload_digest: digest("payload"),
        precondition_digest: digest("precondition"),
        effect_class_digest: digest("effect"),
        deadline_ms: 10,
        expiry_ms: 20,
        authority: AuthorityPosture::DENY_ALL,
    }
}

#[test]
fn control_owner_is_idempotent_and_reconciles_restart() {
    let mut owner = InMemoryControlRoleOwnerV1::default();
    owner
        .activate_generation(
            StableId::new("cell.control").expect("id"),
            Generation::new(/*value*/ 3).expect("generation"),
            digest("fence"),
        )
        .expect("activate");
    let prepared = owner
        .prepare(intent(ControlOperationKindV1::Router))
        .expect("prepare");
    assert_eq!(
        owner
            .prepare(intent(ControlOperationKindV1::Router))
            .expect("retry"),
        prepared
    );
    let forwarded = owner.forward(&prepared.dispatch_id).expect("forward");
    let terminal = owner
        .record_terminal(&prepared.dispatch_id, digest("terminal"))
        .expect("terminal");
    assert_eq!(terminal.status, ControlDispatchStatusV1::Terminal);
    let reconciled = owner
        .reconcile_restart(&prepared.dispatch_id)
        .expect("reconcile");
    assert_eq!(reconciled.status, ControlDispatchStatusV1::Reconciled);
    assert!(reconciled.restart_reconciliation_digest.is_some());
    assert_ne!(forwarded, reconciled);
    let mut invalid = reconciled;
    invalid.restart_reconciliation_digest = None;
    assert_eq!(
        invalid.validate(),
        Err(ControlOwnerErrorV1::ReconciliationMissing)
    );
    let mut invalid = forwarded;
    invalid.restart_reconciliation_digest = Some(digest("unexpected-reconciliation"));
    assert_eq!(
        invalid.validate(),
        Err(ControlOwnerErrorV1::UnexpectedReconciliation)
    );
}

#[test]
fn stale_generation_and_route_fence_are_rejected() {
    let mut owner = InMemoryControlRoleOwnerV1::default();
    owner
        .activate_generation(
            StableId::new("cell.control").expect("id"),
            Generation::new(/*value*/ 4).expect("generation"),
            digest("fence.v2"),
        )
        .expect("activate");
    let mut stale = intent(ControlOperationKindV1::Router);
    stale.generation = Generation::new(/*value*/ 3).expect("generation");
    assert_eq!(
        owner.prepare(stale),
        Err(ControlOwnerErrorV1::GenerationRegression)
    );
    let mut wrong_fence = intent(ControlOperationKindV1::Router);
    wrong_fence.generation = Generation::new(/*value*/ 4).expect("generation");
    assert_eq!(
        owner.prepare(wrong_fence),
        Err(ControlOwnerErrorV1::RouteFenceMismatch)
    );
}

#[test]
fn action_proposal_never_grants_effect_authority() {
    let mut owner = InMemoryControlRoleOwnerV1::default();
    let receipt = owner
        .prepare(intent(ControlOperationKindV1::ActionProposal))
        .expect("prepare");
    assert!(!receipt.execution_allowed);
    assert_eq!(receipt.status, ControlDispatchStatusV1::Prepared);
}

#[test]
fn forward_rechecks_fence_and_restart_requires_terminal_receipt() {
    let mut owner = InMemoryControlRoleOwnerV1::default();
    owner
        .activate_generation(
            StableId::new("cell.control").expect("id"),
            Generation::new(/*value*/ 3).expect("generation"),
            digest("fence"),
        )
        .expect("activate");
    let prepared = owner
        .prepare(intent(ControlOperationKindV1::Router))
        .expect("prepare");
    owner
        .activate_generation(
            StableId::new("cell.control").expect("id"),
            Generation::new(/*value*/ 4).expect("generation"),
            digest("fence.v2"),
        )
        .expect("cutover");
    assert_eq!(
        owner.forward(&prepared.dispatch_id),
        Err(ControlOwnerErrorV1::GenerationRegression)
    );

    let mut fresh = InMemoryControlRoleOwnerV1::default();
    fresh
        .activate_generation(
            StableId::new("cell.control").expect("id"),
            Generation::new(/*value*/ 3).expect("generation"),
            digest("fence"),
        )
        .expect("activate");
    let prepared = fresh
        .prepare(intent(ControlOperationKindV1::Router))
        .expect("prepare");
    fresh.forward(&prepared.dispatch_id).expect("forward");
    assert_eq!(
        fresh.reconcile_restart(&prepared.dispatch_id),
        Err(ControlOwnerErrorV1::TerminalReceiptMissing)
    );
}

#[test]
fn idempotency_key_cannot_be_reused_by_another_dispatch() {
    let mut owner = InMemoryControlRoleOwnerV1::default();
    let first = owner
        .prepare(intent(ControlOperationKindV1::Planner))
        .expect("prepare");
    let mut duplicate = intent(ControlOperationKindV1::Planner);
    duplicate.dispatch_id = StableId::new("dispatch.control.other").expect("id");
    assert_eq!(
        owner.prepare(duplicate),
        Err(ControlOwnerErrorV1::IdempotencyKeyConflict)
    );
    assert_eq!(first.status, ControlDispatchStatusV1::Prepared);
}

#[test]
fn terminal_and_reconciliation_retries_are_idempotent() {
    let mut owner = InMemoryControlRoleOwnerV1::default();
    let prepared = owner
        .prepare(intent(ControlOperationKindV1::Communication))
        .expect("prepare");
    let forwarded = owner.forward(&prepared.dispatch_id).expect("forward");
    assert_eq!(
        owner.forward(&prepared.dispatch_id).expect("forward retry"),
        forwarded
    );
    let terminal_digest = digest("terminal.retry");
    let terminal = owner
        .record_terminal(&prepared.dispatch_id, terminal_digest)
        .expect("terminal");
    assert_eq!(
        owner
            .record_terminal(&prepared.dispatch_id, terminal_digest)
            .expect("terminal retry"),
        terminal
    );
    assert_eq!(
        owner.record_terminal(&prepared.dispatch_id, digest("other")),
        Err(ControlOwnerErrorV1::TerminalReceiptConflict)
    );
    let reconciled = owner
        .reconcile_restart(&prepared.dispatch_id)
        .expect("reconcile");
    assert_eq!(
        owner
            .reconcile_restart(&prepared.dispatch_id)
            .expect("reconcile retry"),
        reconciled
    );
    assert_eq!(
        owner
            .forward(&prepared.dispatch_id)
            .expect("late forward retry"),
        reconciled
    );
}

struct DurableTestDirectory(std::path::PathBuf);

impl DurableTestDirectory {
    fn new() -> Self {
        let root = std::env::temp_dir().join(format!(
            "hepta-control-exclusive-{}-{}",
            std::process::id(),
            std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .expect("clock")
                .as_nanos()
        ));
        std::fs::create_dir(&root).expect("test directory");
        Self(root)
    }

    fn file(&self) -> std::path::PathBuf {
        self.0.join("control")
    }
}

impl Drop for DurableTestDirectory {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}

#[test]
fn durable_control_stale_open_owner_cannot_overwrite_newer_state() {
    let root = DurableTestDirectory::new();
    let path = root.file();
    let mut first = DurableControlRoleOwnerV1::open(&path).expect("first");
    let mut second = DurableControlRoleOwnerV1::open(&path).expect("second");
    first
        .activate_generation(
            StableId::new("cell.control").expect("id"),
            Generation::new(/*value*/ 3).expect("generation"),
            digest("fence"),
        )
        .expect("committed generation");
    assert_eq!(
        second.prepare(intent(ControlOperationKindV1::Router)),
        Err(ControlOwnerErrorV1::StaleWriter)
    );
    let mut reopened = DurableControlRoleOwnerV1::open(&path).expect("reopen");
    let prepared = reopened
        .prepare(intent(ControlOperationKindV1::Router))
        .expect("new writer");
    assert_eq!(prepared.status, ControlDispatchStatusV1::Prepared);
    assert_eq!(
        first.forward(&prepared.dispatch_id),
        Err(ControlOwnerErrorV1::StaleWriter)
    );
}

#[test]
fn durable_control_rejects_os_writer_lock_contention() {
    let root = DurableTestDirectory::new();
    let path = root.file();
    let mut owner = DurableControlRoleOwnerV1::open(&path).expect("open");
    let guard = lock_durable_control_writer(&path).expect("hold lock");
    assert_eq!(
        owner.prepare(intent(ControlOperationKindV1::ActionProposal)),
        Err(ControlOwnerErrorV1::WriterUnavailable)
    );
    drop(guard);
    owner
        .activate_generation(
            StableId::new("cell.control").expect("id"),
            Generation::new(/*value*/ 3).expect("generation"),
            digest("fence"),
        )
        .expect("writer after release");
}

#[test]
fn idempotent_durable_control_retry_does_not_rewrite_snapshot() {
    let root = DurableTestDirectory::new();
    let path = root.file();
    let mut owner = DurableControlRoleOwnerV1::open(&path).expect("open");
    owner
        .prepare(intent(ControlOperationKindV1::Planner))
        .expect("first");
    let before = std::fs::read(&path).expect("read");
    owner
        .prepare(intent(ControlOperationKindV1::Planner))
        .expect("repeat");
    assert_eq!(std::fs::read(&path).expect("read"), before);
}

#[test]
fn durable_control_owner_reopens_terminal_chain_and_rejects_tamper() {
    let path = std::env::temp_dir().join(format!(
        "hepta-control-owner-{}-{}.bin",
        std::process::id(),
        std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .expect("clock")
            .as_nanos()
    ));
    let mut owner = DurableControlRoleOwnerV1::open(&path).expect("open");
    owner
        .activate_generation(
            StableId::new("cell.control").expect("id"),
            Generation::new(/*value*/ 3).expect("generation"),
            digest("fence"),
        )
        .expect("activate");
    let prepared = owner
        .prepare(intent(ControlOperationKindV1::Communication))
        .expect("prepare");
    owner.forward(&prepared.dispatch_id).expect("forward");
    owner
        .record_terminal(&prepared.dispatch_id, digest("terminal"))
        .expect("terminal");
    let mut restored = DurableControlRoleOwnerV1::open(&path).expect("reload");
    let reconciled = restored
        .inner()
        .records
        .get(&prepared.dispatch_id)
        .expect("record");
    assert_eq!(reconciled.receipt.status, ControlDispatchStatusV1::Terminal);
    let terminal = restored
        .record_terminal(&prepared.dispatch_id, digest("terminal"))
        .expect("terminal retry after restart");
    assert_eq!(terminal.status, ControlDispatchStatusV1::Terminal);
    let reconciliation = restored
        .reconcile_restart(&prepared.dispatch_id)
        .expect("reconcile after restart");
    assert_eq!(reconciliation.status, ControlDispatchStatusV1::Reconciled);
    assert_eq!(
        restored
            .reconcile_restart(&prepared.dispatch_id)
            .expect("reconcile retry after restart"),
        reconciliation
    );
    let mut bytes = std::fs::read(&path).expect("read");
    *bytes.last_mut().expect("bytes") ^= 0x40;
    std::fs::write(&path, bytes).expect("tamper");
    assert_eq!(
        DurableControlRoleOwnerV1::open(&path),
        Err(ControlOwnerErrorV1::InvalidDurableSnapshot)
    );
    let _ = std::fs::remove_file(path);
}

#[test]
fn durable_control_discards_abandoned_staging_only_while_holding_the_writer_lock() {
    for staged in [
        b"interrupted partial snapshot".to_vec(),
        encode_durable_control(&InMemoryControlRoleOwnerV1::default())
            .expect("stale valid snapshot"),
    ] {
        let root = DurableTestDirectory::new();
        let path = root.file();
        let mut owner = DurableControlRoleOwnerV1::open(&path).expect("open");
        let prepared = owner
            .prepare(intent(ControlOperationKindV1::Router))
            .expect("prepare");
        let committed = fs::read(&path).expect("committed snapshot");
        let temp = path.with_extension("control.snapshot.tmp");
        fs::write(&temp, &staged).expect("abandoned staging file");
        drop(owner);

        let mut reopened =
            DurableControlRoleOwnerV1::open(&path).expect("reopen committed snapshot");
        let guard = lock_durable_control_writer(&path).expect("another active writer");
        assert_eq!(
            reopened.forward(&prepared.dispatch_id),
            Err(ControlOwnerErrorV1::WriterUnavailable)
        );
        assert_eq!(fs::read(&temp).expect("reserved staging"), staged);
        assert_eq!(fs::read(&path).expect("unchanged snapshot"), committed);
        drop(guard);

        let forwarded = reopened
            .forward(&prepared.dispatch_id)
            .expect("retry after interruption");
        assert_eq!(forwarded.status, ControlDispatchStatusV1::Forwarded);
        assert!(!temp.try_exists().expect("staging path"));
        let recovered = DurableControlRoleOwnerV1::open(&path).expect("reopen new snapshot");
        assert_eq!(recovered.inner(), reopened.inner());
        assert_eq!(
            recovered.dispatch_receipt(&prepared.dispatch_id),
            Some(&forwarded)
        );
    }
}

#[test]
fn durable_control_capacity_preserves_the_last_readable_active_generation_snapshot() {
    let root = DurableTestDirectory::new();
    let path = root.file();
    drop(DurableControlRoleOwnerV1::open(&path).expect("create private snapshot"));
    let generation = Generation::new(/*value*/ 1).expect("generation");
    let fence = digest("capacity-fence");
    let mut full = InMemoryControlRoleOwnerV1::default();
    full.active_generations = (0..DURABLE_CONTROL_MAX_RECORDS_V1)
        .map(|index| {
            (
                StableId::new(format!("cell.{index}")).expect("cell id"),
                (generation, fence),
            )
        })
        .collect();
    let bytes = encode_durable_control(&full).expect("maximum valid snapshot");
    fs::write(&path, &bytes).expect("write fixture");
    fs::OpenOptions::new()
        .read(true)
        .write(true)
        .open(&path)
        .expect("fixture handle")
        .sync_all()
        .expect("sync fixture");
    let mut owner = DurableControlRoleOwnerV1::open(&path).expect("restore maximum capacity");

    assert_eq!(
        owner.activate_generation(
            StableId::new("cell.overflow").expect("new cell"),
            generation,
            fence,
        ),
        Err(ControlOwnerErrorV1::InvalidDurableSnapshot)
    );
    assert_eq!(owner.inner(), &full);
    assert_eq!(fs::read(&path).expect("last readable snapshot"), bytes);
    let reopened = DurableControlRoleOwnerV1::open(&path).expect("reopen unchanged maximum");
    assert_eq!(reopened.inner(), &full);
    drop(reopened);

    let existing = StableId::new("cell.0").expect("existing cell");
    let successor = Generation::new(/*value*/ 2).expect("successor generation");
    owner
        .activate_generation(existing.clone(), successor, fence)
        .expect("update existing cell");
    full.active_generations.insert(existing, (successor, fence));
    let reopened = DurableControlRoleOwnerV1::open(&path).expect("reopen updated maximum");
    assert_eq!(reopened.inner(), &full);
}
