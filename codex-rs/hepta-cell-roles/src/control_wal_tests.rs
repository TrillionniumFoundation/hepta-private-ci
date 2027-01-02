use super::*;
use pretty_assertions::assert_eq;

fn id(name: &str) -> StableId {
    StableId::new(name).expect("id")
}

fn digest(name: &str) -> Digest32 {
    Digest32::of_bytes(name.as_bytes())
}

fn root() -> PathBuf {
    root_at(
        std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .expect("clock")
            .as_nanos(),
    )
}

fn root_at(tick: u128) -> PathBuf {
    super::control_test_directory_at("hepta-control-scope-wal", tick)
}

#[test]
fn scope_wal_same_clock_fixtures_have_independent_writers() {
    // Coarse platform clocks may return the same tick to concurrent tests.
    // Both fixtures must own independent lanes, even with identical IDs.
    let first_directory = root_at(/*tick*/ 0);
    let second_directory = root_at(/*tick*/ 0);
    let scope = digest("same-clock-scope");
    let mut first = ScopedControlWalOwnerV1::open(&first_directory, id("cell-one"), scope)
        .expect("first fixture writer");
    let mut second = ScopedControlWalOwnerV1::open(&second_directory, id("cell-one"), scope)
        .expect("independent same-clock fixture writer");
    assert_ne!(first.path(), second.path());
    first.set_now_ms(/*now*/ 10).expect("first clock");
    second.set_now_ms(/*now*/ 20).expect("second clock");
    drop(first);
    drop(second);
    let first = ScopedControlWalOwnerV1::open(&first_directory, id("cell-one"), scope)
        .expect("reopen first fixture");
    let second = ScopedControlWalOwnerV1::open(&second_directory, id("cell-one"), scope)
        .expect("reopen second fixture");
    assert_eq!(first.inner.now_ms, 10);
    assert_eq!(second.inner.now_ms, 20);
    drop(first);
    drop(second);
    fs::remove_dir_all(first_directory).expect("cleanup first fixture");
    fs::remove_dir_all(second_directory).expect("cleanup second fixture");
}

fn intent(scope: Digest32) -> ControlDispatchIntentV1 {
    ControlDispatchIntentV1 {
        dispatch_id: id("dispatch-one"),
        cell_id: id("cell-one"),
        generation: Generation::new(/*value*/ 3).expect("generation"),
        scope_digest: scope,
        operation: ControlOperationKindV1::Router,
        request_digest: digest("request"),
        route_fence_digest: digest("fence"),
        idempotency_key_digest: digest("idempotency"),
        payload_digest: digest("payload"),
        precondition_digest: digest("precondition"),
        effect_class_digest: digest("effect-class"),
        deadline_ms: 500,
        expiry_ms: 700,
        authority: AuthorityPosture::DENY_ALL,
    }
}

#[test]
fn scope_wal_reopens_exact_committed_terminal_and_rejects_second_writer() {
    let directory = root();
    let scope = digest("scope-one");
    let receipt;
    let path;
    {
        let mut owner =
            ScopedControlWalOwnerV1::open(&directory, id("cell-one"), scope).expect("open");
        path = owner.path().to_path_buf();
        assert!(matches!(
            ScopedControlWalOwnerV1::open(&directory, id("cell-one"), scope),
            Err(ControlOwnerErrorV1::WriterUnavailable)
        ));
        owner
            .activate_generation(Generation::new(/*value*/ 3).unwrap(), digest("fence"))
            .unwrap();
        owner.set_now_ms(/*now*/ 1).unwrap();
        let prepared = owner.prepare(intent(scope)).unwrap();
        owner.forward(&prepared.dispatch_id).unwrap();
        receipt = owner
            .record_terminal(&prepared.dispatch_id, digest("terminal"))
            .unwrap();
        assert_eq!(owner.committed_events(), 5);
    }
    let mut restored =
        ScopedControlWalOwnerV1::open(&directory, id("cell-one"), scope).expect("reopen");
    assert_eq!(
        restored.dispatch_receipt(&receipt.dispatch_id),
        Some(&receipt)
    );
    assert_eq!(
        restored
            .record_terminal(&receipt.dispatch_id, digest("terminal"))
            .unwrap(),
        receipt
    );
    assert_eq!(restored.committed_events(), 5);
    assert_eq!(
        restored
            .reconcile_restart(&receipt.dispatch_id)
            .unwrap()
            .status,
        ControlDispatchStatusV1::Reconciled
    );
    drop(restored);
    let mut bytes = fs::read(&path).unwrap();
    let tamper_at = bytes.len() / 2;
    bytes[tamper_at] ^= 1;
    fs::write(&path, bytes).unwrap();
    assert!(matches!(
        ScopedControlWalOwnerV1::open(&directory, id("cell-one"), scope),
        Err(ControlOwnerErrorV1::InvalidDurableSnapshot)
    ));
    fs::remove_dir_all(directory).unwrap();
}

