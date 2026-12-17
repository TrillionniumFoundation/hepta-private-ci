use super::Event;
use super::RuntimeFacts;
use super::Transition;
use super::project;
use super::resolve;
use super::transition;
use codex_app_server_protocol::ThreadActiveFlag;
use codex_app_server_protocol::ThreadStatus;
use pretty_assertions::assert_eq;

#[test]
fn lifecycle_keeps_error_until_start_and_clears_both_wait_counters() {
    let errored = transition(/*runtime*/ None, Event::SystemError);
    assert_eq!(
        errored,
        Transition {
            runtime: Some(RuntimeFacts {
                is_loaded: true,
                has_system_error: true,
                ..RuntimeFacts::default()
            }),
            status: ThreadStatus::SystemError,
            emit_notification: true,
        }
    );
    let approval = transition(errored.runtime.as_ref(), Event::PermissionRequested);
    let input = transition(approval.runtime.as_ref(), Event::UserInputRequested);
    assert_eq!(
        input.status,
        ThreadStatus::Active {
            active_flags: vec![
                ThreadActiveFlag::WaitingOnApproval,
                ThreadActiveFlag::WaitingOnUserInput,
            ],
        }
    );
    for event in [Event::TurnCompleted, Event::TurnInterrupted] {
        let stopped = transition(input.runtime.as_ref(), event);
        assert_eq!(stopped, errored);
    }
    let restarted = transition(input.runtime.as_ref(), Event::TurnStarted);
    assert_eq!(
        restarted.runtime,
        Some(RuntimeFacts {
            is_loaded: true,
            running: true,
            pending_permission_requests: 1,
            pending_user_input_requests: 1,
            has_system_error: false,
        })
    );
    assert_eq!(restarted.status, input.status);
    assert_eq!(restarted.emit_notification, false);
}

#[test]
fn silent_load_and_late_releases_keep_original_presence_semantics() {
    let silent = transition(/*runtime*/ None, Event::SilentUpsert);
    assert_eq!(silent.status, ThreadStatus::Idle);
    assert_eq!(silent.emit_notification, false);
    let loaded = transition(silent.runtime.as_ref(), Event::Upsert);
    assert_eq!(loaded, silent);
    let shutdown = transition(loaded.runtime.as_ref(), Event::ThreadShutdown);
    assert_eq!(shutdown.status, ThreadStatus::NotLoaded);
    assert_eq!(shutdown.runtime, Some(RuntimeFacts::default()));
    let removed = transition(shutdown.runtime.as_ref(), Event::Remove);
    assert_eq!(
        removed,
        Transition {
            runtime: None,
            status: ThreadStatus::NotLoaded,
            emit_notification: false,
        }
    );
    for prior in [removed.runtime.as_ref(), shutdown.runtime.as_ref()] {
        for event in [Event::PermissionReleased, Event::UserInputReleased] {
            assert_eq!(
                transition(prior, event),
                Transition {
                    runtime: Some(RuntimeFacts {
                        is_loaded: true,
                        ..RuntimeFacts::default()
                    }),
                    status: ThreadStatus::Idle,
                    emit_notification: true,
                }
            );
        }
    }
}

#[test]
fn counters_saturate_independently_and_projection_prioritizes_load() {
    let full = RuntimeFacts {
        is_loaded: true,
        running: false,
        pending_permission_requests: u32::MAX,
        pending_user_input_requests: u32::MAX,
        has_system_error: true,
    };
    for event in [Event::PermissionRequested, Event::UserInputRequested] {
        let saturated = transition(Some(&full), event);
        assert_eq!(saturated.runtime.as_ref(), Some(&full));
        assert_eq!(saturated.emit_notification, false);
    }
    let permission_released = transition(Some(&full), Event::PermissionReleased);
    assert_eq!(
        permission_released.runtime,
        Some(RuntimeFacts {
            pending_permission_requests: u32::MAX - 1,
            ..full.clone()
        })
    );
    let idle = RuntimeFacts {
        is_loaded: true,
        ..RuntimeFacts::default()
    };
    for event in [Event::PermissionReleased, Event::UserInputReleased] {
        assert_eq!(transition(Some(&idle), event).runtime.as_ref(), Some(&idle));
    }
    let unloaded = RuntimeFacts {
        is_loaded: false,
        running: true,
        ..full
    };
    assert_eq!(project(&unloaded), ThreadStatus::NotLoaded);
}

