use codex_app_server_protocol::ThreadStatus;

#[cfg(feature = "hia-native")]
#[path = "thread_status_native.rs"]
mod native;
#[cfg(any(not(feature = "hia-native"), test))]
#[path = "thread_status_oracle.rs"]
mod oracle;

#[derive(Clone, Debug, Default, PartialEq, Eq)]
pub(super) struct RuntimeFacts {
    pub(super) is_loaded: bool,
    pub(super) running: bool,
    pub(super) pending_permission_requests: u32,
    pub(super) pending_user_input_requests: u32,
    pub(super) has_system_error: bool,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(u64)]
pub(super) enum Event {
    Upsert = 1,
    SilentUpsert = 2,
    Remove = 3,
    TurnStarted = 4,
    TurnCompleted = 5,
    TurnInterrupted = 6,
    ThreadShutdown = 7,
    SystemError = 8,
    PermissionRequested = 9,
    PermissionReleased = 10,
    UserInputRequested = 11,
    UserInputReleased = 12,
}

#[derive(Debug, PartialEq)]
pub(super) struct Transition {
    pub(super) runtime: Option<RuntimeFacts>,
    pub(super) status: ThreadStatus,
    pub(super) emit_notification: bool,
}

/// Computes a complete transition before the Rust owner changes its map.
pub(super) fn transition(runtime: Option<&RuntimeFacts>, event: Event) -> Transition {
    #[cfg(feature = "hia-native")]
    {
        native::transition(runtime, event)
            .expect("HIA thread-status transition violated its admitted ABI")
    }
    #[cfg(not(feature = "hia-native"))]
    {
        oracle::transition(runtime, event)
    }
}

pub(super) fn project(runtime: &RuntimeFacts) -> ThreadStatus {
    #[cfg(feature = "hia-native")]
    {
        native::project(runtime).expect("HIA thread-status projection violated its admitted ABI")
    }
    #[cfg(not(feature = "hia-native"))]
    {
        oracle::loaded_thread_status(runtime)
    }
}

pub(super) fn resolve(status: ThreadStatus, has_in_progress_turn: bool) -> ThreadStatus {
    #[cfg(feature = "hia-native")]
    {
        if native::should_promote(&status, has_in_progress_turn)
            .expect("HIA thread-status resolution violated its admitted ABI")
        {
            ThreadStatus::Active {
                active_flags: Vec::new(),
            }
        } else {
            // Preserve duplicate flags and their order in every existing Active Vec.
            status
        }
    }
    #[cfg(not(feature = "hia-native"))]
    {
        oracle::resolve_thread_status(status, has_in_progress_turn)
    }
}

#[cfg(test)]
#[path = "thread_status_kernel_tests.rs"]
mod tests;
