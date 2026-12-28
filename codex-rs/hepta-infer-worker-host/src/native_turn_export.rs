//! Explicit private export of this process's actual settled native turn.
//! This file format is descriptive only: it cannot reconstruct an observation
//! owner, training permission, final-use authority, or useful-work proof.

use std::error::Error as StdError;
use std::fs::File;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;

use codex_hepta_codex_adapter::request_digest;
use codex_hepta_infer_worker_host::native_app_server::NativeObservedTurnV1;
use codex_hepta_infer_worker_host::native_app_server::NativeTurnObservationOwnerV1;
use codex_hepta_types::Digest32;
use serde_json::Value;
use serde_json::json;

type Result<T> = std::result::Result<T, Box<dyn StdError + Send + Sync>>;

pub(super) struct ObservedTurnOutput {
    file: File,
    directory: File,
    path: PathBuf,
    request_id: String,
}

impl ObservedTurnOutput {
    /// Reserve an absent path before any model call. The same file descriptor
    /// is retained through completion; interrupted/failed files are never reused.
    #[cfg(unix)]
    pub(super) fn create(path: &Path, request_id: &str) -> Result<Self> {
        use std::fs::OpenOptions;
        use std::os::unix::fs::MetadataExt;
        use std::os::unix::fs::OpenOptionsExt;
        use std::path::Component;

        if !path.is_absolute()
            || path.file_name().is_none()
            || path
                .components()
                .any(|part| !matches!(part, Component::RootDir | Component::Normal(_)))
        {
            return Err("observed turn output requires an absolute new file path".into());
        }
        let parent = path.parent().ok_or("observed turn output has no parent")?;
        let uid = rustix::process::geteuid().as_raw();
        for ancestor in parent.ancestors() {
            let metadata = std::fs::symlink_metadata(ancestor)?;
            let sticky_root = metadata.uid() == 0 && metadata.mode() & 0o1000 != 0;
            if !metadata.is_dir()
                || (metadata.uid() != 0 && metadata.uid() != uid)
                || (metadata.mode() & 0o022 != 0 && !sticky_root)
            {
                return Err(
                    "observed turn output ancestry must be protected and contain no symlinks"
                        .into(),
                );
            }
        }
        let metadata = std::fs::symlink_metadata(parent)?;
        if metadata.uid() != uid || metadata.mode() & 0o077 != 0 {
            return Err("observed turn output parent must be a private owner directory".into());
        }
        let directory = OpenOptions::new()
            .read(true)
            .custom_flags(libc::O_DIRECTORY | libc::O_NOFOLLOW)
            .open(parent)?;
        let file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .mode(0o600)
            .custom_flags(libc::O_NOFOLLOW)
            .open(path)?;
        let mut output = Self {
            file,
            directory,
            path: path.to_path_buf(),
            request_id: request_id.to_string(),
        };
        output.write_document(&json!({
            "schema": "hepta.native.observed-turn-export.v1",
            "capture_status": "pending",
            "request_id": request_id,
            "authority": "deny_all"
        }))?;
        Ok(output)
    }

    #[cfg(not(unix))]
    pub(super) fn create(_path: &Path, _request_id: &str) -> Result<Self> {
        Err("private observed turn export requires Unix".into())
    }

    /// Capture failure is independent of the model outcome. Only the live owner
    /// is consulted: journal records and existing files are never decoded here.
    pub(super) fn finish(&mut self, owner: &NativeTurnObservationOwnerV1) -> Value {
        let result = (|| -> Result<(&'static str, Option<String>)> {
            let observed = owner.get(&self.request_id)?;
            let digest = observed.as_ref().map(|value| value.digest().to_string());
            let (status, document) = match observed {
                Some(observed) => ("exported", observation_document(&observed)?),
                None => (
                    "unavailable",
                    json!({
                        "schema": "hepta.native.observed-turn-export.v1",
                        "capture_status": "unavailable",
                        "request_id": self.request_id,
                        "reason": "no_fresh_successful_observation",
                        "authority": "deny_all"
                    }),
                ),
            };
            self.write_document(&document)?;
            Ok((status, digest))
        })();
        let (status, digest, reason) = match result {
            Ok((status, digest)) => (status, digest, None),
            Err(error) => ("failed", None, Some(error.to_string())),
        };
        json!({
            "schema": "hepta.native.observed-turn-export-status.v1",
            "request_id": self.request_id,
            "status": status,
            "observed_turn_digest": digest,
            "reason": reason
        })
    }

