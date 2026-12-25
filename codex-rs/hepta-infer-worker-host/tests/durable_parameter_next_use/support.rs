//! New durable owner and real Artifact Owner files; keys and clock are fixtures.
use super::*;

pub(super) enum Fault {
    Clear,
    Read,
    Publish,
}
pub(super) type CurrentHook = Arc<Mutex<Option<Box<dyn FnMut() + Send>>>>;
pub(super) struct Witness {
    original: FileAnchorWitnessStore,
    fault: Arc<AtomicU8>,
    current_hook: CurrentHook,
}
impl AnchorWitnessStore for Witness {
    fn current(&self) -> std::result::Result<Option<JournalAnchor>, WitnessStoreError> {
        if let Some(hook) = self
            .current_hook
            .lock()
            .map_err(|_| WitnessStoreError::Indeterminate)?
            .as_mut()
        {
            hook();
        }
        if self.fault.load(Ordering::SeqCst) == Fault::Read as u8 {
            return Err(WitnessStoreError::Indeterminate);
        }
        self.original.current()
    }
    fn compare_and_swap(
        &mut self,
        expected: Option<JournalAnchor>,
        next: JournalAnchor,
    ) -> std::result::Result<(), WitnessStoreError> {
        if self.fault.load(Ordering::SeqCst) == Fault::Publish as u8 {
            return Err(WitnessStoreError::Indeterminate);
        }
        self.original.compare_and_swap(expected, next)
    }
}
type Durable = AgentdCellParameterJournalV1<Witness>;
struct Selected {
    manifests: [LearningArtifactManifestV2; 3],
    definition: CellDefinitionV1,
    compatibility: CellCompatibilityBundleV1,
    receipt: CellParameterBundleReceiptV1,
}
pub(super) struct Fixture {
    pub(super) root: tempfile::TempDir,
    pub(super) parameters: Arc<Mutex<Durable>>,
    pub(super) fault: Arc<AtomicU8>,
    pub(super) current_hook: CurrentHook,
    artifacts: artifacts::Artifacts,
    base: Vec<u8>,
    adapter: Vec<u8>,
    selected: Option<Selected>,
}
impl Fixture {
    pub(super) fn new() -> Result<Self> {
        let root = tempfile::tempdir()?;
        let file = |name: &str| -> Result<File> {
            Ok(OpenOptions::new()
                .read(true)
                .write(true)
                .create_new(true)
                .open(root.path().join(name))?)
        };
        let origin = scope(CELL);
        let binding = digest("new durable parameter Reader fixture");
        let original = checked(FileAnchorWitnessStore::open(
            file("witness")?,
            JournalScope {
                scope_digest: origin.digest(),
                objective_digest: binding,
            },
            generation(/*value*/ 1),
            /*max_records*/ 8,
        ))?;
        let fault = Arc::new(AtomicU8::new(Fault::Clear as u8));
        let current_hook = Arc::new(Mutex::new(None));
        let witness = Witness {
            original,
            fault: Arc::clone(&fault),
            current_hook: Arc::clone(&current_hook),
        };
        let owner = checked(AgentdCellParameterJournalV1::bootstrap(
            file("journal")?,
            witness,
            AgentdCellParameterJournalConfigV1 {
                scope: origin,
                owner_binding: binding,
                maximum_records: 8,
                maximum_journal_bytes: 128 * 1024,
            },
        ))?;
        let [base, adapter] = definition::external_payloads();
        let artifacts = artifacts::Artifacts::new(&root.path().join("artifacts"), &base, &adapter)?;
        File::open(root.path())?.sync_all()?;
        Ok(Self {
            root,
            parameters: Arc::new(Mutex::new(owner)),
            fault,
            current_hook,
            artifacts,
            base,
            adapter,
            selected: None,
        })
    }
    pub(super) fn publish(&mut self, n: u64, bias: i64) -> Result<()> {
        let bytes = serde_json::to_vec_pretty(&definition::head(bias))?;
        let manifests = self.artifacts.publish_head(n, &bytes)?;
        let artifact = checked(LoadedSequenceHeadV1::load(
            self.artifacts.file(&manifests[2])?,
            Digest32::of_bytes(&bytes),
        ))?;
        let manifest = checked(validate_artifact_manifest_v2(
            manifests[2].clone(),
            /*now*/ 20,
        ))?
        .manifest_digest;
        let mut definition =
            definition::definition(artifact.head().digest(), n, &self.base, manifest)?;
        let mut journal = self
            .parameters
            .lock()
            .map_err(|_| "actual durable owner mutex")?;
        let bundle = bundle(checked(journal.owner())?, &definition, &manifests)?;
        let compatibility = definition::bind(&mut definition, &bundle, &self.base, &self.adapter)?;
        let predecessor = checked(journal.owner())?.head_digest();
        let receipt = checked(journal.publish(CellParameterBundlePublishRequestV1 {
            operation_id: id(&format!("durable-publish-{n}")),
            expected_head_digest: predecessor,
            bundle,
        }))?;
        self.selected = Some(Selected {
            manifests,
            definition,
            compatibility,
            receipt,
        });
        Ok(())
    }
    pub(super) fn reader(
        &self,
    ) -> std::result::Result<AgentdCellParameterReaderV1, AgentdCellParameterErrorV1> {
        self.reader_with_clock(Box::new(|| 20))
    }
    pub(super) fn reader_with_clock(
        &self,
        clock: Box<dyn FnMut() -> u64 + Send>,
    ) -> std::result::Result<AgentdCellParameterReaderV1, AgentdCellParameterErrorV1> {
        let selected = self
            .selected
            .as_ref()
            .expect("original acknowledged publication");
        // Unsizing this Arc keeps the same mutex/journal allocation. The inner
        // CellParameterBundleOwner is never cloned into another owner handle.
        let shared = Arc::clone(&self.parameters);
        let parameters: Arc<dyn AgentdCellParameterReadPortV1> = shared;
        AgentdCellParameterReaderV1::load_with_read_owners(
            AgentdCellParameterReadOwnersV1 {
                parameters,
                artifacts: Arc::clone(&self.artifacts.owner),
            },
            AgentdCellParameterSelectionV1 {
                receipt: selected.receipt.clone(),
                scope: scope(CELL),
                definition: selected.definition.clone(),
                compatibility: selected.compatibility.clone(),
                output_schema_digest: selected.compatibility.components.output_schema,
            },
            self.artifacts
                .inputs(&selected.manifests)
                .expect("same actual CAS files"),
            clock,
        )
    }
    pub(super) fn next(
        &self,
        origin: AgentdCellParameterReaderV1,
    ) -> Result<AgentdCellParameterNextUseV1> {
        let mut target = origin.scope().clone();
        target.run_id = id("durable-reader-target-run");
        let (verifier, signed) = self.select(&origin, &target)?;
        checked(AgentdCellParameterNextUseV1::bind(
            origin, target, verifier, signed,
        ))
    }
    pub(super) fn parameter_bytes(&self) -> Result<[Vec<u8>; 2]> {
        Ok([
            std::fs::read(self.root.path().join("journal"))?,
            std::fs::read(self.root.path().join("witness"))?,
        ])
    }
    pub(super) fn artifact_owner(&self) -> Arc<Mutex<LearningArtifactOwnerService>> {
        Arc::clone(&self.artifacts.owner)
    }
    pub(super) fn head_material(&self) -> Result<(LearningArtifactManifestV2, Vec<u8>)> {
        let manifest = self.selected.as_ref().ok_or("acknowledged head")?.manifests[2].clone();
        let mut payload = Vec::new();
        std::io::Read::read_to_end(&mut self.artifacts.file(&manifest)?, &mut payload)?;
        Ok((manifest, payload))
    }
    fn select(
        &self,
        origin: &AgentdCellParameterReaderV1,
        target: &CellScopeV1,
    ) -> Result<(ArtifactSelectionVerifierV1, SignedArtifactSelectionV1)> {
        let trust = artifacts::owner_config(&self.root.path().join("artifacts")).trust;
        let key = SigningKey::from_bytes(&[31; 32]);
        let selector = TrustedArtifactSelectorV1 {
            selector_id: id("independent-durable-target-selector"),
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
            .map_err(|_| "original Artifact Owner mutex")?;
        let current = checked(owner.current_registry_view(/*now*/ 20))?;
        let artifact_id = &origin.bundle().head.artifact.artifact_id;
        let manifest = current
            .registry()
            .manifest(artifact_id)
            .ok_or("original current artifact")?;
        let mut signed = SignedArtifactSelectionV1 {
            selection_id: checked(AgentdCellParameterNextUseV1::selection_id_for(
                origin, target,
            ))?,
            artifact_id: artifact_id.clone(),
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
            selector_credential_digest: digest("explicit target selector fixture"),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            authority_epoch: 1,
            issued_at: 20,
            expires_at: 30,
            signature: [0; 64],
        };
        signed.signature = key.sign(&signed.signing_bytes()).to_bytes();
        Ok((verifier, signed))
    }
}

fn bundle(
    owner: &CellParameterBundleOwnerV1,
    definition: &CellDefinitionV1,
    manifests: &[LearningArtifactManifestV2; 3],
) -> Result<CellParameterBundleV1> {
    let refs = manifests
        .iter()
        .map(|manifest| -> Result<_> {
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
        })
        .collect::<Result<Vec<_>>>()?;
    let n = definition.runtime.generation.get();
    if n != owner.records().len() as u64 + 1 {
        return Err("original durable frontier".into());
    }
    let mut bundle = CellParameterBundleV1 {
        bundle_id: id(&format!("durable-bundle-{n}")),
        identity: CellIdentityV1 {
            cell_id: definition.cell_id.clone(),
            child_id: id(&format!("durable-child-{n}")),
            generation: generation(n),
            scope_digest: scope(CELL).digest(),
            lineage_digest: Digest32::ZERO,
        },
        parent_predecessor: owner.current().map(|parent| CellBundlePredecessorV1 {
            bundle_id: parent.bundle_id.clone(),
            bundle_digest: parent.bundle_digest,
            generation: parent.identity.generation,
            lineage_digest: parent.identity.lineage_digest,
        }),
        shared_base: refs[0].clone(),
        adapter: CellComponentRefV1 {
            component_id: id("adapter"),
            artifact: refs[1].clone(),
            mode: if n == 1 {
                CellComponentModeV1::Reinitialized
            } else {
                CellComponentModeV1::Cloned
            },
            source_artifact_digest: (n != 1).then_some(refs[1].content_digest),
            compatibility_digest: refs[1].compatibility_digest,
        },
        head: CellComponentRefV1 {
            component_id: id(&format!("head-{n}")),
            artifact: refs[2].clone(),
            mode: CellComponentModeV1::Reinitialized,
            source_artifact_digest: None,
            compatibility_digest: refs[2].compatibility_digest,
        },
        state_schema_digest: definition.state_schema_digest,
        optimizer_lineage_digest: digest("prospective durable fixture"),
        artifact_manifest: checked(CellArtifactManifestV1::from_entries(
            id(&format!("members-{n}")),
            refs,
        ))?,
        rollback_target: None,
        bundle_digest: Digest32::ZERO,
    };
    checked(bundle.seal())?;
    Ok(bundle)
}
