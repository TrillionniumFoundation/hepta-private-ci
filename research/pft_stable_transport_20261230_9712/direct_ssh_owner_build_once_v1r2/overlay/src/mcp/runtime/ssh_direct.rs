// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Direct SSH admission and original-child custody, independent of callers.
use anyhow::{anyhow, bail, Context, Result};
use std::collections::BTreeMap;
use std::process::{ExitStatus, Output};
use std::sync::atomic::{AtomicBool, AtomicU64, AtomicU8, Ordering};
use std::sync::{Arc, Mutex, OnceLock};
use std::time::Duration;
use tokio::io::AsyncWriteExt;
use tokio::process::{Child, Command};
use tokio::sync::{mpsc, oneshot, Mutex as AsyncMutex, Notify};
use tokio::task::JoinSet;
use tokio::time::{timeout_at, Instant};
use tokio_util::sync::CancellationToken;

const REAP: Duration = Duration::from_secs(3);
static DIRECT: OnceLock<std::result::Result<Arc<Proxy>, String>> = OnceLock::new();
static FROZEN: AtomicBool = AtomicBool::new(false);
static FIRST_ADMISSION_FREEZE: OnceLock<&'static str> = OnceLock::new();

const QUEUED: u8 = 0;
const CANCELLED: u8 = 1;
const COMMITTED: u8 = 2;

struct Cancellation {
	token: CancellationToken,
	phase: AtomicU8,
}
impl Cancellation {
	fn new() -> Arc<Self> {
		Arc::new(Self {
			token: CancellationToken::new(),
			phase: AtomicU8::new(QUEUED),
		})
	}
	fn cancel(&self) {
		let _ = self
			.phase
			.compare_exchange(QUEUED, CANCELLED, Ordering::AcqRel, Ordering::Acquire);
		self.token.cancel();
	}
	fn commit(&self) -> Result<()> {
		self.phase
			.compare_exchange(QUEUED, COMMITTED, Ordering::AcqRel, Ordering::Acquire)
			.map_err(|_| anyhow!("direct SSH cancelled before submission; no child submitted"))?;
		Ok(())
	}
}

struct CancelOnDrop(Arc<Cancellation>);
impl Drop for CancelOnDrop {
	fn drop(&mut self) {
		self.0.cancel();
	}
}

struct StopOnDrop(Arc<Core>);
impl Drop for StopOnDrop {
	fn drop(&mut self) {
		self.0.freeze_with_cause("owner_scope_dropped");
	}
}

// Only the independent owner may consume this capability. The caller's task
// can disappear while the request is queued or while its child is being reaped.
type Entry = Box<dyn FnOnce() -> Result<Box<dyn Send>> + Send>;

struct Request {
	target: String,
	command: Command,
	input: Vec<u8>,
	deadline: Instant,
	cancel: Arc<Cancellation>,
	reply: oneshot::Sender<Result<Output>>,
	entry: Option<Entry>,
}

struct ChildState {
	child: Child,
	reaped: bool,
	wait_failed: bool,
	cleanup_deadline: Option<Instant>,
	// The state mutex makes this owned Send guard safe to share through the
	// child registry without requiring the host capability itself to be Sync.
	_entry_guard: Option<Box<dyn Send>>,
}

struct OwnedChild {
	id: u64,
	state: AsyncMutex<ChildState>,
	#[cfg(all(test, unix))]
	hooks: tests::ChildHooks,
}

impl OwnedChild {
	async fn wait(&self) -> Result<ExitStatus> {
		let mut state = self.state.lock().await;
		if state.wait_failed {
			bail!("direct SSH original wait is uncertain; reconciliation required");
		}
		match state.child.wait().await {
			Ok(status) => {
				#[cfg(all(test, unix))]
				if self.hooks.unconfirmed_wait {
					state.wait_failed = true;
					bail!("injected unconfirmed original wait");
				}
				state.reaped = true;
				Ok(status)
			}
			Err(error) => {
				state.wait_failed = true;
				Err(error.into())
			}
		}
	}

