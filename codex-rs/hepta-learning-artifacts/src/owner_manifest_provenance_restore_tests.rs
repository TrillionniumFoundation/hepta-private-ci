//! Real owner-store fixtures; retained preimages are not source credentials.

use super::super::current_reader_tests::publish_manifest;
use super::super::tests::digest;
use super::super::tests::id;
use super::super::tests::lease;
use super::super::tests::manifest;
use super::super::tests::signer;
use super::super::tests::trust;
use super::super::tests::withdrawal_scope;
use super::*;
use crate::DatasetRevocationRequest;
use crate::LearningArtifactManifestV2;
use crate::LearningArtifactOwnerService;
use crate::LearningArtifactOwnerServiceConfigV1;
use crate::LearningArtifactOwnerServiceError;
use crate::admit_manifest_at_withdrawal_head_v3;
use crate::closure_v2::canonical_manifest_bytes;
use crate::test_support::FixtureError;
use crate::test_support::FixtureValue;
use crate::test_support::artifact_test_dir;
use pretty_assertions::assert_eq;

struct Fixture {
    directory: tempfile::TempDir,
    config: LearningArtifactOwnerServiceConfigV1,
    head: SignedCurrentArtifactHeadV1,
    original: Vec<u8>,
    envelope: Vec<u8>,
    path: PathBuf,
}

impl Fixture {
    fn open(&self) -> LearningArtifactOwnerService {
        LearningArtifactOwnerService::open(self.config.clone()).fixture("open service")
    }

    fn prepare(
        &self,
        service: &mut LearningArtifactOwnerService,
        now: u64,
    ) -> ManifestProvenanceRestorePlanV1 {
        service
            .prepare_restore_manifest_provenance_v1(
                &self.head,
                &id("candidate"),
                &self.original,
                now,
            )
            .fixture("prepare exact original preimage")
    }
}

fn fixture(value: LearningArtifactManifestV2) -> Fixture {
    let directory = artifact_test_dir();
    let key = signer();
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(withdrawal_scope());
    let scope = withdrawals.scope_digest().fixture("scope");
    let owner = LearningArtifactOwnerHost::open(
        directory.path(),
        trust(&key, scope),
        lease(&key, scope),
        /*now*/ 20,
    )
    .fixture("owner");
    let value = crate::validate_artifact_manifest_v2(value, /*now*/ 20)
        .fixture("canonical producer manifest")
        .manifest;
    let original = canonical_manifest_bytes(&value).fixture("retain original producer bytes");
    let mut registry = ArtifactRegistry::new();
    let head = publish_manifest(
        &owner,
        &withdrawals,
        &mut registry,
        value,
        /*generation*/ 1,
        /*now*/ 20,
    );
    let support = registry
        .manifest(&id("candidate"))
        .fixture("real Register")
        .support_digest;
    assert_eq!(Digest32::of_bytes(&original), support);
    let path = directory
        .path()
        .join("manifest-provenance-v1")
        .join(format!("{support}.manifest"));
    let envelope = fs::read(&path).fixture("original persisted envelope");
    fs::rename(&path, directory.path().join("retained-original-preimage"))
        .fixture("retain outside legacy namespace");
    fs::remove_dir(path.parent().fixture("namespace")).fixture("old layout has no namespace");
    drop(owner);
    let config = LearningArtifactOwnerServiceConfigV1 {
        root: directory.path().to_owned(),
        trust: trust(&key, scope),
        writer_lease: lease(&key, scope),
        required_current_head: Some(head.clone()),
        withdrawal_registry: withdrawals,
        storage_binding: digest("binding"),
        now: 20,
    };
    Fixture {
        directory,
        config,
        head,
        original,
        envelope,
        path,
    }
}

fn request() -> DatasetRevocationRequest {
    DatasetRevocationRequest {
        operation_id: id("withdrawal"),
        dataset_digest: digest("dataset"),
        source_revocation_digest: digest("host-authenticated-notice-fixture"),
        evaluator_id: id("owner-authority"),
    }
}

