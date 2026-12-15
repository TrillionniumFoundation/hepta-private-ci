//! Real owner files and original publication phases; no in-memory checkpoint
//! fabrication or withdrawal rollback is used to release the recovery fence.

use super::*;
use crate::DatasetWithdrawalNoticeV1;
use crate::test_support::FixtureError;
use pretty_assertions::assert_eq;
use std::collections::BTreeMap;
use std::path::Path;
use std::process::Child;
use std::process::Command;
use std::time::Duration;
use std::time::Instant;

struct Pending {
    directory: TempDir,
    config: LearningArtifactOwnerServiceConfigV1,
    service: LearningArtifactOwnerService,
    request: LearningArtifactPublishRequestV1,
    transaction: ArtifactPublicationTransactionV1,
    staged: ArtifactRegistry,
}

fn pending(phase: ArtifactPublicationPhaseV1) -> Pending {
    let directory = artifact_test_dir();
    let config = configuration(&directory);
    let service = LearningArtifactOwnerService::open(config.clone()).fixture("service");
    let request = publish_request(&service);
    let mut transaction = service
        .host
        .begin_publication(
            request.operation_id.clone(),
            request.admission.clone(),
            service.withdrawal_registry(),
            service.registry(),
            request.expected_registry_predecessor_head,
            request.now,
        )
        .fixture("actual Prepared checkpoint");
    let mut staged = service.registry().clone();
    service
        .host
        .stage_compatibility_registration(&transaction, &mut staged, request.now)
        .fixture("stage original registry transition");
    match phase {
        ArtifactPublicationPhaseV1::Prepared => {}
        ArtifactPublicationPhaseV1::PayloadDurable
        | ArtifactPublicationPhaseV1::RegistryDurable => {
            service
                .host
                .ensure_payload_durable(&mut transaction, &staged, &request.payload, request.now)
                .fixture("actual payload checkpoint");
        }
        ArtifactPublicationPhaseV1::WitnessDurable | ArtifactPublicationPhaseV1::Acknowledged => {
            panic!("pending fixture accepts only unpublished phases");
        }
    }
    if phase == ArtifactPublicationPhaseV1::RegistryDurable {
        service
            .host
            .ensure_registry_durable(
                &mut transaction,
                &staged,
                service.withdrawal_registry(),
                config.storage_binding,
                request.now,
            )
            .fixture("actual registry checkpoint");
    }
    assert_eq!(transaction.phase(), phase);
    Pending {
        directory,
        config,
        service,
        request,
        transaction,
        staged,
    }
}

fn advance(
    previous: &DatasetWithdrawalRegistry,
    dataset: &str,
    notice: &str,
) -> DatasetWithdrawalRegistry {
    let mut next = previous.clone();
    next.append(DatasetWithdrawalNoticeV1 {
        notice_id: id(notice),
        dataset_digest: digest(dataset),
        source_tombstone_digest: digest(notice),
        authority_id: id("dataset-authority"),
        credential_chain_digest: digest("credential"),
        signing_key_digest: digest("withdrawal-key"),
        authority_epoch: 1,
        issued_at: 20,
    })
    .fixture("append real withdrawal record");
    next
}

fn files(root: &Path) -> BTreeMap<PathBuf, Vec<u8>> {
    let mut result = BTreeMap::new();
    let mut directories = vec![root.to_owned()];
    while let Some(directory) = directories.pop() {
        for entry in fs::read_dir(directory).fixture("read owner directory") {
            let entry = entry.fixture("owner entry");
            let kind = entry.file_type().fixture("owner entry type");
            assert!(!kind.is_symlink());
            if kind.is_dir() {
                directories.push(entry.path());
            } else {
                assert!(kind.is_file());
                result.insert(
                    entry
                        .path()
                        .strip_prefix(root)
                        .fixture("relative path")
                        .to_owned(),
                    fs::read(entry.path()).fixture("owner bytes"),
                );
            }
        }
    }
    result
}

fn retired_path(root: &Path, operation: &StableId) -> PathBuf {
    let digest = Digest32::of_bytes(operation.as_str().as_bytes());
    root.join("transactions").join(format!("{digest}.retired"))
}

