use super::*;
use pretty_assertions::assert_eq;

const EMPTY_PLAN: Plan = Plan {
    action: Action::Continue,
    healthy: false,
    exit_lifecycle: None,
    emit_generation_fenced: false,
};

fn reply(request: &Request, fields: [u64; 4]) -> Vec<u8> {
    let mut bytes = vec![0; REPLY_BYTES];
    let header = [
        1,
        request.stage as u64,
        fields[0],
        fields[1],
        fields[2],
        fields[3],
        0,
        0,
    ];
    for (target, word) in bytes[..64].chunks_exact_mut(8).zip(header) {
        target.copy_from_slice(&word.to_le_bytes());
    }
    bytes[64..].copy_from_slice(&encode(request));
    bytes
}

fn fields(plan: Plan) -> [u64; 4] {
    let target = match plan.exit_lifecycle {
        None => 0,
        Some(AgentLifecycle::Stopped) => 1,
        Some(AgentLifecycle::Failed) => 2,
        other => panic!("unexpected test exit lifecycle: {other:?}"),
    };
    [
        plan.action as u64,
        u64::from(plan.healthy),
        target,
        u64::from(plan.emit_generation_fenced),
    ]
}

// Explicit anchors from the frozen original tick/finalize/restart expressions.
// Their names distinguish precedence cases; no test-side reducer selects actions.
fn cases() -> Vec<(&'static str, Request, Plan)> {
    let base = Request {
        registry_lifecycle: Lifecycle::Stopped,
        ..Request::default()
    };
    let generation = Request {
        stage: Stage::Generation,
        runtime_generation: u64::MAX,
        registry_generation: u64::MAX,
        ..base
    };
    let live = Request {
        stage: Stage::Observation,
        phase: Phase::Running,
        ..base
    };
    let exit = Request {
        observation: Observation::Exited,
        ..live
    };
    let awaiting = Request {
        phase: Phase::AwaitingHealth,
        ..live
    };
    let draining = Request {
        phase: Phase::Draining,
        ..live
    };
    let stopping = Request {
        phase: Phase::Stopping,
        ..live
    };
    let finalize = Request {
        stage: Stage::Finalize,
        ..generation
    };
    let restart = Request {
        stage: Stage::PendingRestart,
        restart_pending: true,
        ..base
    };
    vec![
        ("entry-empty", base, EMPTY_PLAN),
        (
            "entry-owned-exit",
            Request {
                observed_exit: true,
                ..base
            },
            Plan {
                action: Action::FinalizeObservedExit,
                ..EMPTY_PLAN
            },
        ),
        ("generation-equal-full-u64", generation, EMPTY_PLAN),
        (
            "generation-already-fenced",
            Request {
                registry_generation: 0,
                fenced: true,
                ..generation
            },
            EMPTY_PLAN,
        ),
        (
            "generation-mismatch",
            Request {
                registry_generation: 0,
                ..generation
            },
            Plan {
                action: Action::FenceGeneration,
                ..EMPTY_PLAN
            },
        ),
        (
            "pending-logs-precedes-kill",
            Request {
                observation: Observation::PendingLogs,
                fenced: true,
                phase_deadline_reached: true,
                healthy: true,
                ..stopping
            },
            EMPTY_PLAN,
        ),
        (
            "exit-queues-restart",
            exit,
            Plan {
                action: Action::QueueRestartAndFinalizeExit,
                ..EMPTY_PLAN
            },
        ),
        (
            "exit-awaiting",
            Request {
                phase: Phase::AwaitingHealth,
                ..exit
            },
            Plan {
                action: Action::FinalizePolledExit,
                ..EMPTY_PLAN
            },
        ),
        (
            "exit-fenced",
            Request {
                fenced: true,
                ..exit
            },
            Plan {
                action: Action::FinalizePolledExit,
                ..EMPTY_PLAN
            },
        ),
        (
            "exit-release",
            Request {
                release_phase: ReleasePhase::WaitingForTargetExit,
                ..exit
            },
            Plan {
                action: Action::FinalizePolledExit,
                ..EMPTY_PLAN
            },
        ),
        (
            "exit-restart-pending",
            Request {
                restart_pending: true,
                ..exit
            },
            Plan {
                action: Action::FinalizePolledExit,
                ..EMPTY_PLAN
            },
        ),
        (
            "fenced-stop-waits",
            Request {
                fenced: true,
                healthy: true,
                ..stopping
            },
            EMPTY_PLAN,
        ),
        (
            "fenced-stop-retries-kill",
            Request {
                fenced: true,
                healthy: true,
                phase_deadline_reached: true,
                ..stopping
            },
            Plan {
                action: Action::KillOverdue,
                ..EMPTY_PLAN
            },
        ),
        (
            "fenced-never-promotes",
            Request {
                fenced: true,
                healthy: true,
                phase_deadline_reached: true,
                ..awaiting
            },
            EMPTY_PLAN,
        ),
        (
            "health-precedes-timeout",
            Request {
                healthy: true,
                phase_deadline_reached: true,
                ..awaiting
            },
            Plan {
                action: Action::BecameHealthy,
                healthy: true,
                ..EMPTY_PLAN
            },
        ),
        (
            "unhealthy-timeout",
            Request {
                phase_deadline_reached: true,
                ..awaiting
            },
            Plan {
                action: Action::HealthTimeout,
                ..EMPTY_PLAN
            },
        ),
        ("awaiting-waits", awaiting, EMPTY_PLAN),
        (
            "drained-stops",
            Request {
                drained: true,
                ..draining
            },
            Plan {
                action: Action::StopAfterDrain,
                ..EMPTY_PLAN
            },
        ),
        (
            "drain-deadline-stops",
            Request {
                healthy: true,
                phase_deadline_reached: true,
                ..draining
            },
            Plan {
                action: Action::StopAfterDrain,
                healthy: true,
                ..EMPTY_PLAN
            },
        ),
        (
            "drain-waits-retains-health",
            Request {
                healthy: true,
                ..draining
            },
            Plan {
                healthy: true,
                ..EMPTY_PLAN
            },
        ),
        (
            "stop-deadline-kills",
            Request {
                healthy: true,
                phase_deadline_reached: true,
                ..stopping
            },
            Plan {
                action: Action::KillOverdue,
                healthy: true,
                ..EMPTY_PLAN
            },
        ),
        (
            "stop-waits-retains-health",
            Request {
                healthy: true,
                ..stopping
            },
            Plan {
                healthy: true,
                ..EMPTY_PLAN
            },
        ),
        (
            "killing-retains-observed-health",
            Request {
                healthy: true,
                phase: Phase::Killing,
                ..live
            },
            Plan {
                healthy: true,
                ..EMPTY_PLAN
            },
        ),
        (
            "target-release-precedes-restart",
            Request {
                healthy: true,
                release_phase: ReleasePhase::TargetStarting,
                restart_not_before_present: true,
                ..live
            },
            Plan {
                action: Action::ReleaseHealthy,
                healthy: true,
                ..EMPTY_PLAN
            },
        ),
        (
            "rollback-release-precedes-restart",
            Request {
                healthy: true,
                release_phase: ReleasePhase::AutomaticRollbackStarting,
                restart_not_before_present: true,
                ..live
            },
            Plan {
                action: Action::ReleaseHealthy,
                healthy: true,
                ..EMPTY_PLAN
            },
        ),
        (
            "waiting-release-does-not-complete",
            Request {
                healthy: true,
                release_phase: ReleasePhase::WaitingForTargetExit,
                restart_not_before_present: true,
                ..live
            },
            Plan {
                action: Action::RestartHealthy,
                healthy: true,
                ..EMPTY_PLAN
            },
        ),
        (
            "unhealthy-does-not-complete",
            Request {
                release_phase: ReleasePhase::TargetStarting,
                restart_not_before_present: true,
                ..live
            },
            EMPTY_PLAN,
        ),
        (
            "healthy-running-idle",
            Request {
                healthy: true,
                ..live
            },
            Plan {
                healthy: true,
                ..EMPTY_PLAN
            },
        ),
        (
            "healthy-restart-completes",
            Request {
                healthy: true,
                restart_not_before_present: true,
                ..live
            },
            Plan {
                action: Action::RestartHealthy,
                healthy: true,
                ..EMPTY_PLAN
            },
        ),
        (
            "finalize-already-fenced",
            Request {
                fenced: true,
                registry_generation: 0,
                registry_lifecycle: Lifecycle::Running,
                ..finalize
            },
            EMPTY_PLAN,
        ),
        (
            "finalize-new-fence",
            Request {
                registry_generation: 0,
                registry_lifecycle: Lifecycle::Running,
                ..finalize
            },
            Plan {
                emit_generation_fenced: true,
                ..EMPTY_PLAN
            },
        ),
        ("finalize-stopped", finalize, EMPTY_PLAN),
        (
            "finalize-starting-awaiting-fails",
            Request {
                registry_lifecycle: Lifecycle::Starting,
                ..finalize
            },
            Plan {
                exit_lifecycle: Some(AgentLifecycle::Failed),
                ..EMPTY_PLAN
            },
        ),
        (
            "finalize-starting-otherwise-stops",
            Request {
                registry_lifecycle: Lifecycle::Starting,
                phase: Phase::Stopping,
                ..finalize
            },
            Plan {
                exit_lifecycle: Some(AgentLifecycle::Stopped),
                ..EMPTY_PLAN
            },
        ),
        (
            "finalize-running-fails",
            Request {
                registry_lifecycle: Lifecycle::Running,
                ..finalize
            },
            Plan {
                exit_lifecycle: Some(AgentLifecycle::Failed),
                ..EMPTY_PLAN
            },
        ),
        (
            "finalize-draining-stops",
            Request {
                registry_lifecycle: Lifecycle::Draining,
                ..finalize
            },
            Plan {
                exit_lifecycle: Some(AgentLifecycle::Stopped),
                ..EMPTY_PLAN
            },
        ),
        (
            "finalize-failed-stops",
            Request {
                registry_lifecycle: Lifecycle::Failed,
                ..finalize
            },
            Plan {
                exit_lifecycle: Some(AgentLifecycle::Stopped),
                ..EMPTY_PLAN
            },
        ),
        (
            "pending-start-without-deadline",
            restart,
            Plan {
                action: Action::StartPendingRestart,
                ..EMPTY_PLAN
            },
        ),
        (
            "pending-start-deadline-reached",
            Request {
                restart_not_before_present: true,
                restart_deadline_reached: true,
                ..restart
            },
            Plan {
                action: Action::StartPendingRestart,
                ..EMPTY_PLAN
            },
        ),
        (
            "pending-live-runtime-denies-start",
            Request {
                runtime_present: true,
                ..restart
            },
            EMPTY_PLAN,
        ),
        (
            "pending-release-denies-start",
            Request {
                release_phase: ReleasePhase::WaitingForTargetExit,
                ..restart
            },
            EMPTY_PLAN,
        ),
        (
            "pending-deadline-waits",
            Request {
                restart_not_before_present: true,
                ..restart
            },
            EMPTY_PLAN,
        ),
        (
            "pending-absent-denies-start",
            Request {
                restart_pending: false,
                ..restart
            },
            EMPTY_PLAN,
        ),
    ]
}

