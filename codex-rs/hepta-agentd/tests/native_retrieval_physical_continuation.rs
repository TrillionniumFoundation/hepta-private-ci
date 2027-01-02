#![cfg(unix)]
//! One independent process-home fixture: real Agentd/App Server, SQLite,
//! witnessed learning writer, strict process loader, and FinalUse issuer.
//! A controlled Responses endpoint checks delivery; this is not a scientific
//! model result, a calibrated observation law, or a signed Outcome relation.
use pretty_assertions::assert_eq;
use std::sync::atomic::Ordering;
use std::time::Duration;

use codex_app_server_protocol::TurnStartParams;
use codex_hepta_agent_protocol::cognitive_learning as wire;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::native::NativeReservationState;
use codex_hepta_infer_worker_host::native_app_server::*;
use codex_hepta_types::Digest32;
use core_test_support::responses;
use tokio_util::sync::CancellationToken;

type TestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

#[path = "support/native_retrieval_physical_context.rs"]
mod context;
#[path = "support/native_retrieval_process_descriptors.rs"]
mod descriptors;
#[path = "support/native_capture_effect.rs"]
mod effect;
#[path = "support/native_retrieval_physical_host.rs"]
mod host;
#[path = "../src/native_terminal_owners_test_support.rs"]
mod owners;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn original_retrieval_ack_reaches_one_real_turn_and_cold_history_cannot_send_again()
-> TestResult<()> {
    tokio::task::LocalSet::new().run_until(run_fixture()).await
}

