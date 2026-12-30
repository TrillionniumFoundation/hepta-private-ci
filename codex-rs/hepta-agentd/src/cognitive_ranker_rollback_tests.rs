//! Rollback of real owner-published predecessor bytes under a separately signed
//! fixture evaluation. These tests establish admission plumbing, not task gains.

use std::fs::File;

use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_intelligence_eval::admit_self_evolution_rollback_v1;
use codex_hepta_intelligence_eval::rollback_signing_payload_v1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_types::Generation;

use super::super::evaluation;
use super::super::owners;
use super::super::owners::id;
use super::*;
use crate::AgentdSharedReplayHostV1;
use crate::shared_terminal_clock::SharedTerminalClockV1;

struct OwnerRegistry(Mutex<LearningArtifactOwnerService>);
impl CurrentCognitiveRegistry for OwnerRegistry {
    fn current(&self) -> Result<VerifiedCurrentRegistryViewV1, String> {
        self.0
            .lock()
            .expect("artifact owner")
            .current_registry_view(now_ms())
            .map_err(|error| error.to_string())
    }
}

#[tokio::test]
async fn signed_rollback_restores_published_predecessor_at_fresh_generation_and_expires() {
    let (_root, store, items) = memory().await;
    let f = ranking_fixture(&items).await;
    let predecessor =
        f.a.with_writer(|writer| {
            AgentdSharedReplayHostV1::fit_bound_from_source(
                f.grant_a.clone(),
                writer,
                &f.request.training_dataset,
                TerminalCellProfileV1 {
                    artifact_id: id("baseline"),
                    producer_id: id("generator"),
                    generation: Generation::new(1).expect("predecessor generation"),
                    sensor_id: cognitive_sensor_id("lemon").expect("query"),
                    objective_digest: digest("native-objective"),
                    run_snapshot_digest: digest("native-run-snapshot"),
                    unit_profile_digest: digest("native-reward-units"),
                    action_ids: vec![
                        cognitive_action_id(&items[1]).expect("action"),
                        cognitive_action_id(&items[0]).expect("action"),
                        id("abstain"),
                    ],
                    minimum_samples_per_action: 1,
                },
                f.request.training_source_bindings.clone(),
                now_ms(),
            )
        })
        .expect("sole training owner")
        .expect("actual predecessor fit");
    let artifacts_root = f.root.path().join("rollback-artifacts");
    let mut artifact_owner = owners::artifact_owner(&artifacts_root, now_ms());
    let request = owners::publication_request(&predecessor, now_ms());
    let published = f
        .host_a
        .publish_with_ledger_check(
            predecessor.clone(),
            &mut artifact_owner,
            request,
            SharedTerminalClockV1::NativeMilliseconds,
            |candidate, _| {
                f.a.with_writer(|writer| candidate.revalidate_ledger(writer, now_ms()))
                    .expect("sole training owner")
            },
        )
        .await
        .expect("durable predecessor publication");
    let receipt = published.receipt().clone();
    let evaluation_root = f.root.path().join("rollback-evaluation");
    std::fs::create_dir(&evaluation_root).expect("separate holdout owner");
    let snapshot =
        f.b.with_writer(|writer| writer.snapshot().expect("evaluation snapshot"))
            .expect("sole evaluation owner");
    let (_, selection) = evaluation::qualify_with_predecessor(
        &evaluation_root,
        &f.request.candidate,
        &f.request.evaluation_dataset,
        &snapshot,
        &f.sign_b,
        predecessor.artifact().artifact_digest,
    );
    let regression = digest("explicit fixture regression observation");
    let evidence = f.sign_b.sign(
        LearningEvidenceRoleV1::Evaluator,
        &rollback_signing_payload_v1(&selection, regression).expect("rollback payload"),
    );
    let rollback = admit_self_evolution_rollback_v1(
        &selection,
        regression,
        &evidence,
        &f.sign_b.verifier,
        super::super::super::now_pair().expect("clock").1,
    )
    .expect("independently signed rollback");
    assert_eq!(
        rollback.rollback_generation(),
        Generation::new(3).expect("fresh generation")
    );
    let admission = Admission::new(&f);
    let original_time = admission.now.load(Ordering::SeqCst);
    let artifact = predecessor.artifact();
    let bytes = encode_tabular_payload_v1(artifact).expect("predecessor payload");
    let pin = TabularPayloadPinV1 {
        payload_digest: Digest32::of_bytes(&bytes),
        artifact_digest: artifact.artifact_digest,
        objective_digest: artifact.objective_digest,
        dataset_digest: artifact.dataset_digest,
        sensor_core_digest: artifact.sensor_core_digest,
        training_profile_digest: artifact.training_profile_digest,
        generation: artifact.generation,
    };
    assert_ne!(pin.payload_digest, pin.artifact_digest);
    let view = artifact_owner
        .current_registry_view(now_ms())
        .expect("CURRENT");
    let selected = PinnedCandidateSpec {
        registry_receipt: view.receipt(),
        manifest: view
            .registry()
            .manifest(&artifact.artifact_id)
            .expect("published predecessor")
            .clone(),
    };
    let snapshot_path = std::fs::read_dir(artifacts_root.join("registries"))
        .expect("registries")
        .map(|entry| entry.expect("entry").path())
        .find(|path| {
            path.file_name()
                .expect("name")
                .to_string_lossy()
                .starts_with(&format!("{}-", receipt.registry_head_digest))
        })
        .expect("exact snapshot");
    let payload_path = artifacts_root.join("payloads").join(format!(
        "{}-{}.bin",
        artifact.artifact_id, pin.payload_digest
    ));
    let current: Arc<dyn CurrentCognitiveRegistry> =
        Arc::new(OwnerRegistry(Mutex::new(artifact_owner)));
    let reload = |generation| {
        PinnedCognitiveRanker::load_evaluated_rollback(
            owner(),
            generation,
            File::open(&snapshot_path).expect("snapshot"),
            File::open(&payload_path).expect("payload"),
            selected.clone(),
            pin.clone(),
            Arc::clone(&current),
            &rollback,
            admission.clone(),
            evaluation_owner(&f),
        )
    };
    assert!(
        reload(1).is_err(),
        "rollback cannot resurrect the predecessor runtime generation"
    );
    let ranker = Arc::new(reload(3).expect("live exact predecessor loader"));
    let read = crate::cognitive_context::read(&store, &owner(), 3, "lemon", 1, Some(&ranker))
        .await
        .expect("ordinary rollback read");
    assert_eq!(read.items, vec![items[1].clone()]);
    drop(ranker);
    let ranker = Arc::new(reload(3).expect("reopened predecessor bytes"));
    admission
        .now
        .store(f.sign_b.now + 300_000_001, Ordering::SeqCst);
    assert!(
        ranker.revalidate().is_err(),
        "expired rollback closes consumption"
    );
    assert_eq!(ranker.metrics().revalidation_failures, 1);
    assert!(
        reload(3).is_err(),
        "expired rollback also closes cold loading"
    );
    // A new explicit load after restoring this fixture clock is separate from
    // the closed cache. It must still reject a subsequently corrected dataset.
    admission.now.store(original_time, Ordering::SeqCst);
    let current_ranker = reload(3).expect("fresh live rollback load");
    let corrected_at = super::currentness::correct_evaluation(&f);
    admission.now.store(corrected_at, Ordering::SeqCst);
    rollback
        .revalidate_current(&f.sign_b.verifier, corrected_at)
        .expect("rollback role token alone is still live");
    assert!(
        current_ranker.revalidate().is_err(),
        "rollback shares the current evaluation cut"
    );
    assert_eq!(current_ranker.metrics().revalidation_failures, 1);
    assert!(
        reload(3).is_err(),
        "corrected evaluation also closes rollback cold loading"
    );
    assert_eq!(std::fs::read(payload_path).expect("stored payload"), bytes);
}
