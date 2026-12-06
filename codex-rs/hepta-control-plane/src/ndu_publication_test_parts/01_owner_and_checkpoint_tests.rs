use super::*;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
#[cfg(unix)]
use std::fs::OpenOptions;

/// A production Control WAL rejects directories writable by group/others.
/// TempDir creation is influenced by the host umask; make these *test* roots
/// private explicitly rather than relaxing the real original-owner check.
#[cfg(unix)]
fn private_control_dir() -> tempfile::TempDir {
    use std::os::unix::fs::PermissionsExt as _;

    // Some Unix platforms expose the system temp root through an alias
    // (for example /var -> /private/var on macOS). All original Control WAL
    // fixtures must exercise an explicitly canonical production path.
    let canonical_temp = std::env::temp_dir()
        .canonicalize()
        .expect("canonical OS temp directory");
    let root = tempfile::Builder::new()
        .tempdir_in(canonical_temp)
        .expect("isolated canonical Control root");
    assert_eq!(
        root.path().canonicalize().expect("fixture path"),
        root.path(),
        "test owner must start from canonical path"
    );
    std::fs::set_permissions(root.path(), std::fs::Permissions::from_mode(0o700))
        .expect("private Control fixture");
    assert_eq!(
        std::fs::symlink_metadata(root.path())
            .expect("original directory")
            .permissions()
            .mode()
            & 0o077,
        0,
        "never relax original Control WAL privacy"
    );
    root
}

#[cfg(unix)]
fn test_only_original_runtime_receipt() -> Result<((), Vec<u8>), &'static str> {
    // Test-only owner bytes are not a production signature or a real runtime
    // receipt. Production still needs independently verified owner readback.
    Ok(((), vec![0x52; 96]))
}

fn snapshot(fence: u64) -> NduSnapshotRefV1 {
    NduSnapshotRefV1 {
        scope_id: StableId::new("scope-1").unwrap(),
        owner_id: StableId::new("ndu-owner").unwrap(),
        generation: Generation::new(3).unwrap(),
        route_fence: fence,
        revocation_epoch: 7,
        policy_digest: Digest32::of_bytes(b"policy"),
        snapshot_digest: Digest32::of_bytes(b"snapshot"),
        projection_head_digest: Digest32::of_bytes(b"projection"),
    }
}

#[cfg(unix)]
#[test]
fn production_owner_replays_checkpoint_and_requires_single_writer() {
    let dir = private_control_dir();
    let path = dir.path().join("control-ndu.wal");
    let original = snapshot(3);
    let next = Digest32::of_bytes(b"checkpoint-one");
    {
        let owner = NduPublicationOwnerV1::open_production(&path, original.clone(), Digest32::ZERO)
            .expect("owner");
        assert!(
            NduPublicationOwnerV1::open_production(&path, original.clone(), Digest32::ZERO)
                .is_err()
        );
        let head = owner
            .compare_and_publish_checkpoint(
                &original,
                Digest32::of_bytes(b"verified-read"),
                Digest32::of_bytes(b"tick"),
                Digest32::ZERO,
                next,
            )
            .expect("durable publication");
        assert!(!head.is_zero());
        assert!(matches!(
            owner.compare_and_publish_checkpoint(
                &original,
                Digest32::of_bytes(b"verified-read"),
                Digest32::of_bytes(b"tick"),
                Digest32::ZERO,
                next,
            ),
            Err(NduPublicationErrorV1::Stale)
        ));
    }
    assert!(matches!(
        NduPublicationOwnerV1::open_production(&path, original.clone(), Digest32::ZERO),
        Err(NduPublicationErrorV1::Stale)
    ));
    let recovered = NduPublicationOwnerV1::open_production(&path, original.clone(), next)
        .expect("canonical checkpoint must match");
    assert_eq!(recovered.current().unwrap(), (original, next));
}

