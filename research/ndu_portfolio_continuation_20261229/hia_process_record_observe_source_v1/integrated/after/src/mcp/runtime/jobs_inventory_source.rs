// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Descriptor-bound original inventory observations and content revalidation.
use super::super::namespace_version;
use super::record_projection::ValidatedJobString;
use super::*;
use std::fs::Metadata;
use std::os::fd::{AsRawFd, FromRawFd};
use std::os::unix::fs::MetadataExt;
use std::time::Instant;

#[path = "jobs_inventory_names.rs"]
mod names;
use names::Names;

#[path = "jobs_record_observe.rs"]
mod record_observe;
pub(super) use record_observe::observe_record;

type DirectoryIdentity = (u64, u64, u32, u32);
type Stamp = (u64, u64, u32, u32, u64, u64, i64, i64, i64, i64);

struct Directories {
	root: File,
	jobs: File,
	root_identity: DirectoryIdentity,
	jobs_identity: DirectoryIdentity,
}

struct RecordProof {
	stamp: [u8; 32],
	sha256: [u8; 32],
}

#[derive(Clone, Copy, Serialize)]
pub(super) struct ContentObservation {
	started_unix_ms: u64,
	completed_unix_ms: u64,
	elapsed_ms: u64,
}

// Pins prevent directory inode reuse while a snapshot is retained. Individual
// receipts are never trusted from timestamps or directory watch state alone.
pub(super) struct SourceProof {
	directories: Directories,
	names: Arc<Names>,
	records: Vec<RecordProof>,
	capture: Option<Arc<capture::CapturedMembership>>,
	content_observation: ContentObservation,
}

#[path = "jobs_inventory_capture.rs"]
mod capture;
pub(super) use capture::before_publish;

#[path = "jobs_inventory_progress.rs"]
mod progress;
pub(super) use progress::Progress;

#[cfg(any(target_os = "macos", test))]
#[path = "jobs_inventory_parallel.rs"]
mod parallel;

#[cfg(any(target_os = "macos", test))]
#[path = "jobs_inventory_prefetch.rs"]
mod prefetch;

impl SourceProof {
	pub(super) fn retained_bytes(&self) -> usize {
		name_bytes(&self.names)
			+ self.records.capacity() * std::mem::size_of::<RecordProof>()
			+ self
				.capture
				.as_ref()
				.map_or(0, |capture| capture.retained_bytes())
	}

	pub(super) fn invalidated(&self) -> bool {
		self.capture
			.as_ref()
			.is_some_and(|capture| capture.invalidated())
	}

	pub(super) fn membership_capture(&self) -> Option<capture::CaptureInterval> {
		self.capture.as_ref().map(|capture| capture.interval())
	}

	pub(super) fn content_observation(&self) -> ContentObservation {
		self.content_observation
	}

	pub(super) fn record_count(&self) -> usize {
		self.names.len()
	}

	pub(super) fn with_lease_fence<T>(
		&self,
		root: &Path,
		response_started: Instant,
		remaining: Duration,
		finish: impl FnOnce(&Budget) -> Result<T>,
	) -> Result<T> {
		let capture = self
			.capture
			.as_ref()
			.context("inventory capture lease unavailable")?;
		let limits = InventoryLimits::default();
		let budget = Budget {
			started: response_started,
			limits: InventoryLimits {
				time: limits.time.min(remaining),
				..limits
			},
		};
		// The same budget includes page preparation before this gate. Only the
		// final ownership/watch fence, bounded response and lease update share
		// the gate; original-byte reads and large serialization already finished.
		let _read = capture::read_gate(&budget)?;
		self.directories.finish(root)?;
		capture.check(root, &budget)?;
		budget.check()?;
		finish(&budget)
	}
}

fn name_bytes(names: &Names) -> usize {
	// One Arc owns the lossless names; continuations share its charged payload.
	names.retained_bytes()
}

pub(super) struct Budget {
	started: Instant,
	limits: InventoryLimits,
}

#[derive(Debug)]
struct SourceTimeBudgetExceeded;

impl std::fmt::Display for SourceTimeBudgetExceeded {
	fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
		formatter.write_str(
			"durable inventory source time budget exceeded; no partial inventory returned",
		)
	}
}

impl std::error::Error for SourceTimeBudgetExceeded {}

