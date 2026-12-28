//! Newly allocated qualification owners; never a reconstruction of N1 history.
use super::*;
use codex_hepta_neuron::FileAnchorWitnessStore;
use codex_hepta_neuron::JournalScope;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use std::fs::OpenOptions;

pub(super) type Journal = AgentdCellParameterJournalV1<FileAnchorWitnessStore>;
pub(super) fn id(value: &str) -> StableId {
    StableId::new(value).expect("fixture ID")
}
pub(super) fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
pub(super) struct Fixture {
    pub(super) root: tempfile::TempDir,
    pub(super) config: AgentdCellParameterJournalConfigV1,
}
impl Fixture {
    pub(super) fn new() -> Self {
        let root = tempfile::tempdir().expect("new owner directory");
        for name in ["journal", "witness"] {
            let file = OpenOptions::new()
                .read(true)
                .write(true)
                .create_new(true)
                .open(root.path().join(name))
                .expect("new original file");
            file.sync_all().expect("durable empty file");
        }
        #[cfg(unix)]
        File::open(root.path())
            .expect("parent")
            .sync_all()
            .expect("durable parent");
        Self {
            root,
            config: AgentdCellParameterJournalConfigV1 {
                scope: CellScopeV1 {
                    agent_id: id("parameter-agent"),
                    cell_id: id("parameter-cell"),
                    run_id: id("parameter-origin"),
                    principal_digest: digest("fixture principal"),
                },
                owner_binding: digest("independently selected parameter owner fixture"),
                maximum_records: 8,
                maximum_journal_bytes: 128 * 1024,
            },
        }
    }
    pub(super) fn file(&self, name: &str) -> File {
        OpenOptions::new()
            .read(true)
            .write(true)
            .open(self.root.path().join(name))
            .expect("existing original file")
    }
    pub(super) fn witness(&self) -> FileAnchorWitnessStore {
        FileAnchorWitnessStore::open(
            self.file("witness"),
            JournalScope {
                scope_digest: self.config.scope.digest(),
                objective_digest: self.config.owner_binding,
            },
            Generation::new(/*value*/ 1).expect("owner witness generation"),
            self.config.maximum_records,
        )
        .expect("same actual file witness")
    }
    pub(super) fn bootstrap(&self) -> Result<Journal, Error> {
        Journal::bootstrap(self.file("journal"), self.witness(), self.config.clone())
    }
    pub(super) fn recover(&self, expected: JournalAnchor) -> Result<Journal, Error> {
        Journal::recover(
            self.file("journal"),
            self.witness(),
            self.config.clone(),
            expected,
        )
    }
    // Windows denies access from a second handle, including in this process.
    // Never unlock the live writer for an observation. Consume it at a test boundary.
    pub(super) fn closed_bytes<W: AnchorWitnessStore>(
        &self,
        owner: AgentdCellParameterJournalV1<W>,
    ) -> [Vec<u8>; 2] {
        drop(owner);
        self.bytes()
    }

    pub(super) fn bytes(&self) -> [Vec<u8>; 2] {
        ["journal", "witness"]
            .map(|name| std::fs::read(self.root.path().join(name)).expect("original bytes"))
    }
    pub(super) fn append(&self, bytes: &[u8]) {
        let mut file = self.file("journal");
        file.seek(SeekFrom::End(0)).expect("end");
        file.write_all(bytes).expect("injected incomplete suffix");
        file.sync_all().expect("suffix durable");
    }
}

fn artifact(name: &str) -> CasArtifactRefV1 {
    CasArtifactRefV1 {
        artifact_id: id(name),
        content_digest: digest(&format!("bytes:{name}")),
        manifest_digest: digest(&format!("manifest:{name}")),
        compatibility_digest: digest("reference compatibility"),
        encoded_size_bytes: 32,
    }
}
pub(super) fn request(
    owner: &CellParameterBundleOwnerV1,
    operation: &str,
) -> CellParameterBundlePublishRequestV1 {
    let n = owner.records().len() as u64 + 1;
    let base = artifact("base");
    let adapter = artifact("adapter");
    let head = artifact(&format!("head-{n}"));
    let parent = owner.current().map(|value| CellBundlePredecessorV1 {
        bundle_id: value.bundle_id.clone(),
        bundle_digest: value.bundle_digest,
        generation: value.identity.generation,
        lineage_digest: value.identity.lineage_digest,
    });
    let mut bundle = CellParameterBundleV1 {
        bundle_id: id(&format!("bundle-{n}")),
        identity: CellIdentityV1 {
            cell_id: id("parameter-cell"),
            child_id: id(&format!("child-{n}")),
            generation: Generation::new(n).expect("generation"),
            scope_digest: owner.scope_digest(),
            lineage_digest: Digest32::ZERO,
        },
        parent_predecessor: parent,
        shared_base: base.clone(),
        adapter: CellComponentRefV1 {
            component_id: id("adapter"),
            mode: if n == 1 {
                CellComponentModeV1::Reinitialized
            } else {
                CellComponentModeV1::Cloned
            },
            source_artifact_digest: (n != 1).then_some(adapter.content_digest),
            compatibility_digest: adapter.compatibility_digest,
            artifact: adapter.clone(),
        },
        head: CellComponentRefV1 {
            component_id: id("head"),
            mode: CellComponentModeV1::Reinitialized,
            source_artifact_digest: None,
            compatibility_digest: head.compatibility_digest,
            artifact: head.clone(),
        },
        state_schema_digest: digest("unchanged state schema"),
        optimizer_lineage_digest: digest("declared host publication fixture"),
        artifact_manifest: CellArtifactManifestV1::from_entries(
            id(&format!("members-{n}")),
            vec![base, adapter, head],
        )
        .expect("exact three refs"),
        rollback_target: None,
        bundle_digest: Digest32::ZERO,
    };
    bundle.seal().expect("valid immutable bundle");
    CellParameterBundlePublishRequestV1 {
        operation_id: id(operation),
        expected_head_digest: owner.head_digest(),
        bundle,
    }
}
