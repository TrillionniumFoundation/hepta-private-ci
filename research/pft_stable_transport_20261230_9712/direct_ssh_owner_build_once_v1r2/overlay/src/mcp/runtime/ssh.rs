// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! SSH transport with original child custody and verified configured hosts.
use anyhow::{anyhow, bail, Context, Result};
use rmcp::schemars;
use serde::de::DeserializeOwned;
use serde::Serialize;
use std::path::{Component, Path};
use std::process::Stdio;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::OnceLock;
use std::time::Duration;
use tokio::io::{AsyncRead, AsyncReadExt};
use tokio::process::Command;

use super::config::HostConfig;

#[path = "ssh_private_config.rs"]
mod private_config;
pub use private_config::PrivateSshConfig;

#[path = "ssh_direct.rs"]
mod direct;
pub use direct::Guard as DirectTransportGuard;

pub fn start_direct_transport() -> Result<DirectTransportGuard> {
	direct::start()
}

pub fn freeze_direct_transport() {
	direct::freeze();
}

#[derive(Debug, Clone, Default, serde::Deserialize, serde::Serialize, schemars::JsonSchema)]
#[serde(deny_unknown_fields)]
pub struct DirectTransportStatusParams {}

/// Read only this controller's existing owner metadata; never initialize transport.
pub fn direct_transport_status(_params: DirectTransportStatusParams) -> Result<String> {
	super::config::runtime_config()?;
	direct::status()
}

const MAX_CAPTURE_BYTES: usize = 8 * 1024 * 1024;
const MAX_OBSERVATION_BYTES: usize = 64 * 1024;
// Published only after successful startup, before accepting MCP requests.
// Shutdown never clears intent: a failed/stopped pool must not select direct SSH.
static FILE_OBSERVATIONS_REQUESTED: AtomicBool = AtomicBool::new(false);

fn validate_observation_bytes(command: &str, input: &[u8]) -> Result<()> {
	if command
		.len()
		.checked_add(input.len())
		.is_none_or(|bytes| bytes > MAX_OBSERVATION_BYTES)
	{
		bail!("observation_pool_payload_unsupported: queued command and stdin exceed64KiB; no fallback");
	}
	Ok(())
}

#[cfg(target_os = "linux")]
#[path = "ssh_observation_pool.rs"]
mod observation_pool;
#[cfg(target_os = "linux")]
pub use observation_pool::PoolGuard as ObservationPoolGuard;

#[cfg(not(target_os = "linux"))]
pub struct ObservationPoolGuard;
#[cfg(not(target_os = "linux"))]
impl ObservationPoolGuard {
	pub async fn shutdown(self) -> Result<()> {
		Ok(())
	}
}

pub async fn start_observation_pool(
	profile: Option<&Path>,
	file_observations: bool,
) -> Result<Option<ObservationPoolGuard>> {
	let Some(profile) = profile else {
		if file_observations {
			bail!("file observation pooling requires an explicit observation pool profile");
		}
		return Ok(None);
	};
	#[cfg(target_os = "linux")]
	{
		let guard = observation_pool::start(profile).await?;
		if file_observations {
			FILE_OBSERVATIONS_REQUESTED.store(true, Ordering::Release);
		}
		Ok(Some(guard))
	}
	#[cfg(not(target_os = "linux"))]
	{
		let _ = profile;
		bail!("observation SSH pooling requires Linux");
	}
}

pub(super) fn file_observation_pool_requested() -> bool {
	FILE_OBSERVATIONS_REQUESTED.load(Ordering::Acquire)
}

pub fn freeze_observation_pool() {
	#[cfg(target_os = "linux")]
	observation_pool::freeze();
}

pub(super) fn observation_pool_requested() -> bool {
	#[cfg(target_os = "linux")]
	{
		observation_pool::requested()
	}
	#[cfg(not(target_os = "linux"))]
	{
		false
	}
}

pub(super) enum ObservationScript {
	Status,
	Read,
}

fn file_observation_command() -> Result<&'static str> {
	static COMMAND: OnceLock<Result<String>> = OnceLock::new();
	COMMAND
		.get_or_init(|| python_json_command("python3", super::binary::observation_source()))
		.as_ref()
		.map(String::as_str)
		.map_err(|error| anyhow!("{error:#}"))
}

