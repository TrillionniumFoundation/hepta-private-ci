//! Actual owner-store contracts at explicit commit boundaries; no rollout claim.

use super::super::current_reader_tests::publish_manifest;
use super::super::current_reader_tests::publish_next;
use super::super::tests::digest;
use super::super::tests::id;
use super::super::tests::lease;
use super::super::tests::manifest;
use super::super::tests::signed_head;
use super::super::tests::signer;
use super::super::tests::trust;
use super::super::tests::withdrawal_scope;
use super::*;
use crate::ArtifactState;
use crate::DatasetWithdrawalNoticeV1;
use crate::LearningArtifactOwnerService;
use crate::LearningArtifactOwnerServiceConfigV1;
use crate::LearningArtifactOwnerServiceError;
use crate::admit_manifest_at_withdrawal_head_v3;
use crate::test_support::FixtureError;
use crate::test_support::FixtureValue;
use crate::test_support::artifact_test_dir;
use ed25519_dalek::Signer;
use pretty_assertions::assert_eq;

struct Fixture {
    directory: tempfile::TempDir,
    owner: LearningArtifactOwnerHost,
    withdrawals: DatasetWithdrawalRegistry,
    request: DatasetRevocationRequest,
    before: SignedCurrentArtifactHeadV1,
    after: SignedCurrentArtifactHeadV1,
}

fn fixture() -> Fixture {
    fixture_with_artifacts(&["candidate"])
}

fn fixture_with_artifacts(names: &[&str]) -> Fixture {
    let directory = artifact_test_dir();
    let key = signer();
    let mut withdrawals = DatasetWithdrawalRegistry::new_scoped(withdrawal_scope());
    let scope = withdrawals.scope_digest().fixture("scope");
    let now = 20;
    let owner = LearningArtifactOwnerHost::open(
        directory.path(),
        trust(&key, scope),
        lease(&key, scope),
        now,
    )
    .fixture("original writer");
    let mut registry = ArtifactRegistry::new();
    let mut before = None;
    for (index, name) in names.iter().enumerate() {
        before = Some(publish_next(
            &owner,
            &withdrawals,
            &mut registry,
            name,
            u64::try_from(index + 1).fixture("fixture generation"),
            now,
        ));
    }
    let before = before.fixture("at least one published artifact");
    // Host-owned fixture input stands for delivery of an authenticated notice;
    // these digest fields are not a signature or external source verification.
    let notice = withdrawals
        .append(DatasetWithdrawalNoticeV1 {
            notice_id: id("source-withdrawal"),
            dataset_digest: digest("dataset"),
            source_tombstone_digest: digest("source-tombstone"),
            authority_id: id("source-owner"),
            credential_chain_digest: digest("source-credential"),
            signing_key_digest: digest("source-key"),
            authority_epoch: 1,
            issued_at: 20,
        })
        .fixture("host-installed source frontier");
    let retained = owner
        .prepare_original_withdrawal_frontier(&withdrawals, before.binding)
        .fixture("prepare actual source CURRENT");
    owner
        .recover_original_withdrawal_frontier(&retained, before.binding)
        .fixture("persist actual source CURRENT");
    let request = DatasetRevocationRequest {
        operation_id: id("revoke-dataset"),
        dataset_digest: digest("dataset"),
        source_revocation_digest: notice.event_digest,
        evaluator_id: id("owner-authority"),
    };
    let prepared = owner
        .prepare_published_dataset_revocation(before.witness.head_digest, &request, now)
        .fixture("prepare actual committed dataset relation");
    let mut after = signed_head(&key, scope, prepared.summary().after_head);
    after.witness.generation = before
        .witness
        .generation
        .next()
        .fixture("next head generation");
    after.witness.predecessor_head_digest = before.witness.head_digest;
    after.signature = key.sign(&after.signing_bytes()).to_bytes();
    Fixture {
        directory,
        owner,
        withdrawals,
        request,
        before,
        after,
    }
}