fn fresh_request(
    service: &LearningArtifactOwnerService,
    template: &LearningArtifactPublishRequestV1,
) -> LearningArtifactPublishRequestV1 {
    let mut request = template.clone();
    request.operation_id = id("fresh-operation");
    request.now = 21;
    let mut candidate = manifest();
    candidate.artifact_id = id("fresh-candidate");
    candidate.source_dataset_digests = vec![digest("clean-dataset")];
    request.admission = admit_manifest_at_withdrawal_head_v3(
        service.withdrawal_registry(),
        service.withdrawal_registry().head_digest(),
        candidate,
        request.now,
    )
    .fixture("fresh admission at actual advanced frontier");
    request.expected_registry_predecessor_head = service.registry().snapshot().head_digest;
    let preview = ArtifactPublicationTransactionV1::begin(
        request.operation_id.clone(),
        request.admission.clone(),
        service.withdrawal_registry(),
        service.registry(),
        request.expected_registry_predecessor_head,
        request.now,
    )
    .fixture("fresh pure preview");
    let mut staged = service.registry().clone();
    service
        .host
        .stage_compatibility_registration(&preview, &mut staged, request.now)
        .fixture("fresh stage");
    request.signed_current_head.witness.head_digest = staged.snapshot().head_digest;
    request.signed_current_head.witness.predecessor_head_digest =
        request.expected_registry_predecessor_head;
    request.signed_current_head.witness.issued_at = request.now;
    request.signed_current_head.signature = key()
        .sign(&request.signed_current_head.signing_bytes())
        .to_bytes();
    request
}

fn assert_retired<T>(result: Result<T, ArtifactOwnerHostError>) {
    assert!(matches!(
        result,
        Err(ArtifactOwnerHostError::PublicationRetired)
    ));
}

#[test]
fn unpublished_phases_retire_without_rewriting_history_and_reopen_after_new_current() {
    for phase in [
        ArtifactPublicationPhaseV1::Prepared,
        ArtifactPublicationPhaseV1::PayloadDurable,
        ArtifactPublicationPhaseV1::RegistryDurable,
    ] {
        for dataset in ["dataset", "unrelated-dataset"] {
            let mut fixture = pending(phase);
            let operation = fixture.request.operation_id.clone();
            let original = fixture
                .service
                .host
                .recover_publication(&operation)
                .fixture("original recovery")
                .fixture("checkpoint")
                .checkpoint;
            let old_withdrawals = fixture.service.withdrawal_registry().clone();
            let advanced = advance(&old_withdrawals, dataset, "withdrawal-1");
            fixture
                .service
                .install_withdrawal_frontier(advanced.clone())
                .fixture("install frontier");
            assert!(fixture.service.publish(fixture.request.clone()).is_err());
            assert_eq!(fixture.service.recovery_required(), Some(&operation));
            let before = files(fixture.directory.path());
            let retired = fixture
                .service
                .retire_pending_after_withdrawal(&operation, /*now*/ 20)
                .fixture("durable unpublished retirement");
            assert_eq!(retired.checkpoint, original);
            assert_eq!(retired.authority, AuthorityPosture::DENY_ALL);
            let mut after = files(fixture.directory.path());
            let path = retired_path(fixture.directory.path(), &operation);
            assert!(
                after
                    .remove(
                        path.strip_prefix(fixture.directory.path())
                            .fixture("relative retirement")
                    )
                    .is_some()
            );
            assert_eq!(after, before);
            assert_eq!(
                fixture
                    .service
                    .retire_pending_after_withdrawal(&operation, /*now*/ 20)
                    .fixture("exact retry resyncs same record"),
                retired
            );
            assert_eq!(
                fixture.service.withdrawal_registry().snapshot(),
                advanced.snapshot()
            );

            let preserved = files(fixture.directory.path());
            let snapshot = fixture.transaction.snapshot();
            assert_retired(
                fixture
                    .service
                    .host
                    .resume_publication(snapshot.clone(), /*now*/ 20),
            );
            assert_retired(fixture.service.host.begin_publication(
                operation.clone(),
                fixture.request.admission.clone(),
                &old_withdrawals,
                fixture.service.registry(),
                fixture.request.expected_registry_predecessor_head,
                /*now*/ 20,
            ));
            let mut registry = fixture.staged.clone();
            assert_retired(fixture.service.host.stage_compatibility_registration(
                &fixture.transaction,
                &mut registry,
                /*now*/ 20,
            ));
            assert_eq!(registry.snapshot(), fixture.staged.snapshot());
            assert_retired(fixture.service.host.ensure_payload_durable(
                &mut fixture.transaction,
                &fixture.staged,
                &fixture.request.payload,
                /*now*/ 20,
            ));
            assert_retired(fixture.service.host.ensure_registry_durable(
                &mut fixture.transaction,
                &fixture.staged,
                &old_withdrawals,
                fixture.config.storage_binding,
                /*now*/ 20,
            ));
            assert_retired(fixture.service.host.ensure_witness_durable(
                &mut fixture.transaction,
                &fixture.request.signed_current_head,
                &old_withdrawals,
                /*now*/ 20,
            ));
            assert_retired(fixture.service.host.acknowledge(
                &mut fixture.transaction,
                &old_withdrawals,
                /*now*/ 20,
            ));
            assert_eq!(fixture.transaction.snapshot(), snapshot);
            assert_eq!(files(fixture.directory.path()), preserved);
            assert!(matches!(
                fixture.service.publish(fixture.request.clone()),
                Err(LearningArtifactOwnerServiceError::Host(
                    ArtifactOwnerHostError::PublicationRetired
                ))
            ));
            assert_eq!(fixture.service.recovery_required(), None);
            let fresh = fresh_request(&fixture.service, &fixture.request);
            let fresh_receipt = fixture
                .service
                .publish(fresh.clone())
                .fixture("new valid operation proceeds");
            let newer = advance(&advanced, "another-dataset", "withdrawal-2");
            fixture.config.withdrawal_registry = newer;
            fixture.config.required_current_head = Some(fresh.signed_current_head.clone());
            fixture.config.now = 21;
            drop(fixture.service);
            let mut reopened = LearningArtifactOwnerService::open(fixture.config)
                .fixture("cold exact retirement reconciliation");
            assert_eq!(reopened.recovery_required(), None);
            assert_eq!(
                reopened
                    .retire_pending_after_withdrawal(&operation, /*now*/ 21)
                    .fixture("history survives later CURRENT and frontier"),
                retired
            );
            assert_eq!(
                reopened
                    .acknowledged_publication_receipt(&fresh)
                    .fixture("historical new ACK"),
                Some(fresh_receipt)
            );
            assert_eq!(
                reopened
                    .host
                    .recover_publication(&operation)
                    .fixture("old checkpoint")
                    .fixture("preserved old operation")
                    .checkpoint,
                original
            );
        }
    }
}

