//! Synthetic calibration/protocol fixtures, actual owner-fenced numerical work
//! and actual pinned file loads. These fixtures claim no calibration result or
//! authenticated artifact publication; publication has separate owner tests.
use std::fs::File;

use codex_hepta_learning_artifacts::*;
use codex_hepta_types::FixedQ32;

use super::*;
use crate::terminal_head_update::prepare_terminal_head_update_v1;
use crate::terminal_head_update::test_support::Fixture;
use crate::terminal_head_update::test_support::budget;
pub(super) use crate::terminal_head_update::test_support::digest;
pub(super) use crate::terminal_head_update::test_support::id;
use crate::terminal_head_update::test_support::owners::now_ms;

pub(super) struct SuccessorFixture {
    pub base: Fixture,
    pub prepared: PreparedTerminalHeadUpdateV1,
    pub iteration: LearningIterationRequestV1,
    pub owners: LearningIterationOwnersV1,
    pub frozen: FrozenLearningScopeV2,
    pub manifests: [ArtifactManifest; 8],
    pub payloads: [Vec<u8>; 8],
    pub calibration: ValidatedArtifactManifestV2,
    pub now: u64,
}

impl SuccessorFixture {
    pub fn new() -> Self {
        Self::with_source_edit(|_| {})
    }

