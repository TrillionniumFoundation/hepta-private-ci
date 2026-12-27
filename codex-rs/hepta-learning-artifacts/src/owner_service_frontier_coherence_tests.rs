//! The original complete frontier and the modern authenticated local floor
//! share the same writer. Neither may make an uncertain installation readable.

use std::fs;
use std::os::unix::fs::MetadataExt;

use pretty_assertions::assert_eq;

use super::original_test_support::digest;
use super::original_test_support::id;
use super::original_test_support::key;
use super::original_test_support::manifest;
use super::original_test_support::publish_request;
use super::tests::configuration;
use super::*;
use crate::DatasetWithdrawalNoticeV1;
use crate::LearningArtifactReadViewV1;
use crate::admit_manifest_at_withdrawal_head_v3;
use crate::test_support::FixtureValue;
use crate::test_support::artifact_test_dir;

struct Fixture {
    service: LearningArtifactOwnerService,
    config: LearningArtifactOwnerServiceConfigV1,
    published: LearningArtifactPublishRequestV1,
    directory: tempfile::TempDir,
}

impl Fixture {
    fn new() -> Self {
        Self::with_floor(/*required*/ true)
    }

    fn with_floor(required: bool) -> Self {
        let directory = artifact_test_dir();
        let config = configuration(&directory);
        let mut service = if required {
            LearningArtifactOwnerService::open_with_durable_withdrawals(config.clone())
        } else {
            LearningArtifactOwnerService::open(config.clone())
        }
        .fixture("open actual owner with selected original floor policy");
        let predecessor = service.registry().snapshot().head_digest;
        let admission = admit_manifest_at_withdrawal_head_v3(
            service.withdrawal_registry(),
            service.withdrawal_registry().head_digest(),
            manifest(),
            /*now*/ 20,
        )
        .fixture("original manifest admission");
        let mut staged = service.registry().clone();
        let transaction = ArtifactPublicationTransactionV1::begin(
            id("operation"),
            admission,
            service.withdrawal_registry(),
            &staged,
            predecessor,
            /*now*/ 20,
        )
        .fixture("original publication intent");
        service
            .host
            .stage_compatibility_registration(&transaction, &mut staged, /*now*/ 20)
            .fixture("preview original signed head");
        let published = publish_request(
            &key(),
            service.withdrawal_registry(),
            predecessor,
            staged.snapshot().head_digest,
        );
        service
            .publish(published.clone())
            .fixture("actual publication");
        Self {
            directory,
            service,
            config,
            published,
        }
    }

    fn reader(&self) -> LearningArtifactReadViewV1 {
        LearningArtifactReadViewV1::open_original(
            self.directory.path().to_owned(),
            fs::metadata(self.directory.path())
                .fixture("owner directory")
                .uid(),
            self.config.trust.clone(),
            self.published.signed_current_head.clone(),
            /*now*/ 21,
        )
        .fixture("independent actual CURRENT reader")
        .with_original_withdrawal_floor(
            self.config.storage_binding,
            self.service.withdrawal_registry().clone(),
        )
        .fixture("independently retained complete frontier")
    }
}

#[test]
fn enabling_the_modern_floor_requires_the_authenticated_complete_frontier() {
    let mut fixture = Fixture::with_floor(/*required*/ false);
    let next = extension(fixture.service.withdrawal_registry());
    fixture
        .service
        .install_withdrawal_frontier(next.clone())
        .fixture("actual compatibility owner publishes complete extension");
    let complete = fs::read(fixture.directory.path().join("withdrawal.CURRENT"))
        .fixture("complete compatibility records");
    let Fixture {
        directory,
        service,
        config,
        published,
    } = fixture;
    drop(service);

    assert!(matches!(
        LearningArtifactOwnerService::open_with_durable_withdrawals(config.clone()),
        Err(LearningArtifactOwnerServiceError::WithdrawalFrontierConflict)
    ));
    assert!(!directory.path().join("writer/withdrawal-floor-v1").exists());
    assert_eq!(
        fs::read(directory.path().join("withdrawal.CURRENT")).fixture("retained records unchanged"),
        complete
    );
    let mut exact = config;
    exact.withdrawal_registry = next.clone();
    exact.required_current_head = Some(published.signed_current_head);
    exact.now = 21;
    let reopened = LearningArtifactOwnerService::open_with_durable_withdrawals(exact)
        .fixture("authenticated full input enables modern floor");
    assert!(reopened.withdrawal_frontier_is_durable());
    assert_eq!(reopened.withdrawal_registry().snapshot(), next.snapshot());
    assert!(!directory.path().join("withdrawal.pending").exists());
}