	async fn stop_and_reap(&self) -> Result<()> {
		let mut state = self.state.lock().await;
		if state.reaped {
			return Ok(());
		}
		if state.wait_failed {
			bail!("direct SSH original wait failed; refusing an uncertain signal");
		}
		match state.child.try_wait() {
			Ok(Some(_)) => {
				state.reaped = true;
				return Ok(());
			}
			Ok(None) => {}
			Err(error) => {
				state.wait_failed = true;
				return Err(error.into());
			}
		}
		let deadline = *state
			.cleanup_deadline
			.get_or_insert_with(|| Instant::now() + REAP);
		if Instant::now() >= deadline {
			bail!("direct SSH original reap deadline exhausted; reconciliation required");
		}
		// This is the original unreaped Child, never a caller-selected PID.
		let signal_error = state.child.start_kill().err();
		#[cfg(all(test, unix))]
		if let Some(gate) = self.hooks.before_reap.lock().unwrap().take() {
			gate.block();
		}
		match timeout_at(deadline, state.child.wait()).await {
			Ok(Ok(_)) => {
				state.reaped = true;
				Ok(())
			}
			Ok(Err(error)) => {
				state.wait_failed = true;
				Err(error).context("direct SSH original reap failed; reconciliation required")
			}
			Err(error) => Err(error).with_context(|| {
				format!("direct SSH original reap incomplete; signal_error={signal_error:?}; reconciliation required")
			}),
		}
	}
}

struct Core {
	stop: CancellationToken,
	first_stop_cause: OnceLock<&'static str>,
	accepting: Mutex<bool>,
	children: Mutex<BTreeMap<u64, Arc<OwnedChild>>>,
	sequence: AtomicU64,
	#[cfg(all(test, unix))]
	hooks: tests::Hooks,
}

impl Core {
	fn stop_with_cause(&self, cause: &'static str) {
		// First recorded stop path, not a retrospective root-cause assertion.
		let _ = self.first_stop_cause.set(cause);
		self.stop.cancel();
	}

	#[cfg(all(test, unix))]
	fn freeze(&self) {
		self.freeze_with_cause("test_explicit_freeze");
	}

	fn freeze_with_cause(&self, cause: &'static str) {
		// Only a short submission-commit transition is serialized here. No
		// caller Drop waits for an OS spawn, pipe I/O or original-child cleanup.
		*self
			.accepting
			.lock()
			.unwrap_or_else(|poisoned| poisoned.into_inner()) = false;
		self.stop_with_cause(cause);
	}

	fn active(&self, deadline: Instant, cancel: &CancellationToken) -> Result<()> {
		if self.stop.is_cancelled() || cancel.is_cancelled() || Instant::now() >= deadline {
			bail!("direct SSH cancelled or original deadline expired; no automatic retry");
		}
		Ok(())
	}

