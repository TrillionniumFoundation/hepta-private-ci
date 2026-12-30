//! Test credentials drive the actual durable artifact and source owners.
use std::path::Path;

use codex_hepta_learning_artifacts::*;
use codex_hepta_neuron::*;
use codex_hepta_types::Generation;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

use super::*;
use crate::terminal_head_update::prepare_terminal_head_update_v1;
pub(super) use crate::terminal_head_update::test_support::Fixture;
pub(super) use crate::terminal_head_update::test_support::budget;
pub(super) use crate::terminal_head_update::test_support::digest;
pub(super) use crate::terminal_head_update::test_support::id;
pub(super) use crate::terminal_head_update::test_support::owners;

pub(super) fn code_digest() -> Digest32 {
    Digest32::of_bytes(include_bytes!("terminal_head_update.rs"))
}

pub(super) fn prepared(fixture: &Fixture) -> PreparedTerminalHeadUpdateV1 {
    let mut port = fixture.port();
    let request = port.request(id("head-publication-proposal"), budget());
    prepare_terminal_head_update_v1(
        &fixture.definition,
        &fixture.cell_owner(),
        &mut port,
        &request,
    )
    .expect("owner-fenced update")
    .expect("changed head")
}

pub(super) fn configuration(root: &Path, now: u64) -> LearningArtifactOwnerServiceConfigV1 {
    let key = SigningKey::from_bytes(&[9; 32]);
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(DatasetWithdrawalScopeV1 {
        authority_domain_id: id("native-dataset-authority"),
        registry_id: id("native-withdrawals"),
        scope_id: id("native-scope"),
    });
    let scope = withdrawals.scope_digest().expect("scope");
    let signer = TrustedArtifactSignerV1 {
        signer_id: id("native-artifact-authority"),
        verifying_key: key.verifying_key().to_bytes(),
        minimum_authority_epoch: 1,
        maximum_authority_epoch: 1,
        valid_from: now - 1_000,
        expires_at: now + 120_000,
        revoked_at: None,
    };
    let trust = ArtifactOwnerTrustV1 {
        registry_id: id("native-artifacts"),
        withdrawal_scope_digest: scope,
        minimum_registry_generation: Generation::new(1).expect("generation"),
        genesis_predecessor_head_digest: Digest32::ZERO,
        minimum_authority_epoch: 1,
        writer_signers: vec![signer.clone()],
        head_signers: vec![signer],
    };
    let mut lease = SignedArtifactWriterLeaseV1 {
        lease_id: id("native-writer-lease"),
        producer_id: id("native-cell-producer"),
        registry_id: trust.registry_id.clone(),
        withdrawal_scope_digest: scope,
        signer_id: id("native-artifact-authority"),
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
        storage_binding: digest("native-artifact-binding"),
        now,
    }
}

pub(super) fn request(
    owner: &LearningArtifactOwnerService,
    candidate: &PreparedTerminalHeadUpdateV1,
    now: u64,
    amend: impl FnOnce(&mut LearningArtifactManifestV2),
) -> LearningArtifactPublishRequestV1 {
    let mut lineage = required_lineage(candidate).to_vec();
    lineage.sort();
    lineage.dedup();
    let mut manifest = LearningArtifactManifestV2 {
        artifact_id: candidate.artifact_id().clone(),
        kind: ArtifactKind::Parameters,
        generation: candidate.head().generation(),
        provenance_mode: ProvenanceModeV1::DatasetDerived,
        source_dataset_digests: vec![candidate.candidate().dataset_digest],
        lineage_digests: lineage,
        predecessor_ids: vec![],
        rollback_predecessor: None,
        bytes_digest: candidate.head().head_digest(),
        encoded_size_bytes: candidate.payload().len() as u64,
        training_code_digest: code_digest(),
        runtime_tuple_digest: candidate.runtime_digest(),
        device_profile_digest: candidate.device_digest(),
        objective_class_digest: candidate.dataset().snapshot.objective_digest,
        compatibility_digest: candidate.candidate().credit_profile_digest,
        schema_profile_digest: cell_head_payload_schema_digest_v1(),
        normalization_digest: candidate.normalization_digest(),
        producer_id: candidate.producer_id().clone(),
        created_at: now,
        expires_at: now + 60_000,
    };
    amend(&mut manifest);
    let predecessor = owner.registry().snapshot().head_digest;
    let admission = admit_manifest_at_withdrawal_head_v3(
        owner.withdrawal_registry(),
        owner.withdrawal_registry().head_digest(),
        manifest,
        now,
    )
    .expect("admission");
    let operation_id = id("publish-terminal-head");
    let preview = ArtifactPublicationTransactionV1::begin(
        operation_id.clone(),
        admission.clone(),
        owner.withdrawal_registry(),
        owner.registry(),
        predecessor,
        now,
    )
    .expect("preview");
    let mut staged = owner.registry().clone();
    staged
        .append(ArtifactEvent::Register {
            event_id: id(&format!(
                "artifact-publication:{}",
                preview.intent().intent_digest
            )),
            manifest: registry_manifest(&admission.validated_manifest),
        })
        .expect("independent registration projection");
    let key = SigningKey::from_bytes(&[9; 32]);
    let mut head = SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: owner.withdrawal_registry().scope_digest().expect("scope"),
        binding: digest("native-artifact-binding"),
        witness: RegistryHeadWitnessV1 {
            registry_id: id("native-artifacts"),
            generation: Generation::new(1).expect("generation"),
            head_digest: staged.snapshot().head_digest,
            predecessor_head_digest: predecessor,
            authority_epoch: 1,
            signer_id: id("native-artifact-authority"),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            issued_at: now,
            expires_at: now + 60_000,
        },
        signature: [0; 64],
    };
    head.signature = key.sign(&head.signing_bytes()).to_bytes();
    LearningArtifactPublishRequestV1 {
        operation_id,
        admission,
        payload: candidate.payload().to_vec(),
        signed_current_head: head,
        expected_registry_predecessor_head: predecessor,
        now,
    }
}

