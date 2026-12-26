//! Durable original parameter owner for the managed Reader integration.
//! Keys, clock 20, external identity bytes and calibration are explicit fixtures.
use super::*;
use codex_hepta_infer_worker_host::LoadedSequenceHeadV1;
use codex_hepta_infer_worker_host::SequenceReaderProviderV1;
use codex_hepta_learning_artifacts::*;
use std::fs::File;
use std::fs::OpenOptions;
use std::os::unix::fs::OpenOptionsExt;
use std::path::Path;

#[path = "../mem_credit_native/artifacts.rs"]
mod artifacts;
type Result<T> = issuer::Result<T>;
fn checked<T, E: std::fmt::Debug>(value: std::result::Result<T, E>) -> Result<T> {
    value.map_err(|error| format!("parameter fixture rejected: {error:?}").into())
}
mod files {
    pub fn create_dir(path: &std::path::Path) -> super::Result<()> {
        std::fs::create_dir(path)?;
        Ok(())
    }
}

pub(super) struct SelectedTask {
    target: CellScopeV1,
    verifier: ArtifactSelectionVerifierV1,
    signed: SignedArtifactSelectionV1,
}

pub(super) struct OwnedParameters {
    pub(super) parameters: Arc<Mutex<AgentdCellParameterJournalV1<FileAnchorWitnessStore>>>,
    pub(super) origin_scope: CellScopeV1,
    pub(super) definition: CellDefinitionV1,
    pub(super) material: reader::ParameterMaterial,
    pub(super) bundle: CellParameterBundleV1,
    compatibility: CellCompatibilityBundleV1,
    receipt: CellParameterBundleReceiptV1,
    manifests: [LearningArtifactManifestV2; 3],
    artifacts: artifacts::Artifacts,
    parameter_config: AgentdCellParameterJournalConfigV1,
}

impl OwnedParameters {
    pub(super) fn new(
        root: &Path,
        parameter_root: &Path,
        value: &Fixture,
        expiry: u64,
    ) -> Result<Self> {
        let material =
            reader::parameter_material(expiry, generation(/*value*/ 1), &id("cell.agentd"));
        let mut artifacts = artifacts::Artifacts::new(root, b"encoder", b"sequence-adapter")?;
        let manifests = artifacts.publish_head(/*generation*/ 1, &material.head_bytes)?;
        let artifact = checked(LoadedSequenceHeadV1::load(
            artifacts.file(&manifests[2])?,
            manifests[2].bytes_digest,
        ))?;
        let provider = checked(SequenceReaderProviderV1::bind(
            artifact,
            Arc::clone(&material.sequence),
            material.runtime.clone(),
            material.config.clone(),
        ))?;
        let mut definition = reader::definition(value, &provider);
        definition.native.generation = generation(/*value*/ 1);
        definition.runtime.generation = generation(/*value*/ 1);
        definition.runtime.calibration.generation = generation(/*value*/ 1);
        definition.runtime.native_config_digest = checked(definition.native.digest())?;
        let origin_scope = CellScopeV1 {
            agent_id: id("agent.product"),
            cell_id: definition.cell_id.clone(),
            run_id: id("parameter-origin-run"),
            principal_digest: value.inputs.objective_profile.principal_scope_digest,
        };
        let refs = [
            reference(&manifests[0])?,
            reference(&manifests[1])?,
            reference(&manifests[2])?,
        ];
        let mut bundle = CellParameterBundleV1 {
            bundle_id: id("managed-parameter-bundle"),
            identity: CellIdentityV1 {
                cell_id: definition.cell_id.clone(),
                child_id: id("managed-parameter-origin"),
                generation: generation(/*value*/ 1),
                scope_digest: origin_scope.digest(),
                lineage_digest: Digest32::ZERO,
            },
            parent_predecessor: None,
            shared_base: refs[0].clone(),
            adapter: component("adapter", refs[1].clone()),
            head: component("head", refs[2].clone()),
            state_schema_digest: definition.state_schema_digest,
            optimizer_lineage_digest: digest("explicit-parameter-genesis-fixture"),
            artifact_manifest: checked(CellArtifactManifestV1::from_entries(
                id("managed-parameter-members"),
                refs.to_vec(),
            ))?,
            rollback_target: None,
            bundle_digest: Digest32::ZERO,
        };
        checked(bundle.seal())?;
        files::create_dir(parameter_root)?;
        let fresh = |name: &str| -> Result<File> {
            Ok(OpenOptions::new()
                .read(true)
                .write(true)
                .create_new(true)
                .mode(0o600)
                .open(parameter_root.join(name))?)
        };
        let parameter_config = AgentdCellParameterJournalConfigV1 {
            scope: origin_scope.clone(),
            owner_binding: digest("managed-durable-parameter-owner-fixture"),
            maximum_records: 8,
            maximum_journal_bytes: 128 * 1024,
        };
        let witness = parameter_witness(fresh("witness")?, &parameter_config)?;
        let mut parameter_owner = checked(AgentdCellParameterJournalV1::bootstrap(
            fresh("journal")?,
            witness,
            parameter_config.clone(),
        ))?;
        let predecessor = checked(parameter_owner.owner())?.head_digest();
        let receipt = checked(
            parameter_owner.publish(CellParameterBundlePublishRequestV1 {
                operation_id: bundle.bundle_id.clone(),
                expected_head_digest: predecessor,
                bundle: bundle.clone(),
            }),
        )?;
        File::open(parameter_root)?.sync_all()?;
        File::open(
            parameter_root
                .parent()
                .ok_or("parameter directory parent")?,
        )?
        .sync_all()?;
        let source = material.sequence.identity();
        let output_schema = digest("managed-scalar-output-schema");
        let layout = AgentdSequenceParameterLayoutV1 {
            weights_digest: provider.runtime().weights_digest,
            input_width: 2,
            output_width: 5,
            drive_index: 0,
            source_encodings: [
                source.base.encoder_digest,
                source.base.tokenizer_digest,
                source.base.normalizer_digest,
                source.base.quantization_digest,
                source.preprocessing_digest,
                source.adapter_digest,
            ],
        };
        let composition = checked(layout.composition_digest(
            &bundle,
            output_schema,
            definition.state_schema_digest,
        ))?;
        let compatibility = CellCompatibilityBundleV1 {
            artifact_id: bundle.bundle_id.clone(),
            generation: definition.runtime.generation,
            components: CellBundleComponentsV1 {
                base: bundle.shared_base.content_digest,
                organ_adapter: None,
                cell_adapter: Some(bundle.adapter.artifact.content_digest),
                heads: definition.runtime.head_digest,
                composition,
                encoder: source.base.encoder_digest,
                tokenizer: source.base.tokenizer_digest,
                normalizer: source.base.normalizer_digest,
                calibration: definition.runtime.calibration.calibration_artifact_digest,
                numeric_profile: source.base.quantization_digest,
                output_schema,
                state_schema: definition.state_schema_digest,
                state_semantics: definition.runtime.native_config_digest,
            },
            training_lineage: None,
            rollback_predecessor: None,
        };
        definition.bundle_digest = checked(compatibility.digest())?;
        checked(definition.semantic_digest())?;
        Ok(Self {
            parameters: Arc::new(Mutex::new(parameter_owner)),
            origin_scope,
            definition,
            material,
            bundle,
            compatibility,
            receipt,
            manifests,
            artifacts,
            parameter_config,
        })
    }

