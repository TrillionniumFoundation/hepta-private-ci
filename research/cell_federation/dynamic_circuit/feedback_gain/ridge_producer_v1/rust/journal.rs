//! Actual public computational API requests and returns.
//!
//! An unmatched durable request may or may not have entered the method. It is
//! never evidence of zero calls. Getter methods and internal constructor work
//! are not separately counted as public computational calls.

use std::fmt::Display;
use std::fs::create_dir;
use std::fs::hard_link;
use std::fs::remove_file;
use std::fs::symlink_metadata;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;
use std::time::Instant;

use codex_hepta_types::Digest32;
use serde::Serialize;
use serde_json::json;
use serde_json::Value;

use crate::files::same_file;
use crate::files::sync_directory;
use crate::files::write_new;

pub const MAX_RECORDS: usize = 64;
pub const MAX_LINE_BYTES: usize = 65_536;
pub const MAX_JOURNAL_BYTES: usize = 1_048_576;

#[derive(Clone, Copy, Debug, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Api {
    ArtifactFromBytes,
    PortFromBytes,
    RawPredictQ12,
    RidgeNew,
    RidgeObserve,
    RidgePropose,
}

#[derive(Clone, Copy, Debug, Default, Serialize)]
pub struct Counts {
    pub requests: u64,
    pub returns: u64,
    pub successes: u64,
}

#[derive(Clone, Debug, Default, Serialize)]
pub struct Counters {
    pub artifact_from_bytes: Counts,
    pub port_from_bytes: Counts,
    pub raw_predict_q12: Counts,
    pub ridge_new: Counts,
    pub ridge_observe: Counts,
    pub ridge_propose: Counts,
}

impl Counters {
    fn slot(&mut self, api: Api) -> &mut Counts {
        match api {
            Api::ArtifactFromBytes => &mut self.artifact_from_bytes,
            Api::PortFromBytes => &mut self.port_from_bytes,
            Api::RawPredictQ12 => &mut self.raw_predict_q12,
            Api::RidgeNew => &mut self.ridge_new,
            Api::RidgeObserve => &mut self.ridge_observe,
            Api::RidgePropose => &mut self.ridge_propose,
        }
    }
}

pub struct Journal {
    directory: PathBuf,
    file: File,
    execution_id: String,
    started: Instant,
    expected: Vec<u8>,
    records: usize,
    calls: u64,
    counters: Counters,
    poisoned: bool,
    sealed: bool,
}

impl Journal {
    pub fn create(directory: &Path, execution_id: &str, request: &[u8]) -> Result<Self, String> {
        create_dir(directory).map_err(|error| format!("journal_create:{error}"))?;
        sync_directory(directory.parent().ok_or("journal_parent_missing")?)?;
        write_new(&directory.join("REQUEST.raw"), request)?;
        let file = OpenOptions::new()
            .read(true)
            .write(true)
            .create_new(true)
            .open(directory.join("EVENTS.jsonl"))
            .map_err(|error| format!("journal_file_create:{error}"))?;
        sync_directory(directory)?;
        let mut journal = Self {
            directory: directory.to_owned(),
            file,
            execution_id: execution_id.to_owned(),
            started: Instant::now(),
            expected: Vec::new(),
            records: 0,
            calls: 0,
            counters: Counters::default(),
            poisoned: false,
            sealed: false,
        };
        journal.record(
            "begin",
            json!({
                "request_bytes": request.len(),
                "request_sha256": Digest32::of_bytes(request).to_string(),
                "max_records": MAX_RECORDS,
                "max_line_bytes": MAX_LINE_BYTES,
                "max_journal_bytes": MAX_JOURNAL_BYTES,
            }),
        )?;
        Ok(journal)
    }

    pub fn attach(&mut self, name: &str, raw: &[u8], limit: usize) -> Result<Value, String> {
        if self.poisoned
            || self.sealed
            || name.is_empty()
            || name.len() > 128
            || name == "."
            || name == ".."
            || !name
                .bytes()
                .all(|byte| byte.is_ascii_alphanumeric() || b"._-".contains(&byte))
            || raw.len() > limit
        {
            return Err("attachment_name_or_budget".to_owned());
        }
        if let Err(error) = write_new(&self.directory.join(name), raw)
            .and_then(|()| sync_directory(&self.directory))
        {
            self.poisoned = true;
            eprintln!("ridge_original_attachment_error:{name}:{error}");
            return Err(error);
        }
        let binding = json!({
            "path": name, "bytes": raw.len(),
            "sha256": Digest32::of_bytes(raw).to_string(),
        });
        self.record("attachment", binding.clone())?;
        Ok(binding)
    }