pub(super) fn files(
    root: &Path,
    candidate: &PreparedTerminalHeadUpdateV1,
    receipt: &ArtifactPublicationReceiptV1,
) -> (File, File) {
    let snapshot = std::fs::read_dir(root.join("registries"))
        .expect("registries")
        .map(|entry| entry.expect("entry").path())
        .find(|path| {
            path.file_name()
                .expect("name")
                .to_string_lossy()
                .starts_with(&format!("{}-", receipt.registry_head_digest))
        })
        .expect("published snapshot");
    let payload = root.join("payloads").join(format!(
        "{}-{}.bin",
        candidate.artifact_id(),
        candidate.head().head_digest()
    ));
    (
        File::open(snapshot).expect("snapshot bytes"),
        File::open(payload).expect("payload bytes"),
    )
}

struct IdentityFeatures;
impl SharedEncoderDriver for IdentityFeatures {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&request.input_features_q24),
            feature_vector_q24: request.input_features_q24.clone(),
        })
    }
}

pub(super) fn batch(head: &CellHeadV1) -> SharedFeatureBatchV1 {
    let features = vec![7 << 24, -3 << 24];
    let mut encoder =
        SharedEncoderOwnerV1::new(head.encoder_digest(), head.generation(), IdentityFeatures)
            .expect("encoder");
    encoder
        .encode_for_cells(
            &SharedEncoderRequestV1 {
                request_id: id("read-only-new-head"),
                generation: head.generation(),
                encoder_digest: head.encoder_digest(),
                input_digest: canonical_shared_encoder_input_digest_v1(&features),
                input_features_q24: features,
            },
            &[head.cell_id().clone()],
        )
        .expect("bound features")
}

pub(super) fn correct_source(fixture: &mut Fixture, now: u64) {
    use codex_hepta_learning_ledger::*;
    let corrected = AuthenticatedOutcomeV1 {
        record_id: id("head-0.corrected-record"),
        outcome_id: id("head-0.corrected"),
        episode_id: id("head-0.episode"),
        observer: fixture.signing.principals[1].clone(),
        observed_at: Some(now - 20),
        value: Some(codex_hepta_types::FixedQ32::ZERO),
        unit_profile_digest: digest("native-reward-units"),
        support_digest: digest("corrected-observation"),
        watermark: OutcomeWatermarkV1 {
            latest_observable_at: now - 10,
            expected_delay_profile_digest: digest("native-delay-profile"),
            terminality: OutcomeTerminalityV1::Terminal,
            censoring_reason: None,
            correction_predecessor: Some(id("head-0.outcome")),
            finalized_at: Some(now - 5),
        },
    };
    let evidence = fixture
        .signing
        .sign(
            LearningEvidenceRoleV1::Observer,
            &outcome_signing_payload_v2(&corrected),
        )
        .expect("independent signed correction");
    let frontier = fixture
        .ledger
        .witness_frontier()
        .expect("frontier")
        .anchor
        .chain_digest;
    fixture
        .ledger
        .append_outcome(frontier, corrected, &evidence, now)
        .expect("durable source correction");
}