fn job_observation_command(script: ObservationScript) -> Result<&'static str> {
	static STATUS: OnceLock<Result<String>> = OnceLock::new();
	static READ: OnceLock<Result<String>> = OnceLock::new();
	let command = match &script {
		ObservationScript::Status => &STATUS,
		ObservationScript::Read => &READ,
	};
	// Both builders consume only fixed python3 and compiled source constants.
	// Hosts, environments and request fields remain outside these caches.
	command
		.get_or_init(|| python_json_command("python3", &super::jobs::observation_script(script)?))
		.as_ref()
		.map(String::as_str)
		.map_err(|error| anyhow!("{error:#}"))
}

/// Only these existing process observations can enter the new transport.
/// There is no raw command, executable, address or caller-selected `op`.
pub(super) enum JobObservation<'a> {
	PythonStatus {
		job_id: &'a str,
		job_dir: &'a str,
		unit: &'a str,
		request_digest: &'a str,
		wait_seconds: u64,
	},
	/// Internal same-request HIA reconciliation only. Its fixed one-second
	/// remote wait fits inside the original zero-wait transport's ten seconds.
	PythonHiaRequestStatus {
		job_id: &'a str,
		job_dir: &'a str,
		unit: &'a str,
		request_digest: &'a str,
	},
	PythonRead {
		job_id: &'a str,
		job_dir: &'a str,
		unit: &'a str,
		request_digest: &'a str,
		stdout_offset: u64,
		stderr_offset: u64,
		limit: u64,
	},
	SystemStatus {
		job_id: &'a str,
	},
	SystemRead {
		job_id: &'a str,
		stdout_offset: u64,
		stderr_offset: u64,
		limit: u64,
	},
}

/// File policy has already selected the configured read root. No caller can
/// choose an operation, script, executable, address, or extra JSON fields here.
pub(super) enum FileObservation<'a> {
	Info {
		root: &'a str,
		path: &'a str,
	},
	Read {
		root: &'a str,
		path: &'a str,
		offset: Option<u64>,
		limit: u64,
		expected_version: Option<&'a str>,
	},
}

fn prepare_file_observation(value: FileObservation<'_>) -> Result<(String, Vec<u8>)> {
	use serde_json::json;
	let fields: &[&str] = match &value {
		FileObservation::Info { root, path } => &[root, path],
		FileObservation::Read {
			root,
			path,
			expected_version,
			..
		} => &[root, path, expected_version.unwrap_or("")],
	};
	// Check borrowed originals before JSON clones or escaping can expand them.
	if fields
		.iter()
		.try_fold(0usize, |total, field| total.checked_add(field.len()))
		.is_none_or(|bytes| bytes > MAX_OBSERVATION_BYTES)
	{
		bail!(
			"observation_pool_payload_unsupported: original file fields exceed64KiB; no fallback"
		);
	}
	let input = match value {
		FileObservation::Info { root, path } => json!({"op":"info","root":root,"path":path}),
		FileObservation::Read {
			root,
			path,
			offset,
			limit,
			expected_version,
		} => {
			json!({"op":"read","root":root,"path":path,"offset":offset,"limit":limit,"expected_version":expected_version})
		}
	};
	let command = file_observation_command()?.to_owned();
	let bytes = serde_json::to_vec(&input)?;
	validate_observation_bytes(&command, &bytes)?;
	Ok((command, bytes))
}

pub(super) async fn run_file_observation(
	host_name: &str,
	value: FileObservation<'_>,
) -> Result<serde_json::Value> {
	if !file_observation_pool_requested() {
		bail!("file observation pool was not requested");
	}
	let host = super::config::runtime_config()?.host(host_name)?;
	let (command, bytes) = prepare_file_observation(value)?;
	// This single capture establishes the original absolute budget before queueing.
	let output = capture_observation(host_name, command, bytes, Duration::from_secs(30)).await?;
	parse_file_observation(host, &output)
}

fn parse_file_observation(
	host: &HostConfig,
	output: &CapturedObservation,
) -> Result<serde_json::Value> {
	// Borrow the wrapper through status and JSON parsing. Global/admission leases
	// remain held here; the host lease already ended at the original SSH reap.
	if !output.status.success() {
		bail!(
			"remote helper on {} failed with {}\nstdout:\n{}\nstderr:\n{}",
			host.ssh_target,
			output.status.code().unwrap_or(-1),
			String::from_utf8_lossy(&output.stdout).trim(),
			String::from_utf8_lossy(&output.stderr).trim()
		);
	}
	serde_json::from_slice(&output.stdout).map_err(|error| {
		anyhow!(
			"remote helper on {} returned invalid JSON: {error}; output={}",
			host.ssh_target,
			String::from_utf8_lossy(&output.stdout)
		)
	})
}

