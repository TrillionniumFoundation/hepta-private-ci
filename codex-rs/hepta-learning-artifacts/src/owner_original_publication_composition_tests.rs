//! Real owner, checkpoint and file regressions for composed publication paths.

use std::cell::Cell;
use std::collections::BTreeMap;
use std::fs;
use std::path::Path;
use std::path::PathBuf;

use pretty_assertions::assert_eq;

use super::super::tests as fixture;
use super::OriginalArtifactPreparationErrorV1;
use super::tests::configuration;
use super::tests::context;
use super::tests::signed;
#[cfg(unix)]
use crate::ArtifactOwnerHostError;
use crate::ArtifactPublicationPhaseV1;
use crate::LearningArtifactOwnerService;
#[cfg(unix)]
use crate::LearningArtifactOwnerServiceError;
#[cfg(unix)]
use crate::LearningArtifactPublishRequestV1;
use crate::test_support::FixtureValue;

fn owned_files(service: &LearningArtifactOwnerService, root: &Path) -> BTreeMap<PathBuf, Vec<u8>> {
    fn visit(
        service: &LearningArtifactOwnerService,
        root: &Path,
        directory: &Path,
        files: &mut BTreeMap<PathBuf, Vec<u8>>,
    ) {
        for entry in fs::read_dir(directory).fixture("owned directory") {
            let path = entry.fixture("owned entry").path();
            if path.is_dir() {
                visit(service, root, &path, files);
            } else {
                files.insert(
                    path.strip_prefix(root)
                        .fixture("owned relative path")
                        .to_owned(),
                    service
                        .read_owned_store_file_for_test(&path)
                        .fixture("read exact bytes through the held fence when needed"),
                );
            }
        }
    }

    let mut files = BTreeMap::new();
    visit(service, root, root, &mut files);
    files
}

#[test]
fn original_continuation_refuses_another_live_owner_with_identical_context() {
    let directory_a = fixture::TestDir::new();
    let directory_b = fixture::TestDir::new();
    let mut owner_a =
        LearningArtifactOwnerService::open(configuration(&directory_a)).fixture("owner A");
    let mut owner_b =
        LearningArtifactOwnerService::open(configuration(&directory_b)).fixture("owner B");
    let context_a = context(&owner_a);
    let context_b = context(&owner_b);
    assert_eq!(context_a, context_b);
    let prepared_a = owner_a
        .prepare_original_registry_with_clock(context_a.clone(), b"payload", &|| Ok(20))
        .fixture("original continuation A");
    let prepared_b = owner_b
        .prepare_original_registry_with_clock(context_b.clone(), b"payload", &|| Ok(20))
        .fixture("original continuation B");
    assert_eq!(
        prepared_a.registry_durable().checkpoint(),
        prepared_b.registry_durable().checkpoint()
    );
    let head_a = signed(prepared_a.registry_durable());
    let head_b = signed(prepared_b.registry_durable());
    assert_eq!(head_a, head_b);
    let before_a = owned_files(&owner_a, &directory_a.0);
    let before_b = owned_files(&owner_b, &directory_b.0);
    let calls = Cell::new(0);
    assert!(matches!(
        owner_b.finish_original_registry_with_clock(prepared_a, head_a, &|| {
            calls.set(calls.get() + 1);
            Ok(30)
        }),
        Err(OriginalArtifactPreparationErrorV1::ReadbackRequired)
    ));
    assert_eq!(calls.get(), 0);
    assert_eq!(owner_b.recovery_required(), Some(&context_b.operation_id));
    assert_eq!(owned_files(&owner_b, &directory_b.0), before_b);
    assert_eq!(owned_files(&owner_a, &directory_a.0), before_a);
    assert!(!owner_b.status(30).ready);
    let receipt = owner_b
        .finish_original_registry_with_clock(prepared_b, head_b, &|| Ok(30))
        .fixture("only B's own continuation can finish B");
    assert!(!receipt.authority.grants_any());
    assert!(owner_b.recovery_required().is_none());
    assert_eq!(owner_a.recovery_required(), Some(&context_a.operation_id));
    assert_eq!(owned_files(&owner_a, &directory_a.0), before_a);
}