#[cfg(unix)]
#[test]
fn scope_wal_refuses_to_write_after_live_path_replacement() {
    let directory = root();
    let scope = digest("scope-live-path");
    let mut owner = ScopedControlWalOwnerV1::open(&directory, id("cell-one"), scope).expect("open");
    owner
        .activate_generation(Generation::new(/*value*/ 3).unwrap(), digest("fence"))
        .unwrap();
    let previous_head = owner.head();
    let previous_count = owner.committed_events();
    let path = owner.path().to_path_buf();
    let orphaned = path.with_extension("orphaned");
    fs::rename(&path, &orphaned).expect("rename locked inode");
    fs::copy(&orphaned, &path).expect("replace with original WAL bytes");

    // flock remains held on the orphaned inode, but cannot authorize
    // a second writer's replacement pathname.
    assert!(matches!(
        owner.set_now_ms(/*now*/ 1),
        Err(ControlOwnerErrorV1::InvalidDurableSnapshot)
    ));
    assert_eq!(owner.head(), previous_head);
    assert_eq!(owner.committed_events(), previous_count);
    assert!(matches!(
        owner.set_now_ms(/*now*/ 2),
        Err(ControlOwnerErrorV1::InvalidDurableSnapshot)
    ));
    drop(owner);
    fs::remove_dir_all(directory).expect("cleanup");
}

#[cfg(unix)]
#[test]
fn scope_wal_refuses_out_of_band_tail_growth_while_writer_is_live() {
    let directory = root();
    let scope = digest("scope-external-append");
    let mut owner = ScopedControlWalOwnerV1::open(&directory, id("cell-one"), scope).expect("open");
    let before = owner.committed_events();
    let mut other = fs::OpenOptions::new()
        .append(true)
        .open(owner.path())
        .expect("rogue append handle");
    other.write_all(b"unexpected").expect("append");
    other.sync_all().expect("sync");
    assert!(matches!(
        owner.set_now_ms(/*now*/ 10),
        Err(ControlOwnerErrorV1::InvalidDurableSnapshot)
    ));
    assert_eq!(owner.committed_events(), before);
    drop(other);
    drop(owner);
    assert!(matches!(
        ScopedControlWalOwnerV1::open(&directory, id("cell-one"), scope),
        Err(ControlOwnerErrorV1::InvalidDurableSnapshot)
    ));
    fs::remove_dir_all(directory).expect("cleanup");
}

#[test]
fn scope_wal_failed_mutations_restore_only_the_local_delta() {
    let directory = root();
    let scope = digest("scope-one");
    let mut owner = ScopedControlWalOwnerV1::open(&directory, id("cell-one"), scope).expect("open");
    owner
        .activate_generation(
            Generation::new(/*value*/ 3).expect("generation"),
            digest("fence"),
        )
        .expect("activate");
    owner.set_now_ms(/*now*/ 10).expect("clock");
    let old = owner.inner.clone();
    let head = owner.head();
    let sequence = owner.committed_events();

    let mut expired = intent(scope);
    expired.deadline_ms = 9;
    expired.expiry_ms = 10;
    assert!(matches!(
        owner.prepare(expired),
        Err(ControlOwnerErrorV1::Expired)
    ));
    assert!(matches!(
        owner.forward(&id("not-present")),
        Err(ControlOwnerErrorV1::MissingDispatch)
    ));
    assert_eq!(owner.inner, old);
    assert_eq!(owner.head(), head);
    assert_eq!(owner.committed_events(), sequence);

    let receipt = owner.prepare(intent(scope)).expect("prepare");
    let prepared_sequence = owner.committed_events();
    assert_eq!(owner.prepare(intent(scope)).expect("idempotent"), receipt);
    assert_eq!(owner.committed_events(), prepared_sequence);
    assert_eq!(
        owner
            .forward(&receipt.dispatch_id)
            .expect("forward")
            .sequence,
        1
    );
    drop(owner);

    let recovered =
        ScopedControlWalOwnerV1::open(&directory, id("cell-one"), scope).expect("replay");
    assert_eq!(recovered.committed_events(), prepared_sequence + 1);
    assert_eq!(
        recovered
            .dispatch_receipt(&receipt.dispatch_id)
            .expect("forwarded")
            .status,
        ControlDispatchStatusV1::Forwarded
    );
    drop(recovered);
    fs::remove_dir_all(directory).expect("remove");
}