fn prepare_observation(value: JobObservation<'_>) -> Result<(String, Vec<u8>, Duration, bool)> {
	use serde_json::json;
	let fields: &[&str] = match &value {
		JobObservation::PythonStatus {
			job_id,
			job_dir,
			unit,
			request_digest,
			..
		}
		| JobObservation::PythonHiaRequestStatus {
			job_id,
			job_dir,
			unit,
			request_digest,
		} => &[job_id, job_dir, unit, request_digest],
		JobObservation::PythonRead {
			job_id,
			job_dir,
			unit,
			request_digest,
			..
		} => &[job_id, job_dir, unit, request_digest],
		JobObservation::SystemStatus { job_id } | JobObservation::SystemRead { job_id, .. } => {
			&[job_id]
		}
	};
	// Reject before json! clones or expands an oversized original string.
	if fields
		.iter()
		.try_fold(0usize, |total, field| total.checked_add(field.len()))
		.is_none_or(|bytes| bytes > MAX_OBSERVATION_BYTES)
	{
		bail!("observation_pool_payload_unsupported: original observation fields exceed64KiB; no fallback");
	}
	let (script, input, timeout, system) = match value {
		JobObservation::PythonStatus {
			job_id,
			job_dir,
			unit,
			request_digest,
			wait_seconds,
		} => (
			Some(ObservationScript::Status),
			json!({"job_id":job_id,"job_dir":job_dir,"request_digest":request_digest,"unit":unit,"wait_seconds":wait_seconds.min(30)}),
			Duration::from_secs(wait_seconds.min(30) + 10),
			false,
		),
		JobObservation::PythonHiaRequestStatus {
			job_id,
			job_dir,
			unit,
			request_digest,
		} => (
			Some(ObservationScript::Status),
			json!({"job_id":job_id,"job_dir":job_dir,"request_digest":request_digest,"unit":unit,"wait_seconds":1}),
			Duration::from_secs(10),
			false,
		),
		JobObservation::PythonRead {
			job_id,
			job_dir,
			unit,
			request_digest,
			stdout_offset,
			stderr_offset,
			limit,
		} => (
			Some(ObservationScript::Read),
			json!({"job_id":job_id,"job_dir":job_dir,"request_digest":request_digest,"unit":unit,"stdout_offset":stdout_offset,"stderr_offset":stderr_offset,"limit":limit}),
			Duration::from_secs(15),
			false,
		),
		JobObservation::SystemStatus { job_id } => (
			None,
			json!({"op":"status","job_id":job_id}),
			Duration::from_secs(20),
			true,
		),
		JobObservation::SystemRead {
			job_id,
			stdout_offset,
			stderr_offset,
			limit,
		} => (
			None,
			json!({"op":"read","job_id":job_id,"stdout_offset":stdout_offset,"stderr_offset":stderr_offset,"limit":limit}),
			Duration::from_secs(20),
			true,
		),
	};
	let command = match script {
		Some(script) => job_observation_command(script)?.to_owned(),
		None => "sudo -n /usr/local/libexec/hepta-runtime-jobctl".to_owned(),
	};
	let mut bytes = serde_json::to_vec(&input)?;
	if system {
		bytes.push(b'\n');
	}
	validate_observation_bytes(&command, &bytes)?;
	Ok((command, bytes, timeout, system))
}

pub(super) async fn run_job_observation(
	host_name: &str,
	value: JobObservation<'_>,
) -> Result<serde_json::Value> {
	let host = super::config::runtime_config()?.host(host_name)?;
	let (command, bytes, duration, system) = prepare_observation(value)?;
	let output = capture_observation(host_name, command, bytes, duration).await?;
	if !output.status.success() {
		if system {
			bail!(
				"job capability failed: {}",
				String::from_utf8_lossy(&output.stderr)
			);
		}
		bail!(
			"remote helper on {} failed with {}\nstdout:\n{}\nstderr:\n{}",
			host.ssh_target,
			output.status.code().unwrap_or(-1),
			String::from_utf8_lossy(&output.stdout).trim(),
			String::from_utf8_lossy(&output.stderr).trim()
		);
	}
	serde_json::from_slice(&output.stdout).map_err(|error| {
		anyhow!(
			"remote helper on {} returned invalid JSON: {error}; output={}",
			host.ssh_target,
			String::from_utf8_lossy(&output.stdout)
		)
	})
}

