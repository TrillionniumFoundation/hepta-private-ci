//! Externally retained test-input identity, never a source/selection permission.
use super::*;
use serde::{Deserialize, Serialize};
use std::collections::BTreeSet;
use std::os::unix::fs::MetadataExt;
use wire::{hash, require};

#[derive(Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct SealedFile {
    pub path: PathBuf, pub bytes: u64, pub sha256: String, pub domain: String,
    pub mode: u32, pub dev: u64, pub ino: u64, pub modified_ns: i128,
}
#[derive(Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct WarmSeal {
    schema: String, warm_pid: u32, warm_exit_code: i32, export_sha256: String,
    pub files: Vec<SealedFile>,
}

fn metadata(path: &Path) -> PipelineResult<(u64, Digest32, serde_json::Value)> {
    let before = std::fs::symlink_metadata(path)?;
    require(before.is_file() && before.nlink() == 1 && before.len() <= 67_108_864, "bounded original file")?;
    let file = File::open(path)?;
    let opened = file.metadata()?;
    require((before.dev(), before.ino()) == (opened.dev(), opened.ino()), "same original file during open")?;
    let digest = Digest32::of_reader(&file, 67_108_864)?;
    let after = file.metadata()?;
    require((before.len(), before.mtime(), before.mtime_nsec()) == (after.len(), after.mtime(), after.mtime_nsec()), "original file changed while read")?;
    Ok((after.len(), digest, serde_json::json!({"mode":after.mode(), "dev":after.dev(), "ino":after.ino(),
        "modified_ns":i128::from(after.mtime()) * 1_000_000_000 + i128::from(after.mtime_nsec())})))
}
fn paths(root: &Path, output: &mut BTreeSet<PathBuf>) -> PipelineResult {
    require(std::fs::symlink_metadata(root)?.is_dir(), "original protected directory")?;
    for entry in std::fs::read_dir(root)? {
        let path = entry?.path();
        let kind = std::fs::symlink_metadata(&path)?.file_type();
        if kind.is_dir() { paths(&path, output)?; }
        else if kind.is_file() { output.insert(path); }
        else { return Err("non-regular protected owner entry".into()); }
    }
    Ok(())
}
pub(super) fn load(root: &Path) -> PipelineResult<(WarmExport, WarmSeal)> {
    let expected: Digest32 = std::env::var("HEPTA_TEMPORAL_WARM_SEAL_SHA256")?.parse()?;
    let raw = wire::bytes(&root.join("WARM_SEAL.json"))?;
    require(Digest32::of_bytes(&raw) == expected, "external warm input pin")?;
    let seal: WarmSeal = serde_json::from_slice(&raw)?;
    let exported = wire::bytes(&root.join("WARM_EXPORT.json"))?;
    require(Digest32::of_bytes(&exported) == seal.export_sha256.parse()?, "original warm export bytes")?;
    let export: WarmExport = serde_json::from_slice(&exported)?;
    require(seal.schema == "hepta.temporal-cold.warm-seal.v1" && export.schema == "hepta.temporal-cold.warm-export.v1"
        && seal.warm_exit_code == 0 && seal.warm_pid == export.warm_pid && export.warm_pid != std::process::id(), "distinct completed warm process")?;
    require(!seal.files.is_empty() && seal.files.len() <= 4096, "bounded complete warm seal")?;
    let protected_roots = [root.join("good"), root.join("task-inputs"), root.join("activation-state"),
        root.join("activation-frontier"), export.artifact_root.clone()];
    let mut actual = BTreeSet::new();
    for path in &protected_roots { paths(path, &mut actual)?; }
    let mut listed = BTreeSet::new();
    let mut all = BTreeSet::new();
    for pin in &seal.files {
        require(pin.path.is_absolute() && pin.path.canonicalize()? == pin.path && all.insert(pin.path.clone()), "unique canonical original path")?;
        let protected = protected_roots.iter().any(|parent| pin.path.starts_with(parent));
        let exported = pin.path == root.join("WARM_EXPORT.json") || pin.path == root.join("FROZEN_PLAN.json");
        require((pin.domain == "protected" && (protected || exported))
            || (pin.domain == "authbus-runtime" && pin.path.starts_with(&export.authbus_root)), "declared original path scope")?;
        if protected { listed.insert(pin.path.clone()); }
        let (length, digest, _) = metadata(&pin.path)?;
        require(length == pin.bytes && digest == pin.sha256.parse()?, "complete original warm input identity")?;
    }
    require(actual == listed, "all protected owner files were sealed; no added input")?;
    require(seal.files.iter().any(|p| p.path == root.join("WARM_EXPORT.json"))
        && seal.files.iter().any(|p| p.path == root.join("FROZEN_PLAN.json")), "export and plan included in external seal")?;
    require(hash(export.qualification_digest) == Digest32::of_bytes(&wire::bytes(&root.join("good/qualification.json"))?), "original measured qualification bytes")?;
    Ok((export, seal))
}

pub(super) fn protected_after(seal: &WarmSeal) -> PipelineResult<serde_json::Value> {
    let mut changes = Vec::new();
    let mut protected = 0;
    for pin in &seal.files {
        if pin.domain != "protected" { continue; }
        let (length, digest, actual) = metadata(&pin.path)?;
        require(length == pin.bytes && digest == pin.sha256.parse()?, "protected source/owner content changed")?;
        let old = serde_json::json!({"mode":pin.mode,"dev":pin.dev,"ino":pin.ino,"modified_ns":pin.modified_ns});
        if old != actual { changes.push(serde_json::json!({"path":pin.path,"before":old,"after":actual})); }
        protected += 1;
    }
    Ok(serde_json::json!({"protected_files":protected,"protected_content_unchanged":true,
        "observed_metadata_changes":changes,"authbus_runtime":"separately diffed; new task may append existing durable owners", "scope":"content checks do not grant authority"}))
}