#[test]
fn original_publication_clocks_keep_every_observed_monotonic_floor() {
    let directory = fixture::TestDir::new();
    let mut owner =
        LearningArtifactOwnerService::open(configuration(&directory)).fixture("prepare owner");
    let original = context(&owner);
    let before = owned_files(&owner, &directory.0);
    let readings = [20, 25, 24];
    let calls = Cell::new(0);
    let clock = || {
        let index = calls.get();
        calls.set(index + 1);
        Ok(*readings.get(index).fixture("prepare clock sample"))
    };
    assert!(matches!(
        owner.prepare_original_registry_with_clock(original.clone(), b"payload", &clock),
        Err(OriginalArtifactPreparationErrorV1::Clock)
    ));
    assert_eq!(calls.get(), 3);
    assert_eq!(owner.last_now, 25);
    assert_eq!(owner.recovery_required(), Some(&original.operation_id));
    assert!(!owner.status(25).ready);
    assert_eq!(owned_files(&owner, &directory.0), before);
    assert!(matches!(
        owner.prepare_original_registry_with_clock(original, b"payload", &|| Ok(26)),
        Err(OriginalArtifactPreparationErrorV1::ReadbackRequired)
    ));
    assert_eq!(owned_files(&owner, &directory.0), before);

    let directory = fixture::TestDir::new();
    let mut owner =
        LearningArtifactOwnerService::open(configuration(&directory)).fixture("finish owner");
    let original = context(&owner);
    let prepared = owner
        .prepare_original_registry_with_clock(original.clone(), b"payload", &|| Ok(20))
        .fixture("fresh original continuation");
    let head = signed(prepared.registry_durable());
    let before = owned_files(&owner, &directory.0);
    let readings = [30, 31, 30];
    let calls = Cell::new(0);
    let clock = || {
        let index = calls.get();
        calls.set(index + 1);
        Ok(*readings.get(index).fixture("finish clock sample"))
    };
    assert!(matches!(
        owner.finish_original_registry_with_clock(prepared, head, &clock),
        Err(OriginalArtifactPreparationErrorV1::Clock)
    ));
    assert_eq!(calls.get(), 3);
    assert_eq!(owner.last_now, 31);
    assert_eq!(owner.recovery_required(), Some(&original.operation_id));
    assert!(!owner.status(31).ready);
    assert_eq!(owned_files(&owner, &directory.0), before);
    let retained = owner
        .read_original_registry_durable_with_clock(&original, &|| Ok(32))
        .fixture("readback is still evidence after the continuation was consumed");
    assert_eq!(
        retained.checkpoint().phase,
        ArtifactPublicationPhaseV1::RegistryDurable
    );
    assert!(retained.current_head().is_none());
    assert_eq!(owned_files(&owner, &directory.0), before);
}