#[test]
fn durable_revocation_advances_original_reader_and_survives_restart() {
    let Fixture {
        directory,
        mut owner,
        withdrawals,
        request,
        before,
        after,
    } = fixture();
    let key = signer();
    let scope = withdrawals.scope_digest().fixture("scope");
    let now = 20;
    let reader = ArtifactOwnerCurrentReaderV1::open_existing(
        directory.path(),
        trust(&key, scope),
        before,
        now,
    )
    .fixture("original live reader");
    assert_eq!(
        reader
            .current_registry_view(now)
            .fixture("before")
            .registry()
            .state(&id("candidate")),
        Some(ArtifactState::Candidate)
    );
    let (receipt, replayed) = owner
        .publish_dataset_revocation(&request, &after, &withdrawals, now)
        .fixture("durable Revoke");
    assert!(!replayed);
    let view = reader
        .current_registry_view(now)
        .fixture("fresh valid successor, not merely a reader failure");
    assert_eq!(view.signed_head(), &after);
    assert_eq!(
        view.registry().state(&id("candidate")),
        Some(ArtifactState::Revoked)
    );
    assert_eq!(view.receipt(), receipt.registry_receipt);
    drop(owner);
    let mut reopened = LearningArtifactOwnerHost::open_with_required_current_head(
        directory.path(),
        trust(&key, scope),
        lease(&key, scope),
        after.clone(),
        now,
    )
    .fixture("restart against independent floor");
    let (replayed_receipt, replayed) = reopened
        .publish_dataset_revocation(&request, &after, &withdrawals, now)
        .fixture("exact persisted retry");
    assert!(replayed);
    assert_eq!(replayed_receipt, receipt);
    assert_eq!(
        reopened
            .recover_current_registry(now)
            .fixture("restart registry")
            .snapshot(),
        view.registry().snapshot()
    );
}

#[test]
fn durable_revocation_resumes_each_explicit_commit_boundary() {
    for phase in [
        Phase::Prepared,
        Phase::RegistryDurable,
        Phase::WitnessDurable,
    ] {
        let Fixture {
            directory,
            owner,
            withdrawals,
            request,
            before,
            after,
        } = fixture();
        let now = 20;
        let (mut checkpoint, prepared) = owner
            .begin_dataset_revocation(&request, &after, &withdrawals, now)
            .fixture("authenticated prepare");
        if phase >= Phase::RegistryDurable {
            owner
                .persist_revocation_registry(&mut checkpoint, &prepared)
                .fixture("registry boundary");
        }
        if phase >= Phase::WitnessDurable {
            owner
                .persist_revocation_witness(&mut checkpoint, now)
                .fixture("witness boundary");
        }
        let mut clean = manifest();
        clean.artifact_id = id("clean-candidate");
        clean.source_dataset_digests = vec![digest("clean-dataset")];
        let admission = admit_manifest_at_withdrawal_head_v3(
            &withdrawals,
            withdrawals.head_digest(),
            clean,
            now,
        )
        .fixture("normal unrelated admission");
        let old_registry = owner
            .recover_registry_by_head(before.witness.head_digest)
            .fixture("original predecessor");
        assert!(matches!(
            owner
                .begin_publication(
                    id("unrelated-register"),
                    admission,
                    &withdrawals,
                    &old_registry,
                    before.witness.head_digest,
                    now
                )
                .fixture_error("a pending Revoke fences the original Register writer"),
            ArtifactOwnerHostError::DatasetRevocationRecoveryRequired(_)
        ));
        drop(owner);
        let key = signer();
        let scope = withdrawals.scope_digest().fixture("scope");
        let mut service =
            LearningArtifactOwnerService::open(LearningArtifactOwnerServiceConfigV1 {
                root: directory.path().to_owned(),
                trust: trust(&key, scope),
                writer_lease: lease(&key, scope),
                required_current_head: Some(before),
                withdrawal_registry: withdrawals,
                storage_binding: digest("binding"),
                now,
            })
            .fixture("restart original serialized service");
        assert_eq!(service.recovery_required(), Some(&request.operation_id));
        let receipt = service
            .publish_dataset_revocation(request, after, now)
            .fixture("resume exact Revoke");
        assert_eq!(service.recovery_required(), None);
        assert_eq!(
            service
                .current_registry_view(now)
                .fixture("committed view")
                .receipt(),
            receipt.registry_receipt
        );
        assert_eq!(
            service.registry().state(&id("candidate")),
            Some(ArtifactState::Revoked)
        );
    }
}