#[test]
fn retirement_requires_frontier_advance_and_real_file_errors_keep_recovery_fenced() {
    let mut fixture = pending(ArtifactPublicationPhaseV1::Prepared);
    let operation = fixture.request.operation_id.clone();
    let before = files(fixture.directory.path());
    assert!(matches!(
        fixture
            .service
            .retire_pending_after_withdrawal(&operation, /*now*/ 20),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::RetirementFrontierConflict
        ))
    ));
    assert_eq!(files(fixture.directory.path()), before);
    let next = advance(
        fixture.service.withdrawal_registry(),
        "unrelated",
        "advance",
    );
    fixture
        .service
        .install_withdrawal_frontier(next)
        .fixture("advance");
    let blocked = retired_path(fixture.directory.path(), &operation);
    fs::create_dir(&blocked).fixture("real retirement path obstruction");
    assert!(
        fixture
            .service
            .retire_pending_after_withdrawal(&operation, /*now*/ 20)
            .is_err()
    );
    assert_eq!(fixture.service.recovery_required(), Some(&operation));
    let mut other = fixture.request.clone();
    other.operation_id = id("unrelated-operation");
    assert!(matches!(
        fixture.service.publish(other),
        Err(LearningArtifactOwnerServiceError::RecoveryRequired(_))
    ));
    fs::remove_dir(&blocked).fixture("remove only test obstruction");
    fixture
        .service
        .retire_pending_after_withdrawal(&operation, /*now*/ 20)
        .fixture("explicit retry after obstruction removed");
    assert_eq!(fixture.service.recovery_required(), None);
}

