// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Fail-closed host configuration and capability policy.
use anyhow::{anyhow, bail, Context, Result};
use regex::Regex;
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use std::ffi::OsString;
use std::path::{Component, Path, PathBuf};
use std::sync::OnceLock;

#[path = "config_identity.rs"]
mod config_identity;
pub use config_identity::LoadedRuntimeConfig;

static RUNTIME_CONFIG: OnceLock<InstalledRuntimeConfig> = OnceLock::new();
static CONTROLLER_OWNER: OnceLock<ControllerLocks> = OnceLock::new();

#[derive(Debug, Clone, Copy, Default, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum Platform {
	#[default]
	Linux,
	Macos,
}

/// Administrator-selected trust boundary, never supplied by a tool invocation.
#[derive(Debug, Clone, Copy, Default, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum ExecutionMode {
	#[default]
	Isolated,
	/// Full authority of the configured SSH login, including its existing sudo rights.
	Operator,
}

#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct PrivilegedAction {
	pub executable: String,
	#[serde(default)]
	pub fixed_args: Vec<String>,
	#[serde(default)]
	pub allow_extra_args: bool,
	/// One full-match regex per accepted extra argument. Empty means none.
	#[serde(default)]
	pub extra_arg_patterns: Vec<String>,
	#[serde(default = "default_action_timeout")]
	pub timeout_seconds: u64,
}

fn default_action_timeout() -> u64 {
	30
}

#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct HostConfig {
	/// Optional administrator-pinned CRIU executable. Disabled when absent.
	#[serde(default)]
	pub checkpoint_binary: Option<String>,
	/// Exact SHA256 for the configured CRIU artifact, never supplied by tool callers.
	#[serde(default)]
	pub checkpoint_binary_sha256: Option<String>,
	#[serde(default)]
	pub execution_mode: ExecutionMode,
	/// OpenSSH config alias or user@host target. Never supplied by a tool call.
	pub ssh_target: String,
	/// Optional administrator-only, private loopback OpenSSH configuration.
	/// Absence preserves the existing OpenSSH selection and command arguments.
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub ssh_config_file: Option<super::ssh::PrivateSshConfig>,
	#[serde(default)]
	pub platform: Platform,
	/// Absolute per-host directory holding durable job state and logs.
	pub remote_state_dir: String,
	#[serde(default)]
	pub allow_execute: bool,
	#[serde(default)]
	pub allow_pty: bool,
	#[serde(default)]
	pub allow_write: bool,
	/// Allow AF_INET/AF_INET6 from durable jobs. Default false creates a fail-closed
	/// private network namespace restricted to AF_UNIX.
	#[serde(default)]
	pub allow_job_network: bool,
	/// Allow a detached supervisor when user-systemd cannot create the unit.
	/// Keep false on production Linux hosts; macOS requires true in v0.1.
	#[serde(default)]
	pub allow_detached_fallback: bool,
	/// Optional absolute cwd allowlist. Empty means any cwd reachable by the SSH identity.
	#[serde(default)]
	pub allowed_cwd_prefixes: Vec<String>,
	/// Absolute remote read roots for inherited SFTP tools. Empty denies reads.
	#[serde(default)]
	pub allowed_read_path_prefixes: Vec<String>,
	/// Absolute remote write roots. Empty denies writes even when allow_write is true.
	#[serde(default)]
	pub allowed_write_path_prefixes: Vec<String>,
	#[serde(default)]
	pub protected_path_prefixes: Vec<String>,
	#[serde(default)]
	pub protected_argument_substrings: Vec<String>,
	#[serde(default)]
	pub denied_executables: Vec<String>,
	#[serde(default)]
	pub allowed_dangerous_executables: Vec<String>,
	#[serde(default)]
	pub privileged_actions: BTreeMap<String, PrivilegedAction>,
}

