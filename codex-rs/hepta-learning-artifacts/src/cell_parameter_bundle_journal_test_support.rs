//! Original bundle contract fixture shared only by the new journal controls.
use crate::CasArtifactRefV1;
use crate::CellArtifactManifestV1;
use crate::CellBundlePredecessorV1;
use crate::CellComponentModeV1;
use crate::CellComponentRefV1;
use crate::CellIdentityV1;
use crate::CellParameterBundlePublishRequestV1;
use crate::CellParameterBundleV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

pub(super) fn id(value: &str) -> StableId {
    StableId::new(value).expect("fixture ID")
}
pub(super) fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn artifact(label: &str) -> CasArtifactRefV1 {
    CasArtifactRefV1 {
        artifact_id: id(&format!("artifact:{label}")),
        content_digest: digest(&format!("content:{label}")),
        manifest_digest: digest(&format!("manifest:{label}")),
        compatibility_digest: digest(&format!("compatibility:{label}")),
        encoded_size_bytes: 32,
    }
}

fn component(label: &str) -> CellComponentRefV1 {
    CellComponentRefV1 {
        component_id: id(&format!("component:{label}")),
        mode: CellComponentModeV1::Reinitialized,
        artifact: artifact(label),
        source_artifact_digest: None,
        compatibility_digest: digest(&format!("component-compatibility:{label}")),
    }
}

pub(super) fn genesis() -> CellParameterBundleV1 {
    let shared_base = artifact("base");
    let adapter = component("adapter");
    let head = component("head1");
    let artifact_manifest = CellArtifactManifestV1::from_entries(
        id("manifest:cell"),
        vec![
            shared_base.clone(),
            adapter.artifact.clone(),
            head.artifact.clone(),
        ],
    )
    .expect("manifest");
    let mut bundle = CellParameterBundleV1 {
        bundle_id: id("bundle:1"),
        identity: CellIdentityV1 {
            cell_id: id("cell:decision"),
            child_id: id("child:1"),
            generation: Generation::new(/*value*/ 1).expect("generation"),
            scope_digest: digest("scope:decision"),
            lineage_digest: Digest32::ZERO,
        },
        parent_predecessor: None,
        shared_base,
        adapter,
        head,
        state_schema_digest: digest("state"),
        optimizer_lineage_digest: digest("optimizer"),
        artifact_manifest,
        rollback_target: None,
        bundle_digest: Digest32::ZERO,
    };
    bundle.seal().expect("sealed genesis");
    bundle
}

pub(super) fn successor(parent: &CellParameterBundleV1) -> CellParameterBundleV1 {
    let generation = parent.identity.generation.next().expect("next generation");
    let mut child = parent.clone();
    child.bundle_id = id(&format!("bundle:{}", generation.get()));
    child.identity.child_id = id(&format!("child:{}", generation.get()));
    child.identity.generation = generation;
    child.parent_predecessor = Some(CellBundlePredecessorV1 {
        bundle_id: parent.bundle_id.clone(),
        bundle_digest: parent.bundle_digest,
        generation: parent.identity.generation,
        lineage_digest: parent.identity.lineage_digest,
    });
    child.adapter.mode = CellComponentModeV1::Cloned;
    child.adapter.source_artifact_digest = Some(parent.adapter.artifact.content_digest);
    child.head = component(&format!("head{}", generation.get()));
    child.artifact_manifest = CellArtifactManifestV1::from_entries(
        id("manifest:cell"),
        vec![
            child.shared_base.clone(),
            child.adapter.artifact.clone(),
            child.head.artifact.clone(),
        ],
    )
    .expect("manifest");
    child.rollback_target = None;
    child.seal().expect("sealed successor");
    child
}

pub(super) fn request(
    bundle: CellParameterBundleV1,
    operation: &str,
    expected: Digest32,
) -> CellParameterBundlePublishRequestV1 {
    CellParameterBundlePublishRequestV1 {
        operation_id: id(operation),
        expected_head_digest: expected,
        bundle,
    }
}
