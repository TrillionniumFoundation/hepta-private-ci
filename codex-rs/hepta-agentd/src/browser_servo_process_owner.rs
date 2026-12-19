//! Own the exact Browser service child through failed setup and transport drop.
//!
//! The registry is resource custody, not an effect receipt. A failed wait never
//! establishes exit. Slots are reserved before process creation and unknown
//! children are never evicted to admit another service.

use std::fmt;
use std::io;
use std::io::BufReader;
use std::process::Child;
use std::process::ChildStdout;
use std::process::Command;
use std::sync::Arc;
use std::sync::Condvar;
use std::sync::Mutex;
use std::sync::OnceLock;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::sync::mpsc;
use std::thread;
use std::time::Duration;
use std::time::Instant;

use super::BrowserServoError;
use super::ChildBrowserTransport;
use super::read_child_frame;

// New, explicit Rust service-owner admission limit. It is independent of the
// Node worker/profile limit and does not change any effect or channel budget.
const MAX_RETAINED_SERVICES: usize = 64;
const REAP_INTERVAL: Duration = Duration::from_millis(10);

type State = Arc<Mutex<ProcessState>>;
static REGISTRY: OnceLock<Result<Arc<Registry>, String>> = OnceLock::new();

struct Registry {
    slots: Mutex<Vec<Option<State>>>,
    changed: Condvar,
    admission_closed: AtomicBool,
}

struct ProcessState {
    child: Option<Child>,
    reader: Option<thread::JoinHandle<()>>,
    preparing: bool,
    shutdown_started: Option<Instant>,
    grace: Duration,
    exit_observed: bool,
    wait_failure: Option<String>,
    cleanup_deadline_elapsed: bool,
    reader_panicked: bool,
    #[cfg(test)]
    inject_wait_error: bool,
    #[cfg(test)]
    wait_calls: usize,
}

pub(super) struct BrowserProcessOwner {
    registry: Arc<Registry>,
    state: State,
    process_id: Option<u32>,
}

impl fmt::Debug for BrowserProcessOwner {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        let mut record = f.debug_struct("BrowserProcessOwner");
        record.field("pid", &self.process_id);
        match self.state.lock() {
            Ok(state) => {
                record
                    .field("exit_observed", &state.exit_observed)
                    .field("wait_failure", &state.wait_failure)
                    .field("cleanup_deadline_elapsed", &state.cleanup_deadline_elapsed)
                    .field("reader_panicked", &state.reader_panicked);
            }
            Err(_) => {
                record.field("state_poisoned", &true);
            }
        }
        record.finish_non_exhaustive()
    }
}

impl Registry {
    fn new(capacity: usize) -> Self {
        Self {
            slots: Mutex::new((0..capacity).map(|_| None).collect()),
            changed: Condvar::new(),
            admission_closed: AtomicBool::new(false),
        }
    }

    fn reserve(
        self: &Arc<Self>,
        grace: Duration,
    ) -> Result<BrowserProcessOwner, BrowserServoError> {
        let mut slots = self.slots.lock().map_err(|_| {
            BrowserServoError::Unavailable("Browser retained-owner registry is poisoned".into())
        })?;
        // The process-exit fence and reservation share this exact mutex. A
        // previously admitted setup stays visible until it fails without a
        // child or its original child and reader have actually settled.
        if self.admission_closed.load(Ordering::Acquire) {
            return Err(BrowserServoError::Unavailable(
                "Browser service admission is closed for process shutdown".into(),
            ));
        }
        let slot = slots
            .iter_mut()
            .find(|slot| slot.is_none())
            .ok_or_else(|| {
                BrowserServoError::Unavailable("Browser retained-service capacity exhausted".into())
            })?;
        let state = Arc::new(Mutex::new(ProcessState {
            child: None,
            reader: None,
            preparing: true,
            shutdown_started: None,
            grace,
            exit_observed: false,
            wait_failure: None,
            cleanup_deadline_elapsed: false,
            reader_panicked: false,
            #[cfg(test)]
            inject_wait_error: false,
            #[cfg(test)]
            wait_calls: 0,
        }));
        *slot = Some(Arc::clone(&state));
        Ok(BrowserProcessOwner {
            registry: Arc::clone(self),
            state,
            process_id: None,
        })
    }