	fn spawn(&self, request: &mut Request) -> Result<Arc<OwnedChild>> {
		// Acquire the only ownership registry before any child can exist. The
		// critical section has no await or fallible pipe/identity preparation.
		let mut children = self.children.lock().map_err(|_| {
			self.stop_with_cause("child_registry_poisoned");
			anyhow!("direct SSH child registry poisoned; no new child submitted")
		})?;
		let id = self.sequence.fetch_add(1, Ordering::Relaxed);
		if id == u64::MAX {
			self.stop_with_cause("child_sequence_exhausted");
			bail!("direct SSH child sequence exhausted");
		}
		#[cfg(all(test, unix))]
		let child_hooks = self.hooks.child.lock().unwrap().take().unwrap_or_default();
		{
			let accepting = self
				.accepting
				.lock()
				.map_err(|_| anyhow!("direct SSH submission gate poisoned"))?;
			if !*accepting {
				bail!("direct SSH admission frozen; no child submitted");
			}
			self.active(request.deadline, &request.cancel.token)?;
			// This CAS is the submission linearization point. Cancellation that
			// wins while queued prevents spawn; cancellation after commit belongs
			// to this original attempt and must await its owner cleanup.
			request.cancel.commit()?;
		}
		#[cfg(all(test, unix))]
		if let Some(gate) = self.hooks.after_commit.lock().unwrap().take() {
			gate.block();
		}
		#[cfg(target_os = "linux")]
		{
			let controller = unsafe { libc::getpid() };
			// Drop/deadline cleanup cannot run after controller SIGKILL. Bind only
			// this local transport child to its lifetime owner; remote durable jobs
			// retain their independent supervisors. After fork, use syscalls only:
			// no allocation, locks, environment lookup or Rust error construction.
			unsafe {
				request.command.pre_exec(move || {
					if libc::prctl(
						libc::PR_SET_PDEATHSIG,
						libc::SIGKILL as libc::c_ulong,
						0 as libc::c_ulong,
						0 as libc::c_ulong,
						0 as libc::c_ulong,
					) != 0 || libc::getppid() != controller
					{
						libc::_exit(127);
					}
					Ok(())
				});
			}
		}
		// This is the final synchronous entry, after all queues and preparation
		// and immediately before physical spawn. Never run it in the caller or
		// drop its guard on a caller timeout while this original child survives.
		let entry_guard = request.entry.take().map(|enter| enter()).transpose()?;
		let child = request
			.command
			.spawn()
			.with_context(|| format!("failed to start ssh for {}", request.target))?;
		#[cfg(all(test, unix))]
		{
			self.hooks.spawned.fetch_add(1, Ordering::AcqRel);
			self.hooks
				.last_spawned_pid
				.store(u64::from(child.id().unwrap_or(0)), Ordering::Release);
		}
		let owned = Arc::new(OwnedChild {
			id,
			state: AsyncMutex::new(ChildState {
				child,
				reaped: false,
				wait_failed: false,
				cleanup_deadline: None,
				_entry_guard: entry_guard,
			}),
			#[cfg(all(test, unix))]
			hooks: child_hooks,
		});
		children.insert(id, owned.clone());
		drop(children);
		#[cfg(all(test, unix))]
		assert!(
			!self
				.hooks
				.panic_after_registration
				.swap(false, Ordering::AcqRel),
			"injected owner unwind after registration"
		);
		Ok(owned)
	}

	async fn release(&self, owned: &Arc<OwnedChild>) -> Result<()> {
		if !owned.state.lock().await.reaped {
			self.stop_with_cause("unreaped_child_release");
			bail!("direct SSH child was not reaped; original custody retained");
		}
		let mut children = self.children.lock().unwrap_or_else(|poisoned| {
			self.stop_with_cause("child_registry_poisoned");
			poisoned.into_inner()
		});
		if children
			.get(&owned.id)
			.is_none_or(|value| !Arc::ptr_eq(value, owned))
		{
			self.stop_with_cause("child_registry_identity_mismatch");
			bail!("direct SSH original registry identity differs");
		}
		children.remove(&owned.id);
		Ok(())
	}

	async fn execute(&self, mut request: Request) {
		let result = self.capture(&mut request).await;
		let _ = request.reply.send(result);
	}