#[test]
fn atomic_retirement_recovers_staging_prefixes_and_installed_links() {
    let mut donor = pending(ArtifactPublicationPhaseV1::Prepared);
    let advanced = advance(donor.service.withdrawal_registry(), "unrelated", "advance");
    donor
        .service
        .install_withdrawal_frontier(advanced.clone())
        .fixture("advance donor");
    donor
        .service
        .retire_pending_after_withdrawal(&donor.request.operation_id, /*now*/ 20)
        .fixture("actual complete source record");
    let complete = fs::read(retired_path(
        donor.directory.path(),
        &donor.request.operation_id,
    ))
    .fixture("real complete retirement bytes");
    drop(donor.service);

    for prefix in [complete.len() / 2, complete.len()] {
        let mut fixture = pending(ArtifactPublicationPhaseV1::Prepared);
        let operation = fixture.request.operation_id.clone();
        let original = fixture
            .service
            .host
            .recover_publication(&operation)
            .fixture("actual checkpoint")
            .fixture("pending")
            .checkpoint;
        fixture
            .service
            .install_withdrawal_frontier(advanced.clone())
            .fixture("advance");
        let canonical = retired_path(fixture.directory.path(), &operation);
        let temporary = canonical.with_extension("retiring");
        fs::write(&temporary, &complete[..prefix]).fixture("uninstalled staging prefix");
        fs::File::open(&temporary)
            .fixture("staging file")
            .sync_all()
            .fixture("sync staged bytes");
        assert!(!canonical.exists());
        fixture.config.withdrawal_registry = advanced.clone();
        fixture.config.now = 20;
        drop(fixture.service);
        let mut reopened = LearningArtifactOwnerService::open(fixture.config.clone())
            .fixture("staging grants no retirement on cold open");
        assert_eq!(reopened.recovery_required(), Some(&operation));
        assert!(!canonical.exists());
        let retired = reopened
            .retire_pending_after_withdrawal(&operation, /*now*/ 20)
            .fixture("revalidate original owner and replace only uninstalled staging");
        assert_eq!(retired.checkpoint, original);
        assert_eq!(reopened.recovery_required(), None);
        assert!(!temporary.exists());
        let canonical_bytes = fs::read(&canonical).fixture("complete installed record");
        fs::hard_link(&canonical, &temporary).fixture("post-install interrupted unlink state");
        drop(reopened);
        let mut reopened = LearningArtifactOwnerService::open(fixture.config)
            .fixture("cold exact record resync and stale link cleanup");
        assert_eq!(reopened.recovery_required(), None);
        assert!(!temporary.exists());
        assert_eq!(
            fs::read(&canonical).fixture("original canonical bytes"),
            canonical_bytes
        );
        assert_eq!(
            reopened
                .retire_pending_after_withdrawal(&operation, /*now*/ 20)
                .fixture("exact historical retry"),
            retired
        );
        assert_eq!(
            reopened
                .host
                .recover_publication(&operation)
                .fixture("preserved prefix")
                .fixture("checkpoint")
                .checkpoint,
            original
        );
    }
}