    pub fn with_source_edit(edit: impl FnOnce(&mut CellCompatibilityBundleV1)) -> Self {
        let mut base = Fixture::new(&[FixedQ32::ONE]);
        let now = now_ms().expect("native clock");
        let profiles = terminal_head_source_profiles_v1(&base.definition, &base.head)
            .expect("actual source profiles");
        let numeric = Digest32::of_bytes(&profiles.numeric);
        let output = Digest32::of_bytes(&profiles.output);
        let composition = terminal_single_head_composition_bytes_v1(
            &base.head,
            &base.profile.action_ids,
            numeric,
            output,
        )
        .expect("explicit head layout");
        let evaluation = b"test-only frozen future-window protocol; no evaluation result".to_vec();
        let mut source = CellCompatibilityBundleV1 {
            artifact_id: id("bundle:original"),
            generation: base.head.generation(),
            components: CellBundleComponentsV1 {
                base: base.definition.runtime.weights_digest,
                organ_adapter: None,
                cell_adapter: None,
                heads: base.head.head_digest(),
                composition: Digest32::of_bytes(&composition),
                encoder: base.head.encoder_digest(),
                tokenizer: base.definition.runtime.tokenizer_digest,
                normalizer: base.definition.runtime.normalization_digest,
                calibration: base
                    .definition
                    .runtime
                    .calibration
                    .calibration_artifact_digest,
                numeric_profile: numeric,
                output_schema: output,
                state_schema: base.definition.state_schema_digest,
                state_semantics: Digest32::of_bytes(&profiles.state),
            },
            training_lineage: None,
            rollback_predecessor: None,
        };
        edit(&mut source);
        base.definition.bundle_digest = source.digest().expect("actual source preimage");
        base.profile.base_bundle_digest = base.definition.bundle_digest;
        let iteration = LearningIterationRequestV1 {
            operation_id: id("test:compose-operation"),
            principal_id: id("test:principal"),
            agent_id: base.profile.scope.agent_id.clone(),
            cell_id: base.profile.scope.cell_id.clone(),
            source_run_id: base.profile.scope.run_id.clone(),
            completed_task_receipt: digest("test:completed-task"),
            selected_artifact_digest: base.profile.selected_artifact_digest,
            evaluation_profile: Digest32::of_bytes(&evaluation),
            selected_bundle: source.clone(),
            envelope: IterationEnvelopeV1 {
                envelope_id: id("test:iteration-window"),
                base_commit: digest("test:commit"),
                base_tree: digest("test:tree"),
                objective_digest: digest("native-objective"),
                grammar_digest: digest("mutation-grammar"),
                maximum_files: 1,
                maximum_diff_bytes: 1024,
                maximum_candidates: 1,
                maximum_parallel_sandboxes: 1,
                expiry_unix_seconds: now / 1000 + 60,
            },
            budget: LearningIterationBudgetV1 {
                maximum_dataset_rows: 10,
                maximum_dataset_bytes: 1_000_000,
                maximum_training_steps: 1,
                maximum_training_milliseconds: 10_000,
                maximum_artifact_bytes: 4096,
            },
        };
        let owners = LearningIterationOwnersV1 {
            evidence_trust_digest: digest("test:iteration-trust"),
            experience: id("owner:experience"),
            dataset: id("owner:dataset"),
            trainer: id("native-cell-producer"),
            evaluator: id("owner:evaluator"),
            proposal: id("owner:proposal"),
            selector: id("owner:selector"),
            next_use_observer: id("owner:observer"),
        };
        let mut port = base.port();
        let request = port.request(id("test:compose-proposal"), budget());
        // Freeze the actual protocol and update rule before training.
        let frozen = FrozenLearningScopeV2::freeze(
            &iteration,
            &owners,
            LearningUpdateScopeV2::Cell,
            request.credit_profile_digest,
        )
        .expect("original frozen scope");
        let prepared = prepare_terminal_head_update_v1(
            &base.definition,
            &base.cell_owner(),
            &mut port,
            &request,
        )
        .expect("original Cell fences")
        .expect("actual numerical proposal");
        drop(port);
        let calibration_bytes =
            b"test-only opaque calibration payload; no passing metrics asserted".to_vec();
        let calibration = validate_artifact_manifest_v2(
            LearningArtifactManifestV2 {
                artifact_id: id("profile:calibration-next"),
                kind: ArtifactKind::Policy,
                generation: prepared.head().generation(),
                provenance_mode: ProvenanceModeV1::DatasetDerived,
                source_dataset_digests: vec![digest("test:calibration-dataset")],
                lineage_digests: vec![
                    prepared.head().head_digest(),
                    prepared.original_definition_digest(),
                    iteration.evaluation_profile,
                    source.components.numeric_profile,
                    source.components.output_schema,
                    source.components.state_semantics,
                ],
                predecessor_ids: vec![],
                rollback_predecessor: None,
                bytes_digest: Digest32::of_bytes(&calibration_bytes),
                encoded_size_bytes: calibration_bytes.len() as u64,
                training_code_digest: digest("test:calibrator-code"),
                runtime_tuple_digest: prepared.runtime_digest(),
                device_profile_digest: prepared.device_digest(),
                objective_class_digest: digest("native-objective"),
                compatibility_digest: digest("test:calibration-contract"),
                schema_profile_digest: digest("test:calibration-schema"),
                normalization_digest: prepared.normalization_digest(),
                producer_id: owners.evaluator.clone(),
                created_at: now,
                expires_at: now + 60_000,
            },
            now,
        )
        .expect("declared calibration manifest");
        let payloads = [
            source.canonical_bytes().expect("source bytes"),
            prepared.payload().to_vec(),
            composition,
            evaluation,
            calibration_bytes,
            profiles.numeric,
            profiles.output,
            profiles.state,
        ];
        let manifests = [
            manifest(
                "bundle:original",
                ArtifactKind::Model,
                source.generation,
                &payloads[0],
            ),
            ArtifactManifest {
                artifact_id: prepared.artifact_id().clone(),
                kind: ArtifactKind::Parameters,
                generation: prepared.head().generation(),
                predecessor_id: None,
                content_digest: prepared.head().head_digest(),
                objective_digest: digest("native-objective"),
                support_digest: digest("test:prepared-support"),
                producer_id: prepared.producer_id().clone(),
                compatibility_digest: prepared.candidate().credit_profile_digest,
                encoded_size_bytes: payloads[1].len() as u64,
            },
            manifest(
                "profile:composition",
                ArtifactKind::Policy,
                source.generation,
                &payloads[2],
            ),
            manifest(
                "profile:evaluation",
                ArtifactKind::Policy,
                source.generation,
                &payloads[3],
            ),
            calibration_projection(&calibration),
            manifest(
                "profile:numeric",
                ArtifactKind::Policy,
                source.generation,
                &payloads[5],
            ),
            manifest(
                "profile:output",
                ArtifactKind::Policy,
                source.generation,
                &payloads[6],
            ),
            manifest(
                "profile:state",
                ArtifactKind::Policy,
                source.generation,
                &payloads[7],
            ),
        ];
        Self {
            base,
            prepared,
            iteration,
            owners,
            frozen,
            manifests,
            payloads,
            calibration,
            now,
        }
    }

