//! Host-pinned registered implementations, staged before a live source scope.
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
use crate::learning_process_profile::LearningProcessProfileV1;

#[cfg(test)]
const PACKAGE: &str = "experiments/verification_cell_verify1";

/// These pins come from the host's source/runtime qualification, never a public task.
pub struct EventMemoryProcessConfigV1 {
    pub python: PathBuf,
    pub python_sha256: Digest32,
    pub project_root: PathBuf,
    /// Relative sources for the registered package; legacy counts are the default.
    pub source_pins: BTreeMap<PathBuf, Digest32>,
    /// Complete runtime_identity() canonical digest, including extensions and threads.
    pub runtime_sha256: Digest32,
    pub maximum_elapsed: Duration,
}

impl EventMemoryProcessConfigV1 {
    pub(super) fn validate(&self) -> Result<()> {
        self.validate_profile(LearningProcessProfileV1::EventCounts)
    }

    pub(crate) fn validate_profile(&self, profile: LearningProcessProfileV1) -> Result<()> {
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
        if profile == LearningProcessProfileV1::ToolState && self.source_pins.len() != profile.required_files().len() {
            return Err("tool worker requires exactly the ten public files".into());
        }
        for name in profile.required_files() {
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
        self.stage_new_profile(attempt, LearningProcessProfileV1::EventCounts)
    }

    pub(crate) fn stage_new_profile(&self, attempt: &Path, profile: LearningProcessProfileV1) -> Result<()> {
        self.validate_profile(profile)?;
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
                &self.project_root.join(profile.package()).join(relative),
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
        let package = attempt.join("package").join(profile.package());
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
        if let Some(namespace) = profile.namespace() {
            write_new(&attempt.join("package/experiments/__init__.py"), namespace)?;
        }
        File::open(attempt.join("package/experiments"))?.sync_all()?;
        File::open(attempt)?.sync_all()?;
        Ok(())
    }

    /// Recovery uses original private files, independent of a later shared checkout.
    pub(super) fn check_original_package(&self, attempt: &Path) -> Result<()> {
        self.check_original_package_profile(attempt, LearningProcessProfileV1::EventCounts)
    }

    pub(crate) fn check_original_package_profile(&self, attempt: &Path, profile: LearningProcessProfileV1) -> Result<()> {
        self.validate_profile(profile)?;
        read_pinned(
            &attempt.join("SOURCE.json"),
            Digest32::of_bytes(&self.manifest_bytes()?),
            128 * 1024,
        )?;
        if let Some(namespace) = profile.namespace() { read_pinned(
            &attempt.join("package/experiments/__init__.py"),
            Digest32::of_bytes(namespace),
            128,
        )?; }
        for (relative, sha) in &self.source_pins {
            read_pinned(
                &attempt.join("package").join(profile.package()).join(relative),
                *sha,
                512 * 1024,
            )?;
        }
        if profile == LearningProcessProfileV1::ToolState {
            for (relative, expected) in [("package", vec!["experiments"]), ("package/experiments", vec!["stateful_tool_loop_v2"]),
                ("package/experiments/stateful_tool_loop_v2", profile.required_files().to_vec())] {
                let directory = attempt.join(relative);
                if !std::fs::symlink_metadata(&directory)?.is_dir() { return Err("original tool package directory replaced".into()); }
                let entries = std::fs::read_dir(&directory)?.map(|e| {
                    let e=e?;
                    if e.file_type()?.is_symlink() { return Err(std::io::Error::other("tool source links forbidden")); }
                    e.file_name().into_string().map_err(|_|std::io::Error::other("ASCII tool source name required"))
                }).collect::<std::io::Result<std::collections::BTreeSet<_>>>()?;
                if entries != expected.iter().map(|s|s.to_string()).collect() { return Err("tool copy has missing or private extra files".into()); }
            }
        }
        Ok(())
    }
}

#[cfg(test)]
#[path = "event_memory_process_source_tests.rs"]
mod tests;
