//! V2 retains its complete parent set; the V1 owner refuses an unrepresentable DAG.

use super::*;
use crate::ArtifactEvent;
use crate::ArtifactManifest;
use crate::ArtifactState;
use crate::LiveArtifactDatasetErrorV1;
use crate::StateChange;
use crate::ValidatedArtifactManifestV2;
use crate::manifest_provenance;
use crate::test_support::FixtureError;
use pretty_assertions::assert_eq;
use std::collections::BTreeMap;
use std::path::Path;
use std::path::PathBuf;

// Test-only reproduction of the former lossy projection. Requests signed over
// this index must be rejected by the real owner when two or more parents exist.
fn historical_projection(value: &ValidatedArtifactManifestV2) -> ArtifactManifest {
    let rich = &value.manifest;
    ArtifactManifest {
        artifact_id: rich.artifact_id.clone(),
        kind: rich.kind,
        generation: rich.generation,
        predecessor_id: if rich.predecessor_ids.len() == 1 {
            rich.predecessor_ids.first().cloned()
        } else {
            None
        },
        content_digest: rich.bytes_digest,
        objective_digest: rich.objective_class_digest,
        support_digest: value.manifest_digest,
        producer_id: rich.producer_id.clone(),
        compatibility_digest: rich.compatibility_digest,
        encoded_size_bytes: rich.encoded_size_bytes,
    }
}

fn request_for(
    service: &LearningArtifactOwnerService,
    value: LearningArtifactManifestV2,
) -> LearningArtifactPublishRequestV1 {
    let operation_id = id(&format!("publish-{}", value.artifact_id));
    let predecessor = service.registry().snapshot().head_digest;
    let admission = admit_manifest_at_withdrawal_head_v3(
        service.withdrawal_registry(),
        service.withdrawal_registry().head_digest(),
        value,
        /*now*/ 20,
    )
    .fixture("rich admission");
    let preview = ArtifactPublicationTransactionV1::begin(
        operation_id.clone(),
        admission.clone(),
        service.withdrawal_registry(),
        service.registry(),
        predecessor,
        /*now*/ 20,
    )
    .fixture("pure preview");
    let mut staged = service.registry().clone();
    staged
        .append(ArtifactEvent::Register {
            event_id: id(&format!(
                "artifact-publication:{}",
                preview.intent().intent_digest
            )),
            manifest: historical_projection(&admission.validated_manifest),
        })
        .fixture("historical index fixture");
    let mut signed = SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: service
            .withdrawal_registry()
            .scope_digest()
            .fixture("scope"),
        binding: digest("binding"),
        witness: RegistryHeadWitnessV1 {
            registry_id: id("learning-artifacts"),
            generation: Generation::new(service.registry().records().len() as u64 + 1)
                .fixture("head generation"),
            head_digest: staged.snapshot().head_digest,
            predecessor_head_digest: predecessor,
            authority_epoch: 1,
            signer_id: id("owner-authority"),
            signing_key_digest: Digest32::of_bytes(&key().verifying_key().to_bytes()),
            issued_at: 20,
            expires_at: 1_000,
        },
        signature: [0; 64],
    };
    signed.signature = key().sign(&signed.signing_bytes()).to_bytes();
    LearningArtifactPublishRequestV1 {
        operation_id,
        admission,
        payload: b"payload".to_vec(),
        signed_current_head: signed,
        expected_registry_predecessor_head: predecessor,
        now: 20,
    }
}

fn durable_snapshot(root: &Path) -> BTreeMap<PathBuf, Option<Vec<u8>>> {
    let mut pending = vec![root.to_owned()];
    let mut result = BTreeMap::new();
    while let Some(directory) = pending.pop() {
        for entry in fs::read_dir(directory).fixture("owner directory") {
            let entry = entry.fixture("owner entry");
            let path = entry.path();
            let kind = entry.file_type().fixture("owner entry type");
            assert!(!kind.is_symlink());
            let relative = path
                .strip_prefix(root)
                .fixture("owner-relative path")
                .to_owned();
            if kind.is_dir() {
                result.insert(relative, None);
                pending.push(path);
            } else {
                result.insert(relative, Some(fs::read(path).fixture("owner bytes")));
            }
        }
    }
    result
}