#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct RuntimeConfig {
	#[serde(default = "default_state_dir")]
	pub state_dir: PathBuf,
	/// Absolute roots exposed through the inherited Octofs local file tools.
	/// Empty denies local file access while runtime mode is enabled.
	#[serde(default)]
	pub controller_workspace_roots: Vec<PathBuf>,
	#[serde(default)]
	pub hosts: BTreeMap<String, HostConfig>,
	/// Named administrator-owned model workers; absent disables all weight tools.
	#[serde(default, skip_serializing_if = "BTreeMap::is_empty")]
	pub weight_workers: BTreeMap<String, crate::mcp::weight_config::WeightWorkerProfile>,
	/// Fixed read-only static analyzers, pinned by executable, version and SHA-256.
	#[serde(default, skip_serializing_if = "BTreeMap::is_empty")]
	pub rea_static_profiles: BTreeMap<String, crate::mcp::rea_provider::ReaStaticProfile>,
	/// Pinned HIA installation and private operator artifact namespace; absent disables HIA.
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub hia_worker: Option<crate::mcp::hia_provider::HiaWorkerProfile>,
	/// Explicit native Read installation; mutually exclusive with the legacy Worker.
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub hia_native_read: Option<crate::mcp::hia_native_read_contract::NativeReadProfile>,
	/// Exact predecessor inputs for observing already admitted HIA jobs only.
	/// This is separate from the current Worker profile and request identity.
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub hia_legacy_observation: Option<crate::mcp::hia_provider::LegacyObservationProfile>,
	/// Optional original-custody development profile for newly selected Workers.
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub hia_worker_terminal: Option<super::hia_release_terminal_profile::OperatorProfile>,
	/// Explicit administrator-installed immutable image; absent keeps the original route.
	#[serde(
		default,
		skip_serializing_if = "Option::is_none",
		deserialize_with = "super::hia_release_selection::verity::optional_operator_non_null"
	)]
	pub hia_worker_connected_verity: Option<super::hia_release_selection::verity::OperatorImage>,
	/// Explicit finite Android device adapter, owned by this resident controller.
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub android_scalar: Option<super::android_scalar_runtime::AndroidScalarProfile>,
}

// The installed value has no mutable accessor or interior-mutable policy fields.
// Keep its derived digest beside that exact value; neither can be replaced by a
// later installation. Laziness preserves startup without observation pooling,
// including configurations whose normalized paths cannot be JSON serialized.
struct InstalledRuntimeConfig {
	config: RuntimeConfig,
	load_provenance: Option<config_identity::LoadProvenance>,
	#[cfg(any(target_os = "linux", test))]
	policy_digest: OnceLock<std::result::Result<[u8; 32], serde_json::Error>>,
}

impl InstalledRuntimeConfig {
	fn new(config: RuntimeConfig) -> Self {
		Self {
			config,
			load_provenance: None,
			#[cfg(any(target_os = "linux", test))]
			policy_digest: OnceLock::new(),
		}
	}

	#[cfg(any(target_os = "linux", test))]
	fn policy_digest(&self) -> Result<[u8; 32]> {
		self.policy_digest
			.get_or_init(|| {
				let bytes = serde_json::to_vec(&self.config)?;
				let mut digest = [0; 32];
				digest
					.copy_from_slice(ring::digest::digest(&ring::digest::SHA256, &bytes).as_ref());
				Ok(digest)
			})
			.as_ref()
			.copied()
			.map_err(|error| anyhow!("{error}"))
	}
}

fn default_state_dir() -> PathBuf {
	if let Some(path) = std::env::var_os("HEPTA_RUNTIME_STATE_DIR") {
		return PathBuf::from(path);
	}
	if let Some(path) = std::env::var_os("XDG_STATE_HOME") {
		return PathBuf::from(path).join("hepta-runtime");
	}
	std::env::var_os("HOME")
		.map(PathBuf::from)
		.unwrap_or_else(std::env::temp_dir)
		.join(".local/state/hepta-runtime")
}

impl RuntimeConfig {
	pub fn load(path: &Path) -> Result<Self> {
		let bytes = std::fs::read(path)
			.with_context(|| format!("failed to read runtime config {}", path.display()))?;
		let config: Self = serde_json::from_slice(&bytes)
			.with_context(|| format!("invalid runtime config JSON {}", path.display()))?;
		config.validate()?;
		Ok(config)
	}