    fn finish_process_shutdown(&self) {
        loop {
            let Ok(slots) = self.slots.lock() else {
                // Poison cannot establish completion. The static registry
                // retains its actual Child/reader, without another wait/signal.
                loop {
                    thread::park();
                }
            };
            self.admission_closed.store(true, Ordering::Release);
            if slots.iter().all(Option::is_none) {
                return;
            }
            // The reaper alone removes settled slots. Waiting here is an
            // explicit process-exit boundary, not transport Drop or an RPC
            // timeout. Unknown custody can retain the process indefinitely.
            if self.changed.wait_timeout(slots, REAP_INTERVAL).is_err() {
                loop {
                    thread::park();
                }
            }
        }
    }

    fn poll(slots: &mut [Option<State>], now: Instant) -> bool {
        let mut pending = false;
        for slot in slots {
            let Some(owner) = slot.as_ref() else {
                continue;
            };
            let (complete, needs_poll) = match owner.lock() {
                Ok(mut state) => state.poll(now),
                // Preserve the original owner on poison. Nothing is moved out
                // of this slot, and no signal or wait is attempted through it.
                Err(_) => (false, false),
            };
            pending |= needs_poll;
            if complete {
                *slot = None;
            }
        }
        pending
    }

    fn run(self: Arc<Self>) {
        loop {
            let Ok(mut slots) = self.slots.lock() else {
                // The static registry still owns every slot. Poison closes
                // new admission without dropping an unobserved child.
                return;
            };
            let pending = Self::poll(&mut slots, Instant::now());
            if pending {
                if self.changed.wait_timeout(slots, REAP_INTERVAL).is_err() {
                    return;
                }
            } else if self.changed.wait(slots).is_err() {
                return;
            }
        }
    }

    fn wake(&self) {
        // The waiter tests state while holding this mutex. Taking it after
        // releasing the per-owner lock prevents a lost notification between
        // that test and Condvar::wait, without reversing the lock order.
        if let Ok(_slots) = self.slots.lock() {
            // One-shot scopes also observe this Condvar. Wake the reaper as
            // well as those observers instead of consuming its only signal.
            self.changed.notify_all();
        }
    }
}

impl ProcessState {
    fn poll(&mut self, now: Instant) -> (bool, bool) {
        let Some(started) = self.shutdown_started else {
            return (false, false);
        };
        if self.preparing {
            return (false, false);
        }
        if let Some(child) = &mut self.child {
            if !self.exit_observed && self.wait_failure.is_none() {
                #[cfg(test)]
                {
                    self.wait_calls += 1;
                }
                let observed = {
                    #[cfg(test)]
                    if self.inject_wait_error {
                        self.inject_wait_error = false;
                        self.wait_failure = Some("injected wait observation failure".into());
                        return (false, false);
                    }
                    child.try_wait()
                };
                match observed {
                    Ok(Some(_status)) => self.exit_observed = true,
                    Ok(None) => {}
                    Err(error) => self.wait_failure = Some(error.to_string()),
                }
            }
            // This service can itself retain an unsettled worker and profile.
            // Deadline expiry cannot authorize killing that custodian. Keep
            // the original Child, and let EOF drive its existing cleanup path.
            // A failed wait also forbids further polling of this Child.
            if !self.exit_observed && now.saturating_duration_since(started) >= self.grace {
                self.cleanup_deadline_elapsed = true;
            }
        }
        if self
            .reader
            .as_ref()
            .is_some_and(thread::JoinHandle::is_finished)
        {
            if let Some(reader) = self.reader.take() {
                self.reader_panicked = reader.join().is_err();
            }
        }
        let process_settled = self.child.is_none() || self.exit_observed;
        let complete = process_settled && self.reader.is_none();
        let pending = !complete && self.wait_failure.is_none();
        (complete, pending)
    }
}

impl BrowserProcessOwner {
    pub(super) fn begin_shutdown(&self) {
        if let Ok(mut state) = self.state.lock() {
            state.preparing = false;
            state.shutdown_started.get_or_insert_with(Instant::now);
        }
        self.registry.wake();
    }
}

impl Drop for BrowserProcessOwner {
    fn drop(&mut self) {
        // Also covers every fallible setup return after the slot reservation.
        // Setup locals (including stdin/stdout) are declared after this guard
        // and are dropped before it on those paths.
        self.begin_shutdown();
    }
}

#[derive(Default)]
struct ReaderSetup {
    #[cfg(test)]
    before_send: Option<mpsc::Sender<()>>,
    #[cfg(test)]
    fail_spawn: bool,
}

