//! File-backed original parameter owners for the managed Reader integration.
//! Keys, clock 20, external identity bytes and calibration are explicit fixtures.
use super::*;
use codex_hepta_infer_worker_host::LoadedSequenceHeadV1;
use codex_hepta_infer_worker_host::SequenceReaderProviderV1;
use codex_hepta_learning_artifacts::*;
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
    pub(super) owners: AgentdCellParameterOwnersV1,
    pub(super) origin_scope: CellScopeV1,
    pub(super) definition: CellDefinitionV1,
    pub(super) material: reader::ParameterMaterial,
    pub(super) bundle: CellParameterBundleV1,
    compatibility: CellCompatibilityBundleV1,
    receipt: CellParameterBundleReceiptV1,
    manifests: [LearningArtifactManifestV2; 3],
    artifacts: artifacts::Artifacts,
}

impl OwnedParameters {
    pub(super) fn new(root: &Path, value: &Fixture, expiry: u64) -> Result<Self> {
        let material = reader::parameter_material(
            expiry,
            generation(/*value*/ 1),
            &id("cell.agentd"),
        );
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
        let mut parameter_owner = checked(CellParameterBundleOwnerV1::new(origin_scope.digest()))?;
        let predecessor = parameter_owner.head_digest();
        let receipt = checked(parameter_owner.append(predecessor, bundle.clone()))?;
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
            owners: AgentdCellParameterOwnersV1 {
                parameters: Arc::new(Mutex::new(parameter_owner)),
                artifacts: Arc::clone(&artifacts.owner),
            },
            origin_scope,
            definition,
            material,
            bundle,
            compatibility,
            receipt,
            manifests,
            artifacts,
        })
    }

    fn origin(&self) -> Result<AgentdCellParameterReaderV1> {
        checked(AgentdCellParameterReaderV1::load(
            AgentdCellParameterOwnersV1 {
                parameters: Arc::clone(&self.owners.parameters),
                artifacts: Arc::clone(&self.owners.artifacts),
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
            .owners
            .artifacts
            .lock()
            .map_err(|_| "fixture artifact mutex")?;
        let current = checked(owner.current_registry_view(/*now*/ 20))?;
        let manifest = current
            .registry()
            .manifest(&self.bundle.head.artifact.artifact_id)
            .ok_or("original selected manifest")?;
        let mut signed = SignedArtifactSelectionV1 {
            selection_id: checked(AgentdCellParameterNextUseV1::selection_id_for(
                &origin,
                &target,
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

fn reference(manifest: &LearningArtifactManifestV2) -> Result<CasArtifactRefV1> {
    Ok(CasArtifactRefV1 {
        artifact_id: manifest.artifact_id.clone(),
        content_digest: manifest.bytes_digest,
        manifest_digest: checked(validate_artifact_manifest_v2(manifest.clone(), /*now*/ 20))?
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