	pub fn validate(&self) -> Result<()> {
		if !self.state_dir.is_absolute() {
			bail!("controller state directory must be absolute");
		}
		if self.hosts.is_empty() {
			bail!("runtime config must declare at least one host");
		}
		for root in &self.controller_workspace_roots {
			if !root.is_absolute() {
				bail!(
					"controller workspace root `{}` must be absolute",
					root.display()
				);
			}
		}
		for (name, host) in &self.hosts {
			match (&host.checkpoint_binary, &host.checkpoint_binary_sha256) {
				(None, None) => {}
				(Some(binary), Some(sha)) => {
					if host.execution_mode != ExecutionMode::Operator
						|| host.platform != Platform::Linux
						|| !host.allow_execute
					{
						bail!("checkpoint pin requires an executable Linux operator host `{name}`");
					}
					if !Path::new(binary).is_absolute()
						|| binary.contains(['\0', '\n', '\r'])
						|| Path::new(binary)
							.components()
							.any(|c| matches!(c, Component::ParentDir))
						|| sha.len() != 64 || !sha
						.bytes()
						.all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
					{
						bail!("invalid checkpoint executable or SHA256 on `{name}`");
					}
				}
				_ => bail!("checkpoint executable and SHA256 must be paired on `{name}`"),
			}
			if host.execution_mode == ExecutionMode::Operator {
				if !host.protected_path_prefixes.is_empty()
					|| !host.protected_argument_substrings.is_empty()
					|| !host.denied_executables.is_empty()
					|| !host.allowed_cwd_prefixes.is_empty()
					|| !host.allowed_dangerous_executables.is_empty()
				{
					bail!("operator host `{name}` cannot claim command/path sandboxing; use isolated mode or OS permissions");
				}
				if (host.allow_execute || host.allow_pty) && !host.allow_job_network {
					bail!("operator host `{name}` requires explicit allow_job_network=true");
				}
			}
			if !valid_name(name) {
				bail!("invalid host name `{name}`; use letters, digits, dot, underscore or dash");
			}
			if host.ssh_target.trim().is_empty()
				|| host.ssh_target.starts_with('-')
				|| host.ssh_target.contains(['\0', '\n', '\r'])
			{
				bail!("host `{name}` has an invalid ssh_target");
			}
			if let Some(profile) = &host.ssh_config_file {
				profile.verified_path(&host.ssh_target)?;
			}
			if host.allow_execute || host.allow_pty {
				let state = Path::new(&host.remote_state_dir);
				if !state.is_absolute() {
					bail!("host `{name}` remote_state_dir must be absolute");
				}
			}
			if host.platform == Platform::Macos && host.allow_execute {
				if !host.allow_detached_fallback {
					bail!("macOS host `{name}` requires allow_detached_fallback for durable jobs");
				}
				if !host.allow_job_network {
					bail!("macOS host `{name}` cannot enforce the Linux private-network sandbox; allow_job_network must be true");
				}
			}
			for prefix in host
				.allowed_cwd_prefixes
				.iter()
				.chain(host.allowed_read_path_prefixes.iter())
				.chain(host.allowed_write_path_prefixes.iter())
				.chain(host.protected_path_prefixes.iter())
			{
				if !Path::new(prefix).is_absolute() {
					bail!("host `{name}` path policy prefix `{prefix}` must be absolute");
				}
			}
			for (action_name, action) in &host.privileged_actions {
				if !valid_name(action_name) || !Path::new(&action.executable).is_absolute() {
					bail!("host `{name}` has invalid privileged action `{action_name}`");
				}
				if action.timeout_seconds == 0 || action.timeout_seconds > 300 {
					bail!("host `{name}` privileged action `{action_name}` timeout must be 1..300 seconds");
				}
				if action.allow_extra_args == action.extra_arg_patterns.is_empty() {
					bail!("host `{name}` privileged action `{action_name}` must pair allow_extra_args with explicit extra_arg_patterns");
				}
				if action.extra_arg_patterns.len() > 32 {
					bail!("host `{name}` privileged action `{action_name}` has too many argument patterns");
				}
				for pattern in &action.extra_arg_patterns {
					Regex::new(&format!(r"\A(?:{pattern})\z")).with_context(|| {
						format!("host `{name}` privileged action `{action_name}` has invalid argument regex")
					})?;
				}
			}
		}
		crate::mcp::weight_config::validate_profiles(self)?;
		crate::mcp::rea_provider::validate_profiles(self)?;
		crate::mcp::hia_provider::validate_profile(self)?;
		super::hia_native_read_release::validate_config(self)?;
		crate::mcp::hia_provider::validate_legacy_observation(self)?;
		if let Some(profile) = &self.hia_worker_terminal {
			profile.validate(self)?;
		}
		if let Some(profile) = &self.hia_worker_connected_verity {
			profile.validate(self)?;
		}
		if let Some(profile) = &self.android_scalar {
			profile.validate()?;
		}
		Ok(())
	}