#[test]
fn multi_parent_owner_rejection_is_atomic_and_does_not_poison_the_writer() {
    let directory = artifact_test_dir();
    let mut service =
        LearningArtifactOwnerService::open(configuration(&directory)).fixture("original owner");
    let original_request = request_for(&service, manifest());
    let original_ack = service
        .publish(original_request.clone())
        .fixture("original valid ACK");
    let registry_before = service.registry().snapshot();
    let files_before = durable_snapshot(directory.path());
    for count in [2, 3, crate::closure_v2::MAX_PREDECESSORS] {
        let mut value = manifest();
        value.artifact_id = id(&format!("multi-{count}"));
        value.predecessor_ids = (0..count)
            .map(|index| id(&format!("parent-{index:02}")))
            .collect();
        let request = request_for(&service, value);
        let result = service.publish(request.clone());
        assert!(
            matches!(result, Err(LearningArtifactOwnerServiceError::Host(_))),
            "a V1 registration must not silently lose parents: {result:?}"
        );
        assert_eq!(service.registry().snapshot(), registry_before);
        assert_eq!(durable_snapshot(directory.path()), files_before);
        assert_eq!(
            service
                .acknowledged_publication_receipt(&request)
                .fixture("rejected request has no ACK"),
            None
        );
        assert_eq!(
            service
                .acknowledged_publication_receipt(&original_request)
                .fixture("original ACK is unchanged"),
            Some(original_ack.clone())
        );
        assert!(service.recovery_required().is_none());
    }
    let mut next = manifest();
    next.artifact_id = id("after-refusal");
    let valid = request_for(&service, next);
    service.publish(valid).fixture("same owner remains usable");
    assert!(service.registry().is_eligible(&id("candidate")));
    assert!(service.registry().is_eligible(&id("after-refusal")));
}

#[test]
fn zero_and_one_parent_projections_preserve_the_complete_v1_manifest() {
    for parents in [vec![], vec![id("parent")]] {
        let mut value = manifest();
        value.predecessor_ids = parents;
        let checked = crate::validate_artifact_manifest_v2(value.clone(), /*now*/ 20)
            .fixture("valid rich manifest");
        assert_eq!(checked.manifest, value);
        assert_eq!(
            checked
                .compatibility_manifest()
                .fixture("lossless V1 projection"),
            historical_projection(&checked)
        );
    }
}

#[test]
fn rich_multi_parent_preimages_remain_complete_but_cannot_reenter_as_v1_roots() {
    for count in [2, 3, crate::closure_v2::MAX_PREDECESSORS] {
        let mut value = manifest();
        value.predecessor_ids = (0..count)
            .map(|index| id(&format!("parent-{index:02}")))
            .collect();
        value.rollback_predecessor = value.predecessor_ids.last().cloned();
        let checked = crate::validate_artifact_manifest_v2(value.clone(), /*now*/ 20)
            .fixture("rich multi-parent manifests remain valid");
        assert_eq!(checked.manifest, value);
        let mut expected = b"HEPTA-ARTIFACT-MANIFEST-PROVENANCE-V1\n".to_vec();
        expected.extend_from_slice(
            &crate::closure_v2::canonical_manifest_bytes(&value)
                .fixture("complete canonical preimage"),
        );
        let bytes = manifest_provenance::encode(&checked).fixture("retain complete preimage");
        assert_eq!(bytes, expected);
        assert!(matches!(
            checked.compatibility_manifest(),
            Err(ArtifactOwnerHostError::UnsupportedCompatibilityLineage)
        ));
        assert!(matches!(
            manifest_provenance::decode(&bytes, &historical_projection(&checked)),
            Err(ArtifactOwnerHostError::UnsupportedCompatibilityLineage)
        ));
        assert!(matches!(
            manifest_provenance::envelope_from_canonical_preimage(
                &crate::closure_v2::canonical_manifest_bytes(&value).fixture("preimage"),
                &historical_projection(&checked)
            ),
            Err(ArtifactOwnerHostError::UnsupportedCompatibilityLineage)
        ));
    }
}