fn extension(before: &DatasetWithdrawalRegistry) -> DatasetWithdrawalRegistry {
    let mut next = before.clone();
    next.append(DatasetWithdrawalNoticeV1 {
        notice_id: id("coherence-withdrawal"),
        dataset_digest: digest("dataset"),
        source_tombstone_digest: digest("tombstone"),
        authority_id: id("dataset-authority"),
        credential_chain_digest: digest("withdrawal-credential"),
        signing_key_digest: digest("withdrawal-key"),
        authority_epoch: 1,
        issued_at: 21,
    })
    .fixture("authenticated fixture extension");
    next
}

#[test]
fn complete_frontier_cannot_bypass_the_existing_durable_floor_on_reopen() {
    let mut fixture = Fixture::new();
    let before = fs::read(fixture.directory.path().join("withdrawal.CURRENT"))
        .fixture("original complete frontier");
    let next = extension(fixture.service.withdrawal_registry());
    fixture
        .service
        .install_withdrawal_frontier(next.clone())
        .fixture("commit both original and modern frontiers");
    assert!(fixture.service.withdrawal_frontier_is_durable());
    assert_eq!(
        fixture
            .reader()
            .read_original_withdrawals()
            .fixture("actual complete frontier")
            .snapshot(),
        next.snapshot()
    );
    let complete = fs::read(fixture.directory.path().join("withdrawal.CURRENT"))
        .fixture("committed complete frontier");
    let floor_path = fixture
        .directory
        .path()
        .join("writer/withdrawal-floor-v1/0001.v1");
    let floor = fs::read(&floor_path).fixture("committed independent floor");
    let Fixture {
        directory,
        service,
        config,
        published,
    } = fixture;
    drop(service);

    // Even rolling back the complete-record file cannot authorize a lower
    // configured frontier: the existing modern prefix is checked first.
    fs::write(directory.path().join("withdrawal.CURRENT"), &before)
        .fixture("controlled complete-record rollback");
    assert!(matches!(
        LearningArtifactOwnerService::open(config.clone()),
        Err(LearningArtifactOwnerServiceError::ControlIo(_))
    ));
    assert_eq!(
        fs::read(directory.path().join("withdrawal.CURRENT")).fixture("no repair from stale input"),
        before
    );
    assert_eq!(
        fs::read(&floor_path).fixture("modern floor unchanged"),
        floor
    );
    assert!(!directory.path().join("withdrawal.pending").exists());

    let mut exact = config;
    exact.withdrawal_registry = next.clone();
    exact.required_current_head = Some(published.signed_current_head);
    exact.now = 21;
    let reopened = LearningArtifactOwnerService::open(exact)
        .fixture("authenticated exact frontier recovers complete records");
    assert!(reopened.withdrawal_frontier_is_durable());
    assert_eq!(reopened.withdrawal_registry().snapshot(), next.snapshot());
    assert_eq!(
        fs::read(directory.path().join("withdrawal.CURRENT")).fixture("same complete encoding"),
        complete
    );
    assert_eq!(
        fs::read(floor_path).fixture("same modern floor bytes"),
        floor
    );
}