#[cfg(unix)]
#[test]
#[allow(deprecated)]
fn direct_single_phase_cns_publication_is_always_denied_and_never_appends() {
    let dir = private_control_dir();
    let path = dir.path().join("legacy-cutover.wal");
    let original = snapshot(3);
    let owner = NduPublicationOwnerV1::open_production(&path, original.clone(), Digest32::ZERO)
        .expect("Control owner");
    let before = std::fs::read(&path).expect("original WAL");
    assert_eq!(
        owner.publish_cutover(
            &original,
            Digest32::ZERO,
            snapshot(4),
            Digest32::of_bytes(b"fake-successor"),
        ),
        Err(NduPublicationErrorV1::Unsupported)
    );
    assert_eq!(owner.current().unwrap(), (original, Digest32::ZERO));
    assert_eq!(std::fs::read(&path).expect("unchanged WAL"), before);
}

#[cfg(unix)]
#[test]
fn valid_hash_chain_cannot_replay_direct_cns_commit_without_prior_begin() {
    let dir = private_control_dir();
    let path = dir.path().join("unprepared-cutover.wal");
    let prior = snapshot(3);
    {
        let control = NduPublicationOwnerV1::open_production(&path, prior.clone(), Digest32::ZERO)
            .expect("protected genesis");
        assert_eq!(control.current().unwrap().0, prior);
    }
    let genesis_bytes = std::fs::read_to_string(&path).expect("genesis");
    let genesis = decode(genesis_bytes.lines().last().expect("genesis row"))
        .expect("authentic ledger record");
    let mut forged = Event {
        sequence: genesis.sequence + 1,
        previous: genesis.head,
        head: Digest32::ZERO,
        kind: 'C',
        snapshot: snapshot(4).semantic_digest().expect("successor digest"),
        before: Digest32::ZERO,
        after: Digest32::of_bytes(b"forged-migration"),
        read: Digest32::ZERO,
        tick: Digest32::ZERO,
    };
    forged.head = event_hash(&forged);
    let frame = format!(
        "N1|{}|{}|{}|{}|{}|{}|{}|{}|{}\n",
        forged.sequence,
        forged.previous,
        forged.head,
        forged.kind,
        forged.snapshot,
        forged.before,
        forged.after,
        forged.read,
        forged.tick,
    );
    let mut writer = OpenOptions::new()
        .append(true)
        .open(&path)
        .expect("append only to simulate tamper");
    writer.write_all(frame.as_bytes()).expect("inject frame");
    writer.sync_all().expect("force forged durable suffix");
    drop(writer);
    assert!(matches!(
        NduPublicationOwnerV1::open_production(&path, snapshot(4), forged.after,),
        Err(NduPublicationErrorV1::Corrupt)
    ));
    assert_eq!(
        std::fs::read_to_string(&path).expect("original bytes still present"),
        genesis_bytes + &frame,
        "invalid signed-shaped commit must not silently repair the WAL"
    );
}

#[cfg(unix)]
#[test]
fn cutover_and_checkpoint_cas_use_same_exclusive_owner() {
    let dir = private_control_dir();
    let path = dir.path().join("frontier.wal");
    let previous = snapshot(3);
    let migrated = Digest32::of_bytes(b"migrated-checkpoint");
    {
        let owner = NduPublicationOwnerV1::open_production(&path, previous.clone(), Digest32::ZERO)
            .expect("owner");
        let (_, receipt) = owner
            .publish_cutover_with_external_effect(
                &previous,
                Digest32::ZERO,
                snapshot(4),
                migrated,
                test_only_original_runtime_receipt,
            )
            .expect("durable Begin / fixture effect / Commit");
        assert!(!receipt.is_zero());
        assert!(matches!(
            owner.compare_and_publish_checkpoint(
                &previous,
                Digest32::of_bytes(b"read"),
                Digest32::of_bytes(b"old-tick"),
                Digest32::ZERO,
                Digest32::of_bytes(b"old-checkpoint"),
            ),
            Err(NduPublicationErrorV1::Stale)
        ));
        assert_eq!(owner.current().unwrap(), (snapshot(4), migrated));
    }
    let recovered = NduPublicationOwnerV1::open_production(&path, snapshot(4), migrated)
        .expect("cutover replay");
    assert_eq!(recovered.current().unwrap(), (snapshot(4), migrated));
}