	async fn capture(&self, request: &mut Request) -> Result<Output> {
		let owned = self.spawn(request)?;
		// Borrow only transport fields across I/O. The owned one-shot callback
		// is Send but intentionally need not be Sync.
		let input = &request.input;
		let deadline = request.deadline;
		let cancel = request.cancel.clone();
		let outcome = async {
			let (stdin, stdout, stderr) = {
				let mut state = owned.state.lock().await;
				(state.child.stdin.take(), state.child.stdout.take(), state.child.stderr.take())
			};
			let mut stdin = stdin.context("missing SSH stdin")?;
			let stdout = stdout.context("missing SSH stdout")?;
			let stderr = stderr.context("missing SSH stderr")?;
			let io = async {
				let input = async {
					stdin.write_all(input).await?;
					stdin.shutdown().await?;
					drop(stdin);
					Ok::<(), anyhow::Error>(())
				};
				let (_, stdout, stderr, status) = tokio::try_join!(
					input, super::read_bounded(stdout), super::read_bounded(stderr), owned.wait()
				)?;
				Ok::<_, anyhow::Error>(Output { status, stdout, stderr })
			};
			let output = tokio::select! {
				biased;
				_ = cancel.token.cancelled() => Err(anyhow!("direct SSH caller cancelled; no automatic retry")),
				_ = self.stop.cancelled() => Err(anyhow!("direct SSH stopped; no automatic retry")),
				value = timeout_at(deadline, io) => value.context("direct SSH original deadline expired; no automatic retry")?,
			}?;
			self.active(deadline, &cancel.token)?;
			Ok::<_, anyhow::Error>(output)
		}.await;
		// Every pipe future/borrow is gone before cleanup, including early errors.
		if outcome.is_err() {
			if let Err(error) = owned.stop_and_reap().await {
				self.stop_with_cause("original_cleanup_failed");
				return Err(error);
			}
		}
		self.release(&owned).await?;
		drop(owned);
		// Drop the last original child owner before the reply is published.
		outcome
	}

	async fn run(
		self: &Arc<Self>,
		mut receiver: mpsc::UnboundedReceiver<Request>,
		tasks: &mut JoinSet<()>,
	) -> Result<()> {
		let outcome = loop {
			tokio::select! {
				biased;
				_ = self.stop.cancelled() => break Ok(()),
				result = tasks.join_next(), if !tasks.is_empty() => {
					if let Some(Err(error)) = result {
						self.stop_with_cause("request_task_panicked");
						break Err(error).context("direct SSH owner work panicked");
					}
				}
				request = receiver.recv() => match request {
					Some(request) => {
						let core = self.clone();
						tasks.spawn(async move { core.execute(request).await; });
					}
					None => break Ok(()),
				},
			}
		};
		// A sender may reserve its slot before close and publish after the
		// receiver's synchronous Drop has already drained the visible queue.
		// Retaining the process-wide sender would then retain that request's
		// reply and entry forever. Close admission and await every reserved
		// message before retiring the receiver; none is submitted to a child.
		receiver.close();
		while receiver.recv().await.is_some() {}
		outcome
	}

	async fn drain(&self) -> Result<()> {
		self.stop_with_cause("drain_started");
		let children: Vec<_> = self
			.children
			.lock()
			.unwrap_or_else(|poisoned| poisoned.into_inner())
			.values()
			.cloned()
			.collect();
		let mut errors = Vec::new();
		for owned in children {
			if let Err(error) = owned.stop_and_reap().await {
				errors.push(format!("{error:#}"));
				continue;
			}
			if let Err(error) = self.release(&owned).await {
				errors.push(format!("{error:#}"));
			}
		}
		if !errors.is_empty()
			|| !self
				.children
				.lock()
				.unwrap_or_else(|poisoned| poisoned.into_inner())
				.is_empty()
		{
			bail!("direct SSH cleanup incomplete; original custody retained: {errors:?}");
		}
		Ok(())
	}
}

struct Proxy {
	sender: mpsc::UnboundedSender<Request>,
	// The process-wide proxy retains quarantined original children
	// even if its owner thread exits with an error. No replacement owner is made.
	core: Arc<Core>,
	join: Arc<JoinReceipt>,
}

struct JoinState {
	thread: Option<std::thread::JoinHandle<Result<()>>>,
	started: bool,
	finished: Option<std::result::Result<(), String>>,
}

struct JoinReceipt {
	state: Mutex<JoinState>,
	done: Notify,
}