async fn capture_observation(
	host: &str,
	command: String,
	bytes: Vec<u8>,
	duration: Duration,
) -> Result<CapturedObservation> {
	#[cfg(target_os = "linux")]
	{
		observation_pool::capture(host, command, bytes, duration).await
	}
	#[cfg(not(target_os = "linux"))]
	{
		let _ = (host, command, bytes, duration);
		bail!("observation SSH pooling requires Linux");
	}
}

#[cfg(target_os = "linux")]
type CapturedObservation = observation_pool::Captured;
#[cfg(not(target_os = "linux"))]
type CapturedObservation = std::process::Output;

pub fn shell_quote(value: &str) -> String {
	if value.is_empty() {
		return "''".to_string();
	}
	let mut out = String::with_capacity(value.len() + 2);
	out.push('\'');
	for ch in value.chars() {
		if ch == '\'' {
			out.push_str("'\"'\"'");
		} else {
			out.push(ch);
		}
	}
	out.push('\'');
	out
}

// Existing trust remains an operator input. Ordinary jobs must not learn and
// persist additional server keys as an incidental connection side effect.
pub(super) fn configured_ssh(host: &HostConfig) -> Result<Command> {
	if let Some(profile) = &host.ssh_config_file {
		let path = profile.verified_path(&host.ssh_target)?;
		let mut command = Command::new("/usr/bin/ssh");
		command.arg("-F").arg(path);
		Ok(command)
	} else {
		Ok(Command::new("ssh"))
	}
}

pub fn ssh_base(host: &HostConfig) -> Result<Command> {
	let mut command = configured_ssh(host)?;
	command
		.arg("-T")
		.arg("-o")
		.arg("BatchMode=yes")
		.arg("-o")
		.arg("ConnectTimeout=8")
		.arg("-o")
		.arg("StrictHostKeyChecking=yes")
		.arg("-o")
		.arg("ForwardAgent=no")
		.arg("-o")
		.arg("UpdateHostKeys=no")
		.arg(&host.ssh_target);
	Ok(command)
}

async fn read_bounded(mut reader: impl AsyncRead + Unpin) -> Result<Vec<u8>> {
	let mut result = Vec::new();
	let mut buf = [0u8; 8192];
	loop {
		let n = reader.read(&mut buf).await?;
		if n == 0 {
			break;
		}
		if result.len() + n > MAX_CAPTURE_BYTES {
			bail!("remote response exceeds 8 MiB capture limit");
		}
		result.extend_from_slice(&buf[..n]);
	}
	Ok(result)
}

pub async fn run_capture(
	host: &HostConfig,
	remote_command: &str,
	stdin_data: &[u8],
	timeout: Duration,
) -> Result<std::process::Output> {
	let deadline = tokio::time::Instant::now()
		.checked_add(timeout)
		.context("SSH deadline exceeds the monotonic clock range")?;
	run_capture_until(host, remote_command, stdin_data, deadline).await
}

async fn run_capture_until(
	host: &HostConfig,
	remote_command: &str,
	stdin_data: &[u8],
	deadline: tokio::time::Instant,
) -> Result<std::process::Output> {
	let mut command = ssh_base(host)?;
	command
		.arg(remote_command)
		.stdin(Stdio::piped())
		.stdout(Stdio::piped())
		.stderr(Stdio::piped())
		.kill_on_drop(true);
	direct::capture(&host.ssh_target, command, stdin_data, deadline).await
}

/// Consume the embedding owner's capability in the independent SSH owner,
/// immediately before its physical spawn. The owned guard follows the original
/// transport child through caller cancellation, timeout and actual reaping.
async fn run_capture_until_with_entry<F, G>(
	host: &HostConfig,
	remote_command: &str,
	stdin_data: &[u8],
	deadline: tokio::time::Instant,
	enter: F,
) -> Result<std::process::Output>
where
	F: FnOnce() -> Result<G> + Send + 'static,
	G: Send + 'static,
{
	let mut command = ssh_base(host)?;
	command.arg(remote_command);
	capture_prepared(command, &host.ssh_target, stdin_data, deadline, enter).await
}