#[test]
fn legacy_restore_is_exact_idempotent_and_survives_restart() {
    let mut value = manifest();
    value.lineage_digests = (0..crate::closure_v2::MAX_LINEAGE_DIGESTS)
        .map(|n| digest(&format!("lineage-{n}")))
        .collect();
    let f = fixture(value);
    assert!(f.envelope.len() > MAX_SMALL_RECORD_BYTES);
    let mut service = f.open();
    let before = service.current_registry_view(/*now*/ 20).fixture("before");
    assert!(matches!(
        service.prepare_dataset_revocation(&request(), /*now*/ 20),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::ManifestProvenanceMissing
        ))
    ));
    let plan = f.prepare(&mut service, /*now*/ 21);
    assert!(!f.path.exists());
    let receipt = service
        .restore_manifest_provenance_v1(&plan, /*now*/ 21)
        .fixture("restore");
    assert_eq!(
        fs::read(&f.path).fixture("actual restored bytes"),
        f.envelope
    );
    assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(
        service
            .restore_manifest_provenance_v1(&plan, /*now*/ 22)
            .fixture("exact replay"),
        receipt
    );
    drop(service);
    let mut reopened = f.open();
    let new_plan = f.prepare(&mut reopened, /*now*/ 23);
    assert_eq!(
        reopened
            .restore_manifest_provenance_v1(&new_plan, /*now*/ 23)
            .fixture("restart replay"),
        receipt
    );
    let after = reopened
        .current_registry_view(/*now*/ 23)
        .fixture("unchanged CURRENT");
    assert_eq!(after.signed_head(), before.signed_head());
    assert_eq!(after.registry().snapshot(), before.registry().snapshot());
    assert_eq!(
        reopened
            .prepare_dataset_revocation(&request(), /*now*/ 23)
            .fixture("relation available, no Revoke committed")
            .summary()
            .direct_artifacts,
        vec![id("candidate")]
    );
}

#[test]
fn wrong_preimage_unknown_register_and_legacy_v1_projection_are_refused() {
    let f = fixture(manifest());
    let mut service = f.open();
    let mut trailing = f.original.clone();
    trailing.push(0);
    for original in [Vec::new(), trailing] {
        assert!(
            service
                .prepare_restore_manifest_provenance_v1(
                    &f.head,
                    &id("candidate"),
                    &original,
                    /*now*/ 20
                )
                .is_err()
        );
    }
    let maximum = MAX_PROVENANCE_BYTES - (f.envelope.len() - f.original.len());
    assert!(matches!(
        service.prepare_restore_manifest_provenance_v1(
            &f.head,
            &id("candidate"),
            &vec![0; maximum],
            /*now*/ 20
        ),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::ManifestProvenanceMismatch
        ))
    ));
    assert!(matches!(
        service.prepare_restore_manifest_provenance_v1(
            &f.head,
            &id("candidate"),
            &vec![0; maximum + 1],
            /*now*/ 20
        ),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::Capacity
        ))
    ));
    assert!(
        service
            .prepare_restore_manifest_provenance_v1(
                &f.head,
                &id("unknown"),
                &f.original,
                /*now*/ 20
            )
            .is_err()
    );
    let target = service
        .registry()
        .manifest(&id("candidate"))
        .fixture("real Register")
        .clone();
    let mut wrong_projection = target.clone();
    wrong_projection.content_digest = digest("different-payload");
    assert!(matches!(
        envelope_from_canonical_preimage(&f.original, &wrong_projection),
        Err(ArtifactOwnerHostError::ManifestProvenanceMismatch)
    ));
    let legacy_v1 = ArtifactManifest {
        support_digest: digest("dataset"),
        ..target
    };
    assert!(matches!(
        envelope_from_canonical_preimage(&f.original, &legacy_v1),
        Err(ArtifactOwnerHostError::ManifestProvenanceMismatch)
    ));
    assert!(!f.path.exists());
}