#[test]
fn scope_wal_isolates_lanes_and_rejects_truncated_tail() {
    let directory = root();
    let first = digest("scope-one");
    let second = digest("scope-two");
    let mut lane_a = ScopedControlWalOwnerV1::open(&directory, id("cell-one"), first).unwrap();
    let mut lane_b = ScopedControlWalOwnerV1::open(&directory, id("cell-one"), second).unwrap();
    lane_a
        .activate_generation(Generation::new(/*value*/ 3).unwrap(), digest("fence"))
        .unwrap();
    lane_b
        .activate_generation(Generation::new(/*value*/ 3).unwrap(), digest("fence"))
        .unwrap();
    assert!(matches!(
        lane_a.prepare(intent(second)),
        Err(ControlOwnerErrorV1::InvalidDurableSnapshot)
    ));
    assert_eq!(lane_b.prepare(intent(second)).unwrap().sequence, 1);
    let wal = lane_b.path().to_path_buf();
    drop(lane_a);
    drop(lane_b);
    let mut append = fs::OpenOptions::new().append(true).open(&wal).unwrap();
    append.write_all(b"torn").unwrap();
    append.sync_all().unwrap();
    assert!(matches!(
        ScopedControlWalOwnerV1::open(&directory, id("cell-one"), second),
        Err(ControlOwnerErrorV1::InvalidDurableSnapshot)
    ));
    fs::remove_dir_all(directory).unwrap();
}

#[cfg(unix)]
#[test]
fn scope_wal_retries_the_directory_barrier_after_header_initialization_failed() {
    let directory = root();
    let cell = id("cell-one");
    let scope = digest("directory-retry");
    let calls = std::cell::Cell::new(0);
    for attempt in 1..=2 {
        let result = ScopedControlWalOwnerV1::open_with_directory_sync(
            &directory,
            cell.clone(),
            scope,
            |_| {
                calls.set(calls.get() + 1);
                Err(std::io::Error::other("injected directory sync failure"))
            },
        );
        assert!(matches!(result, Err(ControlOwnerErrorV1::DurableIo)));
        assert_eq!(calls.get(), attempt);
    }
    let path = fs::read_dir(&directory)
        .expect("retained lane")
        .next()
        .expect("WAL entry")
        .expect("WAL path")
        .path();
    assert_eq!(
        fs::read(&path).expect("retained valid header"),
        wal_header(&cell, scope).expect("header")
    );
    let mut owner = ScopedControlWalOwnerV1::open(&directory, cell.clone(), scope)
        .expect("actual directory synchronization succeeds");
    owner
        .set_now_ms(/*now*/ 1)
        .expect("first acknowledged mutation");
    drop(owner);
    let reopened = ScopedControlWalOwnerV1::open(&directory, cell, scope).expect("reopen");
    assert_eq!(reopened.committed_events(), 1);
    drop(reopened);
    fs::remove_dir_all(directory).expect("cleanup");
}

#[cfg(unix)]
#[test]
fn scope_wal_persists_new_directory_entries_and_retries_failed_ancestor_sync() {
    let root = root();
    let canonical_root = fs::canonicalize(&root).expect("canonical root");
    let directory = root.join("new-parent").join("new-lane");
    let cell = id("cell-one");
    let scope = digest("ancestor-retry");
    for _ in 0..2 {
        let synced = std::cell::RefCell::new(Vec::new());
        let result = ScopedControlWalOwnerV1::open_with_directory_sync(
            &directory,
            cell.clone(),
            scope,
            |parent| {
                synced.borrow_mut().push(parent.to_path_buf());
                if parent == canonical_root.as_path() {
                    return Err(std::io::Error::other("injected ancestor sync failure"));
                }
                File::open(parent).and_then(|directory| directory.sync_all())
            },
        );
        assert!(matches!(result, Err(ControlOwnerErrorV1::DurableIo)));
        assert_eq!(
            synced.into_inner(),
            vec![
                canonical_root.join("new-parent").join("new-lane"),
                canonical_root.join("new-parent"),
                canonical_root.clone(),
            ]
        );
    }
    let mut owner = ScopedControlWalOwnerV1::open(&directory, cell.clone(), scope)
        .expect("all real directory barriers");
    owner
        .set_now_ms(/*now*/ 1)
        .expect("mutation after ancestor synchronization");
    drop(owner);
    let reopened = ScopedControlWalOwnerV1::open(&directory, cell, scope).expect("reopen");
    assert_eq!(reopened.committed_events(), 1);
    drop(reopened);
    fs::remove_dir_all(root).expect("cleanup");
}