#[test]
fn ordinary_register_after_revocation_keeps_historical_retry_read_only() {
    let Fixture {
        directory,
        mut owner,
        withdrawals,
        request,
        before: _,
        after,
    } = fixture();
    let now = 20;
    let (receipt, _) = owner
        .publish_dataset_revocation(&request, &after, &withdrawals, now)
        .fixture("Revoke");
    let mut registry = owner
        .recover_current_registry(now)
        .fixture("revoked registry");
    let mut clean = manifest();
    clean.artifact_id = id("clean-candidate");
    clean.source_dataset_digests = vec![digest("clean-dataset")];
    let latest = publish_manifest(
        &owner,
        &withdrawals,
        &mut registry,
        clean,
        /*generation*/ 3,
        now,
    );
    let (again, replayed) = owner
        .publish_dataset_revocation(&request, &after, &withdrawals, now)
        .fixture("historical ACK lookup");
    assert!(replayed);
    assert_eq!(again, receipt);
    let reader = ArtifactOwnerCurrentReaderV1::open_existing(
        directory.path(),
        trust(&signer(), withdrawal_scope().digest()),
        after,
        now,
    )
    .fixture("latest reader");
    let view = reader
        .current_registry_view(now)
        .fixture("latest Register stays CURRENT");
    assert_eq!(view.signed_head(), &latest);
    assert_eq!(view.registry().snapshot(), registry.snapshot());
}

#[test]
fn revocation_requires_installed_matching_notice_before_any_checkpoint() {
    let Fixture {
        directory: _directory,
        mut owner,
        withdrawals: _,
        request,
        before,
        after,
    } = fixture();
    let frontier_without_notice = DatasetWithdrawalRegistry::new_scoped(withdrawal_scope());
    let now = 20;
    assert!(matches!(
        owner
            .publish_dataset_revocation(&request, &after, &frontier_without_notice, now)
            .fixture_error("incomplete source configuration"),
        ArtifactOwnerHostError::DatasetRevocationNoticeMismatch
    ));
    assert!(
        super::super::dataset_revocation_records::latest(&owner.root)
            .fixture("no checkpoint")
            .is_empty()
    );
    assert_eq!(
        owner
            .current_registry_view(now)
            .fixture("old committed view")
            .signed_head(),
        &before
    );
}

#[test]
fn registry_durable_recovery_requires_the_actual_recorded_snapshot() {
    let Fixture {
        directory,
        owner,
        withdrawals,
        request,
        before,
        after,
    } = fixture();
    let now = 20;
    let (mut checkpoint, prepared) = owner
        .begin_dataset_revocation(&request, &after, &withdrawals, now)
        .fixture("prepare");
    owner
        .persist_revocation_registry(&mut checkpoint, &prepared)
        .fixture("durable registry");
    let receipt = checkpoint.registry_receipt.fixture("registry receipt");
    let original_path = directory.path().join("registries").join(format!(
        "{}-{}.snapshot",
        receipt.head_digest, receipt.file_digest
    ));
    fs::rename(
        &original_path,
        directory.path().join("retained-incomplete-backup-snapshot"),
    )
    .fixture("incomplete-backup fixture");
    drop(owner);
    let key = signer();
    let scope = withdrawals.scope_digest().fixture("scope");
    let mut service = LearningArtifactOwnerService::open(LearningArtifactOwnerServiceConfigV1 {
        root: directory.path().to_owned(),
        trust: trust(&key, scope),
        writer_lease: lease(&key, scope),
        required_current_head: Some(before),
        withdrawal_registry: withdrawals,
        storage_binding: digest("binding"),
        now,
    })
    .fixture("restart with the actual pending transaction");
    assert!(matches!(
        service
            .publish_dataset_revocation(request.clone(), after, now)
            .fixture_error("recorded durability is not synthesized"),
        LearningArtifactOwnerServiceError::Host(ArtifactOwnerHostError::Io(
            std::io::ErrorKind::NotFound
        ))
    ));
    assert!(!original_path.exists());
    assert_eq!(service.recovery_required(), Some(&request.operation_id));
}

