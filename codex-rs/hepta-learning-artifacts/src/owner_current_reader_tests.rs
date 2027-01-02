//! Synthetic owner-store contracts; no production enrollment or model evidence.

use super::tests::digest;
use super::tests::id;
use super::tests::lease;
use super::tests::manifest;
use super::tests::signed_head;
use super::tests::signer;
use super::tests::trust;
use super::tests::withdrawal_scope;
use super::*;

use ed25519_dalek::Signer;
use pretty_assertions::assert_eq;

use crate::PinnedCandidateLoadError;
use crate::PinnedCandidateSpec;
use crate::RevalidatingCandidate;
use crate::admit_manifest_at_withdrawal_head_v3;
use crate::load_pinned_candidate;
use crate::test_support::FixtureError;
use crate::test_support::FixtureValue;
use crate::test_support::artifact_test_dir;

pub(super) fn publish_next(
    owner: &LearningArtifactOwnerHost,
    withdrawals: &DatasetWithdrawalRegistry,
    registry: &mut ArtifactRegistry,
    name: &str,
    generation: u64,
    now: u64,
) -> SignedCurrentArtifactHeadV1 {
    let mut candidate = manifest();
    candidate.artifact_id = id(name);
    publish_manifest(owner, withdrawals, registry, candidate, generation, now)
}

pub(super) fn publish_manifest(
    owner: &LearningArtifactOwnerHost,
    withdrawals: &DatasetWithdrawalRegistry,
    registry: &mut ArtifactRegistry,
    candidate: crate::LearningArtifactManifestV2,
    generation: u64,
    now: u64,
) -> SignedCurrentArtifactHeadV1 {
    let predecessor = registry.snapshot().head_digest;
    let name = candidate.artifact_id.clone();
    let admission = admit_manifest_at_withdrawal_head_v3(
        withdrawals,
        withdrawals.head_digest(),
        candidate,
        now,
    )
    .fixture("admit candidate");
    let mut transaction = owner
        .begin_publication(
            id(&format!("operation-{name}")),
            admission,
            withdrawals,
            registry,
            predecessor,
            now,
        )
        .fixture("begin publication");
    owner
        .stage_compatibility_registration(&transaction, registry, now)
        .fixture("register candidate");
    owner
        .ensure_payload_durable(&mut transaction, registry, b"payload", now)
        .fixture("durable payload");
    owner
        .ensure_registry_durable(
            &mut transaction,
            registry,
            withdrawals,
            digest("binding"),
            now,
        )
        .fixture("durable registry");
    let key = signer();
    let mut head = signed_head(
        &key,
        withdrawals.scope_digest().fixture("withdrawal scope"),
        registry.snapshot().head_digest,
    );
    head.witness.generation = Generation::new(generation).fixture("head generation");
    head.witness.predecessor_head_digest = predecessor;
    head.signature = key.sign(&head.signing_bytes()).to_bytes();
    owner
        .ensure_witness_durable(&mut transaction, &head, withdrawals, now)
        .fixture("durable current head");
    owner
        .acknowledge(&mut transaction, withdrawals, now)
        .fixture("acknowledge publication");
    head
}

fn store_files(root: &Path) -> BTreeMap<PathBuf, Vec<u8>> {
    let mut files = BTreeMap::new();
    for directory in [
        "writer",
        "transactions",
        "payloads",
        "registries",
        "witnesses",
        "heads",
    ] {
        for entry in fs::read_dir(root.join(directory)).fixture("list owner store") {
            let entry = entry.fixture("owner store entry");
            // Windows may deny a data read of the live owner's locked file.
            let bytes = if directory == "writer" {
                entry
                    .metadata()
                    .fixture("writer metadata")
                    .len()
                    .to_be_bytes()
                    .to_vec()
            } else {
                fs::read(entry.path()).fixture("read owner store file")
            };
            files.insert(entry.path(), bytes);
        }
    }
    files
}

