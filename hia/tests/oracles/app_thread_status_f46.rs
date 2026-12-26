// Original f46 pure behavior extracted from thread_status.rs.
// The tests replace only the watch sink; the original state methods and closures
// determine transition facts, notifications, projection and resolve behavior.
use std::collections::HashMap;
use std::io::{self, Read, Write};

#[derive(Clone, Debug, PartialEq)]
enum ThreadActiveFlag { WaitingOnApproval, WaitingOnUserInput }
#[derive(Clone, Debug, PartialEq)]
enum ThreadStatus {
    NotLoaded,
    Idle,
    SystemError,
    Active { active_flags: Vec<ThreadActiveFlag> },
}
struct ThreadStatusChangedNotification { thread_id: String, status: ThreadStatus }
#[derive(Default)]
struct ThreadWatchState { runtime_by_thread_id: HashMap<String, RuntimeFacts> }

#[derive(Clone, Default)]
struct RuntimeFacts {
    is_loaded: bool,
    running: bool,
    pending_permission_requests: u32,
    pending_user_input_requests: u32,
    has_system_error: bool,
}

#[derive(Clone, Copy)]
enum ThreadWatchActiveGuardType {
    Permission,
    UserInput,
}

fn loaded_thread_status(runtime: &RuntimeFacts) -> ThreadStatus {
    if !runtime.is_loaded {
        return ThreadStatus::NotLoaded;
    }

    let mut active_flags = Vec::new();
    if runtime.pending_permission_requests > 0 {
        active_flags.push(ThreadActiveFlag::WaitingOnApproval);
    }
    if runtime.pending_user_input_requests > 0 {
        active_flags.push(ThreadActiveFlag::WaitingOnUserInput);
    }

    if runtime.running || !active_flags.is_empty() {
        return ThreadStatus::Active { active_flags };
    }

    if runtime.has_system_error {
        return ThreadStatus::SystemError;
    }

    ThreadStatus::Idle
}

pub(crate) fn resolve_thread_status(
    status: ThreadStatus,
    has_in_progress_turn: bool,
) -> ThreadStatus {
    // Running-turn events can arrive before the watch runtime state is observed by
    // the listener loop. In that window we prefer to reflect a real active turn as
    // `Active` instead of `Idle`/`NotLoaded`.
    if has_in_progress_turn && matches!(status, ThreadStatus::Idle | ThreadStatus::NotLoaded) {
        return ThreadStatus::Active {
            active_flags: Vec::new(),
        };
    }

    status
}

impl ThreadWatchState {
    fn upsert_thread(
        &mut self,
        thread_id: String,
        emit_notification: bool,
    ) -> Option<ThreadStatusChangedNotification> {
        let previous_status = self.status_for(&thread_id);
        let runtime = self
            .runtime_by_thread_id
            .entry(thread_id.clone())
            .or_default();
        runtime.is_loaded = true;
        self.update_status_watcher_for_thread(&thread_id);
        if emit_notification {
            self.status_changed_notification(thread_id, previous_status)
        } else {
            None
        }
    }

    fn remove_thread(&mut self, thread_id: &str) -> Option<ThreadStatusChangedNotification> {
        let previous_status = self.status_for(thread_id);
        self.runtime_by_thread_id.remove(thread_id);
        self.update_status_watcher(thread_id, &ThreadStatus::NotLoaded);
        if previous_status.is_some() && previous_status != Some(ThreadStatus::NotLoaded) {
            Some(ThreadStatusChangedNotification {
                thread_id: thread_id.to_string(),
                status: ThreadStatus::NotLoaded,
            })
        } else {
            None
        }
    }

    fn update_runtime<F>(
        &mut self,
        thread_id: &str,
        mutate: F,
    ) -> Option<ThreadStatusChangedNotification>
    where
        F: FnOnce(&mut RuntimeFacts),
    {
        let previous_status = self.status_for(thread_id);
        let runtime = self
            .runtime_by_thread_id
            .entry(thread_id.to_string())
            .or_default();
        runtime.is_loaded = true;
        mutate(runtime);
        self.update_status_watcher_for_thread(thread_id);
        self.status_changed_notification(thread_id.to_string(), previous_status)
    }

    fn status_for(&self, thread_id: &str) -> Option<ThreadStatus> {
        self.runtime_by_thread_id
            .get(thread_id)
            .map(loaded_thread_status)
    }

    fn loaded_status_for_thread(&self, thread_id: &str) -> ThreadStatus {
        self.status_for(thread_id)
            .unwrap_or(ThreadStatus::NotLoaded)
    }

    fn status_changed_notification(
        &self,
        thread_id: String,
        previous_status: Option<ThreadStatus>,
    ) -> Option<ThreadStatusChangedNotification> {
        let status = self.status_for(&thread_id)?;

        if previous_status.as_ref() == Some(&status) {
            return None;
        }

        Some(ThreadStatusChangedNotification { thread_id, status })
    }
    fn update_status_watcher_for_thread(&mut self, _thread_id: &str) {}
    fn update_status_watcher(&mut self, _thread_id: &str, _status: &ThreadStatus) {}
}