impl Proxy {
	fn start() -> Result<Arc<Self>> {
		let (sender, receiver) = mpsc::unbounded_channel();
		let core = Arc::new(Core {
			stop: CancellationToken::new(),
			first_stop_cause: OnceLock::new(),
			accepting: Mutex::new(true),
			children: Mutex::new(BTreeMap::new()),
			sequence: AtomicU64::new(1),
			#[cfg(all(test, unix))]
			hooks: tests::Hooks::default(),
		});
		let proxy = Arc::new(Self {
			sender,
			core: core.clone(),
			join: Arc::new(JoinReceipt {
				state: Mutex::new(JoinState {
					thread: None,
					started: false,
					finished: None,
				}),
				done: Notify::new(),
			}),
		});
		let thread = std::thread::Builder::new()
			.name("hepta-direct-ssh".into())
			.spawn(move || {
				let _stop_on_exit = StopOnDrop(core.clone());
				let runtime = tokio::runtime::Builder::new_current_thread()
					.enable_all()
					.build()?;
				// Both the child registry and task set live outside the fallible actor
				// future. A failed request cannot retire this runtime before cleanup.
				let mut tasks = JoinSet::new();
				let outcome = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
					runtime.block_on(core.run(receiver, &mut tasks))
				}));
				let cause = match &outcome {
					Err(_) => "actor_loop_panicked",
					Ok(Err(_)) => "actor_loop_error",
					Ok(Ok(())) => "actor_loop_exited",
				};
				core.freeze_with_cause(cause);
				let cleanup = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
					runtime.block_on(async {
						let mut failed = false;
						while let Some(result) = tasks.join_next().await {
							failed |= result.is_err();
						}
						core.drain().await?;
						if failed {
							bail!("direct SSH request panicked during shutdown");
						}
						Ok(())
					})
				}));
				cleanup.map_err(|_| {
					anyhow!("direct SSH cleanup panicked; original custody retained")
				})??;
				outcome.map_err(|_| anyhow!("direct SSH actor panicked"))?
			})?;
		proxy
			.join
			.state
			.lock()
			.map_err(|_| anyhow!("direct SSH thread registration failed"))?
			.thread = Some(thread);
		Ok(proxy)
	}

	async fn capture(
		&self,
		target: &str,
		command: Command,
		input: &[u8],
		deadline: Instant,
	) -> Result<Output> {
		self.capture_owned(target, command, input, deadline, None)
			.await
	}

	async fn capture_with_entry<F, G>(
		&self,
		target: &str,
		command: Command,
		input: &[u8],
		deadline: Instant,
		enter: F,
	) -> Result<Output>
	where
		F: FnOnce() -> Result<G> + Send + 'static,
		G: Send + 'static,
	{
		// Boxing transfers ownership only; entry is deferred to Core::spawn.
		let entry: Entry = Box::new(move || enter().map(|guard| Box::new(guard) as Box<dyn Send>));
		self.capture_owned(target, command, input, deadline, Some(entry))
			.await
	}

	async fn capture_owned(
		&self,
		target: &str,
		command: Command,
		input: &[u8],
		deadline: Instant,
		entry: Option<Entry>,
	) -> Result<Output> {
		let cancel = Cancellation::new();
		let _cancel_on_drop = CancelOnDrop(cancel.clone());
		self.core.active(deadline, &cancel.token)?;
		let (reply, receive) = oneshot::channel();
		let request = Request {
			target: target.to_owned(),
			command,
			input: input.to_vec(),
			deadline,
			cancel: cancel.clone(),
			reply,
			entry,
		};
		self.core.active(deadline, &cancel.token)?;
		self.sender
			.send(request)
			.map_err(|_| anyhow!("direct SSH owner unavailable; no child submitted"))?;
		let output = timeout_at(deadline, receive)
			.await
			.context("direct SSH original deadline expired; no automatic retry")?
			.context("direct SSH owner failed; outcome unconfirmed; no automatic retry")??;
		self.core.active(deadline, &cancel.token)?;
		Ok(output)
	}

	async fn shutdown(&self) -> Result<()> {
		self.core.freeze_with_cause("shutdown_requested");
		let runtime = tokio::runtime::Handle::try_current()
			.context("direct SSH shutdown requires its joining runtime")?;
		let thread = {
			let mut state = self
				.join
				.state
				.lock()
				.map_err(|_| anyhow!("direct SSH shutdown ownership unavailable"))?;
			let thread = state.thread.take();
			if thread.is_some() {
				state.started = true;
			}
			thread
		};
		if let Some(thread) = thread {
			// This worker only joins the dedicated owner. Admission and original
			// child I/O/reaping never consume a blocking-pool waiter.
			let receipt = self.join.clone();
			runtime.spawn_blocking(move || {
				let result = thread
					.join()
					.map_err(|_| "direct SSH owner thread panicked".to_owned())
					.and_then(|value| value.map_err(|error| format!("{error:#}")));
				// Persist inside the original join worker, even when its caller's
				// shutdown future was cancelled or another guard is also joining.
				receipt
					.state
					.lock()
					.unwrap_or_else(|poisoned| poisoned.into_inner())
					.finished = Some(result);
				receipt.done.notify_waiters();
			});
		}
		loop {
			let notified = self.join.done.notified();
			tokio::pin!(notified);
			notified.as_mut().enable();
			let finished = {
				let state = self
					.join
					.state
					.lock()
					.map_err(|_| anyhow!("direct SSH join receipt unavailable"))?;
				if !state.started {
					bail!("direct SSH original join ownership missing");
				}
				state.finished.clone()
			};
			if let Some(result) = finished {
				return result
					.map_err(|error| anyhow!("direct SSH original shutdown failed: {error}"));
			}
			notified.await;
		}
	}
}

