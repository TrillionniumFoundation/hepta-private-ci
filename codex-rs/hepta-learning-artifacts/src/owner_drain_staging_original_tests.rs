//! Recovery uses actual private owner files and the existing lifetime fence.
//! The fixtures represent interrupted staging; they do not relax admission.

use super::*;
use pretty_assertions::assert_eq;
use std::fs::OpenOptions;
use std::io::Write;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::OpenOptionsExt;
use std::os::unix::fs::symlink;
use std::path::Path;

fn write_private_record(path: &Path, bytes: &[u8]) {
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(path)
        .fixture("create private record");
    file.write_all(bytes).fixture("write private record");
    file.sync_all().fixture("sync private record");
    fs::File::open(path.parent().fixture("record parent"))
        .and_then(|parent| parent.sync_all())
        .fixture("sync record parent");
}

#[test]
fn owner_service_drain_recovers_unpublished_staging_only_after_taking_the_writer_fence() {
    let prefixes: [&[u8]; 2] = [b"", b"HEPTA-ARTIFACT-DRAIN-V1\n"];
    for prefix in prefixes {
        let directory = artifact_test_dir();
        let config = configuration(&directory);
        let service = LearningArtifactOwnerService::open(config.clone()).fixture("service");
        let marker = config.root.join("writer/DRAIN.v1");
        let staging = marker.with_extension("retiring");
        write_private_record(&staging, prefix);

        assert!(matches!(
            LearningArtifactOwnerService::open(config.clone()),
            Err(LearningArtifactOwnerServiceError::Host(
                ArtifactOwnerHostError::WriterFenceBusy
            ))
        ));
        assert_eq!(fs::read(&staging).fixture("retained staging"), prefix);
        drop(service);

        let mut reopened = LearningArtifactOwnerService::open(config.clone())
            .fixture("recover unpublished staging under the new owner fence");
        let status = reopened.status(/*now*/ 20);
        assert_eq!((status.ready, status.draining), (true, false));
        assert!(!staging.exists());
        assert!(!marker.exists());
        reopened
            .begin_drain_durable()
            .fixture("publish a complete stop");
        assert_eq!(fs::metadata(&marker).fixture("marker metadata").nlink(), 1);
        drop(reopened);

        let recovered = LearningArtifactOwnerService::open(config).fixture("recover durable stop");
        let status = recovered.status(/*now*/ 20);
        assert_eq!((status.ready, status.draining), (false, true));
    }
}

#[test]
fn owner_service_drain_finishes_only_its_complete_installed_staging_link_on_reopen() {
    let directory = artifact_test_dir();
    let config = configuration(&directory);
    let mut service = LearningArtifactOwnerService::open(config.clone()).fixture("service");
    service
        .begin_drain_durable()
        .fixture("publish durable stop");
    let marker = config.root.join("writer/DRAIN.v1");
    let staging = marker.with_extension("retiring");
    let original = fs::read(&marker).fixture("complete installed bytes");
    let original_identity = fs::metadata(&marker).fixture("installed identity");
    fs::hard_link(&marker, &staging).fixture("retained post-install staging name");
    assert_eq!(fs::metadata(&marker).fixture("linked identity").nlink(), 2);
    drop(service);

    let mut reopened = LearningArtifactOwnerService::open(config).fixture("finish installed stop");
    let status = reopened.status(/*now*/ 20);
    assert_eq!((status.ready, status.draining), (false, true));
    assert!(!staging.exists());
    assert_eq!(fs::read(&marker).fixture("retained final bytes"), original);
    let retained = fs::metadata(&marker).fixture("retained identity");
    assert_eq!(
        (retained.dev(), retained.ino(), retained.nlink()),
        (original_identity.dev(), original_identity.ino(), 1)
    );
    reopened
        .begin_drain_durable()
        .fixture("exact durable retry");
    let request = publish_request(&reopened);
    assert!(matches!(
        reopened.publish(request),
        Err(LearningArtifactOwnerServiceError::ShuttingDown)
    ));
}

#[test]
fn owner_service_drain_preserves_foreign_staging_content_on_live_and_cold_refusal() {
    let directory = artifact_test_dir();
    let config = configuration(&directory);
    let mut service = LearningArtifactOwnerService::open(config.clone()).fixture("service");
    let marker = config.root.join("writer/DRAIN.v1");
    let staging = marker.with_extension("retiring");
    let foreign = b"a record outside the drain staging protocol";
    write_private_record(&staging, foreign);
    assert!(matches!(
        service.begin_drain_durable(),
        Err(LearningArtifactOwnerServiceError::ControlIo(error))
            if error.kind() == std::io::ErrorKind::InvalidData
    ));
    assert!(!marker.exists());
    assert_eq!(
        fs::read(&staging).fixture("foreign bytes retained"),
        foreign
    );
    drop(service);

    assert!(matches!(
        LearningArtifactOwnerService::open(config),
        Err(LearningArtifactOwnerServiceError::ControlIo(error))
            if error.kind() == std::io::ErrorKind::InvalidData
    ));
    assert_eq!(
        fs::read(&staging).fixture("cold foreign bytes retained"),
        foreign
    );
}

