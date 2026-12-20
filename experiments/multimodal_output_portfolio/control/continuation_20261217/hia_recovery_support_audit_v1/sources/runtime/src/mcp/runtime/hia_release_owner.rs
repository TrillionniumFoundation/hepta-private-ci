// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Private original HIA bindings. Public job records never contain stdin or profiles.
//! A surviving partial owner is a refusal tombstone, never permission to relaunch.

use anyhow::{bail, Context, Result};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::fs::File;
use std::io::{Read, Write};
use std::path::{Path, PathBuf};
use std::sync::Arc;

use super::config::{ExecutionMode, RuntimeConfig};
use crate::mcp::hia_contract::{sha256, ContractView};
use crate::mcp::hia_provider::{canonical, PreparedRequest};
use crate::mcp::hia_worker_release::{WorkerEntryCapture, WorkerReleaseSubject};

const OWNER_SCHEMA: &str = "hepta.hia.worker-release-request-owner.v1";
const OWNER_DIRECTORY: &str = "hia-worker-release-owners";
const MAX_OWNER_BYTES: u64 = 4 << 20;

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
pub(crate) struct Authority {
	pub host: String,
	pub ssh_target: String,
	pub remote_state_dir: String,
	pub execution_mode: ExecutionMode,
	pub controller_state_dir: PathBuf,
	pub worker_state_root: String,
}

impl Authority {
	pub(crate) fn capture(config: &RuntimeConfig) -> Result<Self> {
		let profile = config
			.hia_worker
			.as_ref()
			.context("HIA tools are disabled")?;
		let host = config.host(&profile.host)?;
		Ok(Self {
			host: profile.host.clone(),
			ssh_target: host.ssh_target.clone(),
			remote_state_dir: host.remote_state_dir.clone(),
			execution_mode: host.execution_mode,
			controller_state_dir: config.state_dir.clone(),
			worker_state_root: profile.state_root.clone(),
		})
	}

	fn check_observation(&self, config: &RuntimeConfig) -> Result<()> {
		// Execution revocation does not revoke old-owner observation. Never consult
		// a new manifest, executable, new image, or new execution permission here.
		if &Self::capture(config)? != self {
			bail!("original HIA owner host, SSH binding or state namespace changed");
		}
		Ok(())
	}
}

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
pub(crate) struct ReleaseLeaseSubject {
	pub subject_sha256: String,
	pub collection_sha256: String,
	pub inventory_sha256: String,
	pub authority_sha256: String,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct FrozenOwner {
	pub schema: String,
	pub owner_key: String,
	pub job_id: String,
	pub authority: Authority,
	pub tool: String,
	pub transport_arguments: Value,
	pub prepared: PreparedRequest,
	pub capture: WorkerEntryCapture,
	pub lease_subject: ReleaseLeaseSubject,
	#[serde(default, skip_serializing_if = "Option::is_none")]
	pub terminal: Option<super::hia_release_terminal_profile::Capture>,
	pub ledger: super::hia_release_ledger::LedgerCapture,
}

impl FrozenOwner {
	/// New publication and every lease operation remain current-contract only.
	pub(crate) fn validate(&self) -> Result<()> {
		self.validate_with_contract(ContractView::current())
	}

	/// Only an already persisted, complete original owner may choose this view.
	pub(crate) fn validate_retained(&self) -> Result<ContractView> {
		let contract = ContractView::for_retained_owner(&self.prepared.profile.catalog_sha256)?;
		self.validate_with_contract(contract)?;
		Ok(contract)
	}

	fn validate_with_contract(&self, contract: ContractView) -> Result<()> {
		if self.schema != OWNER_SCHEMA
			|| !super::config::valid_name(&self.job_id)
			|| self.owner_key
				!= self
					.prepared
					.params
					.idempotency_key
					.as_deref()
					.unwrap_or("")
			|| self.authority.host != self.prepared.params.host
			|| self.authority.worker_state_root != self.prepared.profile.state_root
		{
			bail!("private original HIA owner identity differs");
		}
		if contract.is_current() {
			self.prepared
				.validate_frozen(&self.tool, &self.transport_arguments)?;
		} else {
			self.prepared.validate_frozen_with_contract(
				&self.tool,
				&self.transport_arguments,
				contract,
			)?;
		}
		let subject = WorkerReleaseSubject::parse_with_contract(
			&self.capture.subject_json,
			&self.capture.subject_sha256,
			contract,
		)?;
		if self.prepared.profile.worker_release_sha256.as_deref()
			!= Some(self.capture.subject_sha256.as_str())
			|| self.capture.profile_json.as_bytes()
				!= canonical(&serde_json::to_value(&self.prepared.profile)?)?
			|| subject.selected_profile_with_contract(&self.prepared.profile, contract)?
				!= self.prepared.profile
			|| self.lease_subject != Self::lease_binding(&subject, &self.capture, &self.authority)?
		{
			bail!("private original HIA owner does not bind its complete selected subject");
		}
		self.ledger
			.validate_binding(&self.prepared.profile, &subject, &self.lease_subject)?;
		if let Some(terminal) = &self.terminal {
			terminal.configuration()?;
		}
		Ok(())
	}

