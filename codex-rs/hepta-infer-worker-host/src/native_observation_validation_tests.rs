use codex_app_server_client::RemoteAppServerObservedResponse;
use codex_app_server_protocol::RequestId;
use codex_app_server_protocol::ThreadItem;
use codex_app_server_protocol::ThreadReadResponse;
use codex_app_server_protocol::TurnItemsView;
use codex_app_server_protocol::TurnStatus;
use codex_app_server_protocol::UserInput;
use codex_hepta_codex_adapter::APP_SERVER_V2_PROTOCOL_ID;
use codex_hepta_codex_adapter::AppServerRequestBinding;
use codex_hepta_codex_adapter::CodexOperationIntent;
use codex_hepta_codex_adapter::TURN_START_METHOD_ID;
use codex_hepta_codex_adapter::adapt_observed_thread_read_reconciliation;
use codex_hepta_codex_adapter::request_digest;
use codex_hepta_infer_core::durable_control::native::NativeDispatch;
use codex_hepta_infer_core::durable_control::native::NativeRequest;
use codex_hepta_infer_core::durable_control::native::NativeReservationState;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use serde_json::json;

use super::super::retain_reconciled_native_facts;
use super::*;

const REQUEST: &str = "request:observation";
const THREAD: &str = "thread:observation";
const TURN: &str = "turn:observation";
const MODEL: &str = "observation-model";
const PROVIDER: &str = "observation-provider";
const SESSION: &str = "session:observation";
const SERVER_VERSION: &str = "1.2.3";
const CODEX_HOME: &str = "/observation/codex-home";

fn terminal() -> NativeRunOutput {
    NativeRunOutput {
        thread_id: THREAD.to_string(),
        turn_id: TURN.to_string(),
        model: MODEL.to_string(),
        model_provider: PROVIDER.to_string(),
        status: NativeRunStatus::Completed,
        boundary_status: NativeBoundaryStatus::Succeeded,
        output: "observed terminal".to_string(),
        observed_output_tokens: None,
        terminal_observed: true,
        stop_reason: None,
        owner_authority: NativeOwnerAuthority::ObservedReady,
        codex_terminal_correlation_digest: Some(Digest32::of_bytes(b"correlation").to_string()),
    }
}

fn input() -> Vec<UserInput> {
    vec![UserInput::Text {
        text: "original prompt".to_string(),
        text_elements: Vec::new(),
    }]
}

fn fixture() -> Result<(NativeRunRecord, CodexOperationIntent)> {
    let source = Digest32::of_bytes(b"source-admission");
    let payload = Digest32::of_bytes(b"physical-turn-start");
    let home = Digest32::of_bytes(CODEX_HOME.as_bytes());
    let worker_generation = 1;
    let intent = CodexOperationIntent {
        operation_id: StableId::new(format!("native:{}", Digest32::of_bytes(REQUEST.as_bytes())))?,
        thread_id: StableId::new(THREAD)?,
        method_id: StableId::new(TURN_START_METHOD_ID)?,
        payload_digest: payload,
        lease_payload_digest: payload,
        deadline_ms: 10_000,
        app_server_binding: Some(AppServerRequestBinding {
            source_admission_digest: source,
            agent_generation: Generation::new(worker_generation)?,
            session_id: StableId::new(SESSION)?,
            client_user_message_id: StableId::new(REQUEST)?,
            user_input_digest: Digest32::of_bytes(&serde_json::to_vec(&input())?),
            protocol_id: StableId::new(APP_SERVER_V2_PROTOCOL_ID)?,
            app_server_version: SERVER_VERSION.to_string(),
            codex_home_digest: home,
            connection_id: 7,
        }),
    };
    let mut previous = terminal();
    previous.status = NativeRunStatus::Indeterminate;
    previous.boundary_status = NativeBoundaryStatus::Indeterminate;
    previous.terminal_observed = false;
    previous.observed_output_tokens = Some(42);
    let record = NativeRunRecord {
        request: NativeRequest {
            request_id: REQUEST.to_string(),
            principal_id: "agent:observation".to_string(),
            worker_generation,
            model: MODEL.to_string(),
            payload_digest: source.to_string(),
        },
        revision: 3,
        state: NativeReservationState::Indeterminate,
        dispatch: Some(NativeDispatch {
            thread_id: THREAD.to_string(),
            model_provider: PROVIDER.to_string(),
            context_digest: Digest32::of_bytes(b"context").to_string(),
            owner_context_digest: None,
            codex_payload_digest: Some(payload.to_string()),
            codex_request_digest: Some(request_digest(&intent).to_string()),
            app_server_version: Some(SERVER_VERSION.to_string()),
            protocol_id: Some(APP_SERVER_V2_PROTOCOL_ID.to_string()),
            codex_source_admission_digest: Some(source.to_string()),
            codex_home_digest: Some(home.to_string()),
            codex_connection_id: Some(7),
            codex_session_id: Some(SESSION.to_string()),
            codex_deadline_ms: Some(10_000),
            codex_authority_epoch: Some(1),
            codex_revocation_revision: Some(1),
            codex_revocation_head_sha256: Some(Digest32::of_bytes(b"revocation-head").to_string()),
            codex_authority_witness_sha256: Some(
                Digest32::of_bytes(b"authority-witness").to_string(),
            ),
        }),
        turn_id: Some(TURN.to_string()),
        cancel_requested: false,
        pre_dispatch_stop: None,
        owner_binding: None,
        owner_abort: None,
        terminal_owner: None,
        terminal_publication: None,
        dispatch_rejection: None,
        observation: Some(previous),
        execution_binding: None,
        protected_output: None,
        reconciliation: None,
        retirement: None,
    };
    Ok((record, intent))
}