fn shared() -> Result<Arc<Proxy>> {
	if FROZEN.load(Ordering::Acquire) {
		bail!("direct SSH admission frozen");
	}
	let proxy = DIRECT
		.get_or_init(|| Proxy::start().map_err(|error| format!("{error:#}")))
		.as_ref()
		.map_err(|error| anyhow!("direct SSH owner startup failed: {error}"))?
		.clone();
	if FROZEN.load(Ordering::Acquire) || proxy.core.stop.is_cancelled() {
		proxy.core.freeze_with_cause("stopped_owner_observed");
		bail!("direct SSH owner stopped; no automatic replacement");
	}
	Ok(proxy)
}

pub struct Guard(Arc<Proxy>);
impl Drop for Guard {
	fn drop(&mut self) {
		freeze_with_cause("transport_guard_dropped");
		self.0.core.freeze_with_cause("transport_guard_dropped");
	}
}
impl Guard {
	pub async fn shutdown(self) -> Result<()> {
		freeze_with_cause("transport_guard_shutdown");
		self.0.shutdown().await
	}
}

pub(super) fn start() -> Result<Guard> {
	Ok(Guard(shared()?))
}

pub(super) fn freeze() {
	freeze_with_cause("controller_freeze_requested");
}

fn freeze_with_cause(cause: &'static str) {
	let _ = FIRST_ADMISSION_FREEZE.set(cause);
	FROZEN.store(true, Ordering::Release);
	if let Some(Ok(proxy)) = DIRECT.get() {
		proxy.core.freeze_with_cause(cause);
	}
}

pub(super) fn status() -> Result<String> {
	observation::status()
}

#[path = "ssh_direct_observation.rs"]
mod observation;

pub(super) async fn capture(
	target: &str,
	command: Command,
	input: &[u8],
	deadline: Instant,
) -> Result<Output> {
	shared()?.capture(target, command, input, deadline).await
}

pub(super) async fn capture_with_entry<F, G>(
	target: &str,
	command: Command,
	input: &[u8],
	deadline: Instant,
	enter: F,
) -> Result<Output>
where
	F: FnOnce() -> Result<G> + Send + 'static,
	G: Send + 'static,
{
	shared()?
		.capture_with_entry(target, command, input, deadline, enter)
		.await
}

#[cfg(all(test, unix))]
#[path = "ssh_direct_tests.rs"]
mod tests;