#[test]
fn direct_owner_prepare_registration_and_payload_refuse_multi_parent_before_mutation() {
    let directory = artifact_test_dir();
    let service =
        LearningArtifactOwnerService::open(configuration(&directory)).fixture("original owner");
    let mut value = manifest();
    value.predecessor_ids = vec![id("parent-a"), id("parent-b")];
    let request = request_for(&service, value);
    let files_before = durable_snapshot(directory.path());
    let registry_before = service.registry().snapshot();
    assert!(matches!(
        service.host.begin_publication(
            request.operation_id.clone(),
            request.admission.clone(),
            service.withdrawal_registry(),
            service.registry(),
            request.expected_registry_predecessor_head,
            request.now,
        ),
        Err(ArtifactOwnerHostError::UnsupportedCompatibilityLineage)
    ));
    let mut preview = ArtifactPublicationTransactionV1::begin(
        request.operation_id.clone(),
        request.admission.clone(),
        service.withdrawal_registry(),
        service.registry(),
        request.expected_registry_predecessor_head,
        request.now,
    )
    .fixture("pure rich preview is not publication authority");
    let mut staged = service.registry().clone();
    assert!(matches!(
        service
            .host
            .stage_compatibility_registration(&preview, &mut staged, request.now),
        Err(ArtifactOwnerHostError::UnsupportedCompatibilityLineage)
    ));
    assert_eq!(staged.snapshot(), registry_before);
    staged
        .append(ArtifactEvent::Register {
            event_id: id(&format!(
                "artifact-publication:{}",
                preview.intent().intent_digest
            )),
            manifest: historical_projection(&request.admission.validated_manifest),
        })
        .fixture("old lossy index fixture");
    let phase_before = preview.snapshot();
    assert!(matches!(
        service
            .host
            .ensure_payload_durable(&mut preview, &staged, &request.payload, request.now),
        Err(ArtifactOwnerHostError::UnsupportedCompatibilityLineage)
    ));
    assert_eq!(preview.snapshot(), phase_before);
    assert_eq!(durable_snapshot(directory.path()), files_before);
    assert!(
        service
            .host
            .recover_publication(&preview.intent().operation_id)
            .fixture("no Prepared checkpoint")
            .is_none()
    );
}