#[test]
fn retirement_cleanup_failure_stays_fenced_and_partial_canonical_is_never_repaired() {
    let mut fixture = pending(ArtifactPublicationPhaseV1::Prepared);
    let operation = fixture.request.operation_id.clone();
    let advanced = advance(
        fixture.service.withdrawal_registry(),
        "unrelated",
        "advance",
    );
    fixture
        .service
        .install_withdrawal_frontier(advanced.clone())
        .fixture("advance");
    let canonical = retired_path(fixture.directory.path(), &operation);
    let temporary = canonical.with_extension("retiring");
    let other_file = fixture.directory.path().join("unrelated-file");
    fs::write(&other_file, b"unrelated bytes").fixture("other inode contents");
    std::os::unix::fs::symlink(&other_file, &temporary).fixture("staging symlink is forbidden");
    assert!(
        fixture
            .service
            .retire_pending_after_withdrawal(&operation, /*now*/ 20)
            .is_err()
    );
    assert_eq!(fixture.service.recovery_required(), Some(&operation));
    assert!(!canonical.exists());
    assert!(
        fs::symlink_metadata(&temporary)
            .fixture("untouched symlink")
            .file_type()
            .is_symlink()
    );
    assert_eq!(
        fs::read(&other_file).fixture("not followed"),
        b"unrelated bytes"
    );
    fs::remove_file(&temporary).fixture("remove only test symlink");
    fs::hard_link(&other_file, &temporary).fixture("only the staging name may be unlinked");
    let retired = fixture
        .service
        .retire_pending_after_withdrawal(&operation, /*now*/ 20)
        .fixture("complete canonical record");
    assert_eq!(
        fs::read(&other_file).fixture("other hard link is never truncated"),
        b"unrelated bytes"
    );
    assert!(!temporary.exists());
    let original_bytes = fs::read(&canonical).fixture("original canonical bytes");
    fs::create_dir(&temporary).fixture("real cleanup obstruction");
    assert!(
        fixture
            .service
            .retire_pending_after_withdrawal(&operation, /*now*/ 20)
            .is_err()
    );
    assert_eq!(fixture.service.recovery_required(), Some(&operation));
    assert_eq!(
        fs::read(&canonical).fixture("canonical is not replaced"),
        original_bytes
    );
    assert!(temporary.is_dir());
    fs::remove_dir(&temporary).fixture("remove only test obstruction");
    assert_eq!(
        fixture
            .service
            .retire_pending_after_withdrawal(&operation, /*now*/ 20)
            .fixture("explicit exact record and directory resync"),
        retired
    );
    assert_eq!(fixture.service.recovery_required(), None);

    let mut unknown = pending(ArtifactPublicationPhaseV1::Prepared);
    let operation = unknown.request.operation_id.clone();
    unknown
        .service
        .install_withdrawal_frontier(advanced.clone())
        .fixture("advance unknown owner");
    let canonical = retired_path(unknown.directory.path(), &operation);
    let temporary = canonical.with_extension("retiring");
    fs::write(&canonical, &original_bytes[..original_bytes.len() / 2])
        .fixture("partial canonical represents unknown or old-v1 state");
    fs::write(&temporary, &original_bytes).fixture("complete staging cannot authorize repair");
    let before = files(unknown.directory.path());
    assert!(
        unknown
            .service
            .retire_pending_after_withdrawal(&operation, /*now*/ 20)
            .is_err()
    );
    assert_eq!(unknown.service.recovery_required(), Some(&operation));
    assert_eq!(files(unknown.directory.path()), before);
    unknown.config.withdrawal_registry = advanced;
    unknown.config.now = 20;
    drop(unknown.service);
    assert!(LearningArtifactOwnerService::open(unknown.config).is_err());
    assert_eq!(files(unknown.directory.path()), before);
}

#[test]
fn retired_history_rejects_withdrawal_rollback_fork_storage_drift_and_corruption() {
    let mut fixture = pending(ArtifactPublicationPhaseV1::Prepared);
    let original_frontier = fixture.service.withdrawal_registry().clone();
    let next = advance(&original_frontier, "unrelated", "original-notice");
    fixture
        .service
        .install_withdrawal_frontier(next.clone())
        .fixture("advance");
    fixture
        .service
        .retire_pending_after_withdrawal(&fixture.request.operation_id, /*now*/ 20)
        .fixture("retire");
    let before = files(fixture.directory.path());
    drop(fixture.service);
    // The persisted writer floor rejects rollback, forks and binding drift
    // before terminal reconciliation can perform any recovery write.
    for frontier in [
        original_frontier.clone(),
        advance(&original_frontier, "forked", "different-notice"),
    ] {
        let mut config = fixture.config.clone();
        config.withdrawal_registry = frontier;
        assert!(matches!(
            LearningArtifactOwnerService::open(config),
            Err(LearningArtifactOwnerServiceError::Host(
                ArtifactOwnerHostError::WithdrawalFloorConflict
            ))
        ));
        assert_eq!(files(fixture.directory.path()), before);
    }
    fixture.config.withdrawal_registry = next;
    let mut changed_binding = fixture.config.clone();
    changed_binding.storage_binding = digest("different-store-binding");
    assert!(matches!(
        LearningArtifactOwnerService::open(changed_binding),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::WithdrawalFloorConflict
        ))
    ));
    let reopened =
        LearningArtifactOwnerService::open(fixture.config.clone()).fixture("unchanged exact owner");
    assert!(reopened.status(20).ready);
    drop(reopened);
    let path = retired_path(fixture.directory.path(), &fixture.request.operation_id);
    let mut corrupt = fs::read(&path).fixture("retirement bytes");
    corrupt[0] ^= 1;
    fs::write(&path, &corrupt).fixture("inject malformed terminal record");
    assert!(LearningArtifactOwnerService::open(fixture.config).is_err());
    assert_eq!(fs::read(path).fixture("refusal does not repair"), corrupt);
}

