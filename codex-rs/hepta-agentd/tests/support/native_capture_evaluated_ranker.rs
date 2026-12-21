//! Explicit qualification-only predecessor model for the physical product loop.
//! All model, CURRENT, evaluation and selection admissions use public APIs.
//! Deterministic held-out controls establish the route, not measured usefulness.
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;

use codex_hepta_agentd::CognitiveContextItem;
use codex_hepta_agentd::CurrentCognitiveRegistry;
use codex_hepta_agentd::PinnedCognitiveRanker;
use codex_hepta_agentd::cognitive_action_id;
use codex_hepta_agentd::cognitive_sensor_id;
use codex_hepta_bellman_operator::TabularOperatorPlanV1;
use codex_hepta_bellman_operator::TabularOperatorSampleV1;
use codex_hepta_bellman_operator::TabularPayloadPinV1;
use codex_hepta_bellman_operator::encode_tabular_payload_v1;
use codex_hepta_bellman_operator::fit_tabular_operator_strict_v2;
use codex_hepta_contracts::AgentId;
use codex_hepta_learning_artifacts::*;
use codex_hepta_learning_ledger::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

use crate::TestResult;
use crate::host::PreparedRanker;

#[path = "../../src/cross_owner_terminal_test_evaluation.rs"]
mod evaluation;
#[path = "native_capture_ranker_evaluation_owner.rs"]
mod owners;

struct CurrentView {
    snapshot: PathBuf,
    current_path: PathBuf,
    receipt: RegistrySnapshotReceipt,
    signed: SignedCurrentArtifactHeadV1,
    signed_bytes: Vec<u8>,
    verifier: ArtifactOwnerVerifierV1,
    requirement: RegistryHeadRequirementV1,
}

impl CurrentCognitiveRegistry for CurrentView {
    fn current(&self) -> Result<VerifiedCurrentRegistryViewV1, String> {
        if std::fs::read(&self.current_path).map_err(|error| error.to_string())?
            != self.signed_bytes
        {
            return Err("original signed CURRENT changed".into());
        }
        let mut requirement = self.requirement.clone();
        requirement.now = crate::now_pair().map_err(|error| error.to_string())?.0;
        self.verifier
            .verify_current_registry_view(
                File::open(&self.snapshot).map_err(|error| error.to_string())?,
                self.receipt,
                &self.signed,
                &requirement,
            )
            .map_err(|error| error.to_string())
    }
}

fn current_view(
    root: &Path,
    snapshot: PathBuf,
    receipt: RegistrySnapshotReceipt,
    predecessor_head: Digest32,
) -> TestResult<Arc<dyn CurrentCognitiveRegistry>> {
    let now = crate::now_pair()?.0;
    let key = SigningKey::from_bytes(&[23; 32]);
    let verifying_key = key.verifying_key().to_bytes();
    let signer_id = owners::id("evaluated-read-ranker-current-signer")?;
    let registry_id = owners::id("evaluated-read-ranker-registry")?;
    let scope = owners::digest("evaluated-read-ranker-current-scope");
    let signer = TrustedArtifactSignerV1 {
        signer_id: signer_id.clone(),
        verifying_key,
        minimum_authority_epoch: 1,
        maximum_authority_epoch: 10,
        valid_from: now - 1_000,
        expires_at: now + 600_000,
        revoked_at: None,
    };
    let verifier = ArtifactOwnerVerifierV1::new(ArtifactOwnerTrustV1 {
        registry_id: registry_id.clone(),
        withdrawal_scope_digest: scope,
        minimum_registry_generation: Generation::new(1)?,
        genesis_predecessor_head_digest: Digest32::ZERO,
        minimum_authority_epoch: 1,
        writer_signers: vec![signer.clone()],
        head_signers: vec![signer],
    })?;
    let generation = Generation::new(u64::try_from(receipt.records)?)?;
    let mut signed = SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: scope,
        binding: receipt.binding,
        witness: RegistryHeadWitnessV1 {
            registry_id: registry_id.clone(),
            generation,
            head_digest: receipt.head_digest,
            predecessor_head_digest: predecessor_head,
            authority_epoch: 1,
            signer_id,
            signing_key_digest: Digest32::of_bytes(&verifying_key),
            issued_at: now,
            expires_at: now + 600_000,
        },
        signature: [0; 64],
    };
    signed.signature = key.sign(&signed.signing_bytes()).to_bytes();
    let mut signed_bytes = signed.signing_bytes();
    signed_bytes.extend_from_slice(&signed.signature);
    let current_path = root.join("CURRENT");
    let mut file = OpenOptions::new()
        .create_new(true)
        .write(true)
        .open(&current_path)?;
    file.write_all(&signed_bytes)?;
    file.sync_all()?;
    File::open(root)?.sync_all()?;
    let view = Arc::new(CurrentView {
        snapshot,
        current_path,
        receipt,
        signed,
        signed_bytes,
        verifier,
        requirement: RegistryHeadRequirementV1 {
            registry_id,
            minimum_generation: generation,
            expected_predecessor_head_digest: predecessor_head,
            minimum_authority_epoch: 1,
            now,
        },
    });
    view.current()?;
    Ok(view)
}

