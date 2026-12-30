use super::*;

use pretty_assertions::assert_eq;

#[test]
fn exact_pending_and_next_recovery_preserve_the_original_protocol() {
    for boundary in ["partial-intent", "partial-next", "renamed-current"] {
        let directory = artifact_test_dir();
        let mut config = config(&directory);
        let mut service = LearningArtifactOwnerService::enable_anchored_withdrawals(config.clone())
            .fixture("enabled owner");
        let marker =
            fs::read(directory.path().join("writer").join(MARKER)).fixture("initial enablement");
        let before =
            fs::read(directory.path().join("withdrawal.CURRENT")).fixture("actual predecessor");
        let next = extension(service.withdrawal_registry());
        let target = encode_withdrawal_snapshot(&next, config.storage_binding)
            .fixture("exact original target encoding");
        if boundary == "renamed-current" {
            service
                .install_withdrawal_frontier(next.clone())
                .fixture("floor and CURRENT reached target");
        }
        drop(service);
        let intent = format!(
            "HEPTA-WITHDRAWAL-PUBLISH-V1\n{}\n{}\n{}\n",
            config.storage_binding,
            Digest32::of_bytes(&before),
            Digest32::of_bytes(&target)
        )
        .into_bytes();
        let pending = if boundary == "partial-intent" {
            &intent[..intent.len() / 2]
        } else {
            &intent
        };
        private_new(&directory.path().join("withdrawal.pending"), pending);
        if boundary != "partial-intent" {
            private_new(
                &directory.path().join("withdrawal.next"),
                &target[..target.len() / 2],
            );
        }
        config.withdrawal_registry = next.clone();
        if boundary == "renamed-current" {
            let mut premature = config.clone();
            premature.withdrawal_registry = extension(&next);
            let retained = state(directory.path());
            assert!(
                LearningArtifactOwnerService::open_with_anchored_withdrawals(premature).is_err()
            );
            assert_eq!(state(directory.path()), retained);
        }
        let reopened = LearningArtifactOwnerService::open_with_anchored_withdrawals(config)
            .fixture("exact original recovery");
        assert_eq!(reopened.withdrawal_registry().snapshot(), next.snapshot());
        assert!(reopened.withdrawal_frontier_is_durable());
        assert!(!directory.path().join("withdrawal.pending").exists());
        assert!(!directory.path().join("withdrawal.next").exists());
        assert_eq!(
            fs::read(directory.path().join("withdrawal.CURRENT"))
                .fixture("actual committed target"),
            target
        );
        assert_eq!(
            fs::read(directory.path().join("writer").join(MARKER)).fixture("same enablement"),
            marker
        );
    }
}

#[test]
fn invalid_staging_is_rejected_before_any_floor_or_current_write() {
    for invalid in ["orphan-next", "foreign-intent", "foreign-next"] {
        let directory = artifact_test_dir();
        let mut config = config(&directory);
        let service = LearningArtifactOwnerService::enable_anchored_withdrawals(config.clone())
            .fixture("enabled owner");
        config.withdrawal_registry = extension(service.withdrawal_registry());
        drop(service);
        let current =
            fs::read(directory.path().join("withdrawal.CURRENT")).fixture("original CURRENT");
        let target =
            encode_withdrawal_snapshot(&config.withdrawal_registry, config.storage_binding)
                .fixture("original target");
        if invalid != "orphan-next" {
            let intent = format!(
                "HEPTA-WITHDRAWAL-PUBLISH-V1\n{}\n{}\n{}\n",
                config.storage_binding,
                Digest32::of_bytes(&current),
                Digest32::of_bytes(&target)
            );
            let bytes = if invalid == "foreign-intent" {
                b"unrelated intent"
            } else {
                intent.as_bytes()
            };
            private_new(&directory.path().join("withdrawal.pending"), bytes);
        }
        if invalid != "foreign-intent" {
            private_new(
                &directory.path().join("withdrawal.next"),
                b"unrelated target",
            );
        }
        let before = state(directory.path());
        assert!(matches!(
            LearningArtifactOwnerService::open_with_anchored_withdrawals(config),
            Err(LearningArtifactOwnerServiceError::Host(
                ArtifactOwnerHostError::CheckpointMismatch
            ))
        ));
        assert_eq!(state(directory.path()), before);
    }
}

#[test]
fn failed_live_validation_retains_new_memory_and_uncertainty_without_repair() {
    let directory = artifact_test_dir();
    let config = config(&directory);
    let mut service =
        LearningArtifactOwnerService::enable_anchored_withdrawals(config).fixture("enabled owner");
    let next = extension(service.withdrawal_registry());
    let orphan = directory.path().join("writer/withdrawal-floor-v1/0001.v1");
    private_new(&orphan, b"");
    let before = state(directory.path());
    assert!(matches!(service.install_withdrawal_frontier(next.clone()),
        Err(LearningArtifactOwnerServiceError::ControlIo(error)) if error.kind() == io::ErrorKind::InvalidData));
    assert_eq!(service.withdrawal_registry().snapshot(), next.snapshot());
    assert_eq!(state(directory.path()), before);
    assert!(!service.status(/*now*/ 20).ready);
    assert!(!service.withdrawal_frontier_is_durable());
    assert!(matches!(
        service.current_registry_view(/*now*/ 20),
        Err(LearningArtifactOwnerServiceError::WithdrawalDurabilityUnknown)
    ));
    fs::remove_file(orphan).fixture("remove only the injected obstruction");
    service
        .install_withdrawal_frontier(next.clone())
        .fixture("retry the same retained input");
    assert_eq!(service.withdrawal_registry().snapshot(), next.snapshot());
    assert!(service.withdrawal_frontier_is_durable());
    assert!(service.status(/*now*/ 20).ready);
}

#[test]
fn an_existing_inexact_or_nonprivate_marker_is_never_adopted_over() {
    for corruption in ["partial", "hard-link", "permissions"] {
        let directory = artifact_test_dir();
        let outside = artifact_test_dir();
        let config = config(&directory);
        drop(
            LearningArtifactOwnerService::enable_anchored_withdrawals(config.clone())
                .fixture("enabled owner"),
        );
        let path = directory.path().join("writer").join(MARKER);
        match corruption {
            "partial" => fs::write(&path, b"HEPTA-ARTIFACT-WITHDRAWAL-ANCHOR-V1\n"),
            "hard-link" => fs::hard_link(&path, outside.path().join("marker-alias")),
            "permissions" => fs::set_permissions(&path, fs::Permissions::from_mode(/*mode*/ 0o640)),
            _ => unreachable!(),
        }
        .fixture("inject invalid independent enablement");
        let before = state(directory.path());
        let outside_before = state(outside.path());
        assert!(
            matches!(LearningArtifactOwnerService::enable_anchored_withdrawals(config),
            Err(LearningArtifactOwnerServiceError::ControlIo(error)) if error.kind() == io::ErrorKind::InvalidData)
        );
        assert_eq!(state(directory.path()), before);
        assert_eq!(state(outside.path()), outside_before);
    }
}