struct OriginalOwner;
impl OriginalOwner {
    fn pending_counter(
        runtime: &mut RuntimeFacts,
        guard_type: ThreadWatchActiveGuardType,
    ) -> &mut u32 {
        match guard_type {
            ThreadWatchActiveGuardType::Permission => &mut runtime.pending_permission_requests,
            ThreadWatchActiveGuardType::UserInput => &mut runtime.pending_user_input_requests,
        }
    }
    fn apply(state: &mut ThreadWatchState, operation: u64) -> Option<ThreadStatusChangedNotification> {
        match operation {
            1 => state.upsert_thread("thread".to_string(), true),
            2 => state.upsert_thread("thread".to_string(), false),
            3 => state.remove_thread("thread"),
            4 => state.update_runtime("thread", |runtime| {
            runtime.is_loaded = true;
            runtime.running = true;
            runtime.has_system_error = false;
        }),
            5 | 6 => state.update_runtime("thread", |runtime| {
            runtime.running = false;
            runtime.pending_permission_requests = 0;
            runtime.pending_user_input_requests = 0;
        }),
            7 => state.update_runtime("thread", |runtime| {
            runtime.running = false;
            runtime.pending_permission_requests = 0;
            runtime.pending_user_input_requests = 0;
            runtime.is_loaded = false;
        }),
            8 => state.update_runtime("thread", |runtime| {
            runtime.running = false;
            runtime.pending_permission_requests = 0;
            runtime.pending_user_input_requests = 0;
            runtime.has_system_error = true;
        }),
            9 | 11 => {
                let guard_type = if operation == 9 {
                    ThreadWatchActiveGuardType::Permission
                } else {
                    ThreadWatchActiveGuardType::UserInput
                };
                state.update_runtime("thread", |runtime| {
            runtime.is_loaded = true;
            let counter = Self::pending_counter(runtime, guard_type);
            *counter = counter.saturating_add(1);
        })
            }
            10 | 12 => {
                let guard_type = if operation == 10 {
                    ThreadWatchActiveGuardType::Permission
                } else {
                    ThreadWatchActiveGuardType::UserInput
                };
                state.update_runtime("thread", |runtime| {
            let counter = Self::pending_counter(runtime, guard_type);
            *counter = counter.saturating_sub(1);
        })
            }
            _ => panic!("operation outside source oracle"),
        }
    }
}


fn tag(status: &ThreadStatus) -> u64 {
    match status {
        ThreadStatus::NotLoaded => 0,
        ThreadStatus::Idle => 1,
        ThreadStatus::SystemError => 2,
        ThreadStatus::Active { .. } => 3,
    }
}
fn mask(status: &ThreadStatus) -> u64 {
    match status {
        ThreadStatus::Active { active_flags } => active_flags.iter().fold(0, |bits, flag| {
            bits | match flag {
                ThreadActiveFlag::WaitingOnApproval => 1,
                ThreadActiveFlag::WaitingOnUserInput => 2,
            }
        }),
        ThreadStatus::NotLoaded | ThreadStatus::Idle | ThreadStatus::SystemError => 0,
    }
}
fn evaluate(words: [u64; 8]) -> [u64; 10] {
    let [_, operation, bits, permission, user_input, status_tag, in_progress, _] = words;
    if operation == 13 {
        let status = match status_tag {
            0 => ThreadStatus::NotLoaded,
            1 => ThreadStatus::Idle,
            2 => ThreadStatus::SystemError,
            3 => ThreadStatus::Active { active_flags: Vec::new() },
            _ => panic!("status outside source oracle"),
        };
        let after = resolve_thread_status(status.clone(), in_progress != 0);
        return [1, operation, 0, 0, 0, tag(&after), 0, 0, u64::from(after != status), 0];
    }
    let mut state = ThreadWatchState::default();
    if bits & 1 != 0 {
        state.runtime_by_thread_id.insert("thread".to_string(), RuntimeFacts {
            is_loaded: bits & 2 != 0,
            running: bits & 4 != 0,
            has_system_error: bits & 8 != 0,
            pending_permission_requests: u32::try_from(permission).expect("valid source counter"),
            pending_user_input_requests: u32::try_from(user_input).expect("valid source counter"),
        });
    }
    let notification = if operation == 0 { None } else { OriginalOwner::apply(&mut state, operation) };
    let status = state.loaded_status_for_thread("thread");
    if let Some(notification) = &notification {
        assert_eq!(notification.thread_id, "thread");
        assert_eq!(notification.status, status);
    }
    let (next_bits, next_permission, next_input) = match state.runtime_by_thread_id.get("thread") {
        None => (0, 0, 0),
        Some(runtime) => (
            1 | (u64::from(runtime.is_loaded) << 1) | (u64::from(runtime.running) << 2)
                | (u64::from(runtime.has_system_error) << 3),
            u64::from(runtime.pending_permission_requests),
            u64::from(runtime.pending_user_input_requests),
        ),
    };
    [1, operation, next_bits, next_permission, next_input, tag(&status), mask(&status),
     u64::from(notification.is_some()), 0, 0]
}
fn main() -> io::Result<()> {
    let mut bytes = Vec::new();
    io::stdin().read_to_end(&mut bytes)?;
    assert_eq!(bytes.len() % 64, 0);
    let mut output = io::BufWriter::new(io::stdout().lock());
    for request in bytes.chunks_exact(64) {
        let mut words = [0_u64; 8];
        for (word, chunk) in words.iter_mut().zip(request.chunks_exact(8)) {
            *word = u64::from_le_bytes(chunk.try_into().expect("complete source word"));
        }
        for word in evaluate(words) {
            output.write_all(&word.to_le_bytes())?;
        }
    }
    output.flush()
}
