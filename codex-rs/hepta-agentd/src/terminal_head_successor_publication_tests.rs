//! Real signed publication, owner reopen, pinned cohort loading and pure
//! composition. Calibration/protocol data stay explicitly synthetic fixtures.
use std::fs::File;
use std::path::Path;

use codex_hepta_learning_artifacts::*;
use codex_hepta_types::Generation;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::assert_eq;

use super::*;
use crate::terminal_head_publication::PreparedTerminalHeadPublicationV1;
use crate::terminal_head_update::test_support::owners::now_ms;

#[test]
fn published_prepared_borrow_composes_with_one_reopened_authenticated_cohort() {
    let mut fixture = SuccessorFixture::new();
    let root = fixture.base.root.path().join("published-materials");
    let mut required_head = None;
    let mut published = None;
    let mut last_owner = None;
    for index in 0..fixture.manifests.len() {
        let now = now_ms().expect("native clock");
        let value = full_manifest(&fixture, index);
        let mut config = configuration(&root, &value.producer_id, now);
        config.required_current_head = required_head.clone();
        let mut owner = LearningArtifactOwnerService::open(config).expect("original writer lease");
        let request = publication_request(&owner, value, fixture.payloads[index].clone(), now);
        fixture.manifests[index] = project(&request.admission.validated_manifest);
        required_head = Some(request.signed_current_head.clone());
        if index == 1 {
            published = Some(
                PreparedTerminalHeadPublicationV1::prepare(
                    fixture.prepared.clone(),
                    code_digest(),
                    request,
                )
                .expect("actual producer publication binding")
                .publish(&mut owner, &fixture.base.ledger, now)
                .expect("actual signed head publication"),
            );
        } else {
            owner
                .publish(request)
                .expect("actual signed material publication");
        }
        if index + 1 == fixture.manifests.len() {
            last_owner = Some(owner);
        }
        // Earlier owners are dropped before the next signed writer lease.
    }
    drop(last_owner);
    let now = now_ms().expect("clock after publication");
    let mut config = configuration(&root, &fixture.manifests[7].producer_id, now);
    config.required_current_head = required_head;
    let owner = LearningArtifactOwnerService::open(config).expect("cold artifact owner reopen");
    let view = owner
        .current_registry_view(now)
        .expect("authenticated current view");
    let snapshot = std::fs::read_dir(root.join("registries"))
        .expect("registries")
        .map(|entry| entry.expect("entry").path())
        .find(|path| {
            path.file_name()
                .expect("file name")
                .to_string_lossy()
                .starts_with(&format!("{}-", view.receipt().head_digest))
        })
        .expect("exact current registry file");
    let loaded: [LoadedPinnedCandidate; 8] = std::array::from_fn(|index| {
        let manifest = fixture.manifests[index].clone();
        assert_eq!(
            view.registry().manifest(&manifest.artifact_id),
            Some(&manifest)
        );
        let payload = root.join("payloads").join(format!(
            "{}-{}.bin",
            manifest.artifact_id, manifest.content_digest
        ));
        load_pinned_candidate(
            File::open(&snapshot).expect("current registry bytes"),
            File::open(payload).expect("published payload bytes"),
            PinnedCandidateSpec {
                registry_receipt: view.receipt(),
                manifest,
            },
        )
        .expect("same authenticated cohort actual load")
    });
    let published = published.expect("published head");
    let prepared = published.prepared_update();
    let now = now_ms().expect("clock after all file I/O");
    fixture
        .base
        .ledger
        .revalidate_dataset_snapshot(prepared.dataset(), now)
        .expect("current source owner");
    owner
        .revalidate_current_registry_view(&view, now)
        .expect("current artifact owner");
    assert!(
        !owner
            .withdrawal_registry()
            .is_withdrawn(prepared.candidate().dataset_digest)
    );
    let mut materials = fixture.materials(&loaded);
    materials.now_unix_millis = now;
    let composed =
        compose_terminal_head_successor_v1(prepared, fixture.context(&loaded), materials)
            .expect("published prepared composition");
    let now = now_ms().expect("clock after bounded composition");
    fixture
        .base
        .ledger
        .revalidate_dataset_snapshot(prepared.dataset(), now)
        .expect("source still current");
    owner
        .revalidate_current_registry_view(&view, now)
        .expect("cohort still current");
    assert_eq!(
        composed.bundle().components.heads,
        prepared.head().head_digest()
    );
    assert_eq!(
        decode_cell_compatibility_bundle_canonical_v1(composed.payload(), composed.digest())
            .expect("actual candidate bytes"),
        *composed.bundle()
    );
    assert_eq!(owner.registry().records().len(), 8);
    assert!(
        owner
            .registry()
            .manifest(&composed.bundle().artifact_id)
            .is_none()
    );
    assert_eq!(
        fixture.base.definition.runtime.generation,
        fixture.base.head.generation()
    );
}

