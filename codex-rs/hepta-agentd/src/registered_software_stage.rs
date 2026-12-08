//! Shared reversible process staging. The two typed controllers retain their
//! different evidence checks and original FinalUse dispatch boundaries.

use super::RegisteredSoftwareProcessConfigV1;
use super::StagedRegisteredSoftwareV1;
use crate::RegisteredSoftwareActionRequestV1;
use crate::SemanticPredictionResultV1;
use crate::cell_semantic_process::private_new;
use crate::cell_semantic_process::read_pinned;
use crate::cell_semantic_process::write_new;
use crate::cell_semantic_wire::public_canonical_bytes;
use crate::registered_execution_basis::RegisteredExecutionBasisV1;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_types::Digest32;
use std::collections::BTreeMap;
use std::fs::File;
use std::path::PathBuf;
use std::process::Command;
use std::process::Stdio;

pub(crate) struct RegisteredProcessSourceV1<'a> {
    pub(crate) request: &'a RegisteredSoftwareActionRequestV1,
    pub(crate) binding: &'a FinalUseBinding,
    pub(crate) semantic: &'a [u8],
    pub(crate) basis: RegisteredExecutionBasisV1,
    pub(crate) provenance: &'a [u8],
    pub(crate) sources: &'a BTreeMap<PathBuf, Digest32>,
}

pub(crate) fn stage_registered_process(
    config: &RegisteredSoftwareProcessConfigV1,
    source: RegisteredProcessSourceV1<'_>,
) -> SemanticPredictionResultV1<StagedRegisteredSoftwareV1> {
    if Digest32::of_bytes(source.provenance) != source.basis.digest()
        || source.binding.scope_sha256 != source.basis.effect_scope().into_array()
    {
        return Err("exact original registered execution basis required".into());
    }
    let workload = read_pinned(&config.workload, source.basis.workload(), 1024 * 1024)?;
    let mut sources = Vec::new();
    for (relative, digest) in source.sources {
        sources.push((
            relative.clone(),
            read_pinned(&config.project_root.join(relative), *digest, 512 * 1024)?,
        ));
    }
    let mut input = public_canonical_bytes(&serde_json::to_value(source.request)?)?;
    let path = config
        .attempts_root
        .join(Digest32::of_bytes(&input).to_string());
    std::fs::create_dir(&path)?;
    {
        use std::os::unix::fs::PermissionsExt;
        std::fs::set_permissions(&path, std::fs::Permissions::from_mode(0o700))?;
    }
    File::open(&config.attempts_root)?.sync_all()?;
    input.push(b'\n');
    write_new(&path.join("request.json"), &input)?;
    write_new(&path.join("workload.json"), &workload)?;
    write_new(&path.join(source.basis.source_name()), source.provenance)?;
    write_new(
        &path.join("binding.json"),
        &serde_json::to_vec(source.binding)?,
    )?;
    write_new(&path.join("predecision-source.bin"), source.semantic)?;
    let package = path.join("package");
    std::fs::create_dir(&package)?;
    for (relative, bytes) in sources {
        let target = package.join(relative);
        std::fs::create_dir_all(target.parent().ok_or("source parent missing")?)?;
        write_new(&target, &bytes)?;
    }
    if !package.join("experiments/__init__.py").exists() {
        write_new(
            &package.join("experiments/__init__.py"),
            b"\"\"\"Isolated registered actor namespace.\"\"\"\n",
        )?;
    }
    for relative in source.sources.keys() {
        let mut directory = package
            .join(relative)
            .parent()
            .ok_or("source parent missing")?
            .to_path_buf();
        while directory.starts_with(&package) {
            File::open(&directory)?.sync_all()?;
            if !directory.pop() {
                break;
            }
        }
    }
    let stdout = private_new(&path.join("stdout.json"))?;
    let stderr = private_new(&path.join("stderr.log"))?;
    let mut command = Command::new(&config.python);
    command
        .args([
            "-B",
            "-m",
            "experiments.verification_cell_verify1.software_action",
            "execute",
            "--workload",
        ])
        .arg(path.join("workload.json"))
        .arg("--workload-sha")
        .arg(source.basis.workload().to_string())
        .arg("--directory")
        .arg(path.join("actor-result"))
        .current_dir(&package)
        .env_remove("PYTHONPATH")
        .stdin(Stdio::from(File::open(path.join("request.json"))?))
        .stdout(Stdio::from(stdout))
        .stderr(Stdio::from(stderr));
    File::open(&path)?.sync_all()?;
    Ok(StagedRegisteredSoftwareV1 {
        request: source.request.clone(),
        binding: source.binding.clone(),
        basis: source.basis,
        path,
        command,
        maximum_elapsed: config.maximum_elapsed,
    })
}
