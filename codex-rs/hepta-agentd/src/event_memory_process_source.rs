//! Host-supplied event-count implementation, staged before a live source scope.
//! Exact private source copies describe a quiescent host; they confer no owner rights.
use std::collections::BTreeMap;
use std::fs::File;
use std::path::Component;
use std::path::Path;
use std::path::PathBuf;
use std::time::Duration;

use codex_hepta_types::Digest32;

use crate::cell_semantic_process::read_pinned;
use crate::cell_semantic_process::write_new;
use crate::cell_semantic_wire::SemanticPredictionResultV1 as Result;

const PACKAGE: &str = "experiments/verification_cell_verify1";
const NAMESPACE: &[u8] = b"\"\"\"Private event-count update package.\"\"\"\n";

/// These pins come from the host's source/runtime qualification, never a public task.
pub struct EventMemoryProcessConfigV1 {
    pub python: PathBuf,
    pub python_sha256: Digest32,
    pub project_root: PathBuf,
    /// All recursive Python files relative to verification_cell_verify1.
    pub source_pins: BTreeMap<PathBuf, Digest32>,
    /// Complete runtime_identity() canonical digest, including extensions and threads.
    pub runtime_sha256: Digest32,
    pub maximum_elapsed: Duration,
}

impl EventMemoryProcessConfigV1 {
    pub(super) fn validate(&self) -> Result<()> {
        if !self.python.is_absolute()
            || !self.project_root.is_absolute()
            || !(Duration::from_secs(1)..=Duration::from_secs(25)).contains(&self.maximum_elapsed)
            || !(1..=512).contains(&self.source_pins.len())
            || self.python_sha256.is_zero()
            || self.runtime_sha256.is_zero()
        {
            return Err("explicit bounded host memory configuration required".into());
        }
        for relative in self.source_pins.keys() {
            let name = relative.to_str().ok_or("UTF-8 source path required")?;
            if !name.is_ascii()
                || name.len() > 1024
                || name.contains('\\')
                || name.contains(':')
                || relative.is_absolute()
                || relative.extension().and_then(|x| x.to_str()) != Some("py")
                || name
                    .split('/')
                    .any(|p| p.is_empty() || p == "." || p == "..")
                || relative
                    .components()
                    .any(|p| !matches!(p, Component::Normal(_)))
            {
                return Err("normalized ASCII relative Python source required".into());
            }
        }
        for name in [
            "__init__.py",
            "event_memory_live_import.py",
            "source_memory_service_artifact.py",
            "event_memory_dev_io.py",
            "event_scoped_memory.py",
            "source_key_memory.py",
            "source_memory_domain/__init__.py",
            "model_protocol.py",
        ] {
            if !self.source_pins.contains_key(Path::new(name)) {
                return Err("actual source-memory implementation pins incomplete".into());
            }
        }
        Ok(())
    }

    pub(super) fn manifest_bytes(&self) -> Result<Vec<u8>> {
        let values: BTreeMap<_, _> = self
            .source_pins
            .iter()
            .map(|(path, sha)| {
                (
                    path.to_str().expect("source paths validated"),
                    sha.to_string(),
                )
            })
            .collect();
        Ok(serde_json::to_vec(&values)?)
    }

    /// Create an attempt exactly once. Existing or partially written attempts are
    /// retained; this method never removes them, launches Python or retries an update.
    pub(super) fn stage_new(&self, attempt: &Path) -> Result<()> {
        self.validate()?;
        if !attempt.is_absolute() {
            return Err("absolute host-owned attempt directory required".into());
        }
        let executable = File::open(&self.python)?;
        if Digest32::of_reader(executable, 512 * 1024 * 1024)? != self.python_sha256 {
            return Err("host Python executable differs from its pin".into());
        }
        let mut sources = BTreeMap::new();
        let mut total = 0_usize;
        for (relative, sha) in &self.source_pins {
            let bytes = read_pinned(
                &self.project_root.join(PACKAGE).join(relative),
                *sha,
                512 * 1024,
            )?;
            total = total
                .checked_add(bytes.len())
                .ok_or("source length overflow")?;
            if total > 16 * 1024 * 1024 {
                return Err("bounded complete source package required".into());
            }
            sources.insert(relative, bytes);
        }
        std::fs::create_dir(attempt)?;
        {
            use std::os::unix::fs::PermissionsExt;
            std::fs::set_permissions(attempt, std::fs::Permissions::from_mode(0o700))?;
        }
        File::open(attempt.parent().ok_or("attempt parent missing")?)?.sync_all()?;
        write_new(&attempt.join("SOURCE.json"), &self.manifest_bytes()?)?;
        let package = attempt.join("package").join(PACKAGE);
        for (relative, bytes) in sources {
            let path = package.join(relative);
            std::fs::create_dir_all(path.parent().ok_or("source parent absent")?)?;
            write_new(&path, &bytes)?;
            let mut directory = path.parent().ok_or("source parent absent")?.to_path_buf();
            while directory.starts_with(attempt) {
                File::open(&directory)?.sync_all()?;
                if !directory.pop() {
                    break;
                }
            }
        }
        write_new(&attempt.join("package/experiments/__init__.py"), NAMESPACE)?;
        File::open(attempt.join("package/experiments"))?.sync_all()?;
        File::open(attempt)?.sync_all()?;
        Ok(())
    }

    /// Recovery uses original private files, independent of a later shared checkout.
    pub(super) fn check_original_package(&self, attempt: &Path) -> Result<()> {
        self.validate()?;
        read_pinned(
            &attempt.join("SOURCE.json"),
            Digest32::of_bytes(&self.manifest_bytes()?),
            128 * 1024,
        )?;
        read_pinned(
            &attempt.join("package/experiments/__init__.py"),
            Digest32::of_bytes(NAMESPACE),
            128,
        )?;
        for (relative, sha) in &self.source_pins {
            read_pinned(
                &attempt.join("package").join(PACKAGE).join(relative),
                *sha,
                512 * 1024,
            )?;
        }
        Ok(())
    }
}

#[cfg(test)]
#[path = "event_memory_process_source_tests.rs"]
mod tests;