#[test]
fn owner_service_drain_preserves_invalid_final_content_before_staging_cleanup() {
    let directory = artifact_test_dir();
    let config = configuration(&directory);
    let mut service = LearningArtifactOwnerService::open(config.clone()).fixture("service");
    let marker = config.root.join("writer/DRAIN.v1");
    let staging = marker.with_extension("retiring");
    let foreign = b"incomplete final drain record";
    let prefix = b"HEPTA-ARTIFACT-DRAIN-V1\n";
    write_private_record(&marker, foreign);
    write_private_record(&staging, prefix);
    assert!(matches!(
        service.begin_drain_durable(),
        Err(LearningArtifactOwnerServiceError::ControlIo(error))
            if error.kind() == std::io::ErrorKind::InvalidData
    ));
    assert_eq!(fs::read(&marker).fixture("invalid final retained"), foreign);
    assert_eq!(fs::read(&staging).fixture("staging retained"), prefix);
    drop(service);

    assert!(LearningArtifactOwnerService::open(config).is_err());
    assert_eq!(
        fs::read(&marker).fixture("cold invalid final retained"),
        foreign
    );
    assert_eq!(fs::read(&staging).fixture("cold staging retained"), prefix);
}

#[test]
fn owner_service_drain_refuses_a_staging_directory_without_removing_it() {
    let directory = artifact_test_dir();
    let config = configuration(&directory);
    let mut service = LearningArtifactOwnerService::open(config.clone()).fixture("service");
    let staging = config.root.join("writer/DRAIN.retiring");
    fs::create_dir(&staging).fixture("foreign staging directory");
    assert!(service.begin_drain_durable().is_err());
    assert!(
        fs::symlink_metadata(&staging)
            .fixture("directory retained")
            .is_dir()
    );
    drop(service);
    assert!(LearningArtifactOwnerService::open(config).is_err());
    assert!(
        fs::symlink_metadata(staging)
            .fixture("cold directory retained")
            .is_dir()
    );
}

#[test]
fn owner_service_drain_refuses_a_staging_symlink_without_touching_its_target() {
    let directory = artifact_test_dir();
    let config = configuration(&directory);
    let mut service = LearningArtifactOwnerService::open(config.clone()).fixture("service");
    let staging = config.root.join("writer/DRAIN.retiring");
    let foreign = config.root.join("writer/foreign-record");
    let bytes = b"HEPTA-ARTIFACT-DRAIN-V1\n";
    write_private_record(&foreign, bytes);
    symlink(&foreign, &staging).fixture("foreign staging link");
    assert!(service.begin_drain_durable().is_err());
    assert_eq!(fs::read_link(&staging).fixture("link retained"), foreign);
    assert_eq!(fs::read(&foreign).fixture("foreign target retained"), bytes);
    drop(service);
    assert!(LearningArtifactOwnerService::open(config).is_err());
    assert_eq!(
        fs::read_link(&staging).fixture("cold link retained"),
        foreign
    );
    assert_eq!(fs::read(&foreign).fixture("cold target retained"), bytes);
}

#[test]
fn owner_service_drain_refuses_a_foreign_staging_hardlink_without_unlinking_it() {
    let directory = artifact_test_dir();
    let config = configuration(&directory);
    let mut service = LearningArtifactOwnerService::open(config.clone()).fixture("service");
    let staging = config.root.join("writer/DRAIN.retiring");
    let foreign = config.root.join("writer/foreign-record");
    let bytes = b"HEPTA-ARTIFACT-DRAIN-V1\n";
    write_private_record(&foreign, bytes);
    fs::hard_link(&foreign, &staging).fixture("foreign staging inode");
    assert!(matches!(
        service.begin_drain_durable(),
        Err(LearningArtifactOwnerServiceError::ControlIo(error))
            if error.kind() == std::io::ErrorKind::InvalidData
    ));
    assert_eq!(
        fs::metadata(&foreign).fixture("foreign link count").nlink(),
        2
    );
    assert_eq!(
        fs::read(&staging).fixture("foreign staging retained"),
        bytes
    );
    drop(service);
    assert!(LearningArtifactOwnerService::open(config).is_err());
    assert_eq!(
        fs::metadata(&foreign)
            .fixture("cold foreign link count")
            .nlink(),
        2
    );
    assert_eq!(
        fs::read(staging).fixture("cold foreign staging retained"),
        bytes
    );
}