#[test]
fn already_current_or_acknowledged_operations_cannot_be_retired_as_unpublished() {
    for phase in [
        ArtifactPublicationPhaseV1::RegistryDurable,
        ArtifactPublicationPhaseV1::WitnessDurable,
        ArtifactPublicationPhaseV1::Acknowledged,
    ] {
        let mut fixture = pending(ArtifactPublicationPhaseV1::RegistryDurable);
        let digest = Digest32::of_bytes(fixture.request.operation_id.as_str().as_bytes());
        let blocked = fixture
            .directory
            .path()
            .join("transactions")
            .join(format!("{digest}-3.checkpoint"));
        fixture
            .service
            .host
            .ensure_witness_durable(
                &mut fixture.transaction,
                &fixture.request.signed_current_head,
                fixture.service.withdrawal_registry(),
                /*now*/ 20,
            )
            .fixture("actual durable witness and CURRENT");
        if phase == ArtifactPublicationPhaseV1::RegistryDurable {
            // The real CURRENT survives a crash before the trailing checkpoint.
            fs::remove_file(blocked).fixture("simulate loss of the trailing checkpoint");
        }
        let receipt = if phase == ArtifactPublicationPhaseV1::Acknowledged {
            Some(
                fixture
                    .service
                    .host
                    .acknowledge(
                        &mut fixture.transaction,
                        fixture.service.withdrawal_registry(),
                        /*now*/ 20,
                    )
                    .fixture("actual ACK"),
            )
        } else {
            None
        };
        let recovery = fixture
            .service
            .host
            .recover_publication(&fixture.request.operation_id)
            .fixture("disk checkpoint")
            .fixture("operation");
        assert_eq!(recovery.checkpoint.phase, phase);
        assert_eq!(
            fixture
                .service
                .host
                .discover_current_head(/*now*/ 20)
                .fixture("CURRENT")
                .fixture("published CURRENT")
                .signed,
            fixture.request.signed_current_head
        );
        let next = advance(
            fixture.service.withdrawal_registry(),
            "unrelated",
            "after-current",
        );
        fixture
            .service
            .install_withdrawal_frontier(next)
            .fixture("advance after CURRENT");
        let before = files(fixture.directory.path());
        assert!(matches!(
            fixture
                .service
                .retire_pending_after_withdrawal(&fixture.request.operation_id, /*now*/ 20),
            Err(LearningArtifactOwnerServiceError::Host(
                ArtifactOwnerHostError::RetirementNotPermitted
            ))
        ));
        assert_eq!(files(fixture.directory.path()), before);
        assert_eq!(
            fixture
                .service
                .acknowledged_publication_receipt(&fixture.request)
                .fixture("historical receipt remains distinct"),
            receipt
        );
    }
}

#[test]
fn retirement_never_hides_a_checkpoint_gap_changed_prefix_or_stray_record() {
    let mut gap = pending(ArtifactPublicationPhaseV1::RegistryDurable);
    let next = advance(
        gap.service.withdrawal_registry(),
        "unrelated",
        "gap-advance",
    );
    gap.service
        .install_withdrawal_frontier(next)
        .fixture("advance");
    let operation_digest = Digest32::of_bytes(gap.request.operation_id.as_str().as_bytes());
    fs::remove_file(
        gap.directory
            .path()
            .join("transactions")
            .join(format!("{operation_digest}-1.checkpoint")),
    )
    .fixture("inject a real middle-checkpoint gap");
    let before = files(gap.directory.path());
    assert!(matches!(
        gap.service
            .retire_pending_after_withdrawal(&gap.request.operation_id, /*now*/ 20),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::CheckpointGap
        ))
    ));
    assert_eq!(
        gap.service.recovery_required(),
        Some(&gap.request.operation_id)
    );
    assert_eq!(files(gap.directory.path()), before);

    for changed_prefix in [false, true] {
        let mut fixture = pending(ArtifactPublicationPhaseV1::Prepared);
        let next = advance(
            fixture.service.withdrawal_registry(),
            "unrelated",
            "retirement-advance",
        );
        fixture
            .service
            .install_withdrawal_frontier(next.clone())
            .fixture("advance");
        let retired = fixture
            .service
            .retire_pending_after_withdrawal(&fixture.request.operation_id, /*now*/ 20)
            .fixture("retire exact original checkpoint");
        fixture.config.withdrawal_registry = next;
        drop(fixture.service);
        if changed_prefix {
            let digest = Digest32::of_bytes(fixture.request.operation_id.as_str().as_bytes());
            let path = fixture
                .directory
                .path()
                .join("transactions")
                .join(format!("{digest}-0.checkpoint"));
            let original = fs::read_to_string(&path).fixture("actual checkpoint encoding");
            let state = retired.checkpoint.state_digest.to_string();
            assert_eq!(original.matches(&state).count(), 1);
            fs::write(
                path,
                original.replace(&state, &super::digest("changed-state").to_string()),
            )
            .fixture("change actual prefix identity without changing its canonical shape");
        } else {
            fs::copy(
                retired_path(fixture.directory.path(), &fixture.request.operation_id),
                fixture
                    .directory
                    .path()
                    .join("transactions")
                    .join("stray.retired"),
            )
            .fixture("inject a terminal record under the wrong operation filename");
        }
        let before = files(fixture.directory.path());
        assert!(LearningArtifactOwnerService::open(fixture.config).is_err());
        assert_eq!(files(fixture.directory.path()), before);
    }
}

