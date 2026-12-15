//! Delayed local capture facts retain their original Decision and authority.
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::decision_signing_payload_v2;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use codex_hepta_types::FixedQ32;

use crate::PreparedNativeTerminalCaptureV1;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;

use super::super::support::decision;
use super::support::Capture;

async fn release(capture: &Capture, prepared: &PreparedNativeTerminalCaptureV1) {
    capture
        .fixture
        .state
        .response(
            1,
            capture.fixture.identity.spawn_generation,
            crate::AgentdMethod::RunReleaseClosed {
                run_id: prepared.binding().observation.run_id.to_string(),
                expected_revision: prepared.binding().run.terminal_revision,
            },
        )
        .await
        .expect("actual terminal slot release");
}

#[tokio::test]
async fn native_feedback_releases_rebases_and_recovers_only_exact_history() {
    let mut capture = Capture::new().await;
    let task = capture.fixture.start();
    let prepared = capture.prepare().await;
    let signed = capture.signed(
        prepared.binding(),
        false,
        capture.fixture.signing.now + 30_000,
    );
    release(&capture, &prepared).await;
    let before = capture.records();
    assert!(matches!(
        capture
            .fixture
            .handle
            .call(Request::CommitNativeTerminal {
                prepared: prepared.clone(),
                signed: Box::new(signed.clone()),
            })
            .await,
        Err(Error::CaptureRefused(_))
    ));
    assert_eq!(capture.records(), before);

    let other = decision("concurrent-run");
    let evidence = capture.fixture.signing.sign(
        LearningEvidenceRoleV1::Generator,
        &decision_signing_payload_v2(&other).expect("payload"),
    );
    let concurrent = capture
        .fixture
        .learning
        .append_decision(
            prepared.expected_predecessor(),
            other,
            evidence,
            crate::authbus_ingress::now_ms().expect("clock"),
        )
        .expect("another admitted caller advances the shared writer");
    let Reply::NativeTerminalPrepared(refreshed) = capture
        .fixture
        .handle
        .refresh_native_terminal(prepared.clone(), Box::new(signed.clone()))
        .await
        .expect("same generation retained terminal")
    else {
        panic!("expected a new append intent");
    };
    assert_eq!(refreshed.binding(), prepared.binding());
    assert_eq!(refreshed.expected_predecessor(), concurrent.chain_digest);
    assert_ne!(
        refreshed.expected_predecessor(),
        prepared.expected_predecessor()
    );
    let Reply::Append(append) = capture
        .fixture
        .handle
        .call(Request::CommitNativeTerminal {
            prepared: refreshed.clone(),
            signed: Box::new(signed.clone()),
        })
        .await
        .expect("same original run after slot release")
    else {
        panic!("expected durable append");
    };
    let committed = capture.records();
    assert_eq!(committed.len(), 3);
    // The old predecessor cannot be silently rewritten after the result exists.
    assert!(
        capture
            .fixture
            .handle
            .refresh_native_terminal(prepared, Box::new(signed.clone()))
            .await
            .is_err()
    );
    capture
        .fixture
        .source
        .revoke_shared_experience(&capture.access, &capture.source)
        .await
        .expect("current source permission withdrawn");
    let Reply::HistoricalAppend(Some(historical)) = capture
        .fixture
        .handle
        .refresh_native_terminal(refreshed.clone(), Box::new(signed.clone()))
        .await
        .expect("read-only exact recovery after revocation")
    else {
        panic!("expected historical receipt");
    };
    assert_eq!(
        historical.state,
        HistoricalAppendStateV1::WitnessAcknowledged
    );
    let mut expected_history = *append;
    expected_history.disposition = codex_hepta_learning_ledger::AppendDisposition::IdempotentReplay;
    assert_eq!(historical.append, expected_history);
    assert!(matches!(
        capture
            .fixture
            .handle
            .call(Request::CommitNativeTerminal {
                prepared: refreshed.clone(),
                signed: Box::new(signed.clone()),
            })
            .await,
        Err(Error::CaptureRefused(_))
    ));
    let mut changed = signed;
    changed.outcome.value = Some(FixedQ32::ZERO);
    changed.outcome_evidence = capture.fixture.signing.sign(
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&changed.outcome),
    );
    assert!(
        capture
            .fixture
            .handle
            .refresh_native_terminal(refreshed, Box::new(changed))
            .await
            .is_err()
    );
    assert_eq!(capture.records(), committed);
    capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn native_feedback_revalidates_source_and_relation_before_retaining() {
    for change in 0..4 {
        let mut capture = Capture::new().await;
        let task = capture.fixture.start();
        let prepared = capture.prepare().await;
        release(&capture, &prepared).await;
        let mut signed = capture.signed(
            prepared.binding(),
            false,
            capture.fixture.signing.now + 30_000,
        );
        let Reply::NativeTerminalPrepared(prepared) = capture
            .fixture
            .handle
            .refresh_native_terminal(prepared, Box::new(signed.clone()))
            .await
            .expect("initially current permission")
        else {
            panic!("expected retained preparation");
        };
        let before = capture.records();
        match change {
            0 => {
                capture
                    .fixture
                    .source
                    .revoke_shared_experience(&capture.access, &capture.source)
                    .await
                    .expect("source revoked");
            }
            1 => {
                capture.grant.expires_at_unix_seconds += 1;
                capture
                    .fixture
                    .source
                    .grant_shared_experience(
                        &capture.access,
                        &capture.grant,
                        capture.source.policy_revision(),
                    )
                    .await
                    .expect("source policy revised");
            }
            2 => {
                signed.outcome.value = Some(FixedQ32::ZERO);
                signed.outcome_evidence = capture.fixture.signing.sign(
                    LearningEvidenceRoleV1::Observer,
                    &outcome_signing_payload_v2(&signed.outcome),
                );
            }
            _ => {
                signed = capture.signed(prepared.binding(), false, capture.fixture.signing.now - 1);
            }
        }
        assert!(matches!(
            capture
                .fixture
                .handle
                .refresh_native_terminal(prepared.clone(), Box::new(signed.clone()))
                .await,
            Err(Error::CaptureRefused(_))
        ));
        assert!(matches!(
            capture
                .fixture
                .handle
                .call(Request::CommitNativeTerminal {
                    prepared,
                    signed: Box::new(signed),
                })
                .await,
            Err(Error::CaptureRefused(_))
        ));
        assert_eq!(capture.records(), before);
        capture.fixture.cancellation.cancel();
        task.await.expect("join").expect("shutdown");
    }
}

