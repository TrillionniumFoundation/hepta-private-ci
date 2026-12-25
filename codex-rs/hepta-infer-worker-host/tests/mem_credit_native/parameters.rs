//! Two sequential real parameter publications in one retained owner.
use super::CELL;
use super::Result;
use super::artifacts::Artifacts;
use super::checked;
use super::definition;
use super::digest;
use super::generation;
use super::id;
use super::scope;
use codex_hepta_agentd::AgentdCellParameterOwnersV1;
use codex_hepta_agentd::AgentdCellParameterReaderV1;
use codex_hepta_agentd::AgentdCellParameterSelectionV1;
use codex_hepta_infer_worker_host::LoadedSequenceHeadV1;
use codex_hepta_infer_worker_host::MemDirectParameterV1;
use codex_hepta_learning_artifacts::*;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_types::Digest32;
use std::path::Path;
use std::sync::Arc;
use std::sync::Mutex;

pub struct Chain {
    artifacts: Artifacts,
    parameters: Arc<Mutex<CellParameterBundleOwnerV1>>,
    scope: CellScopeV1,
    base: Vec<u8>,
    adapter: Vec<u8>,
    next: u64,
}
impl Chain {
    pub fn new(root: &Path) -> Result<Self> {
        let [base, adapter] = definition::external_payloads();
        let scope = scope(CELL);
        let artifacts = Artifacts::new(root, &base, &adapter)?;
        let parameters = Arc::new(Mutex::new(checked(CellParameterBundleOwnerV1::new(
            scope.digest(),
        ))?));
        Ok(Self {
            artifacts,
            parameters,
            scope,
            base,
            adapter,
            next: 1,
        })
    }
    pub fn publish(&mut self, n: u64, bias: i64) -> Result<MemDirectParameterV1> {
        let reader = self.publish_reader(n, bias, Box::new(|| 20))?;
        let bound = checked(MemDirectParameterV1::bind(reader))?;
        if i64::from(bound.parameters().bias_q24()) != bias {
            return Err("actual reader bias differs from the original published head".into());
        }
        Ok(bound)
    }
    pub fn owners(&self) -> AgentdCellParameterOwnersV1 {
        AgentdCellParameterOwnersV1 {
            parameters: Arc::clone(&self.parameters),
            artifacts: Arc::clone(&self.artifacts.owner),
        }
    }
    pub fn publish_reader(
        &mut self,
        n: u64,
        bias: i64,
        clock: Box<dyn FnMut() -> u64 + Send>,
    ) -> Result<AgentdCellParameterReaderV1> {
        if n != self.next || n > 2 {
            return Err("single original two-version parameter chain".into());
        }
        let source = serde_json::to_vec_pretty(&definition::head(bias))?;
        let manifests = self.artifacts.publish_head(n, &source)?;
        let loaded = checked(LoadedSequenceHeadV1::load(
            self.artifacts.file(&manifests[2])?,
            Digest32::of_bytes(&source),
        ))?;
        let semantic = loaded.head().digest();
        let manifest =
            checked(validate_artifact_manifest_v2(manifests[2].clone(), 20))?.manifest_digest;
        let mut definition = definition::definition(semantic, n, &self.base, manifest)?;
        let (bundle, receipt) = append(&self.parameters, &self.scope, &definition, &manifests)?;
        let compatibility = definition::bind(&mut definition, &bundle, &self.base, &self.adapter)?;
        let reader = checked(AgentdCellParameterReaderV1::load(
            self.owners(),
            AgentdCellParameterSelectionV1 {
                receipt,
                scope: self.scope.clone(),
                definition,
                output_schema_digest: compatibility.components.output_schema,
                compatibility,
            },
            self.artifacts.inputs(&manifests)?,
            clock,
        ))?;
        if reader.head_bytes() != source
            || reader.bundle().bundle_digest != bundle.bundle_digest
            || reader.scope() != &self.scope
        {
            return Err("actual reader material differs from the original published head".into());
        }
        self.next += 1;
        Ok(reader)
    }
    pub fn current_head(&self) -> Result<Digest32> {
        Ok(self
            .parameters
            .lock()
            .map_err(|_| "parameter owner mutex")?
            .head_digest())
    }
    pub fn original_record_count(&self) -> Result<usize> {
        Ok(self
            .parameters
            .lock()
            .map_err(|_| "parameter owner mutex")?
            .records()
            .len())
    }
}