fn cached_candidate(root: &Path, current: VerifiedCurrentRegistryViewV1) -> RevalidatingCandidate {
    let manifest = current
        .registry()
        .manifest(&id("candidate"))
        .fixture("registered candidate")
        .clone();
    let receipt = current.receipt();
    let snapshot = root.join("registries").join(format!(
        "{}-{}.snapshot",
        receipt.head_digest, receipt.file_digest
    ));
    let payload = root.join("payloads").join(format!(
        "{}-{}.bin",
        manifest.artifact_id, manifest.content_digest
    ));
    let loaded = load_pinned_candidate(
        open_owner_file(&snapshot).fixture("original snapshot"),
        open_owner_file(&payload).fixture("original payload"),
        PinnedCandidateSpec {
            registry_receipt: receipt,
            manifest,
        },
    )
    .fixture("exact pinned candidate");
    let mut cached = RevalidatingCandidate::new(loaded);
    assert_eq!(
        cached
            .with_current(current, <[u8]>::to_vec)
            .fixture("first authenticated use"),
        b"payload"
    );
    cached
}

#[test]
fn cached_consumer_binds_first_authenticated_trust_and_closes_on_change() {
    let directory = artifact_test_dir();
    let root = directory.path();
    let key = signer();
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(withdrawal_scope());
    let scope = withdrawals.scope_digest().fixture("scope");
    let now = 20;
    let owner = LearningArtifactOwnerHost::open(root, trust(&key, scope), lease(&key, scope), now)
        .fixture("original owner");
    let mut registry = ArtifactRegistry::new();
    let head = publish_next(
        &owner,
        &withdrawals,
        &mut registry,
        "candidate",
        /*generation*/ 1,
        now,
    );
    let reader =
        ArtifactOwnerCurrentReaderV1::open_existing(root, trust(&key, scope), head.clone(), now)
            .fixture("original reader");
    let mut changed_trust = trust(&key, scope);
    changed_trust.head_signers[0].maximum_authority_epoch += 1;
    let changed_reader =
        ArtifactOwnerCurrentReaderV1::open_existing(root, changed_trust, head, now)
            .fixture("separately admitted reader");
    let original = reader
        .current_registry_view(now)
        .fixture("original CURRENT");
    let changed = changed_reader
        .current_registry_view(now)
        .fixture("valid CURRENT under another trust configuration");
    assert_eq!(original.receipt(), changed.receipt());
    assert_ne!(original.trust_digest(), changed.trust_digest());
    let mut cached = cached_candidate(root, original);
    assert_eq!(
        cached.with_current(changed, |_| panic!("different trust reached the consumer")),
        Err::<(), _>(PinnedCandidateLoadError::FrontierMismatch)
    );
    assert_eq!(
        cached.with_current(
            reader
                .current_registry_view(now)
                .fixture("original CURRENT again"),
            |_| panic!("old trust revived a closed consumer")
        ),
        Err::<(), _>(PinnedCandidateLoadError::Unavailable)
    );
    // A new host-admitted consumer can explicitly adopt the new trust; the
    // already loaded consumer cannot switch its authority implicitly.
    cached_candidate(
        root,
        changed_reader
            .current_registry_view(now)
            .fixture("explicit reload"),
    );
}

#[test]
fn current_reader_reads_while_owner_retains_exclusive_writer_fence() {
    let directory = artifact_test_dir();
    let key = signer();
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(withdrawal_scope());
    let scope = withdrawals.scope_digest().fixture("scope");
    let now = 20;
    let owner = LearningArtifactOwnerHost::open(
        directory.path(),
        trust(&key, scope),
        lease(&key, scope),
        now,
    )
    .fixture("live owner");
    let mut registry = ArtifactRegistry::new();
    let head = publish_next(
        &owner,
        &withdrawals,
        &mut registry,
        "candidate",
        /*generation*/ 1,
        now,
    );
    let before = store_files(directory.path());
    let reader = ArtifactOwnerCurrentReaderV1::open_existing(
        directory.path(),
        trust(&key, scope),
        head,
        now,
    )
    .fixture("read alongside the owner");
    let actual = reader.current_registry_view(now).fixture("fresh read");
    let expected = owner.current_registry_view(now).fixture("owner view");
    assert_eq!(actual.receipt(), expected.receipt());
    assert_eq!(actual.registry().snapshot(), expected.registry().snapshot());
    assert_eq!(store_files(directory.path()), before);
    assert!(matches!(
        LearningArtifactOwnerHost::open(
            directory.path(),
            trust(&key, scope),
            lease(&key, scope),
            now
        )
        .fixture_error("a second writer remains fenced"),
        ArtifactOwnerHostError::WriterFenceBusy
    ));
    drop(owner);
    LearningArtifactOwnerHost::open(
        directory.path(),
        trust(&key, scope),
        lease(&key, scope),
        now,
    )
    .fixture("the reader holds no writer fence");
}

