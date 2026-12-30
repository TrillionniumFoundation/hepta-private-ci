//! Original signed owner publications, not an independently authorizing registry.
use super::*;
use pretty_assertions::assert_eq;
use std::io::Write;
#[cfg(unix)]
use std::os::unix::fs::OpenOptionsExt;

fn body_path(directory: &TempDir, request: &LearningArtifactPublishRequestV1) -> PathBuf {
    let digest = request.admission.validated_manifest.manifest_digest;
    directory
        .path()
        .join("manifests")
        .join(format!("{digest}.manifest-v2"))
}

fn write_private(path: &std::path::Path, bytes: &[u8]) {
    let mut options = fs::OpenOptions::new();
    options.write(true).create(true).truncate(true);
    #[cfg(unix)]
    options.mode(0o600);
    options
        .open(path)
        .fixture("private fixture file")
        .write_all(bytes)
        .fixture("fixture bytes");
}

#[test]
fn signed_owner_retains_full_multi_parent_body_across_cold_restart() {
    let directory = artifact_test_dir();
    let mut config = configuration(&directory);
    let mut service = LearningArtifactOwnerService::open(config.clone()).fixture("owner");
    for (index, name) in ["parent-a", "parent-b"].into_iter().enumerate() {
        let mut parent = manifest();
        parent.artifact_id = id(name);
        parent.source_dataset_digests = vec![digest(name)];
        let request = publish_manifest_request(
            &service,
            parent,
            id(name),
            Generation::new(index as u64 + 1).fixture("registry generation"),
        );
        service
            .publish(request)
            .fixture("actual parent publication");
    }
    let mut child = manifest();
    child.generation = Generation::new(/*value*/ 2).fixture("child generation");
    child.predecessor_ids = vec![id("parent-b"), id("parent-a")];
    child.rollback_predecessor = Some(id("parent-a"));
    child.source_dataset_digests = vec![digest("parent-a"), digest("parent-b")];
    let request = publish_manifest_request(
        &service,
        child,
        id("multi-parent"),
        Generation::new(/*value*/ 3).fixture("registry generation"),
    );
    let receipt = service
        .publish(request.clone())
        .fixture("child publication");
    let expected = request.admission.clone();
    let artifact_id = expected.validated_manifest.manifest.artifact_id.clone();
    let original = fs::read(body_path(&directory, &request)).fixture("full body");
    assert!(original.len() > 300);
    assert_eq!(
        service.publish(request.clone()).fixture("historical retry"),
        receipt
    );
    assert_eq!(
        fs::read(body_path(&directory, &request)).fixture("immutable body"),
        original
    );
    config.required_current_head = Some(request.signed_current_head.clone());
    config.now = 21;
    drop(request);
    drop(service);
    let reopened = LearningArtifactOwnerService::open(config).fixture("cold owner");
    let current = reopened.current_registry_view(21).fixture("real CURRENT");
    let restored = reopened
        .host
        .read_current_manifest_record(&current, &artifact_id, /*registration_index*/ 2)
        .fixture("read full body without a caller-supplied manifest");
    assert_eq!(restored.intent.admission, expected);
    assert_eq!(restored.phase, ArtifactPublicationPhaseV1::Prepared);
    assert_eq!(
        current
            .registry()
            .manifest(&artifact_id)
            .fixture("V1 index")
            .predecessor_id,
        None
    );
}

#[test]
fn original_owner_body_read_refuses_missing_changed_noncanonical_and_oversized_input() {
    let directory = artifact_test_dir();
    let mut service =
        LearningArtifactOwnerService::open(configuration(&directory)).fixture("owner");
    let request = publish_request(&service);
    let receipt = service.publish(request.clone()).fixture("publication");
    let current = service.current_registry_view(20).fixture("real CURRENT");
    let path = body_path(&directory, &request);
    let original = fs::read(&path).fixture("full body");
    let artifact_id = &request.admission.validated_manifest.manifest.artifact_id;
    let magic_len = b"HEPTA-ARTIFACT-MANIFEST-RECORD-V2\0".len();
    let first_count = magic_len
        + 4
        + request.operation_id.as_str().len()
        + 4
        + artifact_id.as_str().len()
        + 1
        + 8
        + 1;
    let mut variants = Vec::new();
    let mut changed = original.clone();
    *changed.last_mut().fixture("state digest byte") ^= 1;
    variants.push(("changed-state", changed));
    let mut trailing = original.clone();
    trailing.push(0);
    variants.push(("trailing-byte", trailing));
    let mut large_count = original.clone();
    large_count[first_count..first_count + 4].copy_from_slice(&u32::MAX.to_be_bytes());
    variants.push(("unbounded-count", large_count));
    let mut long_id = original.clone();
    long_id[magic_len..magic_len + 4].copy_from_slice(&u32::MAX.to_be_bytes());
    variants.push(("unbounded-id", long_id));
    for offset in [original.len() - 97, original.len() - 202] {
        let mut authority = original.clone();
        authority[offset] = 1;
        variants.push(("authority-bit", authority));
    }
    variants.push(("oversized-body", vec![0; 64 * 1024 + 1]));
    variants.push(("truncated-body", original[..original.len() - 1].to_vec()));
    for (label, bytes) in variants {
        write_private(&path, &bytes);
        assert!(
            service
                .host
                .read_current_manifest_record(&current, artifact_id, /*registration_index*/ 0)
                .is_err(),
            "{label}"
        );
        assert_eq!(
            service
                .acknowledged_publication_receipt(&request)
                .fixture("historical ACK"),
            Some(receipt.clone()),
            "{label}"
        );
        assert_eq!(
            fs::read(&path).fixture("unchanged damaged fixture"),
            bytes,
            "{label}"
        );
    }
    fs::remove_file(&path).fixture("remove body");
    assert!(matches!(
        service.host.read_current_manifest_record(
            &current,
            artifact_id,
            /*registration_index*/ 0
        ),
        Err(ArtifactOwnerHostError::ManifestRecordMissing)
    ));
    assert_eq!(
        service
            .publish(request.clone())
            .fixture("historical retry without backfill"),
        receipt
    );
    assert!(!path.exists());
    write_private(&path, &original);
    assert_eq!(
        service
            .host
            .read_current_manifest_record(&current, artifact_id, /*registration_index*/ 0)
            .fixture("restored exact original bytes")
            .intent
            .admission,
        request.admission
    );
}