#[cfg(unix)]
#[test]
fn checkpoint_advance_invalidates_frozen_cutover_without_losing_new_state() {
    let dir = private_control_dir();
    let path = dir.path().join("ndu-frontier.wal");
    let original = snapshot(3);
    let committed = Digest32::of_bytes(b"new-neuron-checkpoint");
    let migrated = Digest32::of_bytes(b"stale-migration-checkpoint");
    let owner = NduPublicationOwnerV1::open_production(&path, original.clone(), Digest32::ZERO)
        .expect("durable Control");
    owner
        .compare_and_publish_checkpoint(
            &original,
            Digest32::of_bytes(b"signed-read"),
            Digest32::of_bytes(b"tick"),
            Digest32::ZERO,
            committed,
        )
        .expect("model CAS must commit");
    assert_eq!(
        owner.publish_cutover_with_external_effect(
            &original,
            Digest32::ZERO,
            snapshot(4),
            migrated,
            test_only_original_runtime_receipt,
        ),
        Err(NduPublicationErrorV1::Stale)
    );
    assert_eq!(owner.current().unwrap(), (original.clone(), committed));
    owner
        .publish_cutover_with_external_effect(
            &original,
            committed,
            snapshot(4),
            migrated,
            test_only_original_runtime_receipt,
        )
        .expect("refrozen migration may advance");
    assert_eq!(owner.current().unwrap(), (snapshot(4), migrated));
}

#[cfg(unix)]
#[test]
fn concurrent_model_and_cns_cas_cannot_both_commit_one_predecessor() {
    use std::sync::Arc;
    use std::sync::Barrier;
    use std::thread;

    let dir = private_control_dir();
    let path = dir.path().join("competing-ndu-frontier.wal");
    let old = snapshot(3);
    let committed = Digest32::of_bytes(b"concurrent-neuron");
    let migrated = Digest32::of_bytes(b"concurrent-migration");
    let owner = Arc::new(
        NduPublicationOwnerV1::open_production(&path, old.clone(), Digest32::ZERO)
            .expect("exclusive Control owner"),
    );
    let barrier = Arc::new(Barrier::new(3));
    let model_owner = Arc::clone(&owner);
    let model_barrier = Arc::clone(&barrier);
    let model_old = old.clone();
    let model = thread::spawn(move || {
        model_barrier.wait();
        model_owner.compare_and_publish_checkpoint(
            &model_old,
            Digest32::of_bytes(b"verified-read"),
            Digest32::of_bytes(b"model-tick"),
            Digest32::ZERO,
            committed,
        )
    });
    let cns_owner = Arc::clone(&owner);
    let cns_barrier = Arc::clone(&barrier);
    let cns_old = old.clone();
    let cns = thread::spawn(move || {
        cns_barrier.wait();
        cns_owner.publish_cutover_with_external_effect(
            &cns_old,
            Digest32::ZERO,
            snapshot(4),
            migrated,
            test_only_original_runtime_receipt,
        )
    });
    barrier.wait();
    let model_ok = model.join().expect("model thread").is_ok();
    let cns_ok = cns.join().expect("CNS thread").is_ok();
    assert_ne!(model_ok, cns_ok, "only one frozen predecessor may win");

    let (latest, checkpoint) = owner.current().expect("single durable winner");
    if model_ok {
        assert_eq!((latest.clone(), checkpoint), (old, committed));
    } else {
        assert_eq!((latest.clone(), checkpoint), (snapshot(4), migrated));
    }
    drop(owner);
    let reopened = NduPublicationOwnerV1::open_production(&path, latest.clone(), checkpoint)
        .expect("winner must replay from original WAL");
    assert_eq!(reopened.current().unwrap(), (latest, checkpoint));
}