struct OwnedChild(Child);
impl Drop for OwnedChild {
    fn drop(&mut self) {
        if !matches!(self.0.try_wait(), Ok(Some(_))) {
            let _ = self.0.kill();
            let _ = self.0.wait();
        }
    }
}

fn check_child_fence(root: &Path, expectation: &str) {
    let child = Command::new(std::env::current_exe().fixture("test executable"))
        .arg("--exact")
        .arg("owner_service::tests::retirement_tests::retirement_lock_child")
        .arg("--ignored")
        .arg("--nocapture")
        .env("HEPTA_RETIREMENT_LOCK_ROOT", root)
        .env("HEPTA_RETIREMENT_LOCK_EXPECT", expectation)
        .spawn()
        .fixture("start owned fence probe");
    let mut child = OwnedChild(child);
    let deadline = Instant::now() + Duration::from_secs(5);
    loop {
        if let Some(status) = child.0.try_wait().fixture("probe status") {
            assert!(status.success());
            break;
        }
        assert!(Instant::now() < deadline, "owned fence probe deadline");
        std::thread::sleep(Duration::from_millis(10));
    }
}

#[test]
#[ignore = "only the parent process controls the exact owner root and expected fence"]
fn retirement_lock_child() {
    let root = std::env::var_os("HEPTA_RETIREMENT_LOCK_ROOT").fixture("parent root");
    let expected = std::env::var("HEPTA_RETIREMENT_LOCK_EXPECT").fixture("parent expectation");
    let result = LearningArtifactOwnerHost::open(
        root,
        trust(&key(), scope().digest()),
        lease(&key(), scope().digest()),
        /*now*/ 20,
    );
    match expected.as_str() {
        "busy" => assert!(matches!(
            result,
            Err(ArtifactOwnerHostError::WriterFenceBusy)
        )),
        "open" => {
            result.fixture("lock released after owner drop");
        }
        _ => panic!("unknown parent expectation"),
    }
}

#[test]
fn retirement_retains_the_original_cross_process_writer_fence() {
    let mut fixture = pending(ArtifactPublicationPhaseV1::Prepared);
    check_child_fence(fixture.directory.path(), "busy");
    let next = advance(
        fixture.service.withdrawal_registry(),
        "unrelated",
        "fence-advance",
    );
    fixture
        .service
        .install_withdrawal_frontier(next)
        .fixture("advance");
    fixture
        .service
        .retire_pending_after_withdrawal(&fixture.request.operation_id, /*now*/ 20)
        .fixture("retire under same lifetime lock");
    check_child_fence(fixture.directory.path(), "busy");
    drop(fixture.service);
    check_child_fence(fixture.directory.path(), "open");
}

#[path = "owner_pending_retirement_revocation_tests.rs"]
mod revocation_tests;