#[test]
fn prepare_time_service_time_and_durable_drain_are_preserved() {
    let f = fixture(manifest());
    let mut service = f.open();
    let plan = f.prepare(&mut service, /*now*/ 22);
    assert!(matches!(
        service.restore_manifest_provenance_v1(&plan, /*now*/ 21),
        Err(LearningArtifactOwnerServiceError::NonMonotonicTime)
    ));
    service
        .prepare_restore_manifest_provenance_v1(
            &f.head,
            &id("candidate"),
            b"wrong",
            /*now*/ 23,
        )
        .fixture_error("failed input still observes the clock");
    assert!(matches!(
        service.restore_manifest_provenance_v1(&plan, /*now*/ 22),
        Err(LearningArtifactOwnerServiceError::NonMonotonicTime)
    ));
    drop(service);
    let mut reopened = f.open();
    assert!(matches!(
        reopened.restore_manifest_provenance_v1(&plan, /*now*/ 21),
        Err(LearningArtifactOwnerServiceError::NonMonotonicTime)
    ));
    reopened.begin_shutdown();
    assert!(matches!(
        reopened.restore_manifest_provenance_v1(&plan, /*now*/ 23),
        Err(LearningArtifactOwnerServiceError::ShuttingDown)
    ));
    #[cfg(unix)]
    {
        reopened.begin_drain_durable().fixture("durable drain");
        drop(reopened);
        assert!(matches!(
            f.open().prepare_restore_manifest_provenance_v1(
                &f.head,
                &id("candidate"),
                &f.original,
                /*now*/ 24
            ),
            Err(LearningArtifactOwnerServiceError::ShuttingDown)
        ));
    }
    assert!(!f.path.exists());
}

#[test]
fn corrupt_existing_sidecar_is_not_overwritten_even_after_reopen() {
    let f = fixture(manifest());
    let mut service = f.open();
    let plan = f.prepare(&mut service, /*now*/ 20);
    fs::create_dir(f.path.parent().fixture("namespace")).fixture("existing namespace");
    let relative = f
        .path
        .strip_prefix(f.directory.path())
        .fixture("relative path");
    let mut file =
        CreateOnlyArtifactFile::create_beneath_trusted_root(f.directory.path(), relative)
            .fixture("partial owner file");
    file.0
        .write_all(b"partial")
        .fixture("interrupted old write");
    drop(file);
    assert!(matches!(
        service.restore_manifest_provenance_v1(&plan, /*now*/ 20),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::ManifestProvenanceMismatch
        ))
    ));
    assert_eq!(fs::read(&f.path).fixture("retained failure"), b"partial");
    drop(service);
    assert!(
        f.open()
            .restore_manifest_provenance_v1(&plan, /*now*/ 21)
            .is_err()
    );
    assert_eq!(fs::read(&f.path).fixture("still not replaced"), b"partial");
}