fn immutable_store_files(root: &Path) -> BTreeMap<PathBuf, Vec<u8>> {
    let mut files = BTreeMap::new();
    for directory in [
        "transactions",
        "payloads",
        "registries",
        "witnesses",
        "heads",
        "manifest-provenance-v1",
        "dataset-revocations-v1",
    ] {
        let path = root.join(directory);
        if !path.exists() {
            continue;
        }
        for entry in fs::read_dir(path).fixture("list original records") {
            let entry = entry.fixture("original record");
            files.insert(
                entry.path(),
                fs::read(entry.path()).fixture("original record bytes"),
            );
        }
    }
    files
}

fn candidate_manifest_path(owner: &LearningArtifactOwnerHost) -> PathBuf {
    let registry = owner
        .recover_current_registry(/*now*/ 20)
        .fixture("actual registry");
    let manifest = registry.manifest(&id("candidate")).fixture("candidate");
    owner
        .root
        .join("manifest-provenance-v1")
        .join(format!("{}.manifest", manifest.support_digest))
}

fn later_clean_register(
    owner: &LearningArtifactOwnerHost,
    withdrawals: &DatasetWithdrawalRegistry,
) -> SignedCurrentArtifactHeadV1 {
    let mut registry = owner
        .recover_current_registry(/*now*/ 20)
        .fixture("actual revoked registry");
    let mut clean = manifest();
    clean.artifact_id = id("clean-candidate");
    clean.source_dataset_digests = vec![digest("clean-dataset")];
    publish_manifest(
        owner,
        withdrawals,
        &mut registry,
        clean,
        /*generation*/ 3,
        /*now*/ 20,
    )
}

#[test]
fn dataset_revocation_is_atomic_for_multiple_direct_artifacts() {
    let mut fixture = fixture_with_artifacts(&["candidate", "second-candidate"]);
    let before = fixture
        .owner
        .recover_current_registry(/*now*/ 20)
        .fixture("both initial registrations");
    let (receipt, replayed) = fixture
        .owner
        .publish_dataset_revocation(
            &fixture.request,
            &fixture.after,
            &fixture.withdrawals,
            /*now*/ 20,
        )
        .fixture("one dataset transaction");
    assert!(!replayed);
    assert_eq!(receipt.summary.appended, 2);
    assert_eq!(receipt.summary.direct_artifacts.len(), 2);
    let after = fixture
        .owner
        .current_registry_view(/*now*/ 20)
        .fixture("atomic successor");
    assert_eq!(after.signed_head(), &fixture.after);
    assert_eq!(after.registry().records().len(), before.records().len() + 2);
    for name in ["candidate", "second-candidate"] {
        assert_eq!(before.state(&id(name)), Some(ArtifactState::Candidate));
        assert_eq!(
            after.registry().state(&id(name)),
            Some(ArtifactState::Revoked)
        );
    }
}