impl Budget {
	#[cfg_attr(test, track_caller)]
	pub(super) fn check(&self) -> Result<()> {
		if self.started.elapsed() >= self.limits.time {
			#[cfg(test)]
			if std::env::var_os("HEPTA_INVENTORY_BUDGET_TRACE").as_deref()
				== Some(std::ffi::OsStr::new("1"))
			{
				eprintln!(
					"INVENTORY_BUDGET_TRACE location={} elapsed_ns={} limit_ns={}",
					std::panic::Location::caller(),
					self.started.elapsed().as_nanos(),
					self.limits.time.as_nanos()
				);
			}
			bail!(SourceTimeBudgetExceeded);
		}
		Ok(())
	}
}

fn open_at(base: Option<&File>, component: &str, flags: i32) -> Result<File> {
	let name = std::ffi::CString::new(component)?;
	let fd = unsafe {
		libc::openat(
			base.map_or(libc::AT_FDCWD, AsRawFd::as_raw_fd),
			name.as_ptr(),
			flags | libc::O_NOFOLLOW | libc::O_NONBLOCK | libc::O_CLOEXEC,
		)
	};
	if fd < 0 {
		return Err(std::io::Error::last_os_error().into());
	}
	Ok(unsafe { File::from_raw_fd(fd) })
}

fn open_root(root: &Path) -> Result<File> {
	let raw = root
		.to_str()
		.ok_or_else(|| anyhow::anyhow!("inventory root must be UTF-8"))?;
	if !root.is_absolute() || raw.split('/').any(|part| matches!(part, "." | "..")) {
		bail!("inventory root must be an explicit absolute path");
	}
	let mut base = open_at(None, "/", libc::O_RDONLY | libc::O_DIRECTORY)?;
	for part in raw.split('/').filter(|part| !part.is_empty()) {
		base = open_at(Some(&base), part, libc::O_RDONLY | libc::O_DIRECTORY)?;
	}
	let info = base.metadata()?;
	if info.uid() != unsafe { libc::geteuid() } || info.mode() & 0o077 != 0 {
		bail!("durable inventory root must be private and account-owned");
	}
	Ok(base)
}

fn directory_identity(info: &Metadata) -> DirectoryIdentity {
	(info.dev(), info.ino(), info.uid(), info.mode())
}

impl Directories {
	fn open(root: &Path) -> Result<Self> {
		let root = open_root(root)?;
		let root_identity = directory_identity(&root.metadata()?);
		let jobs = open_at(Some(&root), "jobs", libc::O_RDONLY | libc::O_DIRECTORY)?;
		let info = jobs.metadata()?;
		if info.uid() != unsafe { libc::geteuid() } || info.mode() & 0o022 != 0 {
			bail!("durable inventory directory must be account-owned and non-writable by others");
		}
		Ok(Self {
			root,
			jobs,
			root_identity,
			jobs_identity: directory_identity(&info),
		})
	}

	fn same_scope(&self, other: &Self) -> bool {
		self.root_identity == other.root_identity && self.jobs_identity == other.jobs_identity
	}

	fn finish(&self, root: &Path) -> Result<()> {
		let held = open_at(Some(&self.root), "jobs", libc::O_RDONLY | libc::O_DIRECTORY)?;
		if directory_identity(&held.metadata()?) != self.jobs_identity
			|| directory_identity(&self.jobs.metadata()?) != self.jobs_identity
			|| directory_identity(&self.root.metadata()?) != self.root_identity
			|| directory_identity(&open_root(root)?.metadata()?) != self.root_identity
		{
			bail!("durable inventory root or directory changed");
		}
		Ok(())
	}
}

fn stamp(info: &Metadata) -> Stamp {
	(
		info.dev(),
		info.ino(),
		info.uid(),
		info.mode(),
		info.nlink(),
		info.len(),
		info.mtime(),
		info.mtime_nsec(),
		info.ctime(),
		info.ctime_nsec(),
	)
}

fn stamp_digest(value: Stamp) -> [u8; 32] {
	// Fixed-width framing preserves every field of the original metadata
	// fence while avoiding a 72-byte tuple per retained receipt.
	let mut digest = Sha256::new();
	digest.update(b"hepta-inventory-stat-v1\0");
	digest.update(value.0.to_le_bytes());
	digest.update(value.1.to_le_bytes());
	digest.update(value.2.to_le_bytes());
	digest.update(value.3.to_le_bytes());
	digest.update(value.4.to_le_bytes());
	digest.update(value.5.to_le_bytes());
	digest.update(value.6.to_le_bytes());
	digest.update(value.7.to_le_bytes());
	digest.update(value.8.to_le_bytes());
	digest.update(value.9.to_le_bytes());
	digest.finalize().into()
}