#[test]
fn failed_floor_write_fences_original_readers_until_the_same_frontier_is_retried() {
    let mut fixture = Fixture::new();
    let reader = fixture.reader();
    let view = fixture
        .service
        .current_registry_view(/*now*/ 21)
        .fixture("current view before the controlled floor failure");
    let before = fs::read(fixture.directory.path().join("withdrawal.CURRENT"))
        .fixture("original complete frontier");
    let next = extension(fixture.service.withdrawal_registry());
    let orphan = fixture
        .directory
        .path()
        .join("writer/withdrawal-floor-v1/0001.v1");
    fs::write(&orphan, b"").fixture("actual incomplete modern floor record");

    assert!(matches!(
        fixture.service.install_withdrawal_frontier(next.clone()),
        Err(LearningArtifactOwnerServiceError::ControlIo(_))
    ));
    assert_eq!(
        fixture.service.withdrawal_registry().snapshot(),
        next.snapshot()
    );
    assert!(!fixture.service.withdrawal_frontier_is_durable());
    assert!(!fixture.service.status(/*now*/ 21).ready);
    assert!(
        fixture
            .directory
            .path()
            .join("withdrawal.pending")
            .is_file()
    );
    assert_eq!(
        fs::read(fixture.directory.path().join("withdrawal.CURRENT"))
            .fixture("complete frontier has not advanced"),
        before
    );
    assert_eq!(
        fs::read(&orphan).fixture("incomplete floor is not overwritten"),
        b""
    );
    assert!(matches!(
        reader.read_original_withdrawals(),
        Err(ArtifactOwnerHostError::Indeterminate)
    ));
    assert!(matches!(
        fixture.service.current_registry_view(/*now*/ 21),
        Err(LearningArtifactOwnerServiceError::WithdrawalDurabilityUnknown)
    ));
    assert!(matches!(
        fixture
            .service
            .revalidate_current_registry_view(&view, /*now*/ 21),
        Err(LearningArtifactOwnerServiceError::WithdrawalDurabilityUnknown)
    ));
    assert!(matches!(
        fixture.service.publish(fixture.published.clone()),
        Err(LearningArtifactOwnerServiceError::WithdrawalDurabilityUnknown)
    ));

    // Only remove this deliberately injected obstruction. Production never
    // repairs a truncated floor; the same authenticated input is retried.
    fs::remove_file(&orphan).fixture("remove controlled obstruction");
    fixture
        .service
        .install_withdrawal_frontier(next.clone())
        .fixture("retry exactly the retained original target");
    assert!(fixture.service.withdrawal_frontier_is_durable());
    assert!(fixture.service.status(/*now*/ 21).ready);
    fixture
        .service
        .revalidate_current_registry_view(&view, /*now*/ 21)
        .fixture("same current view after the exact durable retry");
    assert!(!fixture.directory.path().join("withdrawal.pending").exists());
    assert!(!fixture.directory.path().join("withdrawal.next").exists());
    assert_eq!(
        fixture
            .reader()
            .read_original_withdrawals()
            .fixture("new reader sees synchronized target")
            .snapshot(),
        next.snapshot()
    );
    assert!(matches!(
        reader.read_original_withdrawals(),
        Err(ArtifactOwnerHostError::Indeterminate)
    ));
    assert!(
        !fs::read(orphan)
            .fixture("actual modern floor now complete")
            .is_empty()
    );
}

#[test]
fn independent_reader_checks_the_modern_floor_before_observing_an_extension() {
    let mut fixture = Fixture::new();
    let reader = fixture.reader();
    let path = fixture.directory.path().join("withdrawal.CURRENT");
    let before = fs::read(&path).fixture("original complete frontier");
    let next = extension(fixture.service.withdrawal_registry());
    fixture
        .service
        .install_withdrawal_frontier(next.clone())
        .fixture("publish complete records and independent floor");
    let complete = fs::read(&path).fixture("committed complete frontier");
    let floor_path = fixture
        .directory
        .path()
        .join("writer/withdrawal-floor-v1/0001.v1");
    let floor = fs::read(&floor_path).fixture("independent modern floor");
    fs::write(&path, &before).fixture("rollback before this reader observes the extension");
    assert!(matches!(
        reader.read_original_withdrawals(),
        Err(ArtifactOwnerHostError::CurrentHeadRollback)
    ));
    assert_eq!(fs::read(&path).fixture("no frontier repair"), before);
    assert_eq!(fs::read(&floor_path).fixture("no floor repair"), floor);
    fs::write(&path, &complete).fixture("restore only the controlled mutation");
    assert!(matches!(
        reader.read_original_withdrawals(),
        Err(ArtifactOwnerHostError::Indeterminate)
    ));
    assert_eq!(
        fixture
            .reader()
            .read_original_withdrawals()
            .fixture("fresh complete read")
            .snapshot(),
        next.snapshot()
    );
}