fn code_digest() -> Digest32 {
    Digest32::of_bytes(include_bytes!("terminal_head_update.rs"))
}

fn full_manifest(f: &SuccessorFixture, index: usize) -> LearningArtifactManifestV2 {
    if index == 4 {
        return f.calibration.manifest.clone();
    }
    let m = &f.manifests[index];
    let p = &f.prepared;
    let is_head = index == 1;
    let lineage = if is_head {
        vec![
            p.head().head_digest(),
            p.head().encoder_digest(),
            p.original_definition_digest(),
            p.binding().base_bundle_digest,
            p.binding().source_frontier,
            p.binding().selected_artifact_digest,
            p.rows_digest(),
            p.source_profile_digest(),
            p.unit_profile_digest(),
            p.run_snapshot_digest(),
            p.candidate().trainable_mask_digest,
        ]
    } else {
        vec![p.original_definition_digest()]
    };
    LearningArtifactManifestV2 {
        artifact_id: m.artifact_id.clone(),
        kind: m.kind,
        generation: m.generation,
        provenance_mode: if is_head {
            ProvenanceModeV1::DatasetDerived
        } else {
            ProvenanceModeV1::DatasetIndependent
        },
        source_dataset_digests: if is_head {
            vec![p.candidate().dataset_digest]
        } else {
            vec![]
        },
        lineage_digests: lineage,
        predecessor_ids: vec![],
        rollback_predecessor: None,
        bytes_digest: m.content_digest,
        encoded_size_bytes: m.encoded_size_bytes,
        training_code_digest: if is_head {
            code_digest()
        } else {
            digest("explicit-synthetic-material-producer")
        },
        runtime_tuple_digest: p.runtime_digest(),
        device_profile_digest: p.device_digest(),
        objective_class_digest: m.objective_digest,
        compatibility_digest: m.compatibility_digest,
        schema_profile_digest: if is_head {
            cell_head_payload_schema_digest_v1()
        } else {
            digest("synthetic-material-schema")
        },
        normalization_digest: p.normalization_digest(),
        producer_id: m.producer_id.clone(),
        created_at: f.now,
        expires_at: f.now + 60_000,
    }
}