#[test]
fn scope_wal_recovers_a_terminal_acknowledgement_at_the_event_limit() {
    let directory = root();
    let cell = id("cell-one");
    let scope = digest("event-limit");
    let owner = ScopedControlWalOwnerV1::open(&directory, cell.clone(), scope).expect("create");
    let path = owner.path().to_path_buf();
    drop(owner);
    let mut bytes = fs::read(&path).expect("header");
    let (mut state, mut head, mut sequence) = replay_wal(&bytes, &cell, scope).expect("empty WAL");
    let mut request = intent(scope);
    request.deadline_ms = MAX_WAL_EVENTS + 100;
    request.expiry_ms = MAX_WAL_EVENTS + 200;
    let dispatch = request.dispatch_id.clone();
    let events = (1..=MAX_WAL_EVENTS - 4)
        .map(ControlWalEventV1::Clock)
        .chain([
            ControlWalEventV1::Activate(
                cell.clone(),
                Generation::new(/*value*/ 3).expect("generation"),
                digest("fence"),
            ),
            ControlWalEventV1::Prepare(Box::new(request)),
            ControlWalEventV1::Forward(dispatch.clone()),
        ]);
    // Encode a valid committed prefix once; the boundary mutation below goes
    // through the public WAL writer, including its file synchronization.
    for event in events {
        let output = event
            .apply(&mut state, &cell, scope)
            .expect("valid fixture event");
        sequence += 1;
        let (frame, successor) = wal_frame(
            sequence,
            head,
            output.digest().expect("output digest"),
            &event.encode().expect("event bytes"),
        )
        .expect("frame");
        bytes.extend_from_slice(&frame);
        head = successor;
    }
    let mut file = fs::OpenOptions::new()
        .write(true)
        .truncate(true)
        .open(&path)
        .expect("fixture");
    file.write_all(&bytes).expect("write valid prefix");
    file.sync_all().expect("sync valid prefix");
    drop(file);

    let terminal_digest = digest("terminal-at-capacity");
    let mut owner = ScopedControlWalOwnerV1::open(&directory, cell.clone(), scope).expect("replay");
    let terminal = owner
        .record_terminal(&dispatch, terminal_digest)
        .expect("last event fits");
    assert_eq!(owner.committed_events(), MAX_WAL_EVENTS);
    assert_eq!(
        owner
            .record_terminal(&dispatch, terminal_digest)
            .expect("lost ack retry"),
        terminal
    );
    drop(owner);
    let committed_bytes = fs::read(&path).expect("committed maximum WAL");

    let mut reopened = ScopedControlWalOwnerV1::open(&directory, cell, scope).expect("restart");
    assert_eq!(
        reopened
            .record_terminal(&dispatch, terminal_digest)
            .expect("restart retry"),
        terminal
    );
    let before = (
        reopened.inner.clone(),
        reopened.head(),
        reopened.committed_events(),
        reopened.bytes,
    );
    assert_eq!(
        reopened.reconcile_restart(&dispatch),
        Err(ControlOwnerErrorV1::InvalidDurableSnapshot)
    );
    assert_eq!(
        (
            reopened.inner.clone(),
            reopened.head(),
            reopened.committed_events(),
            reopened.bytes
        ),
        before
    );
    assert_eq!(
        reopened
            .record_terminal(&dispatch, terminal_digest)
            .expect("retry still works"),
        terminal
    );
    drop(reopened);
    assert_eq!(
        fs::read(&path).expect("unchanged maximum WAL"),
        committed_bytes
    );
    fs::remove_dir_all(directory).expect("cleanup");
}