#[cfg(unix)]
#[test]
fn drained_recovery_requires_the_durable_stop_and_exact_retained_operation() {
    let directory = fixture::TestDir::new();
    let mut owner =
        LearningArtifactOwnerService::open(configuration(&directory)).fixture("legacy owner");
    let request = fixture::publish_request(&owner);
    let manifest = &request.admission.validated_manifest.manifest;
    let obstruction = directory.0.join("payloads").join(format!(
        "{}-{}.bin",
        manifest.artifact_id, manifest.bytes_digest
    ));
    fs::create_dir(&obstruction).fixture("interrupt only this real payload write");
    assert!(owner.publish(request.clone()).is_err());
    fs::remove_dir(&obstruction).fixture("remove this fixture's interruption");
    assert_eq!(owner.recovery_required(), Some(&request.operation_id));
    let pending = owner
        .host
        .recover_publication(&request.operation_id)
        .fixture("read actual pending checkpoint")
        .fixture("retained operation");
    assert_eq!(
        pending.checkpoint.phase,
        ArtifactPublicationPhaseV1::Prepared
    );
    let before = owned_files(&owner, &directory.0);
    assert!(matches!(
        owner.resume_drained_publication(request.clone()),
        Err(LearningArtifactOwnerServiceError::ShuttingDown)
    ));
    assert_eq!(owned_files(&owner, &directory.0), before);
    owner.begin_shutdown();
    assert!(!owner.durable_drain_requested());
    assert!(matches!(
        owner.resume_drained_publication(request.clone()),
        Err(LearningArtifactOwnerServiceError::ShuttingDown)
    ));
    assert_eq!(owned_files(&owner, &directory.0), before);

    owner
        .begin_drain_durable()
        .fixture("persist the original stop");
    assert!(owner.durable_drain_requested());
    assert!(!owner.is_drained());
    let stopped = owned_files(&owner, &directory.0);
    let mut unrelated = request.clone();
    unrelated.operation_id = fixture::id("not-the-retained-operation");
    assert!(matches!(
        owner.resume_drained_publication(unrelated),
        Err(LearningArtifactOwnerServiceError::ShuttingDown)
    ));
    assert!(matches!(
        owner.publish(request.clone()),
        Err(LearningArtifactOwnerServiceError::ShuttingDown)
    ));
    assert_eq!(owned_files(&owner, &directory.0), stopped);
    assert_eq!(owner.recovery_required(), Some(&request.operation_id));
    let receipt = owner
        .resume_drained_publication(request.clone())
        .fixture("explicitly resume only the retained legacy publication");
    assert!(!receipt.authority.grants_any());
    assert!(owner.recovery_required().is_none());
    assert!(owner.is_drained());
    assert!(!owner.status(request.now).ready);
    assert_eq!(
        owner
            .acknowledged_publication_receipt(&request)
            .fixture("read the terminal receipt without reopening admission"),
        Some(receipt)
    );
}

#[cfg(unix)]
#[test]
fn durable_drain_cannot_recreate_a_lost_original_split_continuation() {
    let directory = fixture::TestDir::new();
    let mut config = configuration(&directory);
    let mut owner = LearningArtifactOwnerService::open(config.clone()).fixture("original owner");
    let original = context(&owner);
    let prepared = owner
        .prepare_original_registry_with_clock(original.clone(), b"payload", &|| Ok(20))
        .fixture("prepare only to original RegistryDurable");
    let request = LearningArtifactPublishRequestV1 {
        operation_id: original.operation_id.clone(),
        admission: original.admission.clone(),
        payload: b"payload".to_vec(),
        signed_current_head: signed(prepared.registry_durable()),
        expected_registry_predecessor_head: original.expected_registry_predecessor_head,
        now: 21,
    };
    owner
        .begin_drain_durable()
        .fixture("durably stop new admission");
    let before = owned_files(&owner, &directory.0);
    drop(prepared);
    drop(owner);

    config.now = 21;
    let mut reopened =
        LearningArtifactOwnerService::open(config).fixture("cold original owner under the stop");
    assert!(reopened.durable_drain_requested());
    assert!(!reopened.is_drained());
    assert_eq!(reopened.recovery_required(), Some(&original.operation_id));
    assert_eq!(owned_files(&reopened, &directory.0), before);
    assert!(matches!(
        reopened.publish(request.clone()),
        Err(LearningArtifactOwnerServiceError::ShuttingDown)
    ));
    assert!(matches!(
        reopened.resume_drained_publication(request),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::IdentityConflict
        ))
    ));
    assert_eq!(owned_files(&reopened, &directory.0), before);
    assert_eq!(reopened.recovery_required(), Some(&original.operation_id));
    let observed = reopened
        .read_original_registry_durable_with_clock(&original, &|| Ok(22))
        .fixture("cold readback remains evidence without a write continuation");
    assert_eq!(
        observed.checkpoint().phase,
        ArtifactPublicationPhaseV1::RegistryDurable
    );
    assert!(observed.current_head().is_none());
    assert!(matches!(
        reopened.prepare_original_registry_with_clock(original, b"payload", &|| Ok(22)),
        Err(OriginalArtifactPreparationErrorV1::ShuttingDown)
    ));
    assert!(!reopened.is_drained());
    assert_eq!(owned_files(&reopened, &directory.0), before);
}