fn configuration(
    root: &Path,
    producer: &StableId,
    now: u64,
) -> LearningArtifactOwnerServiceConfigV1 {
    let key = SigningKey::from_bytes(&[9; 32]);
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(DatasetWithdrawalScopeV1 {
        authority_domain_id: id("test:dataset-authority"),
        registry_id: id("test:withdrawals"),
        scope_id: id("test:scope"),
    });
    let scope = withdrawals.scope_digest().expect("withdrawal scope");
    let signer = TrustedArtifactSignerV1 {
        signer_id: id("test:artifact-authority"),
        verifying_key: key.verifying_key().to_bytes(),
        minimum_authority_epoch: 1,
        maximum_authority_epoch: 1,
        valid_from: 1,
        expires_at: u64::MAX,
        revoked_at: None,
    };
    // Stable trust times are required across owner reopen, independently of
    // the current writer lease's actual creation time.
    let trust = ArtifactOwnerTrustV1 {
        registry_id: id("test:material-registry"),
        withdrawal_scope_digest: scope,
        minimum_registry_generation: Generation::new(/*value*/ 1).expect("generation"),
        genesis_predecessor_head_digest: Digest32::ZERO,
        minimum_authority_epoch: 1,
        writer_signers: vec![signer.clone()],
        head_signers: vec![signer],
    };
    let mut lease = SignedArtifactWriterLeaseV1 {
        lease_id: id(&format!("test:lease:{producer}")),
        producer_id: producer.clone(),
        registry_id: trust.registry_id.clone(),
        withdrawal_scope_digest: scope,
        signer_id: id("test:artifact-authority"),
        signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
        authority_epoch: 1,
        lease_generation: 1,
        issued_at: now - 100,
        expires_at: now + 60_000,
        signature: [0; 64],
    };
    lease.signature = key.sign(&lease.signing_bytes()).to_bytes();
    LearningArtifactOwnerServiceConfigV1 {
        root: root.to_path_buf(),
        trust,
        writer_lease: lease,
        required_current_head: None,
        withdrawal_registry: withdrawals,
        storage_binding: digest("test:signed-material-binding"),
        now,
    }
}

fn publication_request(
    owner: &LearningArtifactOwnerService,
    manifest: LearningArtifactManifestV2,
    payload: Vec<u8>,
    now: u64,
) -> LearningArtifactPublishRequestV1 {
    let operation_id = id(&format!("publish:{}", manifest.artifact_id));
    let predecessor = owner.registry().snapshot().head_digest;
    let admission = admit_manifest_at_withdrawal_head_v3(
        owner.withdrawal_registry(),
        owner.withdrawal_registry().head_digest(),
        manifest,
        now,
    )
    .expect("actual admission");
    let preview = ArtifactPublicationTransactionV1::begin(
        operation_id.clone(),
        admission.clone(),
        owner.withdrawal_registry(),
        owner.registry(),
        predecessor,
        now,
    )
    .expect("original transaction preview");
    let mut projected = owner.registry().clone();
    projected
        .append(ArtifactEvent::Register {
            event_id: id(&format!(
                "artifact-publication:{}",
                preview.intent().intent_digest
            )),
            manifest: project(&admission.validated_manifest),
        })
        .expect("exact original registry projection");
    let key = SigningKey::from_bytes(&[9; 32]);
    let mut signed = SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: owner.withdrawal_registry().scope_digest().expect("scope"),
        binding: digest("test:signed-material-binding"),
        witness: RegistryHeadWitnessV1 {
            registry_id: id("test:material-registry"),
            generation: Generation::new(owner.registry().records().len() as u64 + 1)
                .expect("strictly advancing owner head"),
            head_digest: projected.snapshot().head_digest,
            predecessor_head_digest: predecessor,
            authority_epoch: 1,
            signer_id: id("test:artifact-authority"),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            issued_at: now,
            expires_at: now + 60_000,
        },
        signature: [0; 64],
    };
    signed.signature = key.sign(&signed.signing_bytes()).to_bytes();
    LearningArtifactPublishRequestV1 {
        operation_id,
        admission,
        payload,
        signed_current_head: signed,
        expected_registry_predecessor_head: predecessor,
        now,
    }
}

fn project(v: &ValidatedArtifactManifestV2) -> ArtifactManifest {
    let m = &v.manifest;
    ArtifactManifest {
        artifact_id: m.artifact_id.clone(),
        kind: m.kind,
        generation: m.generation,
        predecessor_id: if m.predecessor_ids.len() == 1 {
            m.predecessor_ids.first().cloned()
        } else {
            None
        },
        content_digest: m.bytes_digest,
        objective_digest: m.objective_class_digest,
        support_digest: v.manifest_digest,
        producer_id: m.producer_id.clone(),
        compatibility_digest: m.compatibility_digest,
        encoded_size_bytes: m.encoded_size_bytes,
    }
}