#[test]
fn independent_reader_checks_every_floor_record_with_read_only_file_access() {
    use std::os::unix::fs::PermissionsExt;

    let mut fixture = Fixture::new();
    let next = extension(fixture.service.withdrawal_registry());
    fixture
        .service
        .install_withdrawal_frontier(next.clone())
        .fixture("commit both floor records");
    let reader = fixture.reader();
    let floor = fixture.directory.path().join("writer/withdrawal-floor-v1");
    let paths = [floor.join("0000.v1"), floor.join("0001.v1")];
    let before: Vec<_> = paths
        .iter()
        .map(|path| fs::read(path).fixture("original floor bytes"))
        .collect();
    for path in &paths {
        fs::set_permissions(path, fs::Permissions::from_mode(/*mode*/ 0o400))
            .fixture("remove write access from the actual record");
    }
    assert_eq!(
        reader
            .read_original_withdrawals()
            .fixture("read without write access or resync")
            .snapshot(),
        next.snapshot()
    );
    assert_eq!(
        paths
            .iter()
            .map(|path| fs::read(path).fixture("unchanged floor bytes"))
            .collect::<Vec<_>>(),
        before
    );
    assert_eq!(
        paths
            .iter()
            .map(|path| fs::metadata(path)
                .fixture("floor mode")
                .permissions()
                .mode()
                & 0o777)
            .collect::<Vec<_>>(),
        vec![0o400, 0o400]
    );
    fs::set_permissions(&paths[0], fs::Permissions::from_mode(/*mode*/ 0o600))
        .fixture("permit only the controlled genesis mutation");
    let mut corrupted = before[0].clone();
    corrupted[0] ^= 1;
    fs::write(&paths[0], &corrupted).fixture("mutate the prefix rather than the final record");
    assert!(matches!(
        reader.read_original_withdrawals(),
        Err(ArtifactOwnerHostError::CurrentHeadRollback)
    ));
    assert_eq!(
        fs::read(&paths[0]).fixture("corruption is not repaired"),
        corrupted
    );
    assert_eq!(
        fs::read(&paths[1]).fixture("last record is not changed"),
        before[1]
    );
}

#[test]
fn independent_reader_adopts_an_enabled_floor_but_never_downgrades_after_removal() {
    for replace in [false, true] {
        let fixture = Fixture::with_floor(/*required*/ false);
        let reader = fixture.reader();
        let path = fixture.directory.path().join("writer/withdrawal-floor-v1");
        assert!(!path.exists());
        let compatibility = reader
            .read_original_withdrawals()
            .fixture("existing compatibility profile");
        let Fixture {
            directory,
            service,
            config,
            published: _,
        } = fixture;
        drop(service);
        let service = LearningArtifactOwnerService::open_with_durable_withdrawals(config)
            .fixture("the same authenticated frontier enables a floor");
        assert!(service.withdrawal_frontier_is_durable());
        assert_eq!(
            reader
                .read_original_withdrawals()
                .fixture("validate the newly enabled floor")
                .snapshot(),
            compatibility.snapshot()
        );
        let original = fs::read(path.join("0000.v1")).fixture("original modern genesis");
        let retained = directory.path().join("retained-modern-floor");
        fs::rename(&path, &retained).fixture("remove the floor while retaining all bytes");
        if replace {
            fs::create_dir(&path).fixture("create a distinct replacement floor directory");
            fs::copy(retained.join("0000.v1"), path.join("0000.v1"))
                .fixture("copy the exact complete original record");
        }
        assert!(matches!(
            reader.read_original_withdrawals(),
            Err(ArtifactOwnerHostError::PathBoundary)
        ));
        assert_eq!(path.exists(), replace);
        assert_eq!(
            fs::read(retained.join("0000.v1")).fixture("retained floor bytes"),
            original
        );
        if replace {
            assert_eq!(
                fs::read(path.join("0000.v1")).fixture("replacement is not rewritten"),
                original
            );
        }
        assert!(matches!(
            reader.read_original_withdrawals(),
            Err(ArtifactOwnerHostError::Indeterminate)
        ));
    }
}