pub(super) fn prepare(
    root: &Path,
    owner: AgentId,
    body_generation: u64,
    original_order: &[CognitiveContextItem],
) -> TestResult<PreparedRanker> {
    assert_eq!(body_generation, 3);
    assert_eq!(original_order.len(), 2);
    assert_ne!(original_order[0].memory_id, original_order[1].memory_id);
    std::fs::create_dir(root)?;
    let sensor = cognitive_sensor_id("kumquat")?;
    let actions = original_order
        .iter()
        .map(cognitive_action_id)
        .collect::<Result<Vec<_>, _>>()?;
    assert_ne!(actions[0], actions[1]);
    let (_, micros) = crate::now_pair()?;
    let (mut writer, signing) =
        owners::learning(&root.join("historical-training-owner"), micros, 1_000)?;
    let mut predecessor = Digest32::ZERO;
    let mut samples = Vec::new();
    for (index, action) in actions.iter().enumerate() {
        for replicate in 0..2 {
            let name = format!("ranked-memory-{index}-{replicate}");
            let mut decision = owners::decision(&name)?;
            decision.candidate_ids = actions.clone();
            decision.candidate_ids.push(owners::id("abstain")?);
            decision.selected_candidate_id = action.clone();
            decision.completeness.candidate_count = decision.candidate_ids.len().try_into()?;
            decision.completeness.candidates_digest =
                candidate_ids_digest_v2(&decision.candidate_ids);
            decision.completeness.canonical_order_digest =
                candidate_order_digest_v2(&decision.candidate_ids);
            let signed = signing.sign(
                LearningEvidenceRoleV1::Generator,
                &decision_signing_payload_v2(&decision)?,
            );
            let appended =
                writer.append_decision(predecessor, decision.clone(), &signed, micros)?;
            let value = if index == 0 {
                FixedQ32::ZERO
            } else {
                FixedQ32::ONE
            };
            let outcome = AuthenticatedOutcomeV1 {
                record_id: owners::id(&format!("{name}.outcome-record"))?,
                outcome_id: owners::id(&format!("{name}.outcome"))?,
                episode_id: decision.episode_id,
                observer: signing.principals[1].clone(),
                observed_at: Some(micros - 20_000),
                value: Some(value),
                unit_profile_digest: owners::digest("ranked-memory-unit-profile"),
                support_digest: owners::digest(&format!("{name}.independent-observation")),
                watermark: OutcomeWatermarkV1 {
                    latest_observable_at: micros - 10_000,
                    expected_delay_profile_digest: owners::digest("ranked-memory-delay"),
                    terminality: OutcomeTerminalityV1::Terminal,
                    censoring_reason: None,
                    correction_predecessor: None,
                    finalized_at: Some(micros - 5_000),
                },
            };
            let signed = signing.sign(
                LearningEvidenceRoleV1::Observer,
                &outcome_signing_payload_v2(&outcome),
            );
            let observed =
                writer.append_outcome(appended.chain_digest, outcome, &signed, micros)?;
            predecessor = observed.chain_digest;
            samples.push(TabularOperatorSampleV1 {
                sample_id: owners::id(&format!("{name}.sample"))?,
                sensor_id: sensor.clone(),
                action_id: action.clone(),
                target: value,
                evidence_digest: observed.event_digest,
            });
        }
    }
    let plan = DatasetFreezePlanV2 {
        snapshot_id: owners::id("evaluated-read-ranker-dataset")?,
        objective_digest: owners::digest("native-objective"),
        inclusion_policy_digest: owners::digest("ranked-memory-independent-control"),
    };
    let payload = dataset_freeze_signing_payload_v2(&writer.snapshot()?, &plan)?;
    let evaluator = signing.sign(LearningEvidenceRoleV1::Evaluator, &payload);
    let dataset = writer.freeze_dataset(plan, &evaluator, micros)?;
    let snapshot = writer.snapshot()?;
    assert_eq!(snapshot.records().len(), 8);
    // This historical training fixture has one writer and closes it before
    // either physical request. It never writes either live product ledger.
    drop(writer);
    let model = fit_tabular_operator_strict_v2(TabularOperatorPlanV1 {
        artifact_id: owners::id("physical-evaluated-memory-ranker")?,
        producer_id: owners::id("ranked-memory-fixture-trainer")?,
        generation: Generation::new(body_generation)?,
        objective_digest: owners::digest("native-objective"),
        dataset_digest: dataset.snapshot.dataset_digest,
        sensor_core_digest: owners::digest("exact-query-revision-v1"),
        training_profile_digest: owners::digest("strict-table-v1"),
        minimum_samples_per_cell: 2,
        sensor_ids: vec![sensor],
        action_ids: actions,
        samples,
    })?;
    let (_qualification, selected) =
        evaluation::qualify_published_payload(root, &model, &dataset, &snapshot, &signing)?;
    let bytes = encode_tabular_payload_v1(&model)?;
    let model_pin = TabularPayloadPinV1 {
        payload_digest: Digest32::of_bytes(&bytes),
        artifact_digest: model.artifact_digest,
        objective_digest: model.objective_digest,
        dataset_digest: model.dataset_digest,
        sensor_core_digest: model.sensor_core_digest,
        training_profile_digest: model.training_profile_digest,
        generation: model.generation,
    };
    let baseline_bytes = b"baseline-model";
    assert_eq!(
        Digest32::of_bytes(baseline_bytes),
        selected.receipt().predecessor_artifact_digest
    );
    let baseline = ArtifactManifest {
        artifact_id: selected.receipt().predecessor_id.clone(),
        kind: ArtifactKind::Policy,
        generation: selected.receipt().predecessor_generation,
        predecessor_id: None,
        content_digest: Digest32::of_bytes(baseline_bytes),
        objective_digest: model.objective_digest,
        support_digest: model.dataset_digest,
        producer_id: owners::id("independent-baseline-fixture")?,
        compatibility_digest: owners::digest("ranker-consumer-v1"),
        encoded_size_bytes: u64::try_from(baseline_bytes.len())?,
    };
    let manifest = ArtifactManifest {
        artifact_id: model.artifact_id.clone(),
        kind: ArtifactKind::Policy,
        generation: model.generation,
        predecessor_id: Some(baseline.artifact_id.clone()),
        content_digest: model_pin.payload_digest,
        objective_digest: model.objective_digest,
        support_digest: model.dataset_digest,
        producer_id: model.producer_id,
        compatibility_digest: owners::digest("ranker-consumer-v1"),
        encoded_size_bytes: u64::try_from(bytes.len())?,
    };
    let mut registry = ArtifactRegistry::new();
    registry.append(ArtifactEvent::Register {
        event_id: owners::id("register-ranker-baseline")?,
        manifest: baseline.clone(),
    })?;
    write_candidate_payload(
        CreateOnlyArtifactFile::create(root.join("baseline-payload"))?,
        &registry,
        &baseline.artifact_id,
        baseline_bytes,
    )?;
    let predecessor_head = registry.snapshot().head_digest;
    registry.append(ArtifactEvent::Register {
        event_id: owners::id("register-evaluated-ranker")?,
        manifest: manifest.clone(),
    })?;
    let payload_path = root.join("ranker-payload");
    write_candidate_payload(
        CreateOnlyArtifactFile::create(&payload_path)?,
        &registry,
        &manifest.artifact_id,
        &bytes,
    )?;
    let snapshot_path = root.join("registry-snapshot");
    let receipt = write_registry_snapshot(
        CreateOnlyArtifactFile::create(&snapshot_path)?,
        &registry,
        owners::digest("ranker-fixture-registry-binding"),
    )?;
    let current = current_view(root, snapshot_path.clone(), receipt, predecessor_head)?;
    let spec = PinnedCandidateSpec {
        registry_receipt: receipt,
        manifest,
    };
    assert!(
        PinnedCognitiveRanker::load_evaluated(
            owner.clone(),
            body_generation - 1,
            File::open(&snapshot_path)?,
            File::open(&payload_path)?,
            spec.clone(),
            model_pin.clone(),
            Arc::clone(&current),
            &selected,
        )
        .is_err()
    );
    let ranker = Arc::new(PinnedCognitiveRanker::load_evaluated(
        owner,
        body_generation,
        File::open(&snapshot_path)?,
        File::open(&payload_path)?,
        spec,
        model_pin.clone(),
        current,
        &selected,
    )?);
    assert_eq!(ranker.metrics(), Default::default());
    Ok(PreparedRanker {
        ranker,
        expected_order: vec![original_order[1].clone(), original_order[0].clone()],
        payload_digest: model_pin.payload_digest,
    })
}
