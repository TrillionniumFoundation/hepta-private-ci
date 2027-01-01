// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! One controller receipt through the existing descriptor and ownership fences.
use super::super::super::config::{inventory_owner_is_current, ExecutionMode, HostConfig};
use super::super::{
	check_binding, runtime_config, valid_name, verify_host_binding, JobRecord, ProcessRefParams,
	MAX_JOB_RECORD_BYTES, REGISTRY_ACCESS,
};
use super::{named_stamp, open_at, stamp, stamp_digest, Directories, Stamp};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::fs::Metadata;
use std::io::{Read, Seek, SeekFrom};
use std::os::unix::fs::MetadataExt;
use std::path::Path;
use std::time::{Duration, Instant};

const MAX_RESPONSE_BYTES: usize = 8192;
const MAX_ROOT_BYTES: usize = 4096;
const OBSERVATION_BUDGET: Duration = Duration::from_secs(2);
type Observed<T> = std::result::Result<T, Fault>;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Fault {
	Identity,
	Disabled,
	HostDenied,
	OwnerUnavailable,
	RegistryBusy,
	Root,
	Unavailable,
	UnsafeRecord,
	Corrupt,
	Binding,
	Changed,
	Budget,
	Response,
}

impl std::fmt::Display for Fault {
	fn fmt(&self, output: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
		output.write_str(match self {
			Self::Identity => "PROCESS_RECORD_INVALID_IDENTITY",
			Self::Disabled => "PROCESS_RECORD_RUNTIME_UNAVAILABLE",
			Self::HostDenied => "PROCESS_RECORD_HOST_UNAVAILABLE",
			Self::OwnerUnavailable => "PROCESS_RECORD_OWNER_UNAVAILABLE",
			Self::RegistryBusy => "PROCESS_RECORD_REGISTRY_BUSY",
			Self::Root => "PROCESS_RECORD_ROOT_UNAVAILABLE",
			Self::Unavailable => "PROCESS_RECORD_UNAVAILABLE",
			Self::UnsafeRecord => "PROCESS_RECORD_INODE_OR_SIZE_REFUSED",
			Self::Corrupt => "PROCESS_RECORD_SCHEMA_REFUSED",
			Self::Binding => "PROCESS_RECORD_BINDING_MISMATCH",
			Self::Changed => "PROCESS_RECORD_CHANGED_DURING_OBSERVATION",
			Self::Budget => "PROCESS_RECORD_OBSERVATION_BUDGET_EXCEEDED",
			Self::Response => "PROCESS_RECORD_RESPONSE_UNAVAILABLE",
		})
	}
}

impl std::error::Error for Fault {}

#[derive(Serialize)]
struct Projection {
	host: String,
	job_id: String,
	created_unix_ms_decimal: String,
	execution_mode: ExecutionMode,
	system_jobctl: bool,
	request_digest: Option<String>,
	request_digest_state: &'static str,
	recorded_launch_state: Option<&'static str>,
	launch_state_field_present: bool,
	launch_state_recognized: bool,
	launch_error_present: bool,
	launch_error_class: &'static str,
	record_bytes: u64,
	record_sha256: String,
	record_stamp_sha256: String,
}

#[derive(Serialize)]
struct Observation {
	schema: &'static str,
	observation_scope: &'static str,
	status_authoritative: bool,
	historical_execution_outcome: &'static str,
	remote_observation_performed: bool,
	registry_scan_performed: bool,
	observation_started_unix_ms_decimal: String,
	observation_completed_unix_ms_decimal: String,
	record: Projection,
}

fn identity(params: &ProcessRefParams) -> Observed<()> {
	if !valid_name(&params.host) || !valid_name(&params.job_id) {
		return Err(Fault::Identity);
	}
	Ok(())
}

fn safe_inode(info: &Metadata, uid: u32) -> Observed<()> {
	if !info.is_file()
		|| info.uid() != uid
		|| info.mode() & 0o7777 != 0o600
		|| info.nlink() != 1
		|| info.len() == 0
		|| info.len() > MAX_JOB_RECORD_BYTES
	{
		return Err(Fault::UnsafeRecord);
	}
	Ok(())
}

fn projection(record: &JobRecord, raw: &[u8], before: Stamp) -> Observed<Projection> {
	#[derive(Deserialize)]
	struct Presence {
		launch_state: Option<String>,
	}
	let presence: Presence = serde_json::from_slice(raw).map_err(|_| Fault::Corrupt)?;
	if record.request_digest.as_deref().is_some_and(|digest| {
		digest.len() != 64
			|| !digest
				.bytes()
				.all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
	}) {
		return Err(Fault::Corrupt);
	}
	let recorded_launch_state = match presence.launch_state.as_deref() {
		Some("pending") => Some("pending"),
		Some("launched") => Some("launched"),
		Some("launch_failed") => Some("launch_failed"),
		Some("launch_unknown") => Some("launch_unknown"),
		Some("cancelled") => Some("cancelled"),
		_ => None,
	};
	let launch_error_class = match record.launch_error.as_deref() {
		None => "absent",
		Some("Remote launch outcome unavailable") => "remote_launch_outcome_unavailable",
		Some("Remote launch state unavailable") => "remote_launch_state_unavailable",
		Some(_) => "redacted",
	};
	Ok(Projection {
		host: record.host.clone(),
		job_id: record.id.clone(),
		created_unix_ms_decimal: record.created_unix_ms.to_string(),
		execution_mode: record.execution_mode,
		system_jobctl: record.system_jobctl,
		request_digest: record.request_digest.clone(),
		request_digest_state: if record.request_digest.is_some() {
			"present_valid"
		} else {
			"legacy_absent"
		},
		recorded_launch_state,
		launch_state_field_present: presence.launch_state.is_some(),
		launch_state_recognized: recorded_launch_state.is_some(),
		launch_error_present: record.launch_error.is_some(),
		launch_error_class,
		record_bytes: raw.len() as u64,
		record_sha256: Sha256::digest(raw)
			.iter()
			.map(|b| format!("{b:02x}"))
			.collect(),
		record_stamp_sha256: stamp_digest(before)
			.iter()
			.map(|b| format!("{b:02x}"))
			.collect(),
	})
}