#[test]
fn native_reply_admission_rejects_cross_stage_actions_and_noncanonical_frames() {
    for (stage, foreign_action) in [
        (Stage::Entry, 2),
        (Stage::Generation, 1),
        (Stage::Observation, 11),
        (Stage::Finalize, 5),
        (Stage::PendingRestart, 3),
    ] {
        let request = Request {
            stage,
            registry_lifecycle: Lifecycle::Stopped,
            ..Request::default()
        };
        let source = encode(&request);
        let valid = reply(&request, [0, 0, 0, 0]);
        assert_eq!(
            decode(&request, &source, REPLY_BYTES as u32, &valid).unwrap(),
            EMPTY_PLAN
        );
        let foreign = reply(&request, [foreign_action, 0, 0, 0]);
        assert!(matches!(
            decode(&request, &source, REPLY_BYTES as u32, &foreign),
            Err(SupervisorError::Invalid(_))
        ));
        for index in [0, 8, 16, 24, 32, 40, 48, 56, 64, 72, 223] {
            let mut corrupt = valid.clone();
            corrupt[index] = 0xff;
            assert!(matches!(
                decode(&request, &source, REPLY_BYTES as u32, &corrupt),
                Err(SupervisorError::Invalid(_))
            ));
        }
        for written in [0, 223, 225, u32::MAX] {
            assert!(matches!(
                decode(&request, &source, written, &valid),
                Err(SupervisorError::Invalid(_))
            ));
        }
        for length in [0, 223, 225] {
            let mut corrupt = valid.clone();
            corrupt.resize(length, /* value */ 0);
            assert!(matches!(
                decode(&request, &source, REPLY_BYTES as u32, &corrupt),
                Err(SupervisorError::Invalid(_))
            ));
        }
    }
}