#[test]
fn independent_reader_refuses_replacement_of_the_original_writer_directory() {
    let fixture = Fixture::new();
    let reader = fixture.reader();
    let writer = fixture.directory.path().join("writer");
    let retained = fixture.directory.path().join("retained-original-writer");
    let before = fs::read(writer.join("withdrawal-floor-v1/0000.v1")).fixture("original floor");
    fs::rename(&writer, &retained).fixture("retain the original directory");
    fs::create_dir(&writer).fixture("create a distinct replacement directory");
    assert!(matches!(
        reader.read_original_registry(/*now*/ 21),
        Err(ArtifactOwnerHostError::PathBoundary)
    ));
    assert!(matches!(
        reader.read_original_withdrawals(),
        Err(ArtifactOwnerHostError::Indeterminate)
    ));
    assert_eq!(
        fs::read(retained.join("withdrawal-floor-v1/0000.v1")).fixture("original bytes retained"),
        before
    );
    assert_eq!(
        fs::read_dir(&writer)
            .fixture("replacement untouched")
            .count(),
        0
    );
}

#[test]
fn independent_reader_refuses_missing_extra_and_oversized_floor_records_without_repair() {
    #[derive(Clone, Copy, Eq, PartialEq)]
    enum Damage {
        Missing,
        Extra,
        Oversized,
    }
    for damage in [Damage::Missing, Damage::Extra, Damage::Oversized] {
        let mut fixture = Fixture::new();
        let next = extension(fixture.service.withdrawal_registry());
        fixture
            .service
            .install_withdrawal_frontier(next)
            .fixture("commit a complete two-record floor");
        let reader = fixture.reader();
        let floor = fixture.directory.path().join("writer/withdrawal-floor-v1");
        let genesis = floor.join("0000.v1");
        let last = floor.join("0001.v1");
        let retained = fs::read(&last).fixture("retain the complete last record");
        match damage {
            Damage::Missing => fs::remove_file(&genesis).fixture("remove only the original prefix"),
            Damage::Extra => fs::write(floor.join("unknown-entry"), b"unexpected")
                .fixture("add an unknown entry"),
            Damage::Oversized => fs::write(&genesis, vec![b'x'; 4097])
                .fixture("exceed the original modern record bound"),
        }
        let result = reader.read_original_withdrawals();
        if damage == Damage::Oversized {
            assert!(matches!(result, Err(ArtifactOwnerHostError::Capacity)));
            assert_eq!(
                fs::read(&genesis).fixture("oversized bytes are not truncated"),
                vec![b'x'; 4097]
            );
        } else {
            assert!(matches!(
                result,
                Err(ArtifactOwnerHostError::CurrentHeadRollback)
            ));
            if damage == Damage::Missing {
                assert!(!genesis.exists());
            } else {
                assert_eq!(
                    fs::read(floor.join("unknown-entry")).fixture("unknown entry retained"),
                    b"unexpected"
                );
            }
        }
        assert_eq!(
            fs::read(&last).fixture("complete later record is unchanged"),
            retained
        );
        assert!(matches!(
            reader.read_original_withdrawals(),
            Err(ArtifactOwnerHostError::Indeterminate)
        ));
    }
}