fn reference(manifest: &LearningArtifactManifestV2) -> Result<CasArtifactRefV1> {
    Ok(CasArtifactRefV1 {
        artifact_id: manifest.artifact_id.clone(),
        content_digest: manifest.bytes_digest,
        manifest_digest: checked(validate_artifact_manifest_v2(manifest.clone(), 20))?
            .manifest_digest,
        compatibility_digest: manifest.compatibility_digest,
        encoded_size_bytes: manifest.encoded_size_bytes,
    })
}
pub(super) fn append(
    parameters: &Arc<Mutex<CellParameterBundleOwnerV1>>,
    scope: &CellScopeV1,
    definition: &CellDefinitionV1,
    manifests: &[LearningArtifactManifestV2; 3],
) -> Result<(CellParameterBundleV1, CellParameterBundleReceiptV1)> {
    let refs = [
        reference(&manifests[0])?,
        reference(&manifests[1])?,
        reference(&manifests[2])?,
    ];
    let mut owner = parameters
        .lock()
        .map_err(|_| "original parameter owner mutex")?;
    let n = definition.runtime.generation.get();
    if n != owner.records().len() as u64 + 1 || !(1..=2).contains(&n) {
        return Err("original parameter frontier".into());
    }
    let parent = owner.current().map(|p| CellBundlePredecessorV1 {
        bundle_id: p.bundle_id.clone(),
        bundle_digest: p.bundle_digest,
        generation: p.identity.generation,
        lineage_digest: p.identity.lineage_digest,
    });
    let adapter = CellComponentRefV1 {
        component_id: id("adapter"),
        artifact: refs[1].clone(),
        mode: if n == 1 {
            CellComponentModeV1::Reinitialized
        } else {
            CellComponentModeV1::Cloned
        },
        source_artifact_digest: if n == 1 {
            None
        } else {
            Some(refs[1].content_digest)
        },
        compatibility_digest: refs[1].compatibility_digest,
    };
    let head = CellComponentRefV1 {
        component_id: id(&format!("head-version-{n}")),
        artifact: refs[2].clone(),
        mode: CellComponentModeV1::Reinitialized,
        source_artifact_digest: None,
        compatibility_digest: refs[2].compatibility_digest,
    };
    let mut bundle = CellParameterBundleV1 {
        bundle_id: id(&format!("mem-credit-head-bundle-{n}")),
        identity: CellIdentityV1 {
            cell_id: definition.cell_id.clone(),
            child_id: id(&format!("head-{n}")),
            generation: generation(n),
            scope_digest: scope.digest(),
            lineage_digest: Digest32::ZERO,
        },
        parent_predecessor: parent,
        shared_base: refs[0].clone(),
        adapter,
        head,
        state_schema_digest: definition.state_schema_digest,
        optimizer_lineage_digest: digest("declared-two-parent-fixture"),
        artifact_manifest: checked(CellArtifactManifestV1::from_entries(
            id(&format!("three-actual-members-{n}")),
            refs.to_vec(),
        ))?,
        rollback_target: None,
        bundle_digest: Digest32::ZERO,
    };
    checked(bundle.seal())?;
    let previous = owner.head_digest();
    let receipt = checked(owner.append(previous, bundle))?;
    let actual = owner
        .current()
        .ok_or("actual newly appended bundle")?
        .clone();
    if receipt.predecessor_head_digest != previous
        || receipt.head_digest != owner.head_digest()
        || receipt.bundle_digest != actual.bundle_digest
        || receipt.sequence != n
    {
        return Err("real sequential append receipt".into());
    }
    Ok((actual, receipt))
}