#[test]
fn pending_dataset_revocation_fences_compatibility_and_strict_readers() {
    for phase in [
        Phase::Prepared,
        Phase::RegistryDurable,
        Phase::WitnessDurable,
    ] {
        let fixture = fixture();
        let reader = ArtifactOwnerCurrentReaderV1::open_existing(
            fixture.directory.path(),
            trust(&signer(), withdrawal_scope().digest()),
            fixture.before.clone(),
            /*now*/ 20,
        )
        .fixture("reader before pending operation");
        let (mut checkpoint, prepared) = fixture
            .owner
            .begin_dataset_revocation(
                &fixture.request,
                &fixture.after,
                &fixture.withdrawals,
                /*now*/ 20,
            )
            .fixture("prepare original checkpoint");
        if phase >= Phase::RegistryDurable {
            fixture
                .owner
                .persist_revocation_registry(&mut checkpoint, &prepared)
                .fixture("registry boundary");
        }
        if phase >= Phase::WitnessDurable {
            fixture
                .owner
                .persist_revocation_witness(&mut checkpoint, /*now*/ 20)
                .fixture("witness boundary");
        }
        let before = immutable_store_files(fixture.directory.path());
        assert!(matches!(
            reader.current_registry_view(/*now*/ 20),
            Err(ArtifactOwnerHostError::CurrentObservationUnsettled)
        ));
        assert!(matches!(
            reader.current_registry_view_with_revocation_proof(/*now*/ 20),
            Err(ArtifactOwnerHostError::CurrentObservationUnsettled)
        ));
        assert!(fixture.owner.current_registry_view(/*now*/ 20).is_err());
        assert_eq!(immutable_store_files(fixture.directory.path()), before);
    }
}

#[test]
fn strict_dataset_proof_rereads_original_manifest_after_ack() {
    let mut fixture = fixture();
    fixture
        .owner
        .publish_dataset_revocation(
            &fixture.request,
            &fixture.after,
            &fixture.withdrawals,
            /*now*/ 20,
        )
        .fixture("acknowledged dataset revocation");
    let reader = ArtifactOwnerCurrentReaderV1::open_existing(
        fixture.directory.path(),
        trust(&signer(), withdrawal_scope().digest()),
        fixture.after.clone(),
        /*now*/ 20,
    )
    .fixture("reader at acknowledged head");
    reader
        .current_registry_view_with_revocation_proof(/*now*/ 20)
        .fixture("complete original proof");
    let original = candidate_manifest_path(&fixture.owner);
    fs::rename(
        &original,
        fixture.directory.path().join("retained-manifest"),
    )
    .fixture("simulate missing original sidecar");
    let before = immutable_store_files(fixture.directory.path());
    assert!(matches!(
        reader.current_registry_view_with_revocation_proof(/*now*/ 20),
        Err(ArtifactOwnerHostError::ManifestProvenanceMissing)
    ));
    assert_eq!(immutable_store_files(fixture.directory.path()), before);
    assert!(!original.exists());
}

#[test]
fn dataset_operation_cannot_reuse_an_ordinary_publication_identity() {
    let mut fixture = fixture();
    fixture.request.operation_id = id("operation-candidate");
    let before = immutable_store_files(fixture.directory.path());
    assert!(matches!(
        fixture.owner.publish_dataset_revocation(
            &fixture.request,
            &fixture.after,
            &fixture.withdrawals,
            /*now*/ 20,
        ),
        Err(ArtifactOwnerHostError::IdentityConflict)
    ));
    assert_eq!(immutable_store_files(fixture.directory.path()), before);
    assert_eq!(
        fixture
            .owner
            .current_registry_view(/*now*/ 20)
            .fixture("original CURRENT")
            .signed_head(),
        &fixture.before
    );
}