    fn write_document(&mut self, document: &Value) -> Result<()> {
        self.require_original_path()?;
        self.file.seek(SeekFrom::Start(0))?;
        serde_json::to_writer(&mut self.file, document)?;
        self.file.write_all(b"\n")?;
        let length = self.file.stream_position()?;
        self.file.set_len(length)?;
        self.file.sync_all()?;
        self.directory.sync_all()?;
        self.require_original_path()
    }

    #[cfg(unix)]
    fn require_original_path(&self) -> Result<()> {
        use std::os::unix::fs::MetadataExt;

        let actual = std::fs::symlink_metadata(&self.path)?;
        let opened = self.file.metadata()?;
        let parent = self
            .path
            .parent()
            .ok_or("observed turn output has no parent")?;
        let actual_parent = std::fs::symlink_metadata(parent)?;
        let opened_parent = self.directory.metadata()?;
        if !actual.is_file()
            || actual.nlink() != 1
            || actual.uid() != rustix::process::geteuid().as_raw()
            || actual.mode() & 0o777 != 0o600
            || (actual.dev(), actual.ino()) != (opened.dev(), opened.ino())
            || !actual_parent.is_dir()
            || actual_parent.mode() & 0o077 != 0
            || (actual_parent.dev(), actual_parent.ino())
                != (opened_parent.dev(), opened_parent.ino())
        {
            return Err("observed turn output file or private directory identity changed".into());
        }
        Ok(())
    }

    #[cfg(not(unix))]
    fn require_original_path(&self) -> Result<()> {
        Err("private observed turn export requires Unix".into())
    }
}

fn observation_document(observed: &NativeObservedTurnV1) -> Result<Value> {
    let intent = observed.binding();
    let binding = intent
        .app_server_binding
        .as_ref()
        .ok_or("observed turn lacks App Server binding")?;
    Ok(json!({
        "schema": "hepta.native.observed-turn-export.v1",
        "capture_status": "observed",
        "authority": "deny_all",
        "grants_any_authority": observed.authority().grants_any(),
        "owner": observed.owner().as_str(),
        "generation": observed.generation(),
        "observed_turn_digest": observed.digest().to_string(),
        "operation_binding": {
            "operation_id": intent.operation_id.as_str(),
            "thread_id": intent.thread_id.as_str(),
            "method_id": intent.method_id.as_str(),
            "payload_digest": intent.payload_digest.to_string(),
            "lease_payload_digest": intent.lease_payload_digest.to_string(),
            "deadline_ms": intent.deadline_ms,
            "request_digest": request_digest(intent).to_string(),
            "app_server_binding": {
                "source_admission_digest": binding.source_admission_digest.to_string(),
                "agent_generation": binding.agent_generation.get(),
                "session_id": binding.session_id.as_str(),
                "client_user_message_id": binding.client_user_message_id.as_str(),
                "user_input_digest": binding.user_input_digest.to_string(),
                "protocol_id": binding.protocol_id.as_str(),
                "app_server_version": binding.app_server_version,
                "codex_home_digest": binding.codex_home_digest.to_string(),
                "connection_id": binding.connection_id
            }
        },
        "request_payload_digest": Digest32::of_bytes(observed.request_payload()).to_string(),
        "terminal_payload_digest": Digest32::of_bytes(observed.terminal_payload()).to_string(),
        "output_payload_digest": Digest32::of_bytes(observed.output_payload()).to_string(),
        // JSON strings retain the exact serialized UTF-8 bytes after decoding.
        // Parsing and reserializing a Value here would change those bytes.
        "request_payload_json": std::str::from_utf8(observed.request_payload())?,
        "terminal_payload_json": std::str::from_utf8(observed.terminal_payload())?,
        "output_payload_json": std::str::from_utf8(observed.output_payload())?
    }))
}

#[cfg(all(test, unix))]
#[path = "native_turn_export_tests.rs"]
mod tests;