fn turn(id: &str) -> Turn {
    Turn {
        id: id.to_string(),
        items: Vec::new(),
        items_view: TurnItemsView::Full,
        status: TurnStatus::Completed,
        error: None,
        started_at: None,
        completed_at: None,
        duration_ms: None,
    }
}

fn observed(turns: Vec<Turn>) -> Result<RemoteAppServerObservedResponse<ThreadReadResponse>> {
    let response = serde_json::from_value(json!({
        "thread": {
            "id": THREAD, "sessionId": SESSION, "preview": "",
            "ephemeral": true, "modelProvider": PROVIDER,
            "createdAt": 1, "updatedAt": 2, "recencyAt": 2,
            "status": {"type": "idle"}, "cwd": std::env::temp_dir(),
            "cliVersion": SERVER_VERSION, "source": "exec", "turns": turns
        }
    }))?;
    Ok(RemoteAppServerObservedResponse::from_test_response(
        response,
        "thread/read".to_string(),
        RequestId::Integer(20),
        /*connection_id*/ 99,
        Some(SERVER_VERSION.to_string()),
        Some(CODEX_HOME.to_string()),
    ))
}

#[test]
fn intelligence_terminal_publication_preserves_normalized_non_success_boundaries() -> Result<()> {
    for (boundary, expected) in [
        (NativeBoundaryStatus::Succeeded, AgentRunPhase::Succeeded),
        (NativeBoundaryStatus::Failed, AgentRunPhase::Failed),
        (NativeBoundaryStatus::TimedOut, AgentRunPhase::Failed),
        (NativeBoundaryStatus::Quarantined, AgentRunPhase::Failed),
        (NativeBoundaryStatus::Interrupted, AgentRunPhase::Cancelled),
        (NativeBoundaryStatus::Cancelled, AgentRunPhase::Cancelled),
    ] {
        let mut output = terminal();
        output.boundary_status = boundary;
        let before = output.clone();
        assert_eq!(intelligence_terminal_phase(&output)?, expected);
        assert_eq!(output, before);
    }
    Ok(())
}

#[test]
fn intelligence_terminal_publication_requires_authority_and_exact_terminal_correlation() {
    let mut cases = Vec::new();
    let mut output = terminal();
    output.terminal_observed = false;
    cases.push(output);
    for authority in [
        NativeOwnerAuthority::Unverified,
        NativeOwnerAuthority::Lost {
            reason: "owner fenced".to_string(),
        },
    ] {
        let mut output = terminal();
        output.owner_authority = authority;
        cases.push(output);
    }
    for correlation in [
        None,
        Some("0000000000000000000000000000000000000000000000000000000000000000".to_string()),
        Some("malformed".to_string()),
    ] {
        let mut output = terminal();
        output.codex_terminal_correlation_digest = correlation;
        cases.push(output);
    }
    let mut output = terminal();
    output.status = NativeRunStatus::Indeterminate;
    cases.push(output);
    let mut output = terminal();
    output.boundary_status = NativeBoundaryStatus::Indeterminate;
    cases.push(output);
    let mut output = terminal();
    output.status = NativeRunStatus::Failed;
    cases.push(output);
    let mut output = terminal();
    output.stop_reason = Some("local stop".to_string());
    cases.push(output);
    for output in cases {
        assert!(intelligence_terminal_phase(&output).is_err());
    }
}

