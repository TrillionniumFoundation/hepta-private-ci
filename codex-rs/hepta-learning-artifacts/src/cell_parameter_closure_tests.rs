//! R1 uses actual original-owner publications. Keys and opaque parameter bytes
//! here are fixtures; loading them grants no execution or selection authority.

use std::fs;
use std::fs::File;
use std::io::Seek;
use std::io::SeekFrom;
use std::path::Path;
use std::path::PathBuf;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use ed25519_dalek::Signer;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

use super::configuration;
use super::digest;
use super::id;
use super::key;
use super::manifest;
use crate::ArtifactKind;
use crate::ArtifactPublicationTransactionV1;
use crate::ArtifactStorageError;
use crate::CasArtifactRefV1;
use crate::CellArtifactManifestV1;
use crate::CellBundlePredecessorV1;
use crate::CellComponentModeV1;
use crate::CellComponentRefV1;
use crate::CellIdentityV1;
use crate::CellParameterBundleErrorV1;
use crate::CellParameterBundleOwnerV1;
use crate::CellParameterBundleReceiptV1;
use crate::CellParameterBundleV1;
use crate::CellParameterClosureErrorV1 as Error;
use crate::CellParameterClosureInputsV1;
use crate::CellParameterPayloadV1;
use crate::LearningArtifactManifestV2;
use crate::LearningArtifactOwnerService;
use crate::LearningArtifactOwnerServiceConfigV1;
use crate::LearningArtifactPublishRequestV1;
use crate::RegistryHeadWitnessV1;
use crate::SignedCurrentArtifactHeadV1;
use crate::admit_manifest_at_withdrawal_head_v3;
use crate::load_owned_cell_parameter_closure_v1;
use crate::test_support::FixtureValue;
use crate::test_support::artifact_test_dir;
use crate::validate_artifact_manifest_v2;

struct Fixture {
    directory: TempDir,
    config: LearningArtifactOwnerServiceConfigV1,
    artifacts: LearningArtifactOwnerService,
    parameters: CellParameterBundleOwnerV1,
    receipt: CellParameterBundleReceiptV1,
    bundle: CellParameterBundleV1,
    manifests: [LearningArtifactManifestV2; 3],
    payloads: [Vec<u8>; 3],
    last_head: SignedCurrentArtifactHeadV1,
}

fn parameter_manifest(label: &str, payload: &[u8]) -> LearningArtifactManifestV2 {
    LearningArtifactManifestV2 {
        artifact_id: id(label),
        kind: ArtifactKind::Parameters,
        bytes_digest: Digest32::of_bytes(payload),
        encoded_size_bytes: u64::try_from(payload.len()).fixture("fixture size"),
        compatibility_digest: digest(label),
        ..manifest()
    }
}