#[test]
fn successor_head_invalidates_plan_and_other_missing_register_still_blocks_revoke() {
    let mut f = fixture(manifest());
    let mut service = f.open();
    let old_plan = f.prepare(&mut service, /*now*/ 20);
    drop(service);
    let owner = LearningArtifactOwnerHost::open_with_required_current_head(
        &f.config.root,
        f.config.trust.clone(),
        f.config.writer_lease.clone(),
        f.head.clone(),
        /*now*/ 21,
    )
    .fixture("writer");
    let mut registry = owner
        .recover_current_registry(/*now*/ 21)
        .fixture("current registry");
    let mut other = manifest();
    other.artifact_id = id("unrelated");
    other.source_dataset_digests = vec![digest("other-dataset")];
    f.head = publish_manifest(
        &owner,
        &f.config.withdrawal_registry,
        &mut registry,
        other,
        /*generation*/ 2,
        /*now*/ 21,
    );
    let other_support = registry
        .manifest(&id("unrelated"))
        .fixture("other real Register")
        .support_digest;
    fs::rename(
        f.directory
            .path()
            .join("manifest-provenance-v1")
            .join(format!("{other_support}.manifest")),
        f.directory.path().join("retained-other-original"),
    )
    .fixture("unrelated missing provenance");
    drop(owner);
    f.config.required_current_head = Some(f.head.clone());
    f.config.now = 21;
    let mut service = f.open();
    assert!(matches!(
        service.restore_manifest_provenance_v1(&old_plan, /*now*/ 21),
        Err(LearningArtifactOwnerServiceError::RequestMismatch)
    ));
    assert!(!f.path.exists());
    let plan = f.prepare(&mut service, /*now*/ 21);
    service
        .restore_manifest_provenance_v1(&plan, /*now*/ 21)
        .fixture("restore only the supplied original");
    assert!(matches!(
        service.prepare_dataset_revocation(&request(), /*now*/ 21),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::ManifestProvenanceMissing
        ))
    ));
    assert_eq!(
        service
            .current_registry_view(/*now*/ 21)
            .fixture("CURRENT unchanged")
            .signed_head(),
        &f.head
    );
}

#[test]
fn pending_publication_and_expired_writer_refuse_restore() {
    let f = fixture(manifest());
    let mut service = f.open();
    let plan = f.prepare(&mut service, /*now*/ 20);
    drop(service);
    let owner = LearningArtifactOwnerHost::open_with_required_current_head(
        &f.config.root,
        f.config.trust.clone(),
        f.config.writer_lease.clone(),
        f.head.clone(),
        /*now*/ 20,
    )
    .fixture("writer");
    assert!(matches!(
        owner.restore_manifest_provenance_v1(&plan, /*now*/ 1_001),
        Err(ArtifactOwnerHostError::WriterLeaseContext)
    ));
    let registry = owner
        .recover_current_registry(/*now*/ 20)
        .fixture("registry");
    let mut next = manifest();
    next.artifact_id = id("pending");
    let admission = admit_manifest_at_withdrawal_head_v3(
        &f.config.withdrawal_registry,
        f.config.withdrawal_registry.head_digest(),
        next,
        /*now*/ 20,
    )
    .fixture("admission");
    owner
        .begin_publication(
            id("pending-operation"),
            admission,
            &f.config.withdrawal_registry,
            &registry,
            f.head.witness.head_digest,
            /*now*/ 20,
        )
        .fixture("nonterminal ordinary checkpoint");
    assert!(matches!(
        owner.restore_manifest_provenance_v1(&plan, /*now*/ 20),
        Err(ArtifactOwnerHostError::CheckpointMismatch)
    ));
    drop(owner);
    let mut service = f.open();
    assert!(matches!(
        service.prepare_restore_manifest_provenance_v1(
            &f.head,
            &id("candidate"),
            &f.original,
            /*now*/ 20
        ),
        Err(LearningArtifactOwnerServiceError::RecoveryRequired(_))
    ));
    assert!(matches!(
        service.restore_manifest_provenance_v1(&plan, /*now*/ 20),
        Err(LearningArtifactOwnerServiceError::RecoveryRequired(_))
    ));
    assert!(!f.path.exists());
}

#[cfg(unix)]
#[test]
fn exact_bytes_with_multiple_links_do_not_bypass_owner_file_boundary() {
    let f = fixture(manifest());
    let mut service = f.open();
    let plan = f.prepare(&mut service, /*now*/ 20);
    service
        .restore_manifest_provenance_v1(&plan, /*now*/ 20)
        .fixture("restore once");
    fs::hard_link(&f.path, f.directory.path().join("alias")).fixture("unexpected second link");
    assert!(matches!(
        service.restore_manifest_provenance_v1(&plan, /*now*/ 21),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::PathBoundary
        ))
    ));
    assert_eq!(fs::read(&f.path).fixture("unchanged bytes"), f.envelope);
}