#[test]
fn failed_body_durability_keeps_prepared_recovery_fence_before_payload() {
    let directory = artifact_test_dir();
    let mut service =
        LearningArtifactOwnerService::open(configuration(&directory)).fixture("owner");
    let request = publish_request(&service);
    let path = body_path(&directory, &request);
    write_private(&path, b"conflicting immutable body");
    assert!(service.publish(request.clone()).is_err());
    assert_eq!(service.recovery_required(), Some(&request.operation_id));
    assert_eq!(
        service
            .host
            .recover_publication(&request.operation_id)
            .fixture("original recovery")
            .fixture("Prepared checkpoint")
            .checkpoint
            .phase,
        ArtifactPublicationPhaseV1::Prepared
    );
    for name in ["payloads", "registries", "witnesses", "heads"] {
        assert_eq!(
            fs::read_dir(directory.path().join(name))
                .fixture("directory")
                .count(),
            0,
            "{name}"
        );
    }
    assert_eq!(
        service
            .acknowledged_publication_receipt(&request)
            .fixture("no ACK"),
        None
    );
    fs::remove_file(&path).fixture("remove conflicting fixture body");
    service
        .publish(request.clone())
        .fixture("resume using original exact request");
    assert!(service.recovery_required().is_none());
    let current = service.current_registry_view(20).fixture("CURRENT");
    assert_eq!(
        service
            .host
            .read_current_manifest_record(
                &current,
                &request.admission.validated_manifest.manifest.artifact_id,
                /*registration_index*/ 0
            )
            .fixture("durable full declaration")
            .intent
            .admission,
        request.admission
    );
}

#[test]
fn current_body_requires_the_original_ack_checkpoint() {
    let directory = artifact_test_dir();
    let mut service =
        LearningArtifactOwnerService::open(configuration(&directory)).fixture("owner");
    let request = publish_request(&service);
    service.publish(request.clone()).fixture("publication");
    let current = service.current_registry_view(20).fixture("CURRENT");
    let operation_digest = Digest32::of_bytes(request.operation_id.as_str().as_bytes());
    let ack = directory
        .path()
        .join("transactions")
        .join(format!("{operation_digest}-4.checkpoint"));
    fs::remove_file(ack).fixture("remove actual ACK checkpoint");
    assert!(matches!(
        service.host.read_current_manifest_record(
            &current,
            &request.admission.validated_manifest.manifest.artifact_id,
            /*registration_index*/ 0
        ),
        Err(ArtifactOwnerHostError::CheckpointMismatch)
    ));
}

#[cfg(unix)]
#[test]
fn owner_body_read_refuses_symlinks_hardlinks_and_nonprivate_modes() {
    use std::os::unix::fs::PermissionsExt;
    use std::os::unix::fs::symlink;

    let directory = artifact_test_dir();
    let mut service =
        LearningArtifactOwnerService::open(configuration(&directory)).fixture("owner");
    let request = publish_request(&service);
    service.publish(request.clone()).fixture("publication");
    let current = service.current_registry_view(20).fixture("CURRENT");
    let path = body_path(&directory, &request);
    let backup = directory.path().join("retained-fixture-body");
    fs::rename(&path, &backup).fixture("retain actual body");
    symlink(&backup, &path).fixture("fixture symlink");
    assert!(
        service
            .host
            .read_current_manifest_record(
                &current,
                &request.admission.validated_manifest.manifest.artifact_id,
                /*registration_index*/ 0
            )
            .is_err()
    );
    fs::remove_file(&path).fixture("remove symlink");
    fs::hard_link(&backup, &path).fixture("fixture hardlink");
    assert!(
        service
            .host
            .read_current_manifest_record(
                &current,
                &request.admission.validated_manifest.manifest.artifact_id,
                /*registration_index*/ 0
            )
            .is_err()
    );
    fs::remove_file(&path).fixture("remove hardlink");
    fs::rename(&backup, &path).fixture("restore regular body");
    fs::set_permissions(&path, fs::Permissions::from_mode(/*mode*/ 0o644)).fixture("fixture mode");
    assert!(
        service
            .host
            .read_current_manifest_record(
                &current,
                &request.admission.validated_manifest.manifest.artifact_id,
                /*registration_index*/ 0
            )
            .is_err()
    );
    fs::set_permissions(&path, fs::Permissions::from_mode(/*mode*/ 0o600))
        .fixture("restore private mode");
    service
        .host
        .read_current_manifest_record(
            &current,
            &request.admission.validated_manifest.manifest.artifact_id,
            /*registration_index*/ 0,
        )
        .fixture("legal body");
}
