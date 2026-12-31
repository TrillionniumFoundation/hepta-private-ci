//! Two separately loaded actual current head handles, one for physical
//! execution and one for the existing semantic/strict-update host.
use codex_hepta_agentd::*;
use codex_hepta_learning_artifacts::*;
use codex_hepta_neuron::HeadLearningContractV1;
use codex_hepta_types::Digest32;
use crate::TestResult;
use crate::cell_support::{self, digest, id};
use crate::q24_artifacts::Q24Artifacts;
use crate::q24_publication::{self, LIVE_MS, Q, milliseconds};

pub struct CurrentLearning {
    pub head: LoadedPublishedCellHeadV1,
    pub semantics: LoadedCellHeadSemanticRecordV1,
    pub selection: SignedArtifactSelectionV1,
    pub contract: HeadLearningContractV1,
}

impl CurrentLearning {
    pub fn load(fixture: &mut Q24Artifacts) -> TestResult<Self> {
        let now = milliseconds()?;
        let declared = PreparedCellHeadSemanticRecordV1::declare(
            &fixture.artifacts, &fixture.bundles, &mut fixture.head,
            id("fixture:producer"), vec![id("left"), id("right")], Q, now,
        )?;
        let contract = declared.contract().clone();
        let payload = declared.payload().to_vec();
        let manifest = LearningArtifactManifestV2 {
            artifact_id: id("artifact:native-q24-live-semantics"), kind: ArtifactKind::Parameters,
            generation: contract.generation, provenance_mode: ProvenanceModeV1::DatasetDerived,
            source_dataset_digests: declared.source_dataset_digests().to_vec(),
            lineage_digests: declared.required_lineage_digests().to_vec(),
            predecessor_ids: vec![], rollback_predecessor: None,
            bytes_digest: Digest32::of_bytes(&payload), encoded_size_bytes: payload.len() as u64,
            training_code_digest: digest("fixture:q24-semantic-code"),
            runtime_tuple_digest: digest("fixture:q24-semantic-runtime"),
            device_profile_digest: digest("fixture:q24-semantic-host"),
            objective_class_digest: contract.objective_digest,
            compatibility_digest: contract.digest()?, schema_profile_digest: cell_head_semantic_record_schema_v1(),
            normalization_digest: contract.normalization_digest, producer_id: id("fixture:producer"),
            created_at: now, expires_at: now + LIVE_MS,
        };
        let request = q24_publication::publication_request(
            &fixture.publication, &fixture.artifacts, manifest, payload.clone(), now,
        )?;
        let manifest = request.admission.validated_manifest.clone();
        declared.publish(&mut fixture.artifacts, &fixture.bundles, &mut fixture.head, request, now)?;

        // Publication advances the true registry CURRENT. Refresh actual
        // signed selections before loading either physical parameter cache.
        fixture.renew_selections()?;
        let now = milliseconds()?;
        let selection = fixture.selector.sign(&fixture.artifacts,
            &manifest.manifest.artifact_id, now, fixture.created_at + LIVE_MS);
        let head_files = fixture.publication.files_for_payload_at(&fixture.artifacts,
            &fixture.head_manifest.manifest.artifact_id, fixture.head_manifest.manifest.bytes_digest, now);
        let mut head = LoadedPublishedCellHeadV1::load(&fixture.artifacts, head_files.0, head_files.1,
            fixture.head_manifest.clone(), &cell_support::source(), now)?;
        let files = fixture.publication.files_for_payload_at(&fixture.artifacts,
            &manifest.manifest.artifact_id, Digest32::of_bytes(&payload), now);
        let semantics = LoadedCellHeadSemanticRecordV1::load(&fixture.artifacts,
            &fixture.bundles, &mut head, (&fixture.selector.verifier, &selection), files, now)?;
        Ok(Self { head, semantics, selection, contract })
    }
}