#[test]
fn later_owner_phases_and_resume_refuse_legacy_multi_parent_payloads() {
    let directory = artifact_test_dir();
    let service =
        LearningArtifactOwnerService::open(configuration(&directory)).fixture("original owner");
    let mut value = manifest();
    value.predecessor_ids = vec![id("parent-a"), id("parent-b")];
    let request = request_for(&service, value);
    let mut preview = ArtifactPublicationTransactionV1::begin(
        request.operation_id.clone(),
        request.admission.clone(),
        service.withdrawal_registry(),
        service.registry(),
        request.expected_registry_predecessor_head,
        request.now,
    )
    .fixture("pure rich preview");
    let mut staged = service.registry().clone();
    staged
        .append(ArtifactEvent::Register {
            event_id: id(&format!(
                "artifact-publication:{}",
                preview.intent().intent_digest
            )),
            manifest: historical_projection(&request.admission.validated_manifest),
        })
        .fixture("old lossy index fixture");
    // Reproduce only the already-existing old payload. No candidate owner phase
    // is used to manufacture publication authority or a Prepared checkpoint.
    let rich = &request.admission.validated_manifest.manifest;
    let relative =
        PathBuf::from("payloads").join(format!("{}-{}.bin", rich.artifact_id, rich.bytes_digest));
    crate::write_candidate_payload_beneath(
        directory.path(),
        &relative,
        &staged,
        &rich.artifact_id,
        &request.payload,
    )
    .fixture("legacy private payload fixture");
    let files_before = durable_snapshot(directory.path());
    let phase_before = preview.snapshot();
    let results = [
        (
            "registry",
            service
                .host
                .ensure_registry_durable(
                    &mut preview,
                    &staged,
                    service.withdrawal_registry(),
                    digest("binding"),
                    request.now,
                )
                .map(|_| ()),
        ),
        (
            "witness",
            service
                .host
                .ensure_witness_durable(
                    &mut preview,
                    &request.signed_current_head,
                    service.withdrawal_registry(),
                    request.now,
                )
                .map(|_| ()),
        ),
        (
            "ack",
            service
                .host
                .acknowledge(&mut preview, service.withdrawal_registry(), request.now)
                .map(|_| ()),
        ),
        (
            "resume",
            service
                .host
                .resume_publication(preview.snapshot(), request.now)
                .map(|_| ()),
        ),
    ];
    for (name, result) in results {
        assert!(
            matches!(
                result,
                Err(ArtifactOwnerHostError::UnsupportedCompatibilityLineage)
            ),
            "{name}: {result:?}"
        );
    }
    assert_eq!(preview.snapshot(), phase_before);
    assert_eq!(durable_snapshot(directory.path()), files_before);
    assert!(
        service
            .host
            .recover_publication(&request.operation_id)
            .fixture("no phase checkpoint")
            .is_none()
    );
}

#[test]
fn real_owner_keeps_single_parent_ancestry_for_revocation() {
    let directory = artifact_test_dir();
    let mut service =
        LearningArtifactOwnerService::open(configuration(&directory)).fixture("original owner");
    let root_request = request_for(&service, manifest());
    service.publish(root_request).fixture("publish root");
    let mut child = manifest();
    child.artifact_id = id("child");
    child.generation = Generation::new(/*value*/ 2).fixture("child generation");
    child.predecessor_ids = vec![id("candidate")];
    child.rollback_predecessor = Some(id("candidate"));
    let child_request = request_for(&service, child);
    service
        .publish(child_request)
        .fixture("publish single-parent child");
    let mut registry = service.registry().clone();
    assert_eq!(
        registry
            .manifest(&id("child"))
            .fixture("child")
            .predecessor_id,
        Some(id("candidate"))
    );
    assert!(registry.is_eligible(&id("child")));
    registry
        .append(ArtifactEvent::Revoke(StateChange {
            event_id: id("revoke-root"),
            artifact_id: id("candidate"),
            evaluator_id: id("independent-evaluator"),
            reason_digest: digest("withdrawn-source"),
        }))
        .fixture("actual registry ancestor revocation");
    assert_eq!(
        registry.state(&id("candidate")),
        Some(ArtifactState::Revoked)
    );
    assert_eq!(registry.state(&id("child")), Some(ArtifactState::Candidate));
    assert!(!registry.is_eligible(&id("child")));
    assert_eq!(
        registry.eligible_candidates(ArtifactKind::Model, digest("objective")),
        Vec::<&ArtifactManifest>::new()
    );
}

#[test]
fn live_dataset_binding_refuses_the_same_unrepresentable_parent_set() {
    let directory = artifact_test_dir();
    let service =
        LearningArtifactOwnerService::open(configuration(&directory)).fixture("original owner");
    let mut value = manifest();
    value.predecessor_ids = vec![id("parent-a"), id("parent-b")];
    let files_before = durable_snapshot(directory.path());
    let error = service
        .bind_live_dataset_v1(value, digest("dataset"), || Ok(20))
        .fixture_error("a multi-parent binding must fail before current-view lookup");
    assert!(matches!(
        error,
        LiveArtifactDatasetErrorV1::Authority(
            ArtifactOwnerHostError::UnsupportedCompatibilityLineage
        )
    ));
    assert_eq!(durable_snapshot(directory.path()), files_before);
}