	pub fn host(&self, name: &str) -> Result<&HostConfig> {
		self.hosts
			.get(name)
			.ok_or_else(|| anyhow!("unknown host `{name}`; call host_list for configured names"))
	}

	pub fn host_by_alias(&self, alias: &str) -> Option<(&str, &HostConfig)> {
		self.hosts
			.iter()
			.find(|(name, host)| name.as_str() == alias || host.ssh_target == alias)
			.map(|(name, host)| (name.as_str(), host))
	}
}

struct ControllerLocks {
	_owner: std::fs::File,
	_legacy: std::fs::File,
	#[cfg(unix)]
	root: std::fs::File,
	#[cfg(unix)]
	process_id: u32,
}

fn claim_controller_state_dir(state_dir: &Path) -> Result<ControllerLocks> {
	#[cfg(unix)]
	let root = {
		use std::os::unix::fs::OpenOptionsExt;
		std::fs::OpenOptions::new()
			.read(true)
			.custom_flags(libc::O_NOFOLLOW | libc::O_CLOEXEC | libc::O_DIRECTORY)
			.open(state_dir)?
	};
	let open = |name: &str, legacy: bool| -> Result<std::fs::File> {
		let path = state_dir.join(name);
		let mut options = std::fs::OpenOptions::new();
		options.read(true).write(true).create(true).truncate(false);
		#[cfg(unix)]
		{
			use std::os::unix::fs::OpenOptionsExt;
			options
				.mode(0o600)
				.custom_flags(libc::O_NOFOLLOW | libc::O_CLOEXEC | libc::O_NONBLOCK);
		}
		let owner = options
			.open(&path)
			.with_context(|| format!("cannot open controller lock {}", path.display()))?;
		let metadata = owner.metadata()?;
		if !metadata.is_file() {
			bail!("controller owner lock must be a regular file");
		}
		#[cfg(unix)]
		{
			use std::os::unix::fs::{MetadataExt, PermissionsExt};
			if metadata.nlink() != 1 || metadata.uid() != unsafe { libc::geteuid() } {
				bail!("controller owner lock has foreign ownership or hard links");
			}
			if metadata.permissions().mode() & 0o077 != 0 {
				if !legacy {
					bail!("controller owner lock must not be group/world accessible");
				}
				owner.set_permissions(std::fs::Permissions::from_mode(0o600))?;
			}
		}
		#[cfg(not(unix))]
		let _ = legacy;
		super::file_lock::try_lock_exclusive(&owner).map_err(|error| {
			anyhow!(
				"controller state directory {} is already owned or cannot be locked: {error}",
				state_dir.display()
			)
		})?;
		Ok(owner)
	};
	// Fixed ordering plus nonblocking acquisition prevents deadlock. Holding
	// both FDs excludes an old controller that recognizes only one filename.
	let owner = open("controller.owner.lock", false)?;
	let legacy = open("controller.lock", true)?;
	let locks = ControllerLocks {
		_owner: owner,
		_legacy: legacy,
		#[cfg(unix)]
		root,
		#[cfg(unix)]
		process_id: std::process::id(),
	};
	#[cfg(unix)]
	locks.verify_bound_root(state_dir)?;
	Ok(locks)
}

#[cfg(unix)]
impl ControllerLocks {
	fn verify_bound_root(&self, path: &Path) -> Result<()> {
		use std::os::unix::fs::MetadataExt;
		let held = self.root.metadata()?;
		let named = std::fs::symlink_metadata(path)?;
		let identity = |info: &std::fs::Metadata| (info.dev(), info.ino(), info.uid(), info.mode());
		if self.process_id != std::process::id()
			|| !held.is_dir()
			|| !named.is_dir()
			|| identity(&held) != identity(&named)
		{
			bail!("controller ownership root binding changed");
		}
		for (name, file) in [
			("controller.owner.lock", &self._owner),
			("controller.lock", &self._legacy),
		] {
			let held = file.metadata()?;
			let named = std::fs::symlink_metadata(path.join(name))?;
			if !held.is_file()
				|| !named.is_file()
				|| held.nlink() != 1
				|| named.nlink() != 1
				|| held.uid() != unsafe { libc::geteuid() }
				|| held.mode() & 0o077 != 0
				|| identity(&held) != identity(&named)
			{
				bail!("controller ownership lock binding changed");
			}
		}
		Ok(())
	}
}