	fn lease_binding(
		subject: &WorkerReleaseSubject,
		capture: &WorkerEntryCapture,
		authority: &Authority,
	) -> Result<ReleaseLeaseSubject> {
		Ok(ReleaseLeaseSubject {
			subject_sha256: capture.subject_sha256.clone(),
			collection_sha256: subject.collection.sha256.clone(),
			inventory_sha256: subject.worker.inventory_sha256.clone(),
			authority_sha256: sha256(&canonical(&serde_json::to_value(authority)?)?),
		})
	}

	pub(crate) fn observe(
		&self,
		tool: &str,
		arguments: &Value,
		config: &RuntimeConfig,
	) -> Result<()> {
		self.validate()?;
		if self.tool != tool || canonical(&self.transport_arguments)? != canonical(arguments)? {
			bail!("original HIA mutation key is bound to a different tool body; retain its original owner");
		}
		self.authority.check_observation(config)
	}

	pub(crate) fn observe_retained(
		&self,
		tool: &str,
		arguments: &Value,
		config: &RuntimeConfig,
	) -> Result<ContractView> {
		let contract = self.validate_retained()?;
		if self.tool != tool || canonical(&self.transport_arguments)? != canonical(arguments)? {
			bail!("original HIA mutation key is bound to a different tool body; retain its original owner");
		}
		self.authority.check_observation(config)?;
		Ok(contract)
	}
}

#[derive(Debug)]
pub(crate) struct OwnerLock {
	root_path: PathBuf,
	root: File,
	directory: File,
	lock: File,
	key: String,
}

#[cfg(unix)]
fn open_at(parent: &File, name: &str, flags: i32, mode: u32) -> Result<File> {
	use std::ffi::CString;
	use std::os::fd::{AsRawFd, FromRawFd};
	let name = CString::new(name).context("invalid private HIA owner name")?;
	let descriptor = unsafe {
		libc::openat(
			parent.as_raw_fd(),
			name.as_ptr(),
			flags | libc::O_CLOEXEC | libc::O_NOFOLLOW,
			// C variadic arguments require promotion when mode_t is u16 (Darwin).
			mode as libc::c_uint,
		)
	};
	if descriptor < 0 {
		return Err(std::io::Error::last_os_error().into());
	}
	Ok(unsafe { File::from_raw_fd(descriptor) })
}

#[cfg(unix)]
fn private_kind(file: &File, directory: bool) -> Result<()> {
	use std::os::unix::fs::MetadataExt;
	let info = file.metadata()?;
	if (if directory {
		!info.is_dir()
	} else {
		!info.is_file()
	}) || info.uid() != unsafe { libc::geteuid() }
		|| info.mode() & 0o7777 != if directory { 0o700 } else { 0o600 }
		|| (!directory && info.nlink() != 1)
	{
		bail!("private HIA owner storage is not an ordinary owner-private object");
	}
	Ok(())
}

#[cfg(unix)]
fn same_file(left: &File, right: &File) -> Result<bool> {
	use std::os::unix::fs::MetadataExt;
	let (one, two) = (left.metadata()?, right.metadata()?);
	Ok(one.dev() == two.dev() && one.ino() == two.ino())
}

#[cfg(unix)]
fn missing(error: &anyhow::Error) -> bool {
	error
		.downcast_ref::<std::io::Error>()
		.is_some_and(|error| error.kind() == std::io::ErrorKind::NotFound)
}

#[cfg(unix)]
fn acquire_at(root_path: &Path, key: &str, create: bool) -> Result<Option<OwnerLock>> {
	use std::ffi::CString;
	use std::os::fd::AsRawFd;
	use std::os::unix::fs::OpenOptionsExt;
	if !key.starts_with("hia-agent-")
		|| key.len() != 74
		|| !crate::mcp::rea_provider::is_sha256(&key[10..])
	{
		bail!("invalid original HIA owner key");
	}
	let root = std::fs::OpenOptions::new()
		.read(true)
		.custom_flags(libc::O_CLOEXEC | libc::O_DIRECTORY | libc::O_NOFOLLOW)
		.open(root_path)?;
	private_kind(&root, true)?;
	let directory = match open_at(
		&root,
		OWNER_DIRECTORY,
		libc::O_RDONLY | libc::O_DIRECTORY,
		0,
	) {
		Ok(directory) => directory,
		Err(error) if missing(&error) && !create => return Ok(None),
		Err(error) if missing(&error) => {
			let name = CString::new(OWNER_DIRECTORY)?;
			if unsafe { libc::mkdirat(root.as_raw_fd(), name.as_ptr(), 0o700) } < 0 {
				let error = std::io::Error::last_os_error();
				if error.kind() != std::io::ErrorKind::AlreadyExists {
					return Err(error.into());
				}
			}
			root.sync_all()?;
			open_at(
				&root,
				OWNER_DIRECTORY,
				libc::O_RDONLY | libc::O_DIRECTORY,
				0,
			)?
		}
		Err(error) => return Err(error),
	};
	private_kind(&directory, true)?;
	let name = format!("{key}.lock");
	let lock = match open_at(
		&directory,
		&name,
		libc::O_RDWR | if create { libc::O_CREAT } else { 0 },
		0o600,
	) {
		Ok(lock) => lock,
		Err(error) if missing(&error) && !create => {
			match open_at(&directory, &format!("{key}.json"), libc::O_RDONLY, 0) {
				Err(other) if missing(&other) => return Ok(None),
				_ => bail!("original HIA owner lost its immutable lock; no new admission"),
			}
		}
		Err(error) => return Err(error),
	};
	private_kind(&lock, false)?;
	if unsafe { libc::flock(lock.as_raw_fd(), libc::LOCK_EX) } != 0 {
		return Err(std::io::Error::last_os_error().into());
	}
	directory.sync_all()?;
	let result = OwnerLock {
		root_path: root_path.to_owned(),
		root,
		directory,
		lock,
		key: key.to_owned(),
	};
	result.verify()?;
	Ok(Some(result))
}

impl OwnerLock {
	#[cfg(unix)]
	fn verify(&self) -> Result<()> {
		use std::os::unix::fs::OpenOptionsExt;
		let current = std::fs::OpenOptions::new()
			.read(true)
			.custom_flags(libc::O_CLOEXEC | libc::O_DIRECTORY | libc::O_NOFOLLOW)
			.open(&self.root_path)?;
		let directory = open_at(
			&current,
			OWNER_DIRECTORY,
			libc::O_RDONLY | libc::O_DIRECTORY,
			0,
		)?;
		let lock = open_at(&directory, &format!("{}.lock", self.key), libc::O_RDWR, 0)?;
		private_kind(&current, true)?;
		private_kind(&directory, true)?;
		private_kind(&lock, false)?;
		if !same_file(&current, &self.root)?
			|| !same_file(&directory, &self.directory)?
			|| !same_file(&lock, &self.lock)?
		{
			bail!("private original HIA owner storage was replaced");
		}
		Ok(())
	}