async fn run_fixture() -> TestResult<()> {
    let server = responses::start_mock_server().await;
    let response = responses::mount_sse_once(
        &server,
        responses::sse(vec![
            responses::ev_response_created("retained-context"),
            responses::ev_message_item_added("retained-context", ""),
            responses::ev_output_text_delta("original retrieval was delivered"),
            responses::ev_assistant_message("retained-context", "original retrieval was delivered"),
            responses::ev_completed("retained-context"),
        ]),
    )
    .await;
    let host = host::PhysicalHost::start(&server.uri()).await?;
    let journal = host
        .root
        .path()
        .canonicalize()?
        .join("native-retrieval.journal");
    let mut control = DurableInferenceControl::open(&journal, 8)?;
    let parent = CancellationToken::new();
    let deadline = tokio::time::Instant::now() + Duration::from_secs(30);
    let native_id = "retrieval-physical.native";
    let original = host
        .driver
        .read_native_retrieval_v1(
            &mut control,
            NativeAdmission {
                request_id: native_id.into(),
                maximum_in_flight: 1,
            },
            "Answer from the original lemon memory.",
            host.input.clone(),
            deadline,
            &parent,
        )
        .await?;
    assert_eq!(original.original_deadline(), Some(deadline));
    let NativeRetrievalReplyV1::Initial(initial) = original.reply() else {
        return Err("initial physical route requires an original live Context".into());
    };
    let wire::RetrievalCommitEvidenceV2::Committed {
        assignment: Some(assignment),
        witness_acknowledged: true,
        ..
    } = &initial.learning.evidence
    else {
        return Err("original retrieval assignment was not witness acknowledged".into());
    };
    let context = initial.context.as_ref().ok_or("original Context")?;
    assert!(!context.items.is_empty());
    assert!(assignment.context_exposed);
    let context_bytes = serde_json::to_vec(context)?;
    let context_digest = Digest32::of_bytes(&context_bytes).to_string();
    assert_eq!(
        assignment.published_context_digest.as_deref(),
        Some(context_digest.as_str())
    );
    let reply_bytes = serde_json::to_vec(initial)?;
    let key = initial.learning.key.clone();
    assert_ne!(
        key.episode_id,
        host.original.decision.episode_id.to_string()
    );
    assert_eq!(
        original.intent().input().run_id,
        host.original.decision.episode_id.to_string()
    );
    let ledger_after_retrieval = host.records().await?;
    assert_eq!(
        ledger_after_retrieval.len(),
        2,
        "original Decision and one assignment"
    );
    let assignment_cut = context::learning_bytes(host.root.path())?;
    let initial_exchange = control
        .native_retrieval_exchange_v1(native_id, 1)?
        .ok_or("original retained Agentd exchange")?
        .clone();

    let completed = host
        .driver
        .continue_native_retrieval_v1(
            &mut control,
            original,
            "Answer from the original lemon memory.".into(),
        )
        .await?;
    assert!(completed.output().succeeded(), "{:?}", completed.output());
    assert!(
        completed
            .output()
            .output
            .contains("original retrieval was delivered")
    );
    assert_eq!(completed.observation().original_deadline(), Some(deadline));
    let NativeRetrievalReplyV1::Initial(retained) = completed.observation().reply() else {
        return Err("continuation lost original typed ACK".into());
    };
    assert_eq!(serde_json::to_vec(retained)?, reply_bytes);
    assert_eq!(retained.learning.key, key);
    let prepared = completed.prepared().ok_or("original durable preparation")?;
    assert_eq!(prepared.native_request_id(), native_id);
    assert_eq!(prepared.sequence(), 1);
    assert_eq!(prepared.input().context, context_bytes);
    assert_eq!(
        prepared.reply_digest(),
        Digest32::of_bytes(&reply_bytes).to_string()
    );
    let capture = host
        .capture
        .get(native_id)?
        .ok_or("original physical turn capture")?;
    assert_eq!(capture.owner(), &host.identity.agent_id);
    assert_eq!(capture.generation(), host.identity.spawn_generation);
    assert_eq!(prepared.input().turn_payload, capture.request_payload());
    let params: TurnStartParams = serde_json::from_slice(capture.request_payload())?;
    assert_eq!(params.client_user_message_id.as_deref(), Some(native_id));
    assert_eq!(params.thread_id, completed.output().thread_id);
    assert_eq!(
        prepared.input().additional_context,
        serde_json::to_vec(&params.additional_context)?
    );
    assert!(
        String::from_utf8_lossy(&prepared.input().turn_payload).contains("lemon shared memory")
    );
    assert!(completed.agentd_dispatch_acknowledged().is_some());
    assert!(completed.agentd_latest_acknowledged().is_some());
    let terminal = control
        .native_record(native_id)
        .ok_or("original native terminal")?
        .clone();
    assert_eq!(terminal.state, NativeReservationState::Released);
    assert_eq!(terminal.observation.as_ref(), Some(completed.output()));
    assert_eq!(completed.native_acknowledged(), Some(&terminal));
    assert_eq!(terminal.dispatch.as_ref(), Some(&prepared.input().dispatch));
    assert_eq!(
        control.native_retrieval_exchange_v1(native_id, 1)?,
        Some(&initial_exchange)
    );
    assert!(
        matches!(
            control.native_retrieval_selector_binding_digest(native_id),
            Err(codex_hepta_infer_core::durable_control::Error::RequestNotFound)
        ),
        "typed assignment must not become a legacy publication selector"
    );
    assert_eq!(host.records().await?, ledger_after_retrieval);
    assert_eq!(context::learning_bytes(host.root.path())?, assignment_cut);
    assert_eq!(response.requests().len(), 1);
    assert!(
        server
            .received_requests()
            .await
            .unwrap_or_default()
            .iter()
            .any(|request| request.url.path().ends_with("/responses")
                && String::from_utf8_lossy(&request.body).contains("lemon shared memory"))
    );
    let physical_bytes = std::fs::read(&journal)?;
    assert_eq!(
        String::from_utf8(physical_bytes)?
            .lines()
            .filter(|line| line.starts_with("native-retrieval-delivery-v1|")
                && line.contains("\"kind\":\"prepare\""))
            .count(),
        1
    );

    // Actual file-owner destruction/reopen reconstructs facts, never the proof
    // or old Context lease. No provider or retrieval request is replayed.
    let prepared_input = prepared.input().clone();
    drop(completed);
    drop(control);
    let mut cold = DurableInferenceControl::open(&journal, 8)?;
    let recovered = cold
        .native_retrieval_prepared_dispatch_v1(native_id)?
        .ok_or("cold exact preparation")?;
    assert_eq!(recovered.input(), &prepared_input);
    assert_eq!(recovered.current(), &terminal);
    assert!(matches!(
        cold.native_retrieval_selector_binding_digest(native_id),
        Err(codex_hepta_infer_core::durable_control::Error::RequestNotFound)
    ));
    let calls_before_history = host.context.calls.load(Ordering::SeqCst);
    let historical = host
        .driver
        .recover_native_retrieval_v1(
            &mut cold,
            native_id,
            tokio::time::Instant::now() + Duration::from_secs(5),
            &parent,
        )
        .await?;
    let NativeRetrievalReplyV1::History(history) = historical.reply() else {
        return Err("cold status unexpectedly issued Context".into());
    };
    assert_eq!(history.learning.key, key);
    assert_eq!(historical.original_deadline(), None);
    assert_eq!(
        host.context.calls.load(Ordering::SeqCst),
        calls_before_history
    );
    assert_eq!(host.records().await?, ledger_after_retrieval);
    let after_status = std::fs::read(&journal)?;
    let Err(rejected) = host
        .driver
        .continue_native_retrieval_v1(
            &mut cold,
            historical,
            "Answer from the original lemon memory.".into(),
        )
        .await
    else {
        return Err("read-only history is not a second delivery permission".into());
    };
    assert!(!rejected.send_handoff_consumed());
    assert_eq!(std::fs::read(&journal)?, after_status);
    assert_eq!(cold.native_record(native_id), Some(&terminal));
    assert_eq!(
        host.context.calls.load(Ordering::SeqCst),
        calls_before_history
    );
    assert_eq!(context::learning_bytes(host.root.path())?, assignment_cut);
    assert_eq!(response.requests().len(), 1);
    assert_eq!(
        server
            .received_requests()
            .await
            .unwrap_or_default()
            .iter()
            .filter(|request| request.url.path().ends_with("/responses"))
            .count(),
        1
    );
    host.shutdown().await?;
    Ok(())
}