#[test]
fn current_reader_follows_head_advance_and_keeps_independent_floor() {
    let directory = artifact_test_dir();
    let key = signer();
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(withdrawal_scope());
    let scope = withdrawals.scope_digest().fixture("scope");
    let now = 20;
    let owner = LearningArtifactOwnerHost::open(
        directory.path(),
        trust(&key, scope),
        lease(&key, scope),
        now,
    )
    .fixture("live owner");
    let mut registry = ArtifactRegistry::new();
    let first = publish_next(
        &owner,
        &withdrawals,
        &mut registry,
        "candidate",
        /*generation*/ 1,
        now,
    );
    let reader = ArtifactOwnerCurrentReaderV1::open_existing(
        directory.path(),
        trust(&key, scope),
        first,
        now,
    )
    .fixture("initial reader");
    let loaded = reader.current_registry_view(now).fixture("initial current");
    let second = publish_next(
        &owner,
        &withdrawals,
        &mut registry,
        "unrelated",
        /*generation*/ 2,
        now,
    );
    let advanced = reader
        .current_registry_view(now)
        .fixture("discover newer current");
    assert_eq!(advanced.registry().snapshot(), registry.snapshot());
    assert_ne!(advanced.receipt(), loaded.receipt());
    let anchored = ArtifactOwnerCurrentReaderV1::open_existing(
        directory.path(),
        trust(&key, scope),
        second.clone(),
        now,
    )
    .fixture("independently retained newer floor");
    fs::remove_file(owner.signed_head_record_path(&second)).fixture("simulate restored old heads");
    assert!(matches!(
        anchored
            .current_registry_view(now)
            .fixture_error("old backup cannot satisfy floor"),
        ArtifactOwnerHostError::CurrentHeadRollback
    ));
}

#[test]
fn current_reader_rejects_revoked_expired_or_unbacked_current() {
    let directory = artifact_test_dir();
    let key = signer();
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(withdrawal_scope());
    let scope = withdrawals.scope_digest().fixture("scope");
    let now = 20;
    let owner = LearningArtifactOwnerHost::open(
        directory.path(),
        trust(&key, scope),
        lease(&key, scope),
        now,
    )
    .fixture("live owner");
    let mut registry = ArtifactRegistry::new();
    let head = publish_next(
        &owner,
        &withdrawals,
        &mut registry,
        "candidate",
        /*generation*/ 1,
        now,
    );
    let reader = ArtifactOwnerCurrentReaderV1::open_existing(
        directory.path(),
        trust(&key, scope),
        head.clone(),
        now,
    )
    .fixture("reader");
    let mut revoked = trust(&key, scope);
    revoked.head_signers[0].revoked_at = Some(25);
    assert!(matches!(
        ArtifactOwnerCurrentReaderV1::open_existing(
            directory.path(),
            revoked,
            head,
            /*now*/ 30
        )
        .fixture_error("revoked current signer"),
        ArtifactOwnerHostError::SignerRevoked
    ));
    assert!(matches!(
        reader
            .current_registry_view(/*now*/ 1_001)
            .fixture_error("expired current head"),
        ArtifactOwnerHostError::CurrentHeadExpired
    ));
    let receipt = reader
        .current_registry_view(now)
        .fixture("valid current")
        .receipt();
    let snapshot = directory.path().join("registries").join(format!(
        "{}-{}.snapshot",
        receipt.head_digest, receipt.file_digest,
    ));
    fs::remove_file(snapshot).fixture("remove current snapshot");
    assert!(reader.current_registry_view(now).is_err());
}

#[test]
fn current_reader_does_not_initialize_a_missing_owner() {
    let directory = artifact_test_dir();
    let missing = directory.path().join("not-enrolled");
    let key = signer();
    let scope = withdrawal_scope().digest();
    let head = signed_head(&key, scope, digest("uninstalled-head"));
    assert!(
        ArtifactOwnerCurrentReaderV1::open_existing(
            &missing,
            trust(&key, scope),
            head,
            /*now*/ 20,
        )
        .is_err()
    );
    assert!(!missing.exists());
}