#[test]
fn strict_dataset_proof_rejects_missing_history_after_later_register() {
    for whole_family in [true, false] {
        let mut fixture = fixture();
        fixture
            .owner
            .publish_dataset_revocation(
                &fixture.request,
                &fixture.after,
                &fixture.withdrawals,
                /*now*/ 20,
            )
            .fixture("acknowledged revocation");
        let latest = later_clean_register(&fixture.owner, &fixture.withdrawals);
        let reader = ArtifactOwnerCurrentReaderV1::open_existing(
            fixture.directory.path(),
            trust(&signer(), withdrawal_scope().digest()),
            fixture.after.clone(),
            /*now*/ 20,
        )
        .fixture("reader discovers later ordinary CURRENT");
        assert_eq!(
            reader
                .current_registry_view_with_revocation_proof(/*now*/ 20)
                .fixture("complete history after later Register")
                .signed_head(),
            &latest
        );
        let checkpoint = super::super::dataset_revocation_records::latest(fixture.directory.path())
            .fixture("actual dataset history")
            .pop()
            .fixture("acknowledged operation");
        let missing = if whole_family {
            fixture
                .directory
                .path()
                .join(super::super::dataset_revocation_records::DIRECTORY)
        } else {
            checkpoint.path(fixture.directory.path())
        };
        fs::rename(
            &missing,
            fixture.directory.path().join("retained-missing-history"),
        )
        .fixture("simulate incomplete history backup");
        let before = immutable_store_files(fixture.directory.path());
        let error = reader
            .current_registry_view_with_revocation_proof(/*now*/ 20)
            .fixture_error("later Register cannot hide missing revocation evidence");
        if whole_family {
            assert!(matches!(error, ArtifactOwnerHostError::CheckpointMissing));
        } else {
            assert!(matches!(
                error,
                ArtifactOwnerHostError::CurrentObservationUnsettled
            ));
        }
        assert_eq!(immutable_store_files(fixture.directory.path()), before);
        assert!(!missing.exists());
    }
}

#[test]
fn historical_service_retry_stays_fenced_until_original_manifest_returns() {
    let Fixture {
        directory,
        mut owner,
        withdrawals,
        request,
        before: _,
        after,
    } = fixture();
    let (receipt, _) = owner
        .publish_dataset_revocation(&request, &after, &withdrawals, /*now*/ 20)
        .fixture("acknowledged dataset revocation");
    let latest = later_clean_register(&owner, &withdrawals);
    let expected = owner
        .recover_current_registry(/*now*/ 20)
        .fixture("actual latest registry")
        .snapshot();
    let original = candidate_manifest_path(&owner);
    drop(owner);
    let mut service = LearningArtifactOwnerService::open(LearningArtifactOwnerServiceConfigV1 {
        root: directory.path().to_owned(),
        trust: trust(&signer(), withdrawal_scope().digest()),
        writer_lease: lease(&signer(), withdrawal_scope().digest()),
        required_current_head: Some(latest.clone()),
        withdrawal_registry: withdrawals,
        storage_binding: digest("binding"),
        now: 20,
    })
    .fixture("serialized service at latest ordinary CURRENT");
    let retained = directory.path().join("retained-manifest");
    fs::rename(&original, &retained).fixture("missing historical provenance");
    let before = immutable_store_files(directory.path());
    assert!(matches!(
        service.publish_dataset_revocation(request.clone(), after.clone(), /*now*/ 20),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::ManifestProvenanceMissing
        ))
    ));
    assert_eq!(service.recovery_required(), Some(&request.operation_id));
    assert!(service.current_registry_view(/*now*/ 20).is_err());
    assert_eq!(immutable_store_files(directory.path()), before);
    fs::rename(&retained, &original).fixture("restore exact original sidecar");
    let replay = service
        .publish_dataset_revocation(request, after, /*now*/ 20)
        .fixture("exact acknowledged retry after restoration");
    assert_eq!(replay, receipt);
    assert_eq!(service.recovery_required(), None);
    assert_eq!(service.registry().snapshot(), expected);
    assert_eq!(
        service
            .current_registry_view(/*now*/ 20)
            .fixture("latest ordinary CURRENT remains selected")
            .signed_head(),
        &latest
    );
}

#[path = "owner_dataset_revocation_coverage_tests.rs"]
mod coverage;