	#[cfg(not(unix))]
	fn verify(&self) -> Result<()> {
		bail!("selected Worker ownership requires Unix descriptors");
	}

	#[cfg(unix)]
	fn read_captured_inner(&self) -> Result<Option<(FrozenOwner, String)>> {
		self.read_captured_with(|| Ok(()))
	}

	#[cfg(unix)]
	fn read_captured_with(
		&self,
		before_pin: impl FnOnce() -> Result<()>,
	) -> Result<Option<(FrozenOwner, String)>> {
		use std::os::unix::fs::MetadataExt;
		self.verify()?;
		let mut file = match open_at(
			&self.directory,
			&format!("{}.json", self.key),
			libc::O_RDONLY | libc::O_NONBLOCK,
			0,
		) {
			Ok(file) => file,
			Err(error) if missing(&error) => return Ok(None),
			Err(error) => return Err(error),
		};
		private_kind(&file, false)?;
		let before = file.metadata()?;
		if before.len() == 0 || before.len() > MAX_OWNER_BYTES {
			bail!("original HIA binding is partial or exceeds its retained bound");
		}
		let mut bytes = Vec::new();
		(&mut file)
			.take(MAX_OWNER_BYTES + 1)
			.read_to_end(&mut bytes)?;
		let after = file.metadata()?;
		if bytes.len() as u64 != before.len()
			|| before.len() != after.len()
			|| before.mtime() != after.mtime()
			|| before.mtime_nsec() != after.mtime_nsec()
			|| before.ctime() != after.ctime()
			|| before.ctime_nsec() != after.ctime_nsec()
		{
			bail!("original HIA binding changed while observed");
		}
		before_pin()?;
		// The pathname can change after the complete read. A replacement FIFO
		// must not block before its type and held identity can be refused.
		let pinned = open_at(
			&self.directory,
			&format!("{}.json", self.key),
			libc::O_RDONLY | libc::O_NONBLOCK,
			0,
		)?;
		private_kind(&pinned, false)?;
		if !same_file(&file, &pinned)? {
			bail!("original HIA binding pathname changed");
		}
		let value: FrozenOwner =
			serde_json::from_slice(&bytes).context("corrupt private original HIA binding")?;
		if value.owner_key != self.key {
			bail!("private HIA owner key differs");
		}
		value.validate_retained()?;
		self.verify()?;
		Ok(Some((value, sha256(&bytes))))
	}