/// A process-local publication gate is meaningful only for the actual owner of
/// this configured root. Inherited FDs, rebound lock names and other roots do
/// not establish that authority. This never acquires or releases either lock.
#[cfg(unix)]
pub(super) fn inventory_owner_is_current(root: &Path) -> Result<bool> {
	let Some(installed) = RUNTIME_CONFIG.get() else {
		return Ok(false);
	};
	if installed.config.state_dir != root {
		return Ok(false);
	}
	let owner = CONTROLLER_OWNER
		.get()
		.context("controller inventory ownership is not installed")?;
	owner.verify_bound_root(root)?;
	validate_controller_state_root(&owner.root.metadata()?, unsafe { libc::geteuid() })?;
	Ok(true)
}

#[cfg(unix)]
fn validate_controller_state_root(metadata: &std::fs::Metadata, uid: u32) -> Result<()> {
	use std::os::unix::fs::MetadataExt;
	if !metadata.is_dir() || metadata.uid() != uid || metadata.mode() & 0o7777 != 0o700 {
		bail!("controller state directory must be owned by the current user with mode 0700");
	}
	Ok(())
}

fn prepare_controller_state_dir(path: &Path) -> Result<PathBuf> {
	let mut builder = std::fs::DirBuilder::new();
	builder.recursive(true);
	#[cfg(unix)]
	{
		use std::os::unix::fs::DirBuilderExt;
		// Apply privacy in each mkdir, before any lock, audit file or observer
		// can see the new directory. Existing directories are never repaired.
		builder.mode(0o700);
	}
	builder.create(path).with_context(|| {
		format!(
			"cannot create controller state directory {}",
			path.display()
		)
	})?;
	let canonical = std::fs::canonicalize(path)?;
	#[cfg(unix)]
	validate_controller_state_root(&std::fs::metadata(&canonical)?, unsafe { libc::geteuid() })?;
	Ok(canonical)
}

pub fn init_runtime(config: RuntimeConfig) -> Result<()> {
	init_runtime_at(config, None, &RUNTIME_CONFIG, &CONTROLLER_OWNER)
}

/// Opt-in private evidence for this initialization, never an MCP response.
/// A receipt records installed configuration, not listener or worker readiness.
pub fn init_runtime_with_private_receipt(loaded: LoadedRuntimeConfig) -> Result<()> {
	init_runtime_with_private_receipt_at(loaded, &RUNTIME_CONFIG, &CONTROLLER_OWNER).map(|_| ())
}

fn init_runtime_with_private_receipt_at(
	loaded: LoadedRuntimeConfig,
	runtime: &OnceLock<InstalledRuntimeConfig>,
	controller_owner: &OnceLock<ControllerLocks>,
) -> Result<PathBuf> {
	config_identity::require_supported_platform()?;
	let (config, provenance) = loaded.into_parts();
	init_runtime_at(config, Some(provenance), runtime, controller_owner)?;
	// Both sets must have succeeded. In particular, a partial initialization
	// must not be turned into a positive receipt by inspecting only runtime.
	let installed = runtime
		.get()
		.context("runtime configuration was not installed")?;
	let owner = controller_owner
		.get()
		.context("controller ownership was not installed")?;
	config_identity::publish_private_receipt(installed, owner)
}

fn init_runtime_at(
	mut config: RuntimeConfig,
	provenance: Option<config_identity::LoadProvenance>,
	runtime: &OnceLock<InstalledRuntimeConfig>,
	controller_owner: &OnceLock<ControllerLocks>,
) -> Result<()> {
	config.validate()?;
	#[cfg(unix)]
	super::descriptor_budget::prepare_startup()?;
	config.state_dir = prepare_controller_state_dir(&config.state_dir)?;
	let owner = claim_controller_state_dir(&config.state_dir)?;
	// State files and the audit trail must not become readable by other
	// local users under a permissive process umask. Never chmod a symlink.
	for name in ["jobs", "audit"] {
		let dir = config.state_dir.join(name);
		std::fs::create_dir_all(&dir)?;
		let metadata = std::fs::symlink_metadata(&dir)?;
		if !metadata.file_type().is_dir() {
			bail!("controller state subdirectory {name} must not be a symlink");
		}
		#[cfg(unix)]
		{
			use std::os::unix::fs::{MetadataExt, PermissionsExt};
			// Reopening an already private owned store must not change its identity.
			// Other owners still take the original chmod/error path.
			if metadata.mode() & 0o7777 != 0o700 || metadata.uid() != unsafe { libc::geteuid() } {
				std::fs::set_permissions(&dir, std::fs::Permissions::from_mode(0o700))?;
			}
		}
	}
	let mut installed = InstalledRuntimeConfig::new(config);
	installed.load_provenance = provenance;
	runtime
		.set(installed)
		.map_err(|_| anyhow!("runtime config was already initialized"))?;
	controller_owner
		.set(owner)
		.map_err(|_| anyhow!("controller owner lock was already initialized"))
}