fn snapshot_in(
	root: &Path,
	host: &HostConfig,
	params: &ProcessRefParams,
	project: impl FnOnce(&JobRecord, &[u8], Stamp) -> Observed<Projection>,
) -> Observed<Observation> {
	identity(params)?;
	if root.as_os_str().len() > MAX_ROOT_BYTES {
		return Err(Fault::Root);
	}
	let started = Instant::now();
	let began = super::super::now_ms().to_string();
	let directories = Directories::open(root).map_err(|_| Fault::Root)?;
	let name = format!("{}.json", params.job_id);
	let mut file =
		open_at(Some(&directories.jobs), &name, libc::O_RDONLY).map_err(|_| Fault::Unavailable)?;
	let before = file.metadata().map_err(|_| Fault::Unavailable)?;
	safe_inode(&before, unsafe { libc::geteuid() })?;
	let mut raw = Vec::new();
	raw.try_reserve_exact(before.len() as usize + 1)
		.map_err(|_| Fault::Unavailable)?;
	Read::by_ref(&mut file)
		.take(before.len() + 1)
		.read_to_end(&mut raw)
		.map_err(|_| Fault::Unavailable)?;
	if raw.len() as u64 != before.len()
		|| stamp(&before) != stamp(&file.metadata().map_err(|_| Fault::Unavailable)?)
	{
		return Err(Fault::Changed);
	}
	if started.elapsed() >= OBSERVATION_BUDGET {
		return Err(Fault::Budget);
	}
	let digest = Sha256::digest(&raw);
	let record: JobRecord = serde_json::from_slice(&raw).map_err(|_| Fault::Corrupt)?;
	if record.id != params.job_id
		|| record.host != params.host
		|| record.execution_mode != host.execution_mode
	{
		return Err(Fault::Binding);
	}
	verify_host_binding(&record, &host.ssh_target, &host.remote_state_dir)
		.map_err(|_| Fault::Binding)?;
	let before = stamp(&before);
	let projected = project(&record, &raw, before)?;
	drop(record);
	// A previously dirty shared mapping may change bytes without a new stamp.
	// Re-read the same retained descriptor; never trust a metadata-only fence.
	// These bounded comparisons are not a linearizable snapshot against an
	// arbitrary same-account writer, including a writer using shared mappings.
	raw.clear();
	file.seek(SeekFrom::Start(0)).map_err(|_| Fault::Changed)?;
	Read::by_ref(&mut file)
		.take(before.5 + 1)
		.read_to_end(&mut raw)
		.map_err(|_| Fault::Changed)?;
	if raw.len() as u64 != before.5 || Sha256::digest(&raw) != digest {
		return Err(Fault::Changed);
	}
	if before != stamp(&file.metadata().map_err(|_| Fault::Changed)?)
		|| before != named_stamp(&directories.jobs, &name).map_err(|_| Fault::Changed)?
	{
		return Err(Fault::Changed);
	}
	directories.finish(root).map_err(|_| Fault::Changed)?;
	if started.elapsed() >= OBSERVATION_BUDGET {
		return Err(Fault::Budget);
	}
	Ok(Observation {
		schema: "hepta.process-record-observation.v1",
		observation_scope: "controller_original_record",
		status_authoritative: false,
		historical_execution_outcome: "unknown",
		remote_observation_performed: false,
		registry_scan_performed: false,
		observation_started_unix_ms_decimal: began,
		observation_completed_unix_ms_decimal: super::super::now_ms().to_string(),
		record: projected,
	})
}

fn observe(params: ProcessRefParams) -> Observed<String> {
	identity(&params)?;
	let config = runtime_config().map_err(|_| Fault::Disabled)?;
	let host = config.host(&params.host).map_err(|_| Fault::HostDenied)?;
	if !inventory_owner_is_current(&config.state_dir).map_err(|_| Fault::OwnerUnavailable)? {
		return Err(Fault::OwnerUnavailable);
	}
	let _gate = REGISTRY_ACCESS
		.try_read()
		.map_err(|_| Fault::RegistryBusy)?;
	let observed = snapshot_in(&config.state_dir, host, &params, |record, raw, before| {
		// Keep the exact existing host validation as well as the bounded local checks.
		check_binding(record).map_err(|_| Fault::Binding)?;
		projection(record, raw, before)
	})?;
	if !inventory_owner_is_current(&config.state_dir).map_err(|_| Fault::OwnerUnavailable)? {
		return Err(Fault::OwnerUnavailable);
	}
	let output = serde_json::to_string_pretty(&observed).map_err(|_| Fault::Response)?;
	if output.len() > MAX_RESPONSE_BYTES {
		return Err(Fault::Response);
	}
	Ok(output)
}

pub(in super::super) fn observe_record(params: ProcessRefParams) -> anyhow::Result<String> {
	observe(params).map_err(Into::into)
}

#[cfg(test)]
#[path = "jobs_record_observe_tests.rs"]
mod tests;