	#[cfg(not(unix))]
	fn read_captured_inner(&self) -> Result<Option<(FrozenOwner, String)>> {
		bail!("selected Worker ownership requires Unix descriptors");
	}

	fn read_inner(&self) -> Result<Option<FrozenOwner>> {
		Ok(self.read_captured_inner()?.map(|(owner, _)| owner))
	}

	/// Authenticate the retained bytes under this already held original lock.
	/// Never reacquire the same flock or accept a caller-selected owner digest.
	pub(crate) fn retained_sha256(&self, expected: &FrozenOwner) -> Result<String> {
		let (stored, digest) = self
			.read_captured_inner()?
			.context("original HIA owner disappeared before terminal consumption")?;
		if canonical(&serde_json::to_value(&stored)?)?
			!= canonical(&serde_json::to_value(expected)?)?
		{
			bail!("original HIA owner changed before terminal consumption");
		}
		Ok(digest)
	}

	pub(crate) async fn read(self: &Arc<Self>) -> Result<Option<FrozenOwner>> {
		let held = self.clone();
		tokio::task::spawn_blocking(move || held.read_inner())
			.await
			.context("original HIA owner observation unavailable")?
	}

	#[cfg(unix)]
	fn publish(&self, owner: &FrozenOwner) -> Result<()> {
		self.verify()?;
		owner.validate()?;
		if owner.owner_key != self.key {
			bail!("original HIA publication key differs");
		}
		let raw = serde_json::to_vec(owner)?;
		if raw.len() as u64 > MAX_OWNER_BYTES {
			bail!("complete HIA binding exceeds its retained bound");
		}
		// An incomplete create remains a refusal tombstone. Never erase it and
		// never launch before both this complete file and its directory are durable.
		let mut file = open_at(
			&self.directory,
			&format!("{}.json", self.key),
			libc::O_WRONLY | libc::O_CREAT | libc::O_EXCL,
			0o600,
		)?;
		file.write_all(&raw)?;
		file.sync_all()?;
		drop(file);
		self.directory.sync_all()?;
		self.verify()
	}

	#[cfg(unix)]
	fn publish_bound_lease(
		&self,
		owner: &FrozenOwner,
		result: &super::hia_release_ledger::HelperResult,
	) -> Result<()> {
		self.verify()?;
		let stored = self
			.read_inner()?
			.context("complete original owner missing before lease publication")?;
		if canonical(&serde_json::to_value(&stored)?)? != canonical(&serde_json::to_value(owner)?)?
		{
			bail!("original owner changed before private native lease publication");
		}
		result.validate(owner, &super::hia_release_ledger::request(owner)?)?;
		let raw = canonical(&serde_json::json!({
			"schema":"hepta.hia.worker-release-bound-owner.v1","owner_key":owner.owner_key,
			"job_id":owner.job_id,"subject_sha256":owner.lease_subject.subject_sha256,
			"authority_sha256":owner.lease_subject.authority_sha256,"helper_result":result
		}))?;
		let mut file = open_at(
			&self.directory,
			&format!("{}.lease.json", self.key),
			libc::O_WRONLY | libc::O_CREAT | libc::O_EXCL,
			0o600,
		)?;
		file.write_all(&raw)?;
		file.sync_all()?;
		drop(file);
		self.directory.sync_all()?;
		self.verify()
	}
	#[cfg(not(unix))]
	fn publish_bound_lease(
		&self,
		_owner: &FrozenOwner,
		_result: &super::hia_release_ledger::HelperResult,
	) -> Result<()> {
		bail!("selected Worker lease publication requires Unix descriptors");
	}