async fn capture_prepared<F, G>(
	mut command: Command,
	target: &str,
	stdin_data: &[u8],
	deadline: tokio::time::Instant,
	enter: F,
) -> Result<std::process::Output>
where
	F: FnOnce() -> Result<G> + Send + 'static,
	G: Send + 'static,
{
	command
		.stdin(Stdio::piped())
		.stdout(Stdio::piped())
		.stderr(Stdio::piped())
		.kill_on_drop(true);
	direct::capture_with_entry(target, command, stdin_data, deadline, enter).await
}

/// Fixed private operator machinery uses an isolated interpreter. This does not
/// allocate a process job or a replacement business owner.
pub(crate) async fn run_isolated_python_json<I, O>(
	host: &HostConfig,
	code: &str,
	input: &I,
	timeout: Duration,
) -> Result<O>
where
	I: Serialize + ?Sized,
	O: DeserializeOwned,
{
	let deadline = tokio::time::Instant::now()
		.checked_add(timeout)
		.context("private helper deadline exceeds the monotonic clock range")?;
	let command = format!("/usr/bin/python3 -I -S -B -c {}", shell_quote(code));
	let payload = serde_json::to_vec(input)?;
	let output = run_capture_until(host, &command, &payload, deadline).await?;
	decode_python_json(host, output)
}

pub async fn run_python_json<I, O>(
	host: &HostConfig,
	code: &str,
	input: &I,
	timeout: Duration,
) -> Result<O>
where
	I: Serialize + ?Sized,
	O: DeserializeOwned,
{
	run_python_json_with_interpreter(host, "python3", code, input, timeout).await
}

pub(crate) async fn run_python_json_with_entry<I, O, F, G>(
	host: &HostConfig,
	code: &str,
	input: &I,
	timeout: Duration,
	enter: F,
) -> Result<O>
where
	I: Serialize + ?Sized,
	O: DeserializeOwned,
	F: FnOnce() -> Result<G> + Send + 'static,
	G: Send + 'static,
{
	// Preserve the original deadline across encoding, queueing and transport.
	let deadline = tokio::time::Instant::now()
		.checked_add(timeout)
		.context("SSH deadline exceeds the monotonic clock range")?;
	let remote_command = python_json_command("python3", code)?;
	let payload = serde_json::to_vec(input)?;
	let output =
		run_capture_until_with_entry(host, &remote_command, &payload, deadline, enter).await?;
	decode_python_json(host, output)
}

pub(crate) fn validate_python_interpreter(interpreter: &str) -> Result<()> {
	if interpreter != "python3"
		&& (!Path::new(interpreter).is_absolute()
			|| Path::new(interpreter)
				.components()
				.any(|component| matches!(component, Component::ParentDir | Component::CurDir)))
	{
		bail!("configured Python interpreter must be absolute or the fixed python3 default");
	}
	if interpreter.len() > 4096 || interpreter.chars().any(char::is_control) {
		bail!("configured Python interpreter contains invalid characters or exceeds 4096 bytes");
	}
	Ok(())
}

fn python_json_command(interpreter: &str, code: &str) -> Result<String> {
	validate_python_interpreter(interpreter)?;
	Ok(format!(
		"{} -c {}",
		shell_quote(interpreter),
		shell_quote(code)
	))
}

/// Administrator-selected interpreter; tool requests must never choose this executable.
pub async fn run_python_json_with_interpreter<I, O>(
	host: &HostConfig,
	interpreter: &str,
	code: &str,
	input: &I,
	timeout: Duration,
) -> Result<O>
where
	I: Serialize + ?Sized,
	O: DeserializeOwned,
{
	let deadline = tokio::time::Instant::now()
		.checked_add(timeout)
		.context("SSH deadline exceeds the monotonic clock range")?;
	let remote_command = python_json_command(interpreter, code)?;
	let payload = serde_json::to_vec(input)?;
	let output = run_capture_until(host, &remote_command, &payload, deadline).await?;
	decode_python_json(host, output)
}

fn decode_python_json<O: DeserializeOwned>(
	host: &HostConfig,
	output: std::process::Output,
) -> Result<O> {
	if !output.status.success() {
		let stderr = String::from_utf8_lossy(&output.stderr);
		let stdout = String::from_utf8_lossy(&output.stdout);
		bail!(
			"remote helper on {} failed with {}\nstdout:\n{}\nstderr:\n{}",
			host.ssh_target,
			output.status.code().unwrap_or(-1),
			stdout.trim(),
			stderr.trim()
		);
	}
	serde_json::from_slice(&output.stdout).map_err(|error| {
		anyhow!(
			"remote helper on {} returned invalid JSON: {error}; output={}",
			host.ssh_target,
			String::from_utf8_lossy(&output.stdout)
		)
	})
}