fn publish(
    service: &mut LearningArtifactOwnerService,
    manifest: LearningArtifactManifestV2,
    payload: Vec<u8>,
) -> SignedCurrentArtifactHeadV1 {
    let predecessor = service.registry().snapshot().head_digest;
    let generation = service
        .host
        .discover_current_head(/*now*/ 20)
        .fixture("read original CURRENT")
        .map_or(1, |head| {
            head.signed
                .witness
                .generation
                .get()
                .checked_add(1)
                .fixture("generation")
        });
    let operation_id = id(&format!("publish-{}", manifest.artifact_id));
    let admission = admit_manifest_at_withdrawal_head_v3(
        service.withdrawal_registry(),
        service.withdrawal_registry().head_digest(),
        manifest,
        /*now*/ 20,
    )
    .fixture("fixture admission");
    let preview = ArtifactPublicationTransactionV1::begin(
        operation_id.clone(),
        admission.clone(),
        service.withdrawal_registry(),
        service.registry(),
        predecessor,
        /*now*/ 20,
    )
    .fixture("preview publication");
    let mut staged = service.registry().clone();
    service
        .host
        .stage_compatibility_registration(&preview, &mut staged, /*now*/ 20)
        .fixture("preview complete registry");
    let mut signed = SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: service
            .withdrawal_registry()
            .scope_digest()
            .fixture("withdrawal scope"),
        binding: digest("binding"),
        witness: RegistryHeadWitnessV1 {
            registry_id: id("learning-artifacts"),
            generation: Generation::new(generation).fixture("head generation"),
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
    service
        .publish(LearningArtifactPublishRequestV1 {
            operation_id,
            admission,
            payload,
            signed_current_head: signed.clone(),
            expected_registry_predecessor_head: predecessor,
            now: 20,
        })
        .fixture("real owner publication and ACK");
    signed
}

fn artifact_reference(manifest: &LearningArtifactManifestV2) -> CasArtifactRefV1 {
    let validated =
        validate_artifact_manifest_v2(manifest.clone(), /*now*/ 20).fixture("complete V2 manifest");
    CasArtifactRefV1 {
        artifact_id: manifest.artifact_id.clone(),
        content_digest: manifest.bytes_digest,
        manifest_digest: validated.manifest_digest,
        compatibility_digest: manifest.compatibility_digest,
        encoded_size_bytes: manifest.encoded_size_bytes,
    }
}

fn component(label: &str, artifact: CasArtifactRefV1) -> CellComponentRefV1 {
    CellComponentRefV1 {
        component_id: id(label),
        mode: CellComponentModeV1::Reinitialized,
        source_artifact_digest: None,
        compatibility_digest: artifact.compatibility_digest,
        artifact,
    }
}

impl Fixture {
    fn new() -> Self {
        let directory = artifact_test_dir();
        let config = configuration(&directory);
        let mut artifacts =
            LearningArtifactOwnerService::open(config.clone()).fixture("original artifact owner");
        let payloads = [
            b"base parameters".to_vec(),
            b"adapter parameters".to_vec(),
            b"head parameters".to_vec(),
        ];
        let manifests = [
            parameter_manifest("closure-base", &payloads[0]),
            parameter_manifest("closure-adapter", &payloads[1]),
            parameter_manifest("closure-head", &payloads[2]),
        ];
        publish(&mut artifacts, manifests[0].clone(), payloads[0].clone());
        publish(&mut artifacts, manifests[1].clone(), payloads[1].clone());
        let last_head = publish(&mut artifacts, manifests[2].clone(), payloads[2].clone());
        let [base, adapter, head] = manifests.each_ref().map(artifact_reference);
        let artifact_manifest = CellArtifactManifestV1::from_entries(
            id("closure-manifest"),
            vec![base.clone(), adapter.clone(), head.clone()],
        )
        .fixture("three exact CAS references");
        let mut bundle = CellParameterBundleV1 {
            bundle_id: id("closure-bundle-1"),
            identity: CellIdentityV1 {
                cell_id: id("closure-cell"),
                child_id: id("closure-child-1"),
                generation: Generation::new(/*value*/ 1).fixture("genesis"),
                scope_digest: digest("closure-scope"),
                lineage_digest: Digest32::ZERO,
            },
            parent_predecessor: None,
            shared_base: base,
            adapter: component("adapter", adapter),
            head: component("head", head),
            state_schema_digest: digest("state-schema"),
            optimizer_lineage_digest: digest("optimizer-lineage"),
            artifact_manifest,
            rollback_target: None,
            bundle_digest: Digest32::ZERO,
        };
        bundle.seal().fixture("complete genesis");
        let mut parameters = CellParameterBundleOwnerV1::new(bundle.identity.scope_digest)
            .fixture("original parameter owner");
        let receipt = parameters
            .append(Digest32::ZERO, bundle.clone())
            .fixture("original bundle receipt");
        Self {
            directory,
            config,
            artifacts,
            parameters,
            receipt,
            bundle,
            manifests,
            payloads,
            last_head,
        }
    }

    fn inputs(&self) -> (CellParameterClosureInputsV1, [File; 3]) {
        open_inputs(self.directory.path(), &self.manifests)
    }
}

fn payload_path(root: &Path, manifest: &LearningArtifactManifestV2) -> PathBuf {
    root.join("payloads").join(format!(
        "{}-{}.bin",
        manifest.artifact_id, manifest.bytes_digest
    ))
}

fn open_inputs(
    root: &Path,
    manifests: &[LearningArtifactManifestV2; 3],
) -> (CellParameterClosureInputsV1, [File; 3]) {
    let [
        (shared_base, base),
        (adapter, adapter_file),
        (head, head_file),
    ] = (*manifests).clone().map(|manifest| {
        let mut observation = File::open(payload_path(root, &manifest)).fixture("owner CAS file");
        observation
            .seek(SeekFrom::Start(1))
            .fixture("observable initial offset");
        let file = observation
            .try_clone()
            .fixture("shared file-description offset");
        (CellParameterPayloadV1 { file, manifest }, observation)
    });
    (
        CellParameterClosureInputsV1 {
            shared_base,
            adapter,
            head,
            maximum_payload_bytes: manifests.iter().map(|m| m.encoded_size_bytes).sum(),
        },
        [base, adapter_file, head_file],
    )
}

fn positions(files: &mut [File; 3]) -> [u64; 3] {
    files
        .each_mut()
        .map(|file| file.stream_position().fixture("observed shared offset"))
}

#[test]
fn original_three_payloads_survive_owner_reopen_and_load_without_authority() {
    let Fixture {
        directory,
        mut config,
        artifacts,
        parameters,
        receipt,
        bundle,
        manifests,
        payloads,
        last_head,
    } = Fixture::new();
    config.required_current_head = Some(last_head);
    config.now = 21;
    drop(artifacts);
    let reopened = LearningArtifactOwnerService::open(config).fixture("cold original owner");
    let (input, mut observations) = open_inputs(directory.path(), &manifests);
    let mut loaded =
        load_owned_cell_parameter_closure_v1(&parameters, &reopened, &receipt, input, || 21)
            .fixture("all actual original-owner bytes");
    assert_eq!(loaded.bundle(), &bundle);
    assert_eq!(loaded.payloads(), payloads.each_ref().map(Vec::as_slice));
    assert_eq!(
        positions(&mut observations),
        manifests.each_ref().map(|m| m.encoded_size_bytes)
    );
    assert_eq!(loaded.authority(), AuthorityPosture::DENY_ALL);
    loaded
        .revalidate(&parameters, &reopened, /*now*/ 22)
        .fixture("fresh original CURRENT");
}

#[test]
fn budget_complete_manifest_and_role_failures_do_not_read_payloads() {
    let fixture = Fixture::new();
    for case in [
        "zero-budget",
        "short-budget",
        "full-manifest",
        "swapped-role",
        "kind",
        "multiple-predecessors",
    ] {
        let (mut input, mut observations) = fixture.inputs();
        match case {
            "zero-budget" => input.maximum_payload_bytes = 0,
            "short-budget" => input.maximum_payload_bytes -= 1,
            "full-manifest" => input.head.manifest.training_code_digest = digest("other-code"),
            "swapped-role" => {
                std::mem::swap(&mut input.shared_base.manifest, &mut input.adapter.manifest)
            }
            "kind" => input.head.manifest.kind = ArtifactKind::Model,
            "multiple-predecessors" => {
                input.head.manifest.predecessor_ids = vec![id("first"), id("second")]
            }
            _ => unreachable!(),
        }
        let result = load_owned_cell_parameter_closure_v1(
            &fixture.parameters,
            &fixture.artifacts,
            &fixture.receipt,
            input,
            || 20,
        );
        let expected = match case {
            "zero-budget" | "short-budget" => matches!(result, Err(Error::Budget)),
            "kind" | "multiple-predecessors" => matches!(result, Err(Error::ManifestProfile)),
            _ => matches!(result, Err(Error::ReferenceMismatch)),
        };
        assert!(expected, "wrong rejection for {case}");
        assert_eq!(positions(&mut observations), [1; 3], "{case}");
    }
    let mut bundle = fixture.bundle.clone();
    bundle.head.compatibility_digest = digest("different outer component compatibility");
    bundle
        .seal()
        .fixture("legacy generic contract permits distinct outer compatibility");
    let mut parameters = CellParameterBundleOwnerV1::new(bundle.identity.scope_digest)
        .fixture("separate fixture owner");
    let receipt = parameters
        .append(Digest32::ZERO, bundle)
        .fixture("actual owner record");
    let (input, mut observations) = fixture.inputs();
    assert!(matches!(
        load_owned_cell_parameter_closure_v1(
            &parameters,
            &fixture.artifacts,
            &receipt,
            input,
            || 20,
        ),
        Err(Error::ReferenceMismatch)
    ));
    assert_eq!(positions(&mut observations), [1; 3]);
}

#[test]
fn predecessor_mismatch_and_historical_bundle_receipt_stop_before_payload_reads() {
    let mut fixture = Fixture::new();
    let mut mismatched = fixture.receipt.clone();
    mismatched.predecessor_head_digest = digest("wrong-predecessor");
    let (input, mut observations) = fixture.inputs();
    assert!(matches!(
        load_owned_cell_parameter_closure_v1(
            &fixture.parameters,
            &fixture.artifacts,
            &mismatched,
            input,
            || 20,
        ),
        Err(Error::Bundle(CellParameterBundleErrorV1::ReceiptMismatch))
    ));
    assert_eq!(positions(&mut observations), [1; 3]);

    let mut successor = fixture.bundle.clone();
    successor.bundle_id = id("closure-bundle-2");
    successor.identity.child_id = id("closure-child-2");
    successor.identity.generation = Generation::new(/*value*/ 2).fixture("successor generation");
    successor.parent_predecessor = Some(CellBundlePredecessorV1 {
        bundle_id: fixture.bundle.bundle_id.clone(),
        bundle_digest: fixture.bundle.bundle_digest,
        generation: fixture.bundle.identity.generation,
        lineage_digest: fixture.bundle.identity.lineage_digest,
    });
    for component in [&mut successor.adapter, &mut successor.head] {
        component.mode = CellComponentModeV1::Cloned;
        component.source_artifact_digest = Some(component.artifact.content_digest);
    }
    successor.seal().fixture("linear successor, not a fork");
    let new_receipt = fixture
        .parameters
        .append(fixture.parameters.head_digest(), successor.clone())
        .fixture("advance original parameter owner");
    let (input, mut observations) = fixture.inputs();
    assert!(matches!(
        load_owned_cell_parameter_closure_v1(
            &fixture.parameters,
            &fixture.artifacts,
            &fixture.receipt,
            input,
            || 20,
        ),
        Err(Error::RecordNotCurrent)
    ));
    assert_eq!(positions(&mut observations), [1; 3]);
    let (input, _) = fixture.inputs();
    let current = load_owned_cell_parameter_closure_v1(
        &fixture.parameters,
        &fixture.artifacts,
        &new_receipt,
        input,
        || 20,
    )
    .fixture("actual current successor remains readable");
    assert_eq!(current.bundle(), &successor);
    assert_eq!(
        current.payloads(),
        fixture.payloads.each_ref().map(Vec::as_slice)
    );
}

#[test]
fn same_length_corruption_of_each_real_owner_payload_is_rejected() {
    let fixture = Fixture::new();
    for index in 0..3 {
        let path = payload_path(fixture.directory.path(), &fixture.manifests[index]);
        let mut corrupted = fixture.payloads[index].clone();
        corrupted[0] ^= 1;
        fs::write(&path, corrupted).fixture("damage actual owner payload");
        let (input, _) = fixture.inputs();
        assert!(matches!(
            load_owned_cell_parameter_closure_v1(
                &fixture.parameters,
                &fixture.artifacts,
                &fixture.receipt,
                input,
                || 20,
            ),
            Err(Error::Storage(ArtifactStorageError::PayloadMismatch))
        ));
        fs::write(path, &fixture.payloads[index]).fixture("restore exact fixture bytes");
    }
    let (input, _) = fixture.inputs();
    let loaded = load_owned_cell_parameter_closure_v1(
        &fixture.parameters,
        &fixture.artifacts,
        &fixture.receipt,
        input,
        || 20,
    )
    .fixture("complete original bytes restored");
    assert_eq!(
        loaded.payloads(),
        fixture.payloads.each_ref().map(Vec::as_slice)
    );
}

#[test]
fn post_read_expiry_and_failed_refresh_never_restore_live_material() {
    let fixture = Fixture::new();
    let (input, mut observations) = fixture.inputs();
    let mut ticks = [20, 1_001].into_iter();
    assert!(matches!(
        load_owned_cell_parameter_closure_v1(
            &fixture.parameters,
            &fixture.artifacts,
            &fixture.receipt,
            input,
            || ticks.next().fixture("pre/post I/O clock sample"),
        ),
        Err(Error::Owner(_))
    ));
    assert_eq!(ticks.next(), None);
    assert_eq!(
        positions(&mut observations),
        fixture.manifests.each_ref().map(|m| m.encoded_size_bytes)
    );

    for cause in ["CURRENT", "expiry", "clock"] {
        let mut fixture = Fixture::new();
        let (input, _) = fixture.inputs();
        let mut loaded = load_owned_cell_parameter_closure_v1(
            &fixture.parameters,
            &fixture.artifacts,
            &fixture.receipt,
            input,
            || 20,
        )
        .fixture("initially current complete material");
        let now = match cause {
            "CURRENT" => {
                let payload = b"unrelated parameter artifact".to_vec();
                publish(
                    &mut fixture.artifacts,
                    parameter_manifest("closure-unrelated", &payload),
                    payload,
                );
                21
            }
            "expiry" => 1_001,
            _ => 19,
        };
        let rejected = loaded.revalidate(&fixture.parameters, &fixture.artifacts, now);
        assert!(
            match cause {
                "clock" => matches!(rejected, Err(Error::Clock)),
                _ => matches!(rejected, Err(Error::Owner(_))),
            },
            "wrong refresh rejection: {cause}"
        );
        // Even an otherwise valid old clock/view is not a retry permission.
        assert!(
            matches!(
                loaded.revalidate(&fixture.parameters, &fixture.artifacts, /*now*/ 20),
                Err(Error::Invalidated)
            ),
            "{cause}"
        );
    }
}