    pub fn record(&mut self, event: &str, data: Value) -> Result<(), String> {
        if self.poisoned || self.sealed {
            return Err("journal_unavailable".to_owned());
        }
        let record = json!({
            "schema": "hepta.memory-ridge.producer.event.v1",
            "execution_id": self.execution_id,
            "sequence": self.records,
            "elapsed_ns": self.started.elapsed().as_nanos().to_string(),
            "event": event,
            "data": data,
        });
        let mut raw =
            serde_json::to_vec(&record).map_err(|error| format!("journal_encode:{error}"))?;
        raw.push(b'\n');
        if self.records >= MAX_RECORDS
            || raw.len() > MAX_LINE_BYTES
            || self.expected.len() + raw.len() > MAX_JOURNAL_BYTES
        {
            self.poisoned = true;
            return Err("journal_budget_exceeded".to_owned());
        }
        if let Err(error) = self
            .file
            .write_all(&raw)
            .and_then(|()| self.file.sync_all())
        {
            self.poisoned = true;
            return Err(format!("journal_write:{error}"));
        }
        self.expected.extend_from_slice(&raw);
        self.records += 1;
        Ok(())
    }

    pub fn call<T, E: Display>(
        &mut self,
        api: Api,
        input: Value,
        execute: impl FnOnce() -> Result<T, E>,
        output: impl FnOnce(&T) -> Value,
    ) -> Result<(u64, Result<T, E>), String> {
        let call_id = self.calls;
        self.record(
            "api_request",
            json!({"call_id": call_id, "api": api, "input": input}),
        )?;
        self.calls += 1;
        self.counters.slot(api).requests += 1;
        let started = Instant::now();
        let result = execute();
        let call_wall_ns = started.elapsed().as_nanos();
        self.counters.slot(api).returns += 1;
        let returned = match &result {
            Ok(value) => {
                self.counters.slot(api).successes += 1;
                json!({"ok": true, "output": output(value)})
            }
            Err(error) => json!({"ok": false, "error": error.to_string()}),
        };
        if let Err(journal_error) = self.record(
            "api_return",
            json!({
                "call_id": call_id, "api": api, "call_wall_ns": call_wall_ns.to_string(),
                "returned": returned,
            }),
        ) {
            if let Err(original) = &result {
                eprintln!("ridge_original_api_error:{api:?}:{original}");
            }
            return Err(format!("ridge_api_return_publication:{journal_error}"));
        }
        Ok((call_id, result))
    }

    fn verify_frozen(&mut self) -> Result<(), String> {
        let before = self
            .file
            .metadata()
            .map_err(|error| format!("journal_stat:{error}"))?;
        if before.len() != self.expected.len() as u64 {
            return Err("journal_frozen_size".to_owned());
        }
        self.file
            .seek(SeekFrom::Start(0))
            .map_err(|error| format!("journal_seek:{error}"))?;
        let mut raw = Vec::new();
        Read::by_ref(&mut self.file)
            .take(self.expected.len() as u64 + 1)
            .read_to_end(&mut raw)
            .map_err(|error| format!("journal_readback:{error}"))?;
        let after = self
            .file
            .metadata()
            .map_err(|error| format!("journal_final_stat:{error}"))?;
        let named = symlink_metadata(self.directory.join("EVENTS.jsonl"))
            .map_err(|error| format!("journal_final_path_stat:{error}"))?;
        if raw != self.expected
            || raw.iter().filter(|byte| **byte == b'\n').count() != self.records
            || !same_file(&before, &after)
            || !same_file(&after, &named)
        {
            return Err("journal_readback_mismatch".to_owned());
        }
        Ok(())
    }

    pub fn finish(&mut self, outcome: Value) -> Result<Value, String> {
        self.record(
            "outcome",
            json!({"outcome": outcome, "counters": self.counters}),
        )?;
        if let Err(error) = self.verify_frozen() {
            self.poisoned = true;
            return Err(error);
        }
        self.sealed = true;
        let result = json!({
            "schema": "hepta.memory-ridge.producer.result.v1",
            "execution_id": self.execution_id,
            "outcome": outcome,
            "counters": self.counters,
            "journal": {
                "path": "EVENTS.jsonl", "records": self.records,
                "bytes": self.expected.len(),
                "sha256": Digest32::of_bytes(&self.expected).to_string(),
            },
            "counts_scope": "explicit_public_computational_methods",
            "ordinary_execute_runtime_receipt": null,
            "authority_granted_by_builder": false,
        });
        let mut raw =
            serde_json::to_vec(&result).map_err(|error| format!("result_encode:{error}"))?;
        raw.push(b'\n');
        if raw.len() > MAX_JOURNAL_BYTES {
            return Err("result_budget_exceeded".to_owned());
        }
        let pending = self.directory.join(".RESULT.pending");
        let published = self.directory.join("RESULT.json");
        write_new(&pending, &raw)?;
        hard_link(&pending, &published).map_err(|error| format!("result_publish:{error}"))?;
        sync_directory(&self.directory)?;
        remove_file(&pending).map_err(|error| format!("result_unlink_pending:{error}"))?;
        sync_directory(&self.directory)?;
        Ok(result)
    }
}