#[cfg(any(target_os = "linux", target_os = "macos"))]
#[allow(clippy::unnecessary_cast)] // libc inode/device widths vary across Unix.
fn named_stamp(base: &File, name: &str) -> Result<Stamp> {
	let name = std::ffi::CString::new(name)?;
	let mut raw = std::mem::MaybeUninit::<libc::stat>::uninit();
	if unsafe {
		libc::fstatat(
			base.as_raw_fd(),
			name.as_ptr(),
			raw.as_mut_ptr(),
			libc::AT_SYMLINK_NOFOLLOW,
		)
	} < 0
	{
		return Err(std::io::Error::last_os_error().into());
	}
	let raw = unsafe { raw.assume_init() };
	if raw.st_size < 0 {
		bail!("durable inventory metadata byte bound refused");
	}
	// Compare every field from the opened original. A replacement symlink, FIFO,
	// directory or hard link cannot match; no second open or FIFO wait is needed.
	Ok((
		raw.st_dev as u64,
		raw.st_ino as u64,
		raw.st_uid,
		raw.st_mode as u32,
		raw.st_nlink as u64,
		raw.st_size as u64,
		raw.st_mtime,
		raw.st_mtime_nsec,
		raw.st_ctime,
		raw.st_ctime_nsec,
	))
}

#[cfg(not(any(target_os = "linux", target_os = "macos")))]
fn named_stamp(base: &File, name: &str) -> Result<Stamp> {
	Ok(stamp(
		&open_at(Some(base), name, libc::O_RDONLY)?.metadata()?,
	))
}

fn visit_entries(
	base: &File,
	budget: &Budget,
	mut visit: impl FnMut(&str) -> Result<()>,
) -> Result<()> {
	// A new file description keeps repeated membership scans independent.
	let scan = open_at(Some(base), ".", libc::O_RDONLY | libc::O_DIRECTORY)?;
	let fd = unsafe { libc::dup(scan.as_raw_fd()) };
	if fd < 0 {
		return Err(std::io::Error::last_os_error().into());
	}
	let pointer = unsafe { libc::fdopendir(fd) };
	if pointer.is_null() {
		unsafe { libc::close(fd) };
		return Err(std::io::Error::last_os_error().into());
	}
	struct Stream(*mut libc::DIR);
	impl Drop for Stream {
		fn drop(&mut self) {
			unsafe { libc::closedir(self.0) };
		}
	}
	let stream = Stream(pointer);
	loop {
		budget.check()?;
		#[cfg(target_os = "linux")]
		let error = unsafe { libc::__errno_location() };
		#[cfg(target_os = "macos")]
		let error = unsafe { libc::__error() };
		#[cfg(not(any(target_os = "linux", target_os = "macos")))]
		{
			bail!("bounded inventory directory scans require Linux or macOS");
		}
		#[cfg(any(target_os = "linux", target_os = "macos"))]
		{
			unsafe { *error = 0 };
			let item = unsafe { libc::readdir(stream.0) };
			if item.is_null() {
				if unsafe { *error } != 0 {
					return Err(std::io::Error::last_os_error().into());
				}
				break;
			}
			let value = unsafe { std::ffi::CStr::from_ptr((*item).d_name.as_ptr()) }.to_str()?;
			if matches!(value, "." | "..") {
				continue;
			}
			visit(value)?;
		}
	}
	Ok(())
}

