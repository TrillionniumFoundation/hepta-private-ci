#![cfg(test)]

//! Real canonical owner and signed publication fixtures with original trained
//! formal-01 parameters. The trusted test resolver makes no language claim.

use pretty_assertions::assert_eq;

use crate::InventoryCellBundleCandidateV1;
use crate::InventoryCellFeatureBindingV1;
use crate::InventoryCellReleaseHostV1;
use crate::inventory_cell_control_test_support::ControlFixture;
use crate::inventory_cell_release::test_support::fixture_config_for_scope;
use crate::inventory_cell_release::test_support::fixture_manifest_template;
use crate::inventory_cell_release::test_support::fixture_selection;
use crate::inventory_cell_release::test_support::prepare_bound_request;
use crate::inventory_cell_release::test_support::selection_trust;
use codex_hepta_cognitive_types::InventoryCellKindV1;
use codex_hepta_cognitive_types::InventoryCellRequestV1;
use codex_hepta_cognitive_types::hnmf::ContractDigestV1;
use codex_hepta_cognitive_types::hnmf::ContractGenerationV1;
use codex_hepta_cognitive_types::hnmf::ContractIdV1;
use codex_hepta_learning_artifacts::ArtifactSelectionVerifierV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactOwnerServiceConfigV1;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::InventoryCellOwnerSnapshotV1;
use codex_hepta_memory::InventoryCellRecordV1;
use codex_hepta_memory::InventoryCellWriteModeV1;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use std::fs::File;
use std::sync::Arc;
use std::sync::Mutex;

#[derive(Deserialize)]
pub(crate) struct DataBinding {
    pub kind: InventoryCellKindV1,
    pub key: ContractIdV1,
    pub training_source: ContractDigestV1,
    pub features: Vec<f32>,
}
#[derive(Deserialize)]
pub(crate) struct OriginalData {
    pub records: Vec<InventoryCellRecordV1>,
    pub bindings: Vec<DataBinding>,
    pub semantic_json: String,
    pub skill_json: String,
    semantic_artifact_sha256: ContractDigestV1,
    skill_artifact_sha256: ContractDigestV1,
}
impl OriginalData {
    pub fn read() -> Self {
        let data: Self = serde_json::from_str(include_str!(
            "../tests/fixtures/inventory/formal-731-owner.json"
        ))
        .unwrap();
        assert_eq!(
            Digest32::of_bytes(data.semantic_json.as_bytes()),
            data.semantic_artifact_sha256.digest()
        );
        assert_eq!(
            Digest32::of_bytes(data.skill_json.as_bytes()),
            data.skill_artifact_sha256.digest()
        );
        data
    }
    pub async fn import(&self, fixture: &ControlFixture) {
        for row in &self.records {
            fixture
                .store
                .write_inventory_cell(
                    &fixture.access(),
                    &CognitiveScope::AgentPrivate,
                    row,
                    InventoryCellWriteModeV1::Create,
                )
                .await
                .unwrap();
        }
    }
    pub fn bindings(
        &self,
        snapshot: &InventoryCellOwnerSnapshotV1,
    ) -> Vec<InventoryCellFeatureBindingV1> {
        self.bindings
            .iter()
            .map(|row| InventoryCellFeatureBindingV1 {
                kind: row.kind,
                key: row.key.clone(),
                training_source: row.training_source,
                owner_source: snapshot.current(&row.key, row.kind).unwrap().source_id,
                features: row.features.clone(),
            })
            .collect()
    }
    pub fn candidate(
        &self,
        snapshot: &InventoryCellOwnerSnapshotV1,
        generation: u64,
    ) -> Result<InventoryCellBundleCandidateV1, String> {
        InventoryCellBundleCandidateV1::from_owner_snapshot(
            snapshot,
            ContractGenerationV1::new(generation).unwrap(),
            self.semantic_json.as_bytes(),
            self.skill_json.as_bytes(),
            self.bindings(snapshot),
        )
    }
}