fn spawn_reader(
    stdout: ChildStdout,
    sender: mpsc::SyncSender<Result<Vec<u8>, BrowserServoError>>,
    setup: ReaderSetup,
) -> io::Result<thread::JoinHandle<()>> {
    #[cfg(test)]
    let fail_spawn = setup.fail_spawn;
    #[cfg(not(test))]
    let _ = setup;
    let read = move || {
        let mut stdout = BufReader::new(stdout);
        loop {
            let result = read_child_frame(&mut stdout);
            let terminal = result.is_err();
            #[cfg(test)]
            if let Some(probe) = &setup.before_send {
                let _ = probe.send(());
            }
            if sender.send(result).is_err() || terminal {
                break;
            }
        }
    };
    #[cfg(test)]
    if fail_spawn {
        // Deterministic setup-error coverage; no claim of an OS thread error.
        drop(read);
        return Err(io::Error::other("injected Browser reader spawn failure"));
    }
    thread::Builder::new()
        .name("hepta-browser-private-reader".to_string())
        .spawn(read)
}

fn spawn_in_registry(
    command: &mut Command,
    grace: Duration,
    registry: Arc<Registry>,
    reader_setup: ReaderSetup,
) -> Result<ChildBrowserTransport, BrowserServoError> {
    let owner = registry.reserve(grace)?;
    spawn_reserved(command, owner, reader_setup)
}

fn spawn_reserved(
    command: &mut Command,
    mut owner: BrowserProcessOwner,
    reader_setup: ReaderSetup,
) -> Result<ChildBrowserTransport, BrowserServoError> {
    let child = command.spawn().map_err(|error| {
        BrowserServoError::Unavailable(format!("failed to spawn Browser service: {error}"))
    })?;
    owner.process_id = Some(child.id());
    // Store the real Child before any pipe extraction or reader setup can fail.
    let (stdin, stdout) = {
        let mut state = match owner.state.lock() {
            Ok(state) => state,
            Err(poison) => {
                let mut state = poison.into_inner();
                state.child = Some(child);
                return Err(BrowserServoError::Unavailable(
                    "Browser owner was poisoned during process creation".into(),
                ));
            }
        };
        state.child = Some(child);
        let child = state.child.as_mut().ok_or_else(|| {
            BrowserServoError::Unavailable("Browser child ownership was not installed".into())
        })?;
        let stdin = child.stdin.take();
        let stdout = child.stdout.take();
        let stdin = stdin.ok_or_else(|| {
            BrowserServoError::Unavailable("Browser child stdin was not piped".into())
        })?;
        let stdout = stdout.ok_or_else(|| {
            BrowserServoError::Unavailable("Browser child stdout was not piped".into())
        })?;
        (stdin, stdout)
    };
    let (sender, frames) = mpsc::sync_channel(1);
    let reader = spawn_reader(stdout, sender, reader_setup).map_err(|error| {
        BrowserServoError::Unavailable(format!(
            "failed to start Browser private-channel reader: {error}"
        ))
    })?;
    {
        let mut state = match owner.state.lock() {
            Ok(state) => state,
            Err(poison) => {
                // Even poison must not detach the only retained join handle.
                let mut state = poison.into_inner();
                state.reader = Some(reader);
                return Err(BrowserServoError::Unavailable(
                    "Browser owner was poisoned during reader registration".into(),
                ));
            }
        };
        state.reader = Some(reader);
        state.preparing = false;
    }
    Ok(ChildBrowserTransport {
        owner,
        stdin: Some(stdin),
        frames: Some(frames),
    })
}

pub(super) fn spawn(
    command: &mut Command,
    grace: Duration,
) -> Result<ChildBrowserTransport, BrowserServoError> {
    spawn_in_registry(command, grace, registry()?, ReaderSetup::default())
}

pub(super) fn finish_process_shutdown() {
    // Initialize even when there was no child so a concurrent later spawn
    // cannot race the exit fence through an uninitialized OnceLock. Reaper
    // initialization failure precedes all process creation and needs no wait.
    if let Ok(registry) = registry() {
        registry.finish_process_shutdown();
    }
}

fn registry() -> Result<Arc<Registry>, BrowserServoError> {
    let registry = REGISTRY.get_or_init(|| {
        let registry = Arc::new(Registry::new(MAX_RETAINED_SERVICES));
        let worker = Arc::clone(&registry);
        let reaper = thread::Builder::new()
            .name("hepta-browser-owner-reaper".to_string())
            .spawn(move || worker.run())
            .map_err(|error| format!("failed to start Browser owner reaper: {error}"))?;
        // The static registry and its loop retain every occupied slot. This
        // handle does not own or prematurely destroy any service Child.
        drop(reaper);
        Ok(registry)
    });
    registry
        .as_ref()
        .map(Arc::clone)
        .map_err(|message| BrowserServoError::Unavailable(message.clone()))
}

#[cfg(all(test, unix))]
#[path = "browser_servo_process_owner_tests.rs"]
mod tests;