    fn origin(&self) -> Result<AgentdCellParameterReaderV1> {
        let shared = Arc::clone(&self.parameters);
        let parameters: Arc<dyn AgentdCellParameterReadPortV1> = shared;
        checked(AgentdCellParameterReaderV1::load_with_read_owners(
            AgentdCellParameterReadOwnersV1 {
                parameters,
                artifacts: Arc::clone(&self.artifacts.owner),
            },
            AgentdCellParameterSelectionV1 {
                receipt: self.receipt.clone(),
                scope: self.origin_scope.clone(),
                definition: self.definition.clone(),
                compatibility: self.compatibility.clone(),
                output_schema_digest: self.compatibility.components.output_schema,
            },
            self.artifacts.inputs(&self.manifests)?,
            Box::new(|| 20),
        ))
    }

    /// Same-process reopen of the actual original files, after every Reader
    /// holding the old Arc is gone. The expected witness is retained by the
    /// caller from the original acknowledged publication, not inferred here.
    pub(super) fn reopen_parameters(self, root: &Path, expected: JournalAnchor) -> Result<Self> {
        let original = Arc::try_unwrap(self.parameters)
            .map_err(|_| "live Reader prevents original parameter owner close")?;
        let mut original = original
            .into_inner()
            .map_err(|_| "original parameter mutex")?;
        if checked(original.current_anchor())? != Some(expected) {
            return Err("original independently retained parameter witness".into());
        }
        drop(original);
        let existing = |name: &str| -> Result<File> {
            Ok(OpenOptions::new()
                .read(true)
                .write(true)
                .open(root.join(name))?)
        };
        let witness = parameter_witness(existing("witness")?, &self.parameter_config)?;
        let mut recovered = checked(AgentdCellParameterJournalV1::recover(
            existing("journal")?,
            witness,
            self.parameter_config.clone(),
            expected,
        ))?;
        let owner = checked(recovered.owner())?;
        let replay = checked(owner.replay_receipt(&self.receipt))?;
        let expected_replay = CellParameterBundleReceiptV1 {
            disposition: CellParameterBundleAppendDispositionV1::IdempotentReplay,
            ..self.receipt.clone()
        };
        if replay != expected_replay
            || owner.current() != Some(&self.bundle)
            || owner.head_digest() != self.receipt.head_digest
        {
            return Err("recovered original parameter receipt and bundle".into());
        }
        Ok(Self {
            parameters: Arc::new(Mutex::new(recovered)),
            ..self
        })
    }

