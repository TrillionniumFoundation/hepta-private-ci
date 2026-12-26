//! Real-file byte closure checks; these fixtures are not model loading evidence.

use super::*;
use crate::CellArtifactManifestV1;
use crate::CellBundlePredecessorV1;
use crate::CellComponentModeV1;
use crate::CellComponentRefV1;
use crate::CellIdentityV1;
use crate::CellParameterBundleOwnerV1;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use std::fs;
use std::io::Seek;
use std::io::SeekFrom;
use std::path::PathBuf;
use tempfile::TempDir;

struct Fixture {
    _directory: TempDir,
    bundle: CellParameterBundleV1,
    payloads: [Vec<u8>; 3],
    paths: [PathBuf; 3],
}

fn id(value: &str) -> StableId {
    StableId::new(value).expect("fixture identity")
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn artifact(label: &str, bytes: &[u8]) -> CasArtifactRefV1 {
    CasArtifactRefV1 {
        artifact_id: id(&format!("artifact:{label}")),
        content_digest: Digest32::of_bytes(bytes),
        manifest_digest: digest(&format!("opaque-manifest:{label}")),
        compatibility_digest: digest(&format!("opaque-compatibility:{label}")),
        encoded_size_bytes: bytes.len() as u64,
    }
}

fn component(label: &str, bytes: &[u8]) -> CellComponentRefV1 {
    CellComponentRefV1 {
        component_id: id(&format!("component:{label}")),
        mode: CellComponentModeV1::Reinitialized,
        artifact: artifact(label, bytes),
        source_artifact_digest: None,
        compatibility_digest: digest(&format!("component-compatibility:{label}")),
    }
}

fn seal(bundle: &mut CellParameterBundleV1) {
    bundle.artifact_manifest = CellArtifactManifestV1::from_entries(
        id("manifest:byte-fixture"),
        vec![
            bundle.shared_base.clone(),
            bundle.adapter.artifact.clone(),
            bundle.head.artifact.clone(),
        ],
    )
    .expect("exact three component references");
    bundle.seal().expect("sealed bundle fixture");
}

impl Fixture {
    fn new() -> Self {
        let payloads = [
            b"base-1".to_vec(),
            b"adapter-1".to_vec(),
            b"head-1".to_vec(),
        ];
        let shared_base = artifact("base", &payloads[0]);
        let adapter = component("adapter", &payloads[1]);
        let head = component("head", &payloads[2]);
        let artifact_manifest = CellArtifactManifestV1::from_entries(
            id("manifest:byte-fixture"),
            vec![
                shared_base.clone(),
                adapter.artifact.clone(),
                head.artifact.clone(),
            ],
        )
        .expect("fixture manifest");
        let mut bundle = CellParameterBundleV1 {
            bundle_id: id("bundle:bytes:1"),
            identity: CellIdentityV1 {
                cell_id: id("cell:byte-fixture"),
                child_id: id("child:bytes:1"),
                generation: Generation::new(/*value*/ 1).expect("generation"),
                scope_digest: digest("scope:byte-fixture"),
                lineage_digest: Digest32::ZERO,
            },
            parent_predecessor: None,
            shared_base,
            adapter,
            head,
            state_schema_digest: digest("opaque-state-schema"),
            optimizer_lineage_digest: digest("optimizer:byte-fixture"),
            artifact_manifest,
            rollback_target: None,
            bundle_digest: Digest32::ZERO,
        };
        bundle.seal().expect("fixture seal");
        let directory = tempfile::tempdir().expect("fixture directory");
        let paths = ["base.bin", "adapter.bin", "head.bin"].map(|name| directory.path().join(name));
        for (path, bytes) in paths.iter().zip(&payloads) {
            fs::write(path, bytes).expect("fixture payload file");
        }
        Self {
            _directory: directory,
            bundle,
            payloads,
            paths,
        }
    }

    fn files(&self) -> (CellParameterFilesV1, [File; 3]) {
        let mut files = self
            .paths
            .each_ref()
            .map(|path| File::open(path).expect("read capability"));
        for file in &mut files {
            file.seek(SeekFrom::Start(2)).expect("initial offset");
        }
        let observed = files
            .each_ref()
            .map(|file| file.try_clone().expect("same open file offset"));
        let [shared_base, adapter, head] = files;
        (
            CellParameterFilesV1 {
                shared_base,
                adapter,
                head,
            },
            observed,
        )
    }

    fn total_bytes(&self) -> u64 {
        self.payloads.iter().map(|bytes| bytes.len() as u64).sum()
    }
}

fn positions(files: &mut [File; 3]) -> [u64; 3] {
    files
        .each_mut()
        .map(|file| file.stream_position().expect("observed file offset"))
}

#[test]
fn complete_named_components_are_owned_under_the_same_borrowed_bundle() {
    let fixture = Fixture::new();
    let (files, mut observed) = fixture.files();
    let loaded = load_cell_parameter_bytes_v1(
        &fixture.bundle,
        fixture.bundle.bundle_digest,
        files,
        fixture.total_bytes(),
    )
    .expect("complete declared byte closure");
    assert_eq!(
        [loaded.shared_base(), loaded.adapter(), loaded.head()],
        fixture.payloads.each_ref().map(Vec::as_slice),
    );
    assert_eq!(loaded.bundle(), &fixture.bundle);
    assert!(std::ptr::eq(loaded.bundle(), &fixture.bundle));
    assert_eq!(
        positions(&mut observed),
        fixture.payloads.each_ref().map(|bytes| bytes.len() as u64)
    );
    fs::write(&fixture.paths[2], b"changed on disk").expect("independent later disk mutation");
    assert_eq!(loaded.head(), fixture.payloads[2]);
}

#[test]
fn external_bundle_pin_is_checked_before_any_payload_read() {
    let fixture = Fixture::new();
    let (files, mut observed) = fixture.files();
    let result = load_cell_parameter_bytes_v1(
        &fixture.bundle,
        digest("another externally retained bundle"),
        files,
        fixture.total_bytes(),
    );
    assert_eq!(result.err(), Some(CellParameterBytesErrorV1::PinMismatch));
    assert_eq!(positions(&mut observed), [2; 3]);
}

#[test]
fn total_byte_limit_is_checked_before_any_payload_read() {
    let fixture = Fixture::new();
    let (files, mut observed) = fixture.files();
    let result = load_cell_parameter_bytes_v1(
        &fixture.bundle,
        fixture.bundle.bundle_digest,
        files,
        fixture.total_bytes() - 1,
    );
    assert_eq!(
        result.err(),
        Some(CellParameterBytesErrorV1::TotalPayloadCapacity)
    );
    assert_eq!(positions(&mut observed), [2; 3]);
}

#[test]
fn last_component_capacity_is_checked_before_any_payload_read() {
    let mut fixture = Fixture::new();
    fixture.bundle.head.artifact.encoded_size_bytes = MAX_COMPONENT_BYTES as u64 + 1;
    seal(&mut fixture.bundle);
    let (files, mut observed) = fixture.files();
    let result = load_cell_parameter_bytes_v1(
        &fixture.bundle,
        fixture.bundle.bundle_digest,
        files,
        u64::MAX,
    );
    assert_eq!(
        result.err(),
        Some(CellParameterBytesErrorV1::ComponentCapacity)
    );
    assert_eq!(positions(&mut observed), [2; 3]);
}

#[test]
fn last_component_length_failure_returns_no_partial_result() {
    let fixture = Fixture::new();
    fs::write(&fixture.paths[2], b"short").expect("short final component");
    let (files, mut observed) = fixture.files();
    let result = load_cell_parameter_bytes_v1(
        &fixture.bundle,
        fixture.bundle.bundle_digest,
        files,
        fixture.total_bytes(),
    );
    assert_eq!(
        result.err(),
        Some(CellParameterBytesErrorV1::Storage(
            ArtifactStorageError::PayloadMismatch
        ))
    );
    assert_eq!(
        positions(&mut observed),
        [
            fixture.payloads[0].len() as u64,
            fixture.payloads[1].len() as u64,
            2
        ]
    );
}

#[test]
fn mixed_last_component_version_does_not_return_bytes_or_mutate_owner() {
    let fixture = Fixture::new();
    let mut owner =
        CellParameterBundleOwnerV1::new(fixture.bundle.identity.scope_digest).expect("owner");
    owner
        .append(Digest32::ZERO, fixture.bundle.clone())
        .expect("genesis metadata");
    let mut successor = fixture.bundle.clone();
    successor.bundle_id = id("bundle:bytes:2");
    successor.identity.child_id = id("child:bytes:2");
    successor.identity.generation = Generation::new(/*value*/ 2).expect("successor generation");
    successor.parent_predecessor = Some(CellBundlePredecessorV1 {
        bundle_id: fixture.bundle.bundle_id.clone(),
        bundle_digest: fixture.bundle.bundle_digest,
        generation: fixture.bundle.identity.generation,
        lineage_digest: fixture.bundle.identity.lineage_digest,
    });
    successor.adapter.mode = CellComponentModeV1::Cloned;
    successor.adapter.source_artifact_digest = Some(fixture.bundle.adapter.artifact.content_digest);
    successor.head = component("head-v2", b"head-2");
    seal(&mut successor);
    owner
        .append(owner.head_digest(), successor)
        .expect("new generation metadata");
    let original_records = owner.records().to_vec();
    let original_head = owner.head_digest();
    let current = owner.current().expect("current metadata record");
    let (files, mut observed) = fixture.files();
    let result =
        load_cell_parameter_bytes_v1(current, current.bundle_digest, files, fixture.total_bytes());
    assert_eq!(
        result.err(),
        Some(CellParameterBytesErrorV1::Storage(
            ArtifactStorageError::PayloadMismatch
        ))
    );
    assert_eq!(
        positions(&mut observed),
        fixture.payloads.each_ref().map(|bytes| bytes.len() as u64)
    );
    assert_eq!(owner.records(), original_records);
    assert_eq!(owner.head_digest(), original_head);
}

#[test]
fn named_file_roles_cannot_be_interchanged() {
    let fixture = Fixture::new();
    let (mut files, _) = fixture.files();
    std::mem::swap(&mut files.shared_base, &mut files.head);
    let result = load_cell_parameter_bytes_v1(
        &fixture.bundle,
        fixture.bundle.bundle_digest,
        files,
        fixture.total_bytes(),
    );
    assert_eq!(
        result.err(),
        Some(CellParameterBytesErrorV1::Storage(
            ArtifactStorageError::PayloadMismatch
        ))
    );
}
