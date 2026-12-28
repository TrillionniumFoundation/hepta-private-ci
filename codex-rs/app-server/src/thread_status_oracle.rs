//! Rust baseline for the fixed f46 thread-status semantics.
//! The native product path never uses this module as an error fallback.

use super::Event;
use super::RuntimeFacts;
use super::Transition;
use codex_app_server_protocol::ThreadActiveFlag;
use codex_app_server_protocol::ThreadStatus;

pub(super) fn transition(previous: Option<&RuntimeFacts>, event: Event) -> Transition {
    let previous_status = previous.map(loaded_thread_status);
    let next = if event == Event::Remove {
        None
    } else {
        let mut runtime = previous.cloned().unwrap_or_default();
        runtime.is_loaded = true;
        match event {
            Event::Upsert | Event::SilentUpsert => {}
            Event::Remove => unreachable!("removal precedes entry creation"),
            Event::TurnStarted => {
                runtime.is_loaded = true;
                runtime.running = true;
                runtime.has_system_error = false;
            }
            Event::TurnCompleted | Event::TurnInterrupted => {
                runtime.running = false;
                runtime.pending_permission_requests = 0;
                runtime.pending_user_input_requests = 0;
            }
            Event::ThreadShutdown => {
                runtime.running = false;
                runtime.pending_permission_requests = 0;
                runtime.pending_user_input_requests = 0;
                runtime.is_loaded = false;
            }
            Event::SystemError => {
                runtime.running = false;
                runtime.pending_permission_requests = 0;
                runtime.pending_user_input_requests = 0;
                runtime.has_system_error = true;
            }
            Event::PermissionRequested => {
                runtime.is_loaded = true;
                runtime.pending_permission_requests =
                    runtime.pending_permission_requests.saturating_add(1);
            }
            Event::PermissionReleased => {
                runtime.pending_permission_requests =
                    runtime.pending_permission_requests.saturating_sub(1);
            }
            Event::UserInputRequested => {
                runtime.is_loaded = true;
                runtime.pending_user_input_requests =
                    runtime.pending_user_input_requests.saturating_add(1);
            }
            Event::UserInputReleased => {
                runtime.pending_user_input_requests =
                    runtime.pending_user_input_requests.saturating_sub(1);
            }
        }
        Some(runtime)
    };
    let status = next
        .as_ref()
        .map(loaded_thread_status)
        .unwrap_or(ThreadStatus::NotLoaded);
    let emit_notification = match event {
        Event::Remove => previous_status.is_some_and(|status| status != ThreadStatus::NotLoaded),
        Event::SilentUpsert => false,
        Event::Upsert
        | Event::TurnStarted
        | Event::TurnCompleted
        | Event::TurnInterrupted
        | Event::ThreadShutdown
        | Event::SystemError
        | Event::PermissionRequested
        | Event::PermissionReleased
        | Event::UserInputRequested
        | Event::UserInputReleased => previous_status.as_ref() != Some(&status),
    };
    Transition {
        runtime: next,
        status,
        emit_notification,
    }
}

pub(super) fn loaded_thread_status(runtime: &RuntimeFacts) -> ThreadStatus {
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

pub(super) fn resolve_thread_status(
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