#[test]
fn resolution_preserves_active_flags_order_duplicates_and_allocation() {
    for has_in_progress_turn in [false, true] {
        let flags = vec![
            ThreadActiveFlag::WaitingOnUserInput,
            ThreadActiveFlag::WaitingOnApproval,
            ThreadActiveFlag::WaitingOnUserInput,
        ];
        let pointer = flags.as_ptr();
        let original = flags.clone();
        let status = resolve(
            ThreadStatus::Active {
                active_flags: flags,
            },
            has_in_progress_turn,
        );
        let ThreadStatus::Active { active_flags } = status else {
            panic!("an existing active status must remain active");
        };
        assert_eq!(active_flags, original);
        assert!(std::ptr::eq(active_flags.as_ptr(), pointer));
        assert_eq!(
            resolve(ThreadStatus::SystemError, has_in_progress_turn),
            ThreadStatus::SystemError
        );
    }
}

#[cfg(feature = "hia-native")]
#[test]
fn native_all_events_and_counter_boundaries_match_fixed_rust_oracle() {
    use super::native;
    use super::oracle;

    let counters = [0, 1, u32::MAX - 1, u32::MAX];
    let events = [
        Event::Upsert,
        Event::SilentUpsert,
        Event::Remove,
        Event::TurnStarted,
        Event::TurnCompleted,
        Event::TurnInterrupted,
        Event::ThreadShutdown,
        Event::SystemError,
        Event::PermissionRequested,
        Event::PermissionReleased,
        Event::UserInputRequested,
        Event::UserInputReleased,
    ];
    let mut states = vec![None];
    for is_loaded in [false, true] {
        for running in [false, true] {
            for has_system_error in [false, true] {
                for pending_permission_requests in counters {
                    for pending_user_input_requests in counters {
                        states.push(Some(RuntimeFacts {
                            is_loaded,
                            running,
                            has_system_error,
                            pending_permission_requests,
                            pending_user_input_requests,
                        }));
                    }
                }
            }
        }
    }
    for state in states {
        for event in events {
            assert_eq!(
                native::transition(state.as_ref(), event).expect("admitted native transition"),
                oracle::transition(state.as_ref(), event),
                "state={state:?}, event={event:?}"
            );
        }
        if let Some(runtime) = state {
            assert_eq!(
                native::project(&runtime).expect("admitted native projection"),
                oracle::loaded_thread_status(&runtime),
                "runtime={runtime:?}"
            );
        }
    }
}

#[cfg(feature = "hia-native")]
#[test]
fn native_resolution_matches_original_for_all_statuses() {
    use super::oracle;

    let statuses = [
        ThreadStatus::NotLoaded,
        ThreadStatus::Idle,
        ThreadStatus::SystemError,
        ThreadStatus::Active {
            active_flags: vec![],
        },
        ThreadStatus::Active {
            active_flags: vec![
                ThreadActiveFlag::WaitingOnUserInput,
                ThreadActiveFlag::WaitingOnApproval,
                ThreadActiveFlag::WaitingOnApproval,
            ],
        },
    ];
    for status in statuses {
        for has_in_progress_turn in [false, true] {
            assert_eq!(
                resolve(status.clone(), has_in_progress_turn),
                oracle::resolve_thread_status(status.clone(), has_in_progress_turn)
            );
        }
    }
}

#[cfg(feature = "hia-native")]
#[test]
fn native_frame_rejections_preserve_output_and_input() {
    use codex_utils_hia_native::NativeAbiError;
    use codex_utils_hia_native::app_thread_status;

    let valid = [1_u64, 1, 0, 0, 0, 0, 0, 0];
    let frame = |words: [u64; 8]| {
        words
            .into_iter()
            .flat_map(u64::to_le_bytes)
            .collect::<Vec<_>>()
    };
    let source = frame(valid);
    for length in [0, 63] {
        let mut output = [0xa5; 80];
        assert_eq!(
            app_thread_status(&source[..length], &mut output, &mut []),
            Err(NativeAbiError::InvalidRequest)
        );
        assert_eq!(output, [0xa5; 80]);
    }
    for (index, value) in [(0, 0), (1, 14), (2, 16), (3, 1), (6, 1), (7, 1)] {
        let mut words = valid;
        words[index] = value;
        let source = frame(words);
        let before = source.clone();
        let mut output = [0xa5; 80];
        assert_eq!(
            app_thread_status(&source, &mut output, &mut []),
            Err(NativeAbiError::InvalidRequest)
        );
        assert_eq!((source, output), (before, [0xa5; 80]));
    }
    let mut short = [0xa5; 79];
    assert_eq!(
        app_thread_status(&source, &mut short, &mut []),
        Err(NativeAbiError::InsufficientBuffer)
    );
    assert_eq!(short, [0xa5; 79]);
    let mut output = [0xa5; 80];
    let mut workspace = [0x3c];
    assert_eq!(
        app_thread_status(&source, &mut output, &mut workspace),
        Err(NativeAbiError::InvalidRequest)
    );
    assert_eq!((output, workspace), ([0xa5; 80], [0x3c]));
}