fn entries(
	base: &File,
	budget: &Budget,
	memory_limit: usize,
	mut reserve: impl FnMut(usize) -> Result<()>,
) -> Result<Names> {
	let mut names = Vec::new();
	let mut strings_bytes = 0usize;
	visit_entries(base, budget, |name| {
		if !name.ends_with(".json") {
			return Ok(());
		}
		if names.len() >= budget.limits.records {
			bail!("durable inventory source row bound exceeded");
		}
		let additional = if names.len() == names.capacity() {
			256.min(budget.limits.records - names.len())
		} else {
			0
		};
		let names_capacity = names.capacity() + additional;
		let projected = 2 * std::mem::size_of::<usize>()
			+ std::mem::size_of::<Vec<String>>()
			+ names_capacity * std::mem::size_of::<String>()
			+ strings_bytes
			+ name.len();
		if projected > memory_limit {
			bail!("durable inventory progress cache byte bound exceeded");
		}
		reserve(projected)?;
		if additional != 0 {
			names
				.try_reserve_exact(additional)
				.context("cannot allocate bounded durable inventory names")?;
		}
		let owned = name.to_owned();
		strings_bytes += owned.capacity();
		names.push(owned);
		let actual = 2 * std::mem::size_of::<usize>()
			+ std::mem::size_of::<Vec<String>>()
			+ names.capacity() * std::mem::size_of::<String>()
			+ strings_bytes;
		if actual > memory_limit {
			bail!("durable inventory progress cache byte bound exceeded");
		}
		reserve(actual)
	})?;
	names.sort_unstable();
	if names.windows(2).any(|pair| pair[0] == pair[1]) {
		bail!("durable inventory duplicate directory entry");
	}
	Names::from_sorted(names, budget, memory_limit, reserve)
}

fn entries_match(base: &File, budget: &Budget, names: &Names) -> Result<()> {
	if names.len() > budget.limits.records {
		bail!("durable inventory source row bound exceeded");
	}
	// Revalidation needs one bit per original, not a second collection of
	// owned filenames. Duplicate directory entries cannot replace a missing
	// original: every original must be encountered exactly once.
	let mut seen = vec![0u64; names.len().div_ceil(64)];
	let mut finder = names.reader();
	let mut count = 0;
	visit_entries(base, budget, |name| {
		if !name.ends_with(".json") {
			return Ok(());
		}
		let at = finder.find(name)?.ok_or_else(|| {
			anyhow::anyhow!("durable inventory membership changed; restart from the first page")
		})?;
		let mask = 1u64 << (at % 64);
		if seen[at / 64] & mask != 0 {
			bail!("durable inventory duplicate directory entry");
		}
		seen[at / 64] |= mask;
		count += 1;
		Ok(())
	})?;
	if count != names.len() {
		bail!("durable inventory membership changed; restart from the first page");
	}
	Ok(())
}

fn content_watch(base: &File) -> Option<namespace_version::Version> {
	// An unavailable, exhausted or lost watch may only choose the full original
	// read path. The namespace fingerprint alone never authorizes content reuse.
	namespace_version::content_version(base).ok().flatten()
}

fn same_content_watch(
	one: Option<namespace_version::Version>,
	other: Option<namespace_version::Version>,
) -> bool {
	#[cfg(target_os = "linux")]
	{
		matches!(one, Some(namespace_version::Version::Watch(_, _))) && one == other
	}
	#[cfg(not(target_os = "linux"))]
	{
		let _ = (one, other);
		false
	}
}