#[test]
fn native_reply_cannot_admit_readiness_for_fenced_or_terminal_observations() {
    for request in [
        Request {
            stage: Stage::Observation,
            fenced: true,
            ..Request::default()
        },
        Request {
            stage: Stage::Observation,
            observation: Observation::PendingLogs,
            ..Request::default()
        },
        Request {
            stage: Stage::Observation,
            observation: Observation::Exited,
            ..Request::default()
        },
    ] {
        let source = encode(&request);
        let corrupt = reply(&request, [0, 1, 0, 0]);
        assert!(matches!(
            decode(&request, &source, REPLY_BYTES as u32, &corrupt),
            Err(SupervisorError::Invalid(_))
        ));
    }
    for stage in [Stage::Entry, Stage::Generation, Stage::PendingRestart] {
        let request = Request {
            stage,
            ..Request::default()
        };
        let source = encode(&request);
        for header in [[0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]] {
            let corrupt = reply(&request, header);
            assert!(matches!(
                decode(&request, &source, REPLY_BYTES as u32, &corrupt),
                Err(SupervisorError::Invalid(_))
            ));
        }
    }
}

#[test]
fn every_action_and_result_field_requires_its_exact_state_before_effects() {
    for (name, request, expected) in cases() {
        let source = encode(&request);
        let expected_fields = fields(expected);
        for action in 0..=11 {
            for healthy in 0..=1 {
                for target in 0..=2 {
                    for fence in 0..=1 {
                        let header = [action, healthy, target, fence];
                        let bytes = reply(&request, header);
                        let result = decode(&request, &source, REPLY_BYTES as u32, &bytes);
                        if header == expected_fields {
                            assert_eq!(result.unwrap(), expected, "{name}");
                        } else {
                            assert!(
                                matches!(result, Err(SupervisorError::Invalid(_))),
                                "{name} admitted inconsistent fields {header:?}"
                            );
                        }
                    }
                }
            }
        }
    }
}

#[test]
fn rejected_native_frame_returns_without_unwinding() {
    let request = Request::default();
    let source = encode(&request);
    let corrupt = reply(&request, [2, 0, 0, 0]);
    let observed =
        std::panic::catch_unwind(|| decode(&request, &source, REPLY_BYTES as u32, &corrupt));
    assert!(
        observed.is_ok(),
        "native rejection unwound past runtime retention"
    );
    assert!(matches!(
        observed.unwrap(),
        Err(SupervisorError::Invalid(_))
    ));
}

#[cfg(feature = "hia-native")]
#[test]
fn actual_native_output_passes_strict_admission_for_original_precedence_cases() {
    for (name, request, expected) in cases() {
        assert_eq!(transition(request).unwrap(), expected, "{name}");
    }
}