	#[cfg(not(unix))]
	fn publish(&self, _owner: &FrozenOwner) -> Result<()> {
		bail!("selected Worker ownership requires Unix descriptors");
	}
}

pub(crate) async fn acquire(key: &str, create: bool) -> Result<Option<Arc<OwnerLock>>> {
	let root = super::config::runtime_config()?.state_dir.clone();
	let key = key.to_owned();
	tokio::task::spawn_blocking(move || {
		#[cfg(unix)]
		{
			if !super::config::inventory_owner_is_current(&root)? {
				bail!("selected Worker admission lacks its original controller state owner");
			}
			acquire_at(&root, &key, create).map(|value| value.map(Arc::new))
		}
		#[cfg(not(unix))]
		{
			let _ = (root, key);
			if !create {
				return Ok(None);
			}
			bail!("selected Worker ownership requires Unix descriptors")
		}
	})
	.await
	.context("original HIA owner acquisition unavailable")?
}

#[derive(Clone, Debug)]
pub(crate) struct Admission {
	pub lock: Arc<OwnerLock>,
	pub terminal: Option<super::hia_release_terminal_profile::Capture>,
	pub prepared: PreparedRequest,
	pub capture: WorkerEntryCapture,
	pub ledger: super::hia_release_ledger::LedgerCapture,
	pub authority: Authority,
	pub tool: String,
	pub transport_arguments: Value,
}

impl Admission {
	pub(crate) fn frozen(&self, job_id: &str) -> Result<FrozenOwner> {
		let subject =
			WorkerReleaseSubject::parse(&self.capture.subject_json, &self.capture.subject_sha256)?;
		let owner = FrozenOwner {
			schema: OWNER_SCHEMA.to_owned(),
			owner_key: self
				.prepared
				.params
				.idempotency_key
				.clone()
				.context("selected HIA owner key missing")?,
			job_id: job_id.to_owned(),
			authority: self.authority.clone(),
			tool: self.tool.clone(),
			transport_arguments: self.transport_arguments.clone(),
			prepared: self.prepared.clone(),
			capture: self.capture.clone(),
			ledger: self.ledger.clone(),
			terminal: self.terminal.clone(),
			lease_subject: FrozenOwner::lease_binding(&subject, &self.capture, &self.authority)?,
		};
		owner.validate()?;
		Ok(owner)
	}

	/// Called only for the first native owner, under its admission permit and
	/// exact key guards, before ordinary pending-job publication or remote spawn.
	/// This is the release-lease acquisition seam; old observations never call it.
	pub(crate) fn persist_first_owner(&self, job_id: &str) -> Result<()> {
		self.lock.publish(&self.frozen(job_id)?)
	}

	/// A physical publisher retains every owner guard while awaiting this fixed
	/// helper. Lost acknowledgement keeps the original private owner forever;
	/// subsequent observation never calls this first-admission method.
	pub(crate) fn bind_and_persist_native_lease(
		&self,
		job_id: &str,
		handle: &tokio::runtime::Handle,
		host: &super::config::HostConfig,
	) -> Result<()> {
		let owner = self.frozen(job_id)?;
		let stored = self
			.lock
			.read_inner()?
			.context("original owner was not durable before native lease binding")?;
		if canonical(&serde_json::to_value(&owner)?)? != canonical(&serde_json::to_value(&stored)?)?
		{
			bail!("complete original owner changed before native lease binding");
		}
		if host.ssh_target != owner.authority.ssh_target
			|| host.remote_state_dir != owner.authority.remote_state_dir
			|| host.execution_mode != owner.authority.execution_mode
		{
			bail!("fixed helper transport cannot change the original Worker authority");
		}
		let receipt = handle.block_on(super::hia_release_ledger::bind_first_owner(&owner, host))?;
		self.lock.publish_bound_lease(&owner, &receipt)
	}
}

#[cfg(test)]
#[path = "hia_release_owner_tests.rs"]
mod tests;