#[test]
fn reconciliation_rejects_ambiguous_turn_identity_after_opaque_adapter() -> Result<()> {
    let (record, intent) = fixture()?;
    let mut matched = turn(TURN);
    matched
        .items
        .push(serde_json::from_value::<ThreadItem>(json!({
            "type": "userMessage", "id": "input:observation",
            "clientId": REQUEST, "content": input()
        }))?);
    matched
        .items
        .push(serde_json::from_value::<ThreadItem>(json!({
            "type": "agentMessage", "id": "answer:observation", "text": "observed terminal"
        }))?);
    let mut shadow = turn(TURN);
    shadow
        .items
        .push(serde_json::from_value::<ThreadItem>(json!({
            "type": "agentMessage", "id": "answer:other", "text": "unassigned output"
        }))?);
    let observed = observed(vec![shadow, matched.clone()])?;
    let receipt = adapt_observed_thread_read_reconciliation(&intent, REQUEST, &input(), &observed)?
        .ok_or("fixture did not produce an opaque terminal receipt")?;
    let turn_id = receipt
        .turn_id
        .as_ref()
        .ok_or("fixture receipt has no turn")?
        .as_str();
    assert_eq!(turn_id, TURN);
    let Err(error) = reconciled_turn(&record, &observed.response().thread.turns, turn_id) else {
        return Err("ambiguous turn identity was accepted".into());
    };
    assert_eq!(
        error.to_string(),
        "reconciled terminal receipt has an ambiguous turn identity"
    );
    let unique = vec![turn("unrelated:turn"), matched.clone()];
    assert_eq!(reconciled_turn(&record, &unique, TURN)?, &matched);
    assert!(reconciled_turn(&record, &unique, "missing:turn").is_err());
    Ok(())
}

#[test]
fn reconciliation_rejects_mixed_prior_assignments_before_reusing_usage() -> Result<()> {
    let (record, _) = fixture()?;
    let turns = vec![turn(TURN)];
    let previous = record
        .observation
        .clone()
        .ok_or("fixture observation is missing")?;
    let mut mismatches = Vec::new();
    let mut mismatch = previous.clone();
    mismatch.thread_id = "other:thread".to_string();
    mismatches.push(mismatch);
    let mut mismatch = previous.clone();
    mismatch.turn_id = "other:turn".to_string();
    mismatches.push(mismatch);
    let mut mismatch = previous.clone();
    mismatch.model = "other-model".to_string();
    mismatches.push(mismatch);
    let mut mismatch = previous.clone();
    mismatch.model_provider = "other-provider".to_string();
    mismatches.push(mismatch);
    let mut mismatch = previous.clone();
    mismatch.turn_id.clear();
    mismatches.push(mismatch);
    for previous in mismatches {
        let mut candidate = record.clone();
        candidate.observation = Some(previous);
        assert!(reconciled_turn(&candidate, &turns, TURN).is_err());
    }
    let mut wrong_turn = record.clone();
    wrong_turn.turn_id = Some("other:durable-turn".to_string());
    assert!(reconciled_turn(&wrong_turn, &turns, TURN).is_err());
    let mut missing_dispatch = record.clone();
    missing_dispatch.dispatch = None;
    assert!(reconciled_turn(&missing_dispatch, &turns, TURN).is_err());
    assert_eq!(reconciled_turn(&record, &turns, TURN)?, &turns[0]);
    let mut recovered = terminal();
    let mut expected = recovered.clone();
    expected.observed_output_tokens = previous.observed_output_tokens;
    retain_reconciled_native_facts(&mut recovered, record.observation.as_ref());
    assert_eq!(recovered, expected);
    let mut unknown = record.clone();
    unknown.observation = None;
    assert!(reconciled_turn(&unknown, &turns, TURN).is_ok());
    let mut prior_without_turn = previous;
    prior_without_turn.turn_id.clear();
    prior_without_turn.observed_output_tokens = None;
    unknown.observation = Some(prior_without_turn);
    assert!(reconciled_turn(&unknown, &turns, TURN).is_ok());
    Ok(())
}

#[test]
fn provider_terminal_digest_requires_terminal_observation_and_binds_full_output() {
    let mut output = terminal();
    output.terminal_observed = false;
    assert!(native_provider_terminal_digest_v1(&output).is_err());

    output.terminal_observed = true;
    let original = native_provider_terminal_digest_v1(&output).expect("terminal digest");
    assert!(!original.is_zero());

    output.output.push_str(" changed");
    let changed = native_provider_terminal_digest_v1(&output).expect("changed terminal digest");
    assert_ne!(original, changed);
}