pub fn build_exec_command(
	executable: &str,
	args: &[String],
	cwd: Option<&str>,
	env: &std::collections::BTreeMap<String, String>,
	rows: u16,
	cols: u16,
	allowed_cwd_prefixes: &[String],
) -> Result<String> {
	for key in env.keys() {
		if key.is_empty()
			|| !key.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'_')
			|| key.as_bytes()[0].is_ascii_digit()
		{
			bail!("invalid environment variable name `{key}`");
		}
	}
	if !allowed_cwd_prefixes.is_empty() && cwd.is_none() {
		bail!("cwd is required for guarded remote execution");
	}
	let mut command = String::new();
	if rows > 0 && cols > 0 {
		command.push_str(&format!(
			"stty rows {rows} cols {cols} 2>/dev/null || true; "
		));
	}
	if let Some(cwd) = cwd {
		command.push_str("cd ");
		command.push_str(&shell_quote(cwd));
		command.push_str(" && ");
		if !allowed_cwd_prefixes.is_empty() {
			// Check the actual directory after chdir; exec inherits its inode
			// instead of reopening a mutable symlink after authorization.
			command.push_str("cwd_physical=$(pwd -P) || exit 125; cwd_guard=0; ");
			for prefix in allowed_cwd_prefixes {
				command.push_str("root_physical=$(cd ");
				command.push_str(&shell_quote(prefix));
				command.push_str(" && pwd -P) || exit 125; ");
				command.push_str("if [ \"$root_physical\" = / ]; then cwd_guard=1; else ");
				command.push_str("case \"$cwd_physical\" in \"$root_physical\"|\"$root_physical\"/*) cwd_guard=1;; esac; fi; ");
			}
			command.push_str("[ \"$cwd_guard\" = 1 ] || exit 126; ");
		}
	}
	command.push_str("exec env");
	for (key, value) in env {
		command.push(' ');
		command.push_str(key);
		command.push('=');
		command.push_str(&shell_quote(value));
	}
	command.push(' ');
	command.push_str(&shell_quote(executable));
	for arg in args {
		command.push(' ');
		command.push_str(&shell_quote(arg));
	}
	Ok(command)
}

/// Fixed no-argument capability; the administrator policy, not the caller, owns
/// systemd properties, DynamicUser selection and protected paths.
pub async fn run_jobctl(host: &HostConfig, input: &serde_json::Value) -> Result<serde_json::Value> {
	let deadline = tokio::time::Instant::now() + Duration::from_secs(20);
	let mut data = serde_json::to_vec(input)?;
	data.push(b'\n');
	let output = run_capture_until(
		host,
		"sudo -n /usr/local/libexec/hepta-runtime-jobctl",
		&data,
		deadline,
	)
	.await?;
	decode_jobctl(output)
}

pub(crate) async fn run_jobctl_with_entry<F, G>(
	host: &HostConfig,
	input: &serde_json::Value,
	enter: F,
) -> Result<serde_json::Value>
where
	F: FnOnce() -> Result<G> + Send + 'static,
	G: Send + 'static,
{
	let deadline = tokio::time::Instant::now() + Duration::from_secs(20);
	let mut data = serde_json::to_vec(input)?;
	data.push(b'\n');
	let output = run_capture_until_with_entry(
		host,
		"sudo -n /usr/local/libexec/hepta-runtime-jobctl",
		&data,
		deadline,
		enter,
	)
	.await?;
	decode_jobctl(output)
}

fn decode_jobctl(output: std::process::Output) -> Result<serde_json::Value> {
	if !output.status.success() {
		bail!(
			"job capability failed: {}",
			String::from_utf8_lossy(&output.stderr)
		);
	}
	Ok(serde_json::from_slice(&output.stdout)?)
}

#[cfg(test)]
#[path = "ssh_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "ssh_observation_transport_tests.rs"]
mod observation_tests;

#[cfg(test)]
#[path = "ssh_file_observation_tests.rs"]
mod file_observation_tests;

#[cfg(all(test, unix))]
#[path = "ssh_entry_tests.rs"]
mod entry_tests;

#[cfg(test)]
#[path = "ssh_preparation_bench.rs"]
mod preparation_bench;
