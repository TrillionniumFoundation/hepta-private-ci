//! Explicit qualification fixture: fit real Bellman cells, persist their real
//! artifact, and verify signed fixture CURRENT through the original loader.
//! This does not certify production training data or a task utility profile.

use std::fs::File;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_bellman_operator::TabularOperatorArtifactV1;
use codex_hepta_bellman_operator::TabularOperatorPlanV1;
use codex_hepta_bellman_operator::TabularOperatorSampleV1;
use codex_hepta_bellman_operator::TabularPayloadPinV1;
use codex_hepta_bellman_operator::encode_tabular_payload_v1;
use codex_hepta_bellman_operator::fit_tabular_operator_strict_v2;
use codex_hepta_contracts::AgentId;
use codex_hepta_learning_artifacts::ArtifactEvent;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactManifest;
use codex_hepta_learning_artifacts::ArtifactRegistry;
use codex_hepta_learning_artifacts::CreateOnlyArtifactFile;
use codex_hepta_learning_artifacts::PinnedCandidateSpec;
use codex_hepta_learning_artifacts::RegistrySnapshotReceipt;
use codex_hepta_learning_artifacts::StateChange;
use codex_hepta_learning_artifacts::VerifiedCurrentRegistryViewV1;
use codex_hepta_learning_artifacts::write_candidate_payload;
use codex_hepta_learning_artifacts::write_registry_snapshot;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use crate::CognitiveContextItem;
use crate::CurrentCognitiveRegistry;
use crate::PinnedCognitiveRanker;
use crate::cognitive_action_id;
use crate::cognitive_ranker::verified_fixture_current_view;
use crate::cognitive_sensor_id;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("fixture ID")
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

pub(super) struct CurrentView(
    pub(super) Mutex<Option<(PathBuf, RegistrySnapshotReceipt, Digest32)>>,
);

impl CurrentCognitiveRegistry for CurrentView {
    fn current(&self) -> Result<VerifiedCurrentRegistryViewV1, String> {
        let current = self.0.lock().expect("fixture CURRENT");
        let (path, receipt, predecessor) = current.as_ref().ok_or("CURRENT withdrawn")?;
        verified_fixture_current_view(
            File::open(path).map_err(|error| error.to_string())?,
            *receipt,
            *predecessor,
        )
    }
}

pub(super) struct RankFixture {
    directory: tempfile::TempDir,
    registry: ArtifactRegistry,
    pub(super) current: Arc<CurrentView>,
    pub(super) ranker: Arc<PinnedCognitiveRanker>,
    pub(super) model: TabularOperatorArtifactV1,
    pub(super) pin: TabularPayloadPinV1,
}

impl RankFixture {
    pub(super) fn new(owner: AgentId, items: &[CognitiveContextItem], raw_targets: &[i64]) -> Self {
        assert_eq!(items.len(), raw_targets.len());
        let directory = tempfile::tempdir().expect("actual artifact directory");
        let sensor = cognitive_sensor_id("lemon").expect("original query encoder");
        let actions: Vec<_> = items
            .iter()
            .map(|item| cognitive_action_id(item).expect("original action encoder"))
            .collect();
        let model = fit_tabular_operator_strict_v2(TabularOperatorPlanV1 {
            artifact_id: id("memory-value-fixture"),
            producer_id: id("memory-value-trainer"),
            generation: Generation::new(1).expect("generation"),
            objective_digest: digest("fixture-rank-objective"),
            dataset_digest: digest("fixture-dataset"),
            sensor_core_digest: digest("exact-query-revision-v1"),
            training_profile_digest: digest("strict-table-v1"),
            minimum_samples_per_cell: 2,
            sensor_ids: vec![sensor.clone()],
            action_ids: actions.clone(),
            samples: actions
                .iter()
                .zip(raw_targets)
                .enumerate()
                .flat_map(|(index, (action, target))| {
                    let sensor = sensor.clone();
                    [0, 1].map(move |replicate| TabularOperatorSampleV1 {
                        sample_id: id(&format!("sample-{index}-{replicate}")),
                        sensor_id: sensor.clone(),
                        action_id: action.clone(),
                        target: FixedQ32::from_raw(*target),
                        evidence_digest: digest(&format!("sample-evidence-{index}-{replicate}")),
                    })
                })
                .collect(),
        })
        .expect("fit original Bellman model");
        let bytes = encode_tabular_payload_v1(&model).expect("original payload encoding");
        let pin = TabularPayloadPinV1 {
            payload_digest: Digest32::of_bytes(&bytes),
            artifact_digest: model.artifact_digest,
            objective_digest: model.objective_digest,
            dataset_digest: model.dataset_digest,
            sensor_core_digest: model.sensor_core_digest,
            training_profile_digest: model.training_profile_digest,
            generation: model.generation,
        };
        let manifest = ArtifactManifest {
            artifact_id: model.artifact_id.clone(),
            kind: ArtifactKind::Policy,
            generation: model.generation,
            predecessor_id: None,
            content_digest: pin.payload_digest,
            objective_digest: pin.objective_digest,
            support_digest: pin.dataset_digest,
            producer_id: id("memory-value-trainer"),
            compatibility_digest: digest("memory-value-consumer"),
            encoded_size_bytes: u64::try_from(bytes.len()).expect("payload length"),
        };
        let mut registry = ArtifactRegistry::new();
        registry
            .append(ArtifactEvent::Register {
                event_id: id("register-memory-value"),
                manifest: manifest.clone(),
            })
            .expect("actual registry registration");
        let payload = directory.path().join("payload");
        write_candidate_payload(
            CreateOnlyArtifactFile::create(&payload).expect("create payload"),
            &registry,
            &manifest.artifact_id,
            &bytes,
        )
        .expect("persist original payload");
        let snapshot = directory.path().join("snapshot");
        let receipt = write_registry_snapshot(
            CreateOnlyArtifactFile::create(&snapshot).expect("create snapshot"),
            &registry,
            digest("fixture-host-binding"),
        )
        .expect("persist original registry");
        let current = Arc::new(CurrentView(Mutex::new(Some((
            snapshot.clone(),
            receipt,
            Digest32::ZERO,
        )))));
        let ranker = Arc::new(
            PinnedCognitiveRanker::load(
                owner,
                /*body_generation*/ 1,
                File::open(snapshot).expect("open original snapshot"),
                File::open(payload).expect("open original payload"),
                PinnedCandidateSpec {
                    registry_receipt: receipt,
                    manifest,
                },
                pin.clone(),
                current.clone(),
            )
            .expect("original loader verifies exact pin and signed CURRENT"),
        );
        Self {
            directory,
            registry,
            current,
            ranker,
            model,
            pin,
        }
    }

    pub(super) fn revoke(&mut self) {
        let predecessor = self.registry.snapshot().head_digest;
        self.registry
            .append(ArtifactEvent::Revoke(StateChange {
                event_id: id("revoke-memory-value"),
                artifact_id: self.model.artifact_id.clone(),
                evaluator_id: id("fixture-independent-evaluator"),
                reason_digest: digest("withdrawn"),
            }))
            .expect("actual artifact revocation");
        let snapshot = self.directory.path().join("revoked-snapshot");
        let receipt = write_registry_snapshot(
            CreateOnlyArtifactFile::create(&snapshot).expect("create revoked snapshot"),
            &self.registry,
            digest("fixture-host-binding"),
        )
        .expect("persist revoked registry");
        *self.current.0.lock().expect("current fixture") = Some((snapshot, receipt, predecessor));
    }
}