pub fn runtime_config() -> Result<&'static RuntimeConfig> {
	RUNTIME_CONFIG
		.get()
		.map(|installed| &installed.config)
		.ok_or_else(|| anyhow!("runtime tools are disabled; start with --runtime-config <file>"))
}

pub fn maybe_runtime_config() -> Option<&'static RuntimeConfig> {
	RUNTIME_CONFIG.get().map(|installed| &installed.config)
}

#[cfg(any(target_os = "linux", test))]
pub(super) fn runtime_policy_digest() -> Result<[u8; 32]> {
	RUNTIME_CONFIG
		.get()
		.ok_or_else(|| anyhow!("runtime tools are disabled; start with --runtime-config <file>"))?
		.policy_digest()
}

pub fn valid_name(value: &str) -> bool {
	!value.is_empty()
		&& value.len() <= 128
		&& value
			.bytes()
			.all(|b| b.is_ascii_alphanumeric() || matches!(b, b'.' | b'_' | b'-' | b'@'))
}

const DEFAULT_DANGEROUS: &[&str] = &[
	"sudo",
	"su",
	"doas",
	"sh",
	"bash",
	"dash",
	"zsh",
	"fish",
	"ksh",
	"ssh",
	"scp",
	"sftp",
	"nohup",
	"setsid",
	"tmux",
	"screen",
	"systemd-run",
	"crontab",
	"at",
	"nsenter",
	"unshare",
	"kill",
	"pkill",
	"killall",
	"systemctl",
	"service",
	"loginctl",
	"reboot",
	"shutdown",
	"poweroff",
	"halt",
	"init",
	"mount",
	"umount",
	"modprobe",
	"insmod",
	"rmmod",
	"apt",
	"apt-get",
	"dpkg",
	"rpm",
	"dnf",
	"yum",
	"snap",
	"docker",
	"podman",
	"virsh",
	"nft",
	"iptables",
	"ip6tables",
];

fn executable_basename(executable: &str) -> &str {
	executable.rsplit('/').next().unwrap_or(executable)
}

fn protected_value(host: &HostConfig, value: &str) -> Option<String> {
	host.protected_path_prefixes
		.iter()
		.chain(host.protected_argument_substrings.iter())
		.find(|prefix| !prefix.is_empty() && value.contains(prefix.as_str()))
		.cloned()
}

const DANGEROUS_ENV: &[&str] = &[
	"LD_PRELOAD",
	"LD_LIBRARY_PATH",
	"DYLD_INSERT_LIBRARIES",
	"DYLD_LIBRARY_PATH",
	"PYTHONPATH",
	"PYTHONHOME",
	"NODE_OPTIONS",
	"BASH_ENV",
	"ENV",
	"PERL5OPT",
	"RUBYOPT",
	"GIT_SSH",
	"GIT_SSH_COMMAND",
	"SSH_ASKPASS",
	"SUDO_ASKPASS",
];

pub fn check_environment(host_name: &str, env: &BTreeMap<String, String>) -> Result<()> {
	let host = runtime_config()?.host(host_name)?;
	for (key, value) in env {
		if value.contains('\0') {
			bail!("environment values may not contain NUL bytes");
		}
		if host.execution_mode == ExecutionMode::Isolated && DANGEROUS_ENV.contains(&key.as_str()) {
			bail!("environment variable `{key}` is denied on host `{host_name}`");
		}
		if let Some(prefix) = protected_value(host, value) {
			bail!("environment value intersects protected value `{prefix}` on host `{host_name}`");
		}
	}
	Ok(())
}