#[tokio::test]
async fn native_feedback_retained_capture_cannot_cross_owner_or_fleet_generation() {
    let mut capture = Capture::new().await;
    let task = capture.fixture.start();
    let prepared = capture.prepare().await;
    let signed = capture.signed(
        prepared.binding(),
        false,
        capture.fixture.signing.now + 30_000,
    );
    release(&capture, &prepared).await;
    let Reply::NativeTerminalPrepared(retained) = capture
        .fixture
        .handle
        .refresh_native_terminal(prepared, Box::new(signed.clone()))
        .await
        .expect("retained")
    else {
        panic!("expected retained preparation");
    };
    let mut other = Capture::new().await;
    let other_task = other.fixture.start();
    let other_before = other.records();
    assert!(matches!(
        other
            .fixture
            .handle
            .refresh_native_terminal(retained.clone(), Box::new(signed.clone()))
            .await,
        Err(Error::Binding("native capture runtime owner"))
    ));
    assert_eq!(other.records(), other_before);
    other.fixture.cancellation.cancel();
    other_task
        .await
        .expect("join other")
        .expect("shutdown other");
    let before = capture.records();
    for next in [
        AgentLifecycle::Draining,
        AgentLifecycle::Stopped,
        AgentLifecycle::Starting,
        AgentLifecycle::Running,
    ] {
        let current = capture
            .fixture
            .registry
            .load_agent(&capture.fixture.identity.agent_id)
            .expect("current generation")
            .lifecycle
            .generation;
        capture
            .fixture
            .registry
            .compare_and_transition(&capture.fixture.identity.agent_id, current, next)
            .expect("real supervisor transition");
        assert!(
            capture
                .fixture
                .handle
                .refresh_native_terminal(retained.clone(), Box::new(signed.clone()))
                .await
                .is_err()
        );
        assert!(
            capture
                .fixture
                .handle
                .call(Request::CommitNativeTerminal {
                    prepared: retained.clone(),
                    signed: Box::new(signed.clone()),
                })
                .await
                .is_err()
        );
        assert_eq!(capture.records(), before);
    }
    capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn native_feedback_second_cas_race_reports_refusal_without_append() {
    let mut capture = Capture::new().await;
    let task = capture.fixture.start();
    let prepared = capture.prepare().await;
    let signed = capture.signed(
        prepared.binding(),
        false,
        capture.fixture.signing.now + 30_000,
    );
    release(&capture, &prepared).await;
    let Reply::NativeTerminalPrepared(retained) = capture
        .fixture
        .handle
        .refresh_native_terminal(prepared, Box::new(signed.clone()))
        .await
        .expect("retained")
    else {
        panic!("expected retained preparation");
    };
    let other = decision("after-refresh");
    let evidence = capture.fixture.signing.sign(
        LearningEvidenceRoleV1::Generator,
        &decision_signing_payload_v2(&other).expect("payload"),
    );
    capture
        .fixture
        .learning
        .append_decision(
            retained.expected_predecessor(),
            other,
            evidence,
            crate::authbus_ingress::now_ms().expect("clock"),
        )
        .expect("another admitted writer after Refresh");
    let before = capture.records();
    let error = capture
        .fixture
        .handle
        .call(Request::CommitNativeTerminal {
            prepared: retained,
            signed: Box::new(signed),
        })
        .await
        .err()
        .expect("stale CAS must fail");
    assert!(error.native_capture_append_refused());
    assert!(error.recovery().is_none());
    assert_eq!(capture.records(), before);
    capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}