#[test]
fn live_writer_checks_every_enabled_floor_record_before_read_or_publication() {
    for damage in [
        "missing-record",
        "extra-record",
        "changed-record",
        "missing-directory",
    ] {
        let mut fixture = Fixture::new();
        let next = extension(fixture.service.withdrawal_registry());
        fixture
            .service
            .install_withdrawal_frontier(next)
            .fixture("commit both actual complete frontiers");
        let view = fixture
            .service
            .current_registry_view(/*now*/ 21)
            .fixture("current view before physical damage");
        let complete_path = fixture.directory.path().join("withdrawal.CURRENT");
        let complete = fs::read(&complete_path).fixture("original complete frontier");
        let floor = fixture.directory.path().join("writer/withdrawal-floor-v1");
        let last = fs::read(floor.join("0001.v1")).fixture("complete final floor record");
        let retained = fixture.directory.path().join("retained-floor");
        match damage {
            "missing-record" => {
                fs::remove_file(floor.join("0000.v1")).fixture("remove actual prefix")
            }
            "extra-record" => fs::write(floor.join("unknown"), b"unrecognized")
                .fixture("add an actual foreign floor entry"),
            "changed-record" => {
                fs::write(floor.join("0000.v1"), b"changed").fixture("damage actual prefix bytes")
            }
            "missing-directory" => fs::rename(&floor, &retained)
                .fixture("retain all floor bytes under another directory name"),
            _ => unreachable!("listed physical damage"),
        }
        let read = fixture.service.current_registry_view(/*now*/ 21);
        let revalidate = fixture
            .service
            .revalidate_current_registry_view(&view, /*now*/ 21);
        let mut request = fixture.published.clone();
        request.operation_id = id("blocked-by-physical-withdrawal-floor");
        let publish = fixture.service.publish(request);
        let receipt = fixture
            .service
            .read_original_publication(&fixture.published.operation_id);
        let context = OriginalArtifactPublicationContextV1 {
            operation_id: id("original-preparation-blocked-by-physical-floor"),
            admission: fixture.published.admission.clone(),
            expected_registry_predecessor_head: fixture.service.registry().snapshot().head_digest,
        };
        let prepare = fixture
            .service
            .prepare_original_registry(context.clone(), &fixture.published.payload);
        let readback = fixture.service.read_original_registry_durable(&context);
        if damage == "missing-directory" {
            assert!(matches!(
                read,
                Err(LearningArtifactOwnerServiceError::Host(
                    ArtifactOwnerHostError::Io(std::io::ErrorKind::NotFound)
                ))
            ));
            assert!(matches!(
                revalidate,
                Err(LearningArtifactOwnerServiceError::Host(
                    ArtifactOwnerHostError::Io(std::io::ErrorKind::NotFound)
                ))
            ));
            assert!(matches!(
                publish,
                Err(LearningArtifactOwnerServiceError::Host(
                    ArtifactOwnerHostError::Io(std::io::ErrorKind::NotFound)
                ))
            ));
            assert!(matches!(
                receipt,
                Err(LearningArtifactOwnerServiceError::Host(
                    ArtifactOwnerHostError::Io(std::io::ErrorKind::NotFound)
                ))
            ));
            assert!(matches!(
                prepare,
                Err(OriginalArtifactPreparationErrorV1::Owner(
                    ArtifactOwnerHostError::Io(std::io::ErrorKind::NotFound)
                ))
            ));
            assert!(matches!(
                readback,
                Err(OriginalArtifactPreparationErrorV1::Owner(
                    ArtifactOwnerHostError::Io(std::io::ErrorKind::NotFound)
                ))
            ));
            assert!(!floor.exists());
            assert_eq!(
                fs::read(retained.join("0001.v1")).fixture("retained floor"),
                last
            );
        } else {
            assert!(matches!(
                read,
                Err(LearningArtifactOwnerServiceError::Host(
                    ArtifactOwnerHostError::CurrentHeadRollback
                ))
            ));
            assert!(matches!(
                revalidate,
                Err(LearningArtifactOwnerServiceError::Host(
                    ArtifactOwnerHostError::CurrentHeadRollback
                ))
            ));
            assert!(matches!(
                publish,
                Err(LearningArtifactOwnerServiceError::Host(
                    ArtifactOwnerHostError::CurrentHeadRollback
                ))
            ));
            assert!(matches!(
                receipt,
                Err(LearningArtifactOwnerServiceError::Host(
                    ArtifactOwnerHostError::CurrentHeadRollback
                ))
            ));
            assert!(matches!(
                prepare,
                Err(OriginalArtifactPreparationErrorV1::Owner(
                    ArtifactOwnerHostError::CurrentHeadRollback
                ))
            ));
            assert!(matches!(
                readback,
                Err(OriginalArtifactPreparationErrorV1::Owner(
                    ArtifactOwnerHostError::CurrentHeadRollback
                ))
            ));
            assert_eq!(
                fs::read(floor.join("0001.v1")).fixture("last record unchanged"),
                last
            );
            match damage {
                "missing-record" => assert!(!floor.join("0000.v1").exists()),
                "extra-record" => assert_eq!(
                    fs::read(floor.join("unknown")).fixture("unknown entry not deleted"),
                    b"unrecognized"
                ),
                "changed-record" => assert_eq!(
                    fs::read(floor.join("0000.v1")).fixture("damaged prefix not repaired"),
                    b"changed"
                ),
                _ => unreachable!("present floor cases"),
            }
        }
        assert_eq!(
            fs::read(&complete_path).fixture("complete frontier not rewritten"),
            complete
        );
        assert!(!fixture.directory.path().join("withdrawal.pending").exists());
        assert!(!fixture.directory.path().join("withdrawal.next").exists());
        assert!(fixture.service.recovery_required().is_none());
    }
}