pub fn check_protected_input(host_name: &str, value: &str) -> Result<()> {
	let host = runtime_config()?.host(host_name)?;
	if let Some(prefix) = protected_value(host, value) {
		bail!("value intersects protected value `{prefix}` on host `{host_name}`");
	}
	Ok(())
}

pub fn check_execution(
	host_name: &str,
	executable: &str,
	args: &[String],
	cwd: Option<&str>,
	pty: bool,
) -> Result<&'static HostConfig> {
	let config = runtime_config()?;
	let host = config.host(host_name)?;
	validate_execution(host_name, host, executable, args, cwd, pty)?;
	Ok(host)
}

fn validate_execution(
	host_name: &str,
	host: &HostConfig,
	executable: &str,
	args: &[String],
	cwd: Option<&str>,
	pty: bool,
) -> Result<()> {
	if pty && !host.allow_pty {
		bail!("PTY execution is disabled for host `{host_name}`");
	}
	if !pty && !host.allow_execute {
		bail!("process execution is disabled for host `{host_name}`");
	}
	if executable.trim().is_empty() || executable.contains('\0') {
		bail!("executable must be a non-empty absolute path");
	}
	let executable_path = Path::new(executable);
	if !executable_path.is_absolute()
		|| executable_path
			.components()
			.any(|part| matches!(part, Component::ParentDir))
	{
		bail!("executable `{executable}` must be an absolute path without parent traversal");
	}
	if let Some(prefix) = protected_value(host, executable) {
		bail!("executable intersects protected value `{prefix}` on host `{host_name}`");
	}
	let base = executable_basename(executable);
	let explicitly_denied = host
		.denied_executables
		.iter()
		.any(|x| x == base || x == executable);
	let dangerous = DEFAULT_DANGEROUS.contains(&base);
	let explicitly_allowed = host
		.allowed_dangerous_executables
		.iter()
		.any(|x| x == base || x == executable);
	if explicitly_denied
		|| (host.execution_mode == ExecutionMode::Isolated && dangerous && !explicitly_allowed)
	{
		bail!(
            "executable `{base}` is denied on host `{host_name}`; use a named privileged_action when configured"
        );
	}
	if cwd.is_none() && !host.allowed_cwd_prefixes.is_empty() {
		bail!("cwd is required when execution roots are configured for host `{host_name}`");
	}
	if let Some(cwd) = cwd {
		if cwd.contains('\0')
			|| !Path::new(cwd).is_absolute()
			|| Path::new(cwd)
				.components()
				.any(|c| matches!(c, Component::ParentDir))
		{
			bail!("cwd must be an absolute path");
		}
		if !host.allowed_cwd_prefixes.is_empty()
			&& !host.allowed_cwd_prefixes.iter().any(|prefix| {
				cwd == prefix || cwd.starts_with(&format!("{}/", prefix.trim_end_matches('/')))
			}) {
			bail!("cwd `{cwd}` is outside configured execution roots on host `{host_name}`");
		}
		if let Some(prefix) = protected_value(host, cwd) {
			bail!("cwd intersects protected value `{prefix}` on host `{host_name}`");
		}
	}
	for arg in args {
		if arg.contains('\0') {
			bail!("arguments may not contain NUL bytes");
		}
		if let Some(prefix) = protected_value(host, arg) {
			bail!("argument intersects protected value `{prefix}` on host `{host_name}`");
		}
	}
	Ok(())
}

fn canonical_policy_path(path: &Path) -> Result<PathBuf> {
	if !path.is_absolute() {
		bail!("path `{}` must be absolute", path.display());
	}
	// Resolve the spelling that the subsequent filesystem operation will use.
	// Lexically collapsing `link/..` before resolving `link` can authorize an
	// in-root name while the kernel opens a different, out-of-root inode.
	let mut probe = path;
	let mut suffix: Vec<OsString> = Vec::new();
	loop {
		match std::fs::symlink_metadata(probe) {
			Ok(_) => break,
			Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
			Err(error) => {
				return Err(error)
					.with_context(|| format!("failed to inspect `{}`", probe.display()));
			}
		}
		// Only absent normal components can be appended to an existing physical
		// ancestor. A dangling symlink is an existing entry and must reach the
		// canonicalize call below, which rejects its unresolved target.
		let name = probe
			.file_name()
			.ok_or_else(|| anyhow!("no existing ancestor for `{}`", path.display()))?;
		suffix.push(name.to_os_string());
		probe = probe
			.parent()
			.ok_or_else(|| anyhow!("no existing ancestor for `{}`", path.display()))?;
	}
	let mut canonical = std::fs::canonicalize(probe)
		.with_context(|| format!("failed to canonicalize `{}`", probe.display()))?;
	for part in suffix.iter().rev() {
		canonical.push(part);
	}
	Ok(canonical)
}

