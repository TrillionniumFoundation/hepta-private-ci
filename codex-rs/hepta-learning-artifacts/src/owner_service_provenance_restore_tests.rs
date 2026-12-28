use super::super::original_test_support as fixture;
use super::super::revocation_tests::published;
use super::*;
use crate::DatasetWithdrawalNoticeV1;
use crate::test_support::FixtureValue;
use pretty_assertions::assert_eq;
use std::fs;
#[cfg(unix)]
use std::os::unix::fs::PermissionsExt;

struct Fixture {
    directory: fixture::TestDir,
    service: LearningArtifactOwnerService,
    head: SignedCurrentArtifactHeadV1,
    original: Vec<u8>,
    path: PathBuf,
    plan: ManifestProvenanceRestorePlanV1,
}

fn ready() -> Fixture {
    let (directory, _config, mut service, _) = published();
    let head = service
        .current_registry_view(/*now*/ 20)
        .fixture("actual signed CURRENT")
        .signed_head()
        .clone();
    let support = service
        .registry()
        .manifest(&fixture::id("candidate"))
        .fixture("registered manifest")
        .support_digest;
    let path = directory
        .root
        .join("manifest-provenance-v1")
        .join(format!("{support}.manifest"));
    let envelope = fs::read(&path).fixture("retained exact envelope");
    let body = envelope
        .iter()
        .position(|byte| *byte == b'\n')
        .fixture("envelope boundary")
        + 1;
    let original = envelope[body..].to_vec();
    fs::rename(&path, directory.root.join("retained-original-preimage"))
        .fixture("missing immutable sidecar");
    let plan = service
        .prepare_restore_manifest_provenance_v1(
            &head,
            &fixture::id("candidate"),
            &original,
            /*now*/ 20,
        )
        .fixture("prepare before independent interference");
    Fixture {
        directory,
        service,
        head,
        original,
        path,
        plan,
    }
}

#[test]
fn restoration_holds_the_actual_observation_fence_and_releases_after_completion() {
    let mut f = ready();
    let guard = f
        .service
        .host
        .acquire_current_observation_exclusive()
        .fixture("independent actual observation lock");
    assert!(matches!(
        f.service.prepare_restore_manifest_provenance_v1(
            &f.head,
            &fixture::id("candidate"),
            &f.original,
            /*now*/ 20,
        ),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::CurrentObservationBusy
        ))
    ));
    assert!(matches!(
        f.service
            .restore_manifest_provenance_v1(&f.plan, /*now*/ 20),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::CurrentObservationBusy
        ))
    ));
    assert!(!f.path.exists());
    drop(guard);
    let receipt = f
        .service
        .restore_manifest_provenance_v1(&f.plan, /*now*/ 20)
        .fixture("restore after actual fence release");
    assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(
        f.service
            .current_registry_view(/*now*/ 20)
            .fixture("CURRENT remains readable")
            .signed_head(),
        &f.head
    );
    let _released = f
        .service
        .host
        .acquire_current_observation_exclusive()
        .fixture("restoration does not retain the completed observation lock");
}

#[test]
fn restoration_refuses_a_physically_uncertain_withdrawal_frontier() {
    let mut f = ready();
    let mut frontier = f.service.withdrawal_registry().clone();
    frontier
        .append(DatasetWithdrawalNoticeV1 {
            notice_id: fixture::id("later-withdrawal"),
            dataset_digest: fixture::digest("unrelated dataset"),
            source_tombstone_digest: fixture::digest("later tombstone"),
            authority_id: fixture::id("source-owner"),
            credential_chain_digest: fixture::digest("source credentials"),
            signing_key_digest: fixture::digest("source key"),
            authority_epoch: 1,
            issued_at: 20,
        })
        .fixture("extended actual frontier");
    let pending = f.directory.root.join("withdrawal.pending");
    fs::write(&pending, b"interrupted original frontier").fixture("physical pending fault");
    #[cfg(unix)]
    fs::set_permissions(&pending, fs::Permissions::from_mode(/*mode*/ 0o600))
        .fixture("private pending fault");
    assert!(f.service.install_withdrawal_frontier(frontier).is_err());
    let before = fs::read(&pending).fixture("pending bytes before refusal");
    assert!(matches!(
        f.service.prepare_restore_manifest_provenance_v1(
            &f.head,
            &fixture::id("candidate"),
            &f.original,
            /*now*/ 20,
        ),
        Err(LearningArtifactOwnerServiceError::WithdrawalDurabilityUnknown)
    ));
    assert!(matches!(
        f.service
            .restore_manifest_provenance_v1(&f.plan, /*now*/ 20),
        Err(LearningArtifactOwnerServiceError::WithdrawalDurabilityUnknown)
    ));
    assert_eq!(fs::read(&pending).fixture("pending unchanged"), before);
    assert!(!f.path.exists());
    assert!(!f.service.withdrawals_settled());
}