// Construct a complete V1 record family entirely inside this synthetic store.
// The local preparation helper uses an exact support digest. No dataset-source
// selection, writer service upgrade, or production publication is exercised.
fn install_revoked_successor(
    owner: &LearningArtifactOwnerHost,
    registry: &ArtifactRegistry,
    first: &SignedCurrentArtifactHeadV1,
    now: u64,
) -> (SignedCurrentArtifactHeadV1, RegistrySnapshotReceipt) {
    use super::revocation_records::Checkpoint;
    use super::revocation_records::Phase;

    let key = signer();
    let request = crate::DatasetRevocationRequest {
        operation_id: id("reader-revocation"),
        dataset_digest: registry
            .manifest(&id("candidate"))
            .fixture("registered")
            .support_digest,
        source_revocation_digest: digest("withdrawal-notice"),
        evaluator_id: id("evaluator"),
    };
    let prepared = crate::prepare_dataset_revocation(registry, first.witness.head_digest, &request)
        .fixture("revoke the registered fixture");
    let mut after = signed_head(
        &key,
        first.withdrawal_scope_digest,
        prepared.summary().after_head,
    );
    after.witness.generation = first
        .witness
        .generation
        .next()
        .fixture("successor generation");
    after.witness.predecessor_head_digest = first.witness.head_digest;
    after.signature = key.sign(&after.signing_bytes()).to_bytes();
    let requirement = RegistryHeadRequirementV1 {
        registry_id: first.witness.registry_id.clone(),
        minimum_generation: after.witness.generation,
        expected_predecessor_head_digest: first.witness.head_digest,
        minimum_authority_epoch: first.witness.authority_epoch,
        now,
    };
    let verified = owner
        .verifier
        .verify_signed_head(&after, &requirement, /*require_current_signer*/ true)
        .fixture("signed successor");
    let root = &owner.root;
    ensure_real_directory(root, revocation_records::DIRECTORY).fixture("fixture directory");
    let persist_fixture =
        |record: &Checkpoint| write_create_only_or_exact(&record.path(root), &record.encode());
    let mut record = Checkpoint {
        phase: Phase::Prepared,
        request,
        head: after.clone(),
        original_writer_lease_digest: owner.writer_lease_digest(),
        registry_receipt: None,
        witness_receipt: None,
        acknowledged_at: None,
    };
    persist_fixture(&record).fixture("prepared");
    let encoded = encode_snapshot(prepared.registry(), after.binding).fixture("snapshot bytes");
    let path = PathBuf::from("registries").join(format!(
        "{}-{}.snapshot",
        after.witness.head_digest,
        Digest32::of_bytes(&encoded)
    ));
    let receipt = write_registry_snapshot_beneath(root, &path, prepared.registry(), after.binding)
        .fixture("registry");
    record.registry_receipt = Some(receipt);
    record.phase = Phase::RegistryDurable;
    persist_fixture(&record).fixture("registry durable");
    let witness_path =
        LearningArtifactOwnerHost::witness_path(after.witness.generation, verified.witness_digest);
    record.witness_receipt = Some(
        write_registry_head_witness_beneath(
            root,
            &witness_path,
            &after.witness,
            &requirement,
            after.binding,
        )
        .fixture("witness"),
    );
    owner
        .persist_signed_head_record(&after)
        .fixture("successor head");
    record.phase = Phase::WitnessDurable;
    persist_fixture(&record).fixture("witness durable");
    record.acknowledged_at = Some(now);
    record.phase = Phase::Acknowledged;
    persist_fixture(&record).fixture("acknowledged");
    (after, receipt)
}