    /// Real storage/decoder paths, with a single retained registry receipt.
    pub fn load(&self, label: &str) -> [LoadedPinnedCandidate; 8] {
        let root = self.base.root.path().join(label);
        std::fs::create_dir(&root).expect("material directory");
        let mut registry = ArtifactRegistry::new();
        for (index, manifest) in self.manifests.iter().enumerate() {
            registry
                .append(ArtifactEvent::Register {
                    event_id: id(&format!("material:{index}")),
                    manifest: manifest.clone(),
                })
                .expect("original registry append");
        }
        let snapshot = root.join("registry");
        let receipt = write_registry_snapshot(
            CreateOnlyArtifactFile::create(&snapshot).expect("create snapshot"),
            &registry,
            digest("test:pinned-material-cohort"),
        )
        .expect("actual snapshot write");
        std::array::from_fn(|index| {
            let path = root.join(format!("payload-{index}"));
            write_candidate_payload(
                CreateOnlyArtifactFile::create(&path).expect("create payload"),
                &registry,
                &self.manifests[index].artifact_id,
                &self.payloads[index],
            )
            .expect("actual immutable payload write");
            load_pinned_candidate(
                File::open(&snapshot).expect("open snapshot"),
                File::open(path).expect("open payload"),
                PinnedCandidateSpec {
                    registry_receipt: receipt,
                    manifest: self.manifests[index].clone(),
                },
            )
            .expect("actual strict pinned load")
        })
    }

    pub fn context<'a>(
        &'a self,
        loaded: &'a [LoadedPinnedCandidate; 8],
    ) -> TerminalHeadSuccessorContextV1<'a> {
        TerminalHeadSuccessorContextV1 {
            source_bundle: &loaded[0],
            original_definition: &self.base.definition,
            original_head: &self.base.head,
            iteration: &self.iteration,
            owners: &self.owners,
            frozen_scope: &self.frozen,
        }
    }

    pub fn materials<'a>(
        &'a self,
        loaded: &'a [LoadedPinnedCandidate; 8],
    ) -> TerminalHeadSuccessorMaterialsV1<'a> {
        TerminalHeadSuccessorMaterialsV1 {
            head: &loaded[1],
            composition: &loaded[2],
            evaluation_profile: &loaded[3],
            calibration: &loaded[4],
            calibration_manifest: &self.calibration,
            numeric_profile: &loaded[5],
            output_schema: &loaded[6],
            state_semantics: &loaded[7],
            calibration_schema_digest: digest("test:calibration-schema"),
            successor_artifact_id: id("bundle:candidate"),
            now_unix_millis: self.now,
        }
    }

    pub fn replace_payload(&mut self, index: usize, bytes: Vec<u8>) {
        self.manifests[index].content_digest = Digest32::of_bytes(&bytes);
        self.manifests[index].encoded_size_bytes = bytes.len() as u64;
        self.payloads[index] = bytes;
    }

    pub fn amend_calibration(&mut self, amend: impl FnOnce(&mut LearningArtifactManifestV2)) {
        let mut manifest = self.calibration.manifest.clone();
        amend(&mut manifest);
        self.calibration =
            validate_artifact_manifest_v2(manifest, self.now).expect("valid altered manifest");
        self.manifests[4] = calibration_projection(&self.calibration);
    }
}

fn manifest(
    name: &str,
    kind: ArtifactKind,
    generation: codex_hepta_types::Generation,
    bytes: &[u8],
) -> ArtifactManifest {
    ArtifactManifest {
        artifact_id: id(name),
        kind,
        generation,
        predecessor_id: None,
        content_digest: Digest32::of_bytes(bytes),
        objective_digest: digest("native-objective"),
        support_digest: digest("test:material-support"),
        producer_id: id("test:material-producer"),
        compatibility_digest: digest("test:material-contract"),
        encoded_size_bytes: bytes.len() as u64,
    }
}

fn calibration_projection(value: &ValidatedArtifactManifestV2) -> ArtifactManifest {
    let m = &value.manifest;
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
        support_digest: value.manifest_digest,
        producer_id: m.producer_id.clone(),
        compatibility_digest: m.compatibility_digest,
        encoded_size_bytes: m.encoded_size_bytes,
    }
}