pub(crate) async fn snapshot(fixture: &ControlFixture) -> InventoryCellOwnerSnapshotV1 {
    fixture
        .store
        .inventory_cell_snapshot(
            &fixture.access(),
            &CognitiveScope::AgentPrivate,
            now_unix_seconds().unwrap(),
        )
        .await
        .unwrap()
}
pub(crate) fn key(kind: &str, index: usize) -> ContractIdV1 {
    ContractIdV1::new(format!("inventory:{kind}:{index}")).unwrap()
}
pub(crate) fn request(owner: &InventoryCellOwnerSnapshotV1) -> InventoryCellRequestV1 {
    InventoryCellRequestV1 {
        schema: "hepta.memory.inventory-request.v1".to_string(),
        query_id: ContractIdV1::new("query:inventory-control").unwrap(),
        scope: owner.scope().clone(),
        text: "Trusted integration resolver; not language evidence".to_string(),
        at: 15,
        since: 10,
        max_cells: 3,
        max_hops: 3,
        max_steps: 4,
    }
}

pub(crate) struct InventoryReleaseFixture {
    pub directory: tempfile::TempDir,
    pub service: Arc<Mutex<LearningArtifactOwnerService>>,
    pub host: Arc<InventoryCellReleaseHostV1>,
    pub initial_request: LearningArtifactPublishRequestV1,
    pub config: LearningArtifactOwnerServiceConfigV1,
}
impl InventoryReleaseFixture {
    pub fn new(snapshot: &InventoryCellOwnerSnapshotV1, data: &OriginalData) -> Self {
        let directory = crate::inventory_cell_control_test_support::private_tempdir();
        let now = now_unix_seconds().unwrap() as u64;
        let config =
            fixture_config_for_scope(snapshot.scope(), directory.path().to_path_buf(), now);
        let service = Arc::new(Mutex::new(
            LearningArtifactOwnerService::open(config.clone()).unwrap(),
        ));
        let verifier =
            ArtifactSelectionVerifierV1::new(selection_trust(&config), &config.trust).unwrap();
        let host = Arc::new(InventoryCellReleaseHostV1::new(
            Arc::clone(&service),
            verifier,
        ));
        let candidate = data.candidate(snapshot, /*generation*/ 1).unwrap();
        let mut template = fixture_manifest_template(
            &config,
            /*generation*/ 1,
            Digest32::of_bytes(b"native-import-integration-fixture"),
        );
        template.device_profile_digest = Digest32::of_bytes(b"test-cpu-f32-factored");
        let manifest = candidate.bind_manifest(template).unwrap();
        let initial_request = prepare_bound_request(
            &service,
            &config,
            manifest,
            candidate.bytes().to_vec(),
            /*generation*/ 1,
        );
        let fixture = Self {
            directory,
            service,
            host,
            initial_request,
            config,
        };
        fixture
            .host
            .publish(fixture.initial_request.clone(), snapshot)
            .unwrap();
        fixture
            .install(&fixture.host, &fixture.initial_request)
            .unwrap();
        fixture
    }
    pub fn install(
        &self,
        host: &InventoryCellReleaseHostV1,
        request: &LearningArtifactPublishRequestV1,
    ) -> Result<(), String> {
        let now = now_unix_seconds().unwrap() as u64;
        let current = self
            .service
            .lock()
            .unwrap()
            .current_registry_view(now)
            .map_err(|error| error.to_string())?;
        let signed = fixture_selection(&self.service, &self.config, request, &current);
        let verifier =
            ArtifactSelectionVerifierV1::new(selection_trust(&self.config), &self.config.trust)
                .map_err(|error| error.to_string())?;
        verifier
            .verify(&signed, &current, now)
            .map_err(|error| error.to_string())?;
        let receipt = current.receipt();
        let registry = self.directory.path().join("registries").join(format!(
            "{}-{}.snapshot",
            receipt.head_digest, receipt.file_digest
        ));
        let manifest = &request.admission.validated_manifest.manifest;
        let payload = self.directory.path().join("payloads").join(format!(
            "{}-{}.bin",
            manifest.artifact_id, manifest.bytes_digest
        ));
        host.install_selected(
            File::open(registry).map_err(|error| error.to_string())?,
            File::open(payload).map_err(|error| error.to_string())?,
            signed,
            request.admission.clone(),
        )
    }
}

pub(crate) fn now_unix_seconds() -> Result<i64, crate::AgentdError> {
    let seconds = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map_err(|error| crate::AgentdError::Protocol(error.to_string()))?
        .as_secs();
    i64::try_from(seconds)
        .map_err(|_| crate::AgentdError::Protocol("fixture clock exceeds i64 seconds".to_string()))
}