    pub(super) fn provider(&self) -> Result<SequenceReaderProviderV1> {
        checked(SequenceReaderProviderV1::bind(
            checked(LoadedSequenceHeadV1::load(
                self.artifacts.file(&self.manifests[2])?,
                self.manifests[2].bytes_digest,
            ))?,
            Arc::clone(&self.material.sequence),
            self.material.runtime.clone(),
            self.material.config.clone(),
        ))
    }

    pub(super) fn select(&self, root: &Path, target: CellScopeV1) -> Result<SelectedTask> {
        let origin = self.origin()?;
        let trust = artifacts::owner_config(root).trust;
        let key = SigningKey::from_bytes(&[31; 32]);
        let selector = TrustedArtifactSelectorV1 {
            selector_id: id("independent-next-task-selector"),
            verifying_key: key.verifying_key().to_bytes(),
            minimum_authority_epoch: 1,
            maximum_authority_epoch: 1,
            valid_from: 1,
            expires_at: 1_000,
            revoked_at: None,
        };
        let verifier = checked(ArtifactSelectionVerifierV1::new(
            ArtifactSelectionTrustV1 {
                registry_id: trust.registry_id.clone(),
                withdrawal_scope_digest: trust.withdrawal_scope_digest,
                minimum_authority_epoch: 1,
                selectors: vec![selector.clone()],
            },
            &trust,
        ))?;
        let owner = self
            .artifacts
            .owner
            .lock()
            .map_err(|_| "fixture artifact mutex")?;
        let current = checked(owner.current_registry_view(/*now*/ 20))?;
        let manifest = current
            .registry()
            .manifest(&self.bundle.head.artifact.artifact_id)
            .ok_or("original selected manifest")?;
        let mut signed = SignedArtifactSelectionV1 {
            selection_id: checked(AgentdCellParameterNextUseV1::selection_id_for(
                &origin, &target,
            ))?,
            artifact_id: manifest.artifact_id.clone(),
            registry_id: trust.registry_id,
            withdrawal_scope_digest: trust.withdrawal_scope_digest,
            registry_head_digest: current.receipt().head_digest,
            current_witness_digest: current.witness_digest(),
            current_trust_digest: current.trust_digest(),
            artifact_kind: manifest.kind,
            artifact_generation: manifest.generation,
            predecessor_id: manifest.predecessor_id.clone(),
            content_digest: manifest.content_digest,
            objective_digest: manifest.objective_digest,
            support_digest: manifest.support_digest,
            compatibility_digest: manifest.compatibility_digest,
            encoded_size_bytes: manifest.encoded_size_bytes,
            selector_id: selector.selector_id,
            selector_credential_digest: digest("fixture-target-selector-credential"),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            authority_epoch: 1,
            issued_at: 20,
            expires_at: 30,
            signature: [0; 64],
        };
        signed.signature = key.sign(&signed.signing_bytes()).to_bytes();
        Ok(SelectedTask {
            target,
            verifier,
            signed,
        })
    }

    pub(super) fn next_use(&self, selected: &SelectedTask) -> Result<AgentdCellParameterNextUseV1> {
        checked(AgentdCellParameterNextUseV1::bind(
            self.origin()?,
            selected.target.clone(),
            selected.verifier.clone(),
            selected.signed.clone(),
        ))
    }
}

fn parameter_witness(
    file: File,
    config: &AgentdCellParameterJournalConfigV1,
) -> Result<FileAnchorWitnessStore> {
    checked(FileAnchorWitnessStore::open(
        file,
        JournalScope {
            scope_digest: config.scope.digest(),
            objective_digest: config.owner_binding,
        },
        generation(/*value*/ 1),
        config.maximum_records,
    ))
}

fn reference(manifest: &LearningArtifactManifestV2) -> Result<CasArtifactRefV1> {
    Ok(CasArtifactRefV1 {
        artifact_id: manifest.artifact_id.clone(),
        content_digest: manifest.bytes_digest,
        manifest_digest: checked(validate_artifact_manifest_v2(
            manifest.clone(),
            /*now*/ 20,
        ))?
        .manifest_digest,
        compatibility_digest: manifest.compatibility_digest,
        encoded_size_bytes: manifest.encoded_size_bytes,
    })
}
fn component(name: &str, artifact: CasArtifactRefV1) -> CellComponentRefV1 {
    CellComponentRefV1 {
        component_id: id(name),
        mode: CellComponentModeV1::Reinitialized,
        source_artifact_digest: None,
        compatibility_digest: artifact.compatibility_digest,
        artifact,
    }
}