#[cfg(test)]
fn scan<T>(
	root: &Path,
	budget: &Budget,
	expected: Option<&SourceProof>,
	mut project: impl FnMut(&str, &[u8]) -> Result<T>,
) -> Result<(Vec<T>, SourceProof)> {
	let started_unix_ms = now_ms().try_into()?;
	budget.check()?;
	let directories = Directories::open(root)?;
	if expected.is_some_and(|old| !directories.same_scope(&old.directories)) {
		bail!("durable inventory root or directory changed");
	}
	let watch = content_watch(&directories.jobs);
	let names = Arc::new(entries(
		&directories.jobs,
		budget,
		MAX_INVENTORY_RETAINED_BYTES,
		|_| Ok(()),
	)?);
	if names.len() > budget.limits.records {
		bail!("durable inventory source row bound exceeded");
	}
	if expected.is_some_and(|old| old.names != names) {
		bail!("durable inventory membership changed; restart from the first page");
	}
	let mut rows = Vec::with_capacity(names.len());
	let mut records = Vec::with_capacity(names.len());
	let mut bytes = 0u64;
	let mut raw = Vec::new();
	let mut name_reader = names.reader();
	for index in 0..names.len() {
		let name = name_reader.get(index)?;
		budget.check()?;
		let id = name
			.strip_suffix(".json")
			.context("invalid inventory identity")?;
		if !valid_name(id) {
			bail!("invalid durable inventory identity");
		}
		let mut file = open_at(Some(&directories.jobs), name, libc::O_RDONLY)?;
		let before = file.metadata()?;
		if !before.is_file()
			|| before.uid() != unsafe { libc::geteuid() }
			|| before.mode() & 0o7777 != 0o600
			|| before.nlink() != 1
			|| before.len() == 0
			|| before.len() > budget.limits.record_bytes
		{
			bail!("durable inventory metadata inode or byte bound refused");
		}
		bytes = bytes
			.checked_add(before.len())
			.context("durable inventory byte overflow")?;
		if bytes > budget.limits.bytes {
			bail!("durable inventory total source byte bound exceeded");
		}
		raw.clear();
		// One spare byte observes EOF without growing an exactly full input buffer.
		raw.try_reserve_exact(before.len() as usize + 1)
			.context("cannot allocate bounded durable inventory read buffer")?;
		Read::by_ref(&mut file)
			.take(before.len() + 1)
			.read_to_end(&mut raw)?;
		budget.check()?;
		let before = stamp(&before);
		if raw.len() as u64 != before.5 || before != stamp(&file.metadata()?) {
			bail!("durable inventory metadata changed during observation");
		}
		let sha256: [u8; 32] = Sha256::digest(&raw).into();
		if let Some(old) = expected {
			if old.records[index].stamp != stamp_digest(before)
				|| old.records[index].sha256 != sha256
			{
				bail!("durable inventory original content changed; restart from the first page");
			}
		}
		rows.push(project(id, &raw)?);
		records.push(RecordProof {
			stamp: stamp_digest(before),
			sha256,
		});
	}
	drop(raw);
	entries_match(&directories.jobs, budget, &names)?;
	for (index, before) in records.iter().enumerate() {
		let name = name_reader.get(index)?;
		budget.check()?;
		if stamp_digest(named_stamp(&directories.jobs, name)?) != before.stamp {
			bail!("durable inventory metadata changed");
		}
	}
	directories.finish(root)?;
	let after = content_watch(&directories.jobs);
	if watch.is_some() && !same_content_watch(watch, after) {
		bail!("durable inventory content watch changed during observation");
	}
	budget.check()?;
	Ok((
		rows,
		SourceProof {
			directories,
			names,
			records,
			capture: None,
			content_observation: ContentObservation {
				started_unix_ms,
				completed_unix_ms: now_ms().try_into()?,
				elapsed_ms: budget.started.elapsed().as_millis().try_into()?,
			},
		},
	))
}

#[cfg(test)]
pub(super) fn observe<T>(
	root: &Path,
	limits: InventoryLimits,
	mut project: impl FnMut(JobRecordData<ValidatedJobString>) -> T,
) -> Result<(Vec<T>, SourceProof)> {
	let budget = Budget {
		started: Instant::now(),
		limits,
	};
	scan(root, &budget, None, |id, raw| {
		// The original complete schema validates every field, including escaped
		// private strings and unselected hosts. No private text survives decoding.
		let record: JobRecordData<ValidatedJobString> =
			serde_json::from_slice(raw).context("corrupt durable inventory metadata")?;
		if record.id != id || !valid_name(&record.host) {
			bail!("durable inventory record identity mismatch");
		}
		Ok(project(record))
	})
}

#[cfg(test)]
pub(super) fn observe_owned<T>(
	root: &Path,
	limits: InventoryLimits,
	mut project: impl FnMut(JobRecord) -> T,
) -> Result<(Vec<T>, SourceProof)> {
	let budget = Budget {
		started: Instant::now(),
		limits,
	};
	scan(root, &budget, None, |id, raw| {
		let record: JobRecord =
			serde_json::from_slice(raw).context("corrupt durable inventory metadata")?;
		if record.id != id || !valid_name(&record.host) {
			bail!("durable inventory record identity mismatch");
		}
		Ok(project(record))
	})
}

#[cfg(test)]
#[derive(Debug, PartialEq, Eq)]
pub(super) enum ValidationPath {
	OriginalBytes,
}

#[cfg(test)]
pub(super) fn validate(
	root: &Path,
	limits: InventoryLimits,
	proof: &SourceProof,
) -> Result<ValidationPath> {
	let budget = Budget {
		started: Instant::now(),
		limits,
	};
	// A directory content watch cannot prove unchanged receipt bytes: Linux
	// inotify does not report writes through an existing MAP_SHARED mapping.
	// Every continuation therefore rechecks the full originals on every host,
	// including inode safety, byte/record/time limits and final membership and
	// metadata fences. The cache reuses only the previously checked projection.
	scan(root, &budget, Some(proof), |_, _| Ok(()))?;
	Ok(ValidationPath::OriginalBytes)
}

#[cfg(test)]
#[path = "jobs_inventory_source_tests.rs"]
mod tests;