#[cfg(unix)]
#[test]
fn retirement_recovery_rejects_foreign_extra_or_nonprivate_links() {
    use std::os::unix::fs::MetadataExt;
    use std::os::unix::fs::PermissionsExt;

    #[derive(Debug)]
    enum Alias {
        UnrelatedName,
        ThirdLink,
        NonPrivate,
        StagingSymlink,
        DifferentStagingInode,
    }

    #[derive(Debug, PartialEq)]
    enum Observed {
        File(Vec<u8>),
        Symlink(PathBuf),
    }
    let snapshot = |root: &Path| {
        let mut result = BTreeMap::new();
        let mut directories = vec![root.to_owned()];
        while let Some(directory) = directories.pop() {
            for entry in fs::read_dir(directory).fixture("read fixture directory") {
                let entry = entry.fixture("fixture entry");
                let kind = entry.file_type().fixture("fixture entry type");
                if kind.is_dir() {
                    directories.push(entry.path());
                    continue;
                }
                let value = if kind.is_symlink() {
                    Observed::Symlink(fs::read_link(entry.path()).fixture("retain link target"))
                } else {
                    assert!(kind.is_file());
                    Observed::File(fs::read(entry.path()).fixture("retain file bytes"))
                };
                result.insert(
                    entry
                        .path()
                        .strip_prefix(root)
                        .fixture("relative path")
                        .to_owned(),
                    value,
                );
            }
        }
        result
    };

    for alias in [
        Alias::UnrelatedName,
        Alias::ThirdLink,
        Alias::NonPrivate,
        Alias::StagingSymlink,
        Alias::DifferentStagingInode,
    ] {
        let mut fixture = pending(ArtifactPublicationPhaseV1::Prepared);
        let operation = fixture.request.operation_id.clone();
        let advanced = advance(
            fixture.service.withdrawal_registry(),
            "unrelated",
            "retirement-link-boundary",
        );
        fixture
            .service
            .install_withdrawal_frontier(advanced.clone())
            .fixture("actual withdrawal extension");
        fixture
            .service
            .retire_pending_after_withdrawal(&operation, /*now*/ 20)
            .fixture("actual complete retirement");
        let canonical = retired_path(fixture.directory.path(), &operation);
        let temporary = canonical.with_extension("retiring");
        let foreign = fixture.directory.path().join("foreign-retirement-alias");
        let canonical_bytes = fs::read(&canonical).fixture("original terminal bytes");
        match alias {
            Alias::UnrelatedName => {
                fs::hard_link(&canonical, &foreign).fixture("unrecognized second name");
            }
            Alias::ThirdLink => {
                fs::hard_link(&canonical, &temporary).fixture("reserved staging link");
                fs::hard_link(&canonical, &foreign).fixture("unrecognized third name");
            }
            Alias::NonPrivate => {
                fs::hard_link(&canonical, &temporary).fixture("reserved staging link");
                fs::set_permissions(&canonical, fs::Permissions::from_mode(0o640))
                    .fixture("nonprivate canonical inode");
            }
            Alias::StagingSymlink => {
                fs::hard_link(&canonical, &foreign).fixture("unrecognized second name");
                std::os::unix::fs::symlink(&canonical, &temporary)
                    .fixture("staging must not follow a symlink");
            }
            Alias::DifferentStagingInode => {
                fs::hard_link(&canonical, &foreign).fixture("unrecognized second name");
                fs::write(&temporary, &canonical_bytes).fixture("same bytes in another inode");
                fs::set_permissions(&temporary, fs::Permissions::from_mode(0o600))
                    .fixture("private but unrelated staging inode");
            }
        }
        fixture.config.withdrawal_registry = advanced;
        fixture.config.now = 20;
        let before = snapshot(fixture.directory.path());
        let metadata = fs::symlink_metadata(&canonical).fixture("canonical metadata");
        let original_identity = (
            metadata.dev(),
            metadata.ino(),
            metadata.nlink(),
            metadata.mode(),
        );
        drop(fixture.service);
        let error = LearningArtifactOwnerService::open(fixture.config)
            .fixture_error("invalid aliases cannot be adopted or cleaned up");
        // Startup inventories every transaction entry before terminal recovery,
        // so a symlink is refused by the original checkpoint boundary first.
        assert!(
            matches!(
                (&alias, &error),
                (
                    Alias::StagingSymlink,
                    LearningArtifactOwnerServiceError::Host(
                        ArtifactOwnerHostError::CheckpointMismatch
                    )
                ) | (
                    Alias::UnrelatedName
                        | Alias::ThirdLink
                        | Alias::NonPrivate
                        | Alias::DifferentStagingInode,
                    LearningArtifactOwnerServiceError::Host(ArtifactOwnerHostError::PathBoundary)
                )
            ),
            "{alias:?}: {error:?}"
        );
        assert_eq!(snapshot(fixture.directory.path()), before);
        let metadata = fs::symlink_metadata(&canonical).fixture("unchanged canonical metadata");
        assert_eq!(
            (
                metadata.dev(),
                metadata.ino(),
                metadata.nlink(),
                metadata.mode()
            ),
            original_identity
        );
        assert_eq!(
            fs::read(&canonical).fixture("unchanged terminal"),
            canonical_bytes
        );
    }
}