fn path_under(candidate: &Path, root: &Path) -> bool {
	candidate == root || candidate.starts_with(root)
}

pub fn check_local_path(path: &Path) -> Result<()> {
	let Some(config) = maybe_runtime_config() else {
		return Ok(());
	};
	if config.controller_workspace_roots.is_empty() {
		bail!("local file tools are disabled in runtime mode");
	}
	let candidate = canonical_policy_path(path)?;
	for root in &config.controller_workspace_roots {
		let root = std::fs::canonicalize(root).with_context(|| {
			format!(
				"configured controller workspace `{}` is unavailable",
				root.display()
			)
		})?;
		if path_under(&candidate, &root) {
			return Ok(());
		}
	}
	bail!(
		"local path `{}` is outside configured controller workspaces",
		candidate.display()
	)
}

/// An administrator-selected controller root is a durable authority boundary.
/// Even when a process has OS rename permission on that directory, relocating
/// the root (or one of its ancestors) would silently invalidate workspace
/// confinement for later operations. This check does not grant new authority.
/// Directory parents may still be changed concurrently by independent owners;
/// the fd-relative kernel rename remains the final no-symlink/no-overwrite gate.
fn check_directory_move_against_roots(source: &Path, roots: &[PathBuf]) -> Result<()> {
	let candidate = std::fs::canonicalize(source)
		.with_context(|| "cannot resolve directory move source identity")?;
	for root in roots {
		let pinned = std::fs::canonicalize(root)
			.with_context(|| "configured controller workspace root is unavailable")?;
		if pinned.starts_with(&candidate) {
			bail!("directory move would relocate a configured controller workspace root");
		}
	}
	Ok(())
}

/// Protect every configured root, including a nested root contained in a
/// larger authorized workspace. Only callable after normal path checks.
pub fn check_directory_move_source(source: &Path) -> Result<()> {
	let config = runtime_config()?;
	check_directory_move_against_roots(source, &config.controller_workspace_roots)
}

fn remote_path_allowed(path: &str, prefixes: &[String]) -> bool {
	prefixes.iter().any(|prefix| {
		path == prefix || path.starts_with(&format!("{}/", prefix.trim_end_matches('/')))
	})
}

pub fn check_remote_path(
	alias: &str,
	path: &str,
	user_explicit: bool,
	port_explicit: bool,
	write: bool,
) -> Result<()> {
	let Some(config) = maybe_runtime_config() else {
		return Ok(());
	};
	let Some((name, host)) = config.host_by_alias(alias) else {
		bail!("remote file access to unregistered SSH host `{alias}` is disabled");
	};
	if user_explicit || port_explicit {
		bail!(
			"remote file access must use the registered SSH alias without user or port overrides"
		);
	}
	if !path.starts_with('/') || path == "/~" || path.starts_with("/~/") {
		bail!("remote file access requires an absolute target path");
	}
	if path.split('/').any(|component| component == "..") {
		bail!("remote path traversal is not allowed");
	}
	if let Some(prefix) = host
		.protected_path_prefixes
		.iter()
		.find(|prefix| remote_path_allowed(path, std::slice::from_ref(prefix)))
	{
		bail!("path `{path}` is protected by prefix `{prefix}` on host `{name}`");
	}
	if write {
		if !host.allow_write {
			bail!("remote writes are disabled for host `{name}`");
		}
		if !remote_path_allowed(path, &host.allowed_write_path_prefixes) {
			bail!("path `{path}` is outside configured write roots on host `{name}`");
		}
	} else if !remote_path_allowed(path, &host.allowed_read_path_prefixes) {
		bail!("path `{path}` is outside configured read roots on host `{name}`");
	}
	Ok(())
}

pub fn check_remote_write(alias: &str, path: &str) -> Result<()> {
	check_remote_path(alias, path, false, false, true)
}

#[cfg(test)]
#[path = "config_tests.rs"]
mod tests;

#[cfg(all(test, unix))]
#[path = "config_inventory_owner_tests.rs"]
mod inventory_owner_tests;