#[test]
fn current_reader_tracks_revocation_across_reopen_without_writing() {
    let directory = artifact_test_dir();
    let root = directory.path();
    let key = signer();
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(withdrawal_scope());
    let scope = withdrawals.scope_digest().fixture("scope");
    let now = 20;
    let owner = LearningArtifactOwnerHost::open(root, trust(&key, scope), lease(&key, scope), now)
        .fixture("owner");
    let mut registry = ArtifactRegistry::new();
    let candidate = id("candidate");
    let first = publish_next(
        &owner,
        &withdrawals,
        &mut registry,
        "candidate",
        /*generation*/ 1,
        now,
    );
    let open_reader = || {
        ArtifactOwnerCurrentReaderV1::open_existing(root, trust(&key, scope), first.clone(), now)
            .fixture("reader anchored at registration")
    };
    let reader = open_reader();
    let initial = reader.current_registry_view(now).fixture("first view");
    assert_eq!(initial.signed_head(), &first);
    let mut cached = cached_candidate(
        root,
        reader.current_registry_view(now).fixture("cache admission"),
    );
    let (second, receipt) = install_revoked_successor(&owner, &registry, &first, now);
    drop(owner);
    let stored = || {
        let mut files = store_files(root);
        for entry in fs::read_dir(root.join(revocation_records::DIRECTORY)).fixture("record family")
        {
            let path = entry.fixture("checkpoint").path();
            let bytes = fs::read(&path).fixture("record bytes");
            files.insert(path, bytes);
        }
        files
    };
    let before = stored();
    let mut consumption = Vec::new();
    for client in [reader, open_reader()] {
        let view = client
            .current_registry_view(now)
            .fixture("revoked successor");
        assert_eq!(view.signed_head(), &second);
        assert_eq!(view.receipt(), receipt);
        assert_eq!(view.trust_digest(), initial.trust_digest());
        assert_eq!(
            view.registry().state(&candidate),
            Some(crate::ArtifactState::Revoked)
        );
        consumption.push(cached.with_current(view, |_| panic!("revoked candidate consumed")));
    }
    assert_eq!(
        consumption,
        vec![
            Err::<(), _>(PinnedCandidateLoadError::Ineligible),
            Err(PinnedCandidateLoadError::Unavailable),
        ]
    );
    assert_eq!(
        initial.registry().state(&candidate),
        Some(crate::ArtifactState::Candidate)
    );
    assert_eq!(
        cached.with_current(initial, |_| panic!("retained view revived the consumer")),
        Err::<(), _>(PinnedCandidateLoadError::Unavailable)
    );
    assert_eq!(stored(), before);
}

#[test]
fn independent_reader_rejects_damaged_revocation_records_without_writing() {
    enum Damage {
        MissingPhase,
        NoncanonicalRecord,
        MismatchedWitness,
    }
    for damage in [
        Damage::MissingPhase,
        Damage::NoncanonicalRecord,
        Damage::MismatchedWitness,
    ] {
        let directory = artifact_test_dir();
        let root = directory.path();
        let key = signer();
        let withdrawals = DatasetWithdrawalRegistry::new_scoped(withdrawal_scope());
        let scope = withdrawals.scope_digest().fixture("scope");
        let now = 20;
        let owner =
            LearningArtifactOwnerHost::open(root, trust(&key, scope), lease(&key, scope), now)
                .fixture("owner");
        let mut registry = ArtifactRegistry::new();
        let first = publish_next(
            &owner,
            &withdrawals,
            &mut registry,
            "candidate",
            /*generation*/ 1,
            now,
        );
        let reader = ArtifactOwnerCurrentReaderV1::open_existing(
            root,
            trust(&key, scope),
            first.clone(),
            now,
        )
        .fixture("independent reader");
        let (second, _) = install_revoked_successor(&owner, &registry, &first, now);
        drop(owner);
        assert_eq!(
            reader
                .current_registry_view(now)
                .fixture("valid successor")
                .signed_head(),
            &second
        );
        let mut records: Vec<_> = fs::read_dir(root.join(revocation_records::DIRECTORY))
            .fixture("revocation records")
            .map(|entry| entry.fixture("checkpoint path").path())
            .collect();
        records.sort();
        assert_eq!(records.len(), 4);
        match damage {
            Damage::MissingPhase => {
                fs::remove_file(&records[1]).fixture("remove required intermediate phase");
            }
            Damage::NoncanonicalRecord => {
                let mut bytes = fs::read(&records[3]).fixture("acknowledged record");
                bytes.push(b'!');
                fs::write(&records[3], bytes).fixture("append invalid record byte");
            }
            Damage::MismatchedWitness => {
                let bytes = fs::read_to_string(&records[3]).fixture("acknowledged record");
                let mut fields: Vec<String> = bytes.lines().map(str::to_owned).collect();
                let mut receipt: Vec<String> = fields[9].split(',').map(str::to_owned).collect();
                assert_eq!(receipt.len(), 4);
                receipt[1] = digest("different-witness").to_string();
                fields[9] = receipt.join(",");
                fs::write(&records[3], format!("{}\n", fields.join("\n")))
                    .fixture("persist canonical record with conflicting witness");
            }
        }
        let stored = || {
            let mut files = store_files(root);
            for entry in
                fs::read_dir(root.join(revocation_records::DIRECTORY)).fixture("record family")
            {
                let path = entry.fixture("checkpoint").path();
                let bytes = fs::read(&path).fixture("record bytes");
                files.insert(path, bytes);
            }
            files
        };
        let before = stored();
        assert!(reader.current_registry_view(now).is_err());
        assert_eq!(stored(), before);
    }
}
