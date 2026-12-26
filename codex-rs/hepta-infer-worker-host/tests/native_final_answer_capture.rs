#![cfg(unix)]

use std::collections::BTreeSet;
use std::error::Error as StdError;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::time::Duration;

use codex_app_server_protocol::TurnCompletedNotification;
use codex_app_server_protocol::TurnItemsView;
use codex_hepta_agentd::test_support::CognitiveTestHost;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_worker_host::final_use_authorizer::FinalUseAuthorizerConfig;
use codex_hepta_infer_worker_host::final_use_authorizer::UnixFinalUseAuthorizer;
use codex_hepta_infer_worker_host::native_app_server::AppServerModelDriver;
use codex_hepta_infer_worker_host::native_app_server::NativeAdmission;
use codex_hepta_infer_worker_host::native_app_server::NativeFinalAnswerRejectionV1;
use codex_hepta_infer_worker_host::native_app_server::NativeTurnCaptureCapacityV1;
use codex_hepta_infer_worker_host::native_app_server::NativeTurnObservationOwnerV1;
use codex_hepta_infer_worker_host::native_app_server::NativeWorkerConfig;
use core_test_support::responses;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use serde_json::Value;
use serde_json::json;
use tokio::net::UnixListener;
use tokio::time::timeout;
use tokio_util::sync::CancellationToken;

#[path = "../src/final_use_issuer_test_support.rs"]
mod issuer_fixture;

type Result<T> = std::result::Result<T, Box<dyn StdError + Send + Sync>>;
const MODEL: &str = "mock-final-answer-model";
const PROMPT: &str = "choose one task action from the supplied two choices";
const CHOICE: &str = "{\"action\":\"left\"}";

fn message_events(id: &str, text: &str, phase: Option<&str>) -> Vec<Value> {
    let mut started = responses::ev_message_item_added(id, "");
    let mut completed = responses::ev_assistant_message(id, text);
    if let Some(phase) = phase {
        started["item"]["phase"] = json!(phase);
        completed["item"]["phase"] = json!(phase);
    }
    vec![started, responses::ev_output_text_delta(text), completed]
}

fn response(id: &str, messages: &[(&str, &str, Option<&str>)]) -> String {
    let mut events = vec![responses::ev_response_created(id)];
    for (item, text, phase) in messages {
        events.extend(message_events(item, text, *phase));
    }
    events.push(responses::ev_completed(id));
    responses::sse(events)
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn native_driver_captures_live_final_items_through_summary_and_refuses_unknown_or_ambiguous_turns()
-> Result<()> {
    let provider = responses::start_mock_server().await;
    let calls = responses::mount_sse_sequence(
        &provider,
        vec![
            response(
                "explicit-final",
                &[
                    ("comment", "working first", Some("commentary")),
                    ("answer", CHOICE, Some("final_answer")),
                ],
            ),
            response("unknown-phase", &[("legacy-answer", CHOICE, None)]),
            response(
                "ambiguous-final",
                &[
                    ("first-final", CHOICE, Some("final_answer")),
                    (
                        "second-final",
                        "{\"action\":\"right\"}",
                        Some("final_answer"),
                    ),
                ],
            ),
            responses::sse_failed("failed-turn", "invalid_prompt", "synthetic rejected prompt"),
        ],
    )
    .await;
    // Keep Unix sockets in an existing absolute disk root, as in the current
    // process-bound issuer fixture. Canonicalize before exercising real guards.
    let socket_tmp = std::env::var_os("HEPTA_TEST_SOCKET_TMPDIR")
        .or_else(|| std::env::var_os("HEPTA_NATIVE_CAPTURE_TEST_TMPDIR"))
        .or_else(|| std::env::var_os("CODEX_BAZEL_LINUX_SOCKET_TMPDIR"))
        .map(PathBuf::from)
        .unwrap_or_else(|| PathBuf::from("/tmp"));
    if !socket_tmp.is_absolute() {
        return Err("native capture fixture requires an absolute socket root".into());
    }
    let temporary = tempfile::Builder::new()
        .prefix("hw")
        .tempdir_in(socket_tmp.canonicalize()?)?;
    std::fs::set_permissions(temporary.path(), std::fs::Permissions::from_mode(0o700))?;
    let root = temporary.path().canonicalize()?;
    let codex = if let Some(path) = std::env::var_os("HEPTA_COGNITIVE_TEST_CODEX_EXE") {
        PathBuf::from(path)
    } else if codex_utils_cargo_bin::runfiles_available() {
        codex_utils_cargo_bin::resolve_bazel_runfile(Some("codex-rs/cli"), Path::new("codex"))?
    } else {
        codex_utils_cargo_bin::cargo_bin("codex")?
    };
    let host = CognitiveTestHost::start(
        root.join("h"),
        AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?,
        MODEL,
        &format!("{}/v1", provider.uri()),
        &codex,
    )
    .await?;

    // The independent signer is a synthetic test fixture; production workers
    // retain the existing authority requirement and never receive its key.
    let signer = SigningKey::from_bytes(&[81; 32]);
    let socket = root.join("authority.sock");
    let listener = UnixListener::bind(&socket)?;
    std::fs::set_permissions(&socket, std::fs::Permissions::from_mode(0o600))?;
    let config_path = root.join("authority.json");
    std::fs::write(
        &config_path,
        serde_json::to_vec(&FinalUseAuthorizerConfig {
            issuer_socket: socket,
            issuer_uid: rustix::process::geteuid().as_raw(),
            signer_id: "authority-owner".into(),
            verifying_key: signer.verifying_key().to_bytes(),
            authority_state_dir: root.join("authority-state"),
            authority_epoch: 9,
            revocation_revision: 1,
            revoked_grant_ids: BTreeSet::new(),
            issuer_timeout_ms: 30_000,
            issuer_process_identity: None,
        })?,
    )?;
    std::fs::set_permissions(&config_path, std::fs::Permissions::from_mode(0o600))?;
    let issuer = tokio::spawn(async move {
        for nonce in 1..=4 {
            let (stream, _) =
                timeout(Duration::from_secs(/*secs*/ 40), listener.accept()).await??;
            let (reader, writer) = stream.into_split();
            issuer_fixture::serve_connection(
                reader,
                writer,
                Some(&signer),
                FinalUseRevocations {
                    authority_epoch: 9,
                    revision: 1,
                    revoked_grant_ids: BTreeSet::new(),
                },
                nonce,
                /*denial_reason*/ None,
            )
            .await?;
        }
        Ok::<(), Box<dyn StdError + Send + Sync>>(())
    });
    let authorizer = Arc::new(UnixFinalUseAuthorizer::open(&config_path)?);
    let make_owner = || {
        NativeTurnObservationOwnerV1::new(
            host.agent_id().clone(),
            /*generation*/ 1,
            MODEL.into(),
            NativeTurnCaptureCapacityV1 {
                maximum_records: 3,
                maximum_payload_bytes: 2 * 1024 * 1024,
            },
        )
        .map(NativeTurnObservationOwnerV1::with_final_answer_capture)
    };
    let owner = Arc::new(make_owner()?);
    let make_driver =
        |observations: Arc<NativeTurnObservationOwnerV1>| -> Result<AppServerModelDriver> {
            AppServerModelDriver::new(NativeWorkerConfig {
                agentd_socket: host.control_socket().to_path_buf(),
                agent_id: host.agent_id().clone(),
                generation: 1,
                model: MODEL.into(),
                timeout: Duration::from_secs(/*secs*/ 20),
            })?
            .with_turn_start_authorizer(authorizer.clone())
            .with_observation_owner(observations)
        };
    let driver = make_driver(owner.clone())?;
    let mut control =
        DurableInferenceControl::open(root.join("journal.json"), /*capacity*/ 16_384)?;
    let admission = |id: &str| NativeAdmission {
        request_id: id.into(),
        maximum_in_flight: 1,
    };
    let cancel = CancellationToken::new();
    let fresh = driver
        .run(
            &mut control,
            admission("explicit-turn"),
            PROMPT.into(),
            /*context_query*/ None,
            &cancel,
        )
        .await?;
    assert!(fresh.succeeded());
    let actual = owner
        .get("explicit-turn")?
        .ok_or("missing real observation")?;
    let final_answer = actual
        .final_answer()
        .map_err(|reason| format!("live final answer rejected: {reason:?}"))?;
    assert_eq!(final_answer.text(), CHOICE);
    assert_eq!(final_answer.item_id(), "answer");
    assert_eq!(final_answer.observed_turn_digest(), actual.digest());
    assert!(fresh.output.contains("working first"));
    assert_ne!(fresh.output, final_answer.text());
    let terminal: TurnCompletedNotification = serde_json::from_slice(actual.terminal_payload())?;
    assert_eq!(terminal.turn.items_view, TurnItemsView::Summary);
    assert_eq!(
        terminal.turn.items.as_slice(),
        std::slice::from_ref(final_answer.item())
    );
    assert_eq!(calls.requests().len(), 1);

    // A fresh owner around a durable replay must not gain a message stream or
    // final-answer value, nor cause another issuer or provider call.
    let replay_owner = Arc::new(make_owner()?);
    let replay = make_driver(replay_owner.clone())?
        .run(
            &mut control,
            admission("explicit-turn"),
            PROMPT.into(),
            /*context_query*/ None,
            &cancel,
        )
        .await?;
    assert_eq!(replay, fresh);
    assert!(replay_owner.get("explicit-turn")?.is_none());
    assert_eq!(calls.requests().len(), 1);

    for (id, expected) in [
        ("unknown-turn", NativeFinalAnswerRejectionV1::UnknownPhase),
        (
            "ambiguous-turn",
            NativeFinalAnswerRejectionV1::MultipleFinalAnswers,
        ),
    ] {
        let result = driver
            .run(
                &mut control,
                admission(id),
                PROMPT.into(),
                /*context_query*/ None,
                &cancel,
            )
            .await?;
        assert!(
            result.succeeded(),
            "capture refusal cannot replace model success"
        );
        let actual = owner.get(id)?.ok_or("missing settled observation")?;
        assert_eq!(actual.final_answer().unwrap_err(), expected);
    }
    assert_eq!(owner.final_answer_refusals()?, 2);
    assert_eq!(calls.requests().len(), 3);
    let failed = driver
        .run(
            &mut control,
            admission("failed-turn"),
            PROMPT.into(),
            /*context_query*/ None,
            &cancel,
        )
        .await?;
    assert!(failed.terminal_observed);
    assert!(!failed.succeeded());
    assert!(owner.get("failed-turn")?.is_none());
    assert_eq!(owner.capacity_refusals()?, 0);
    assert_eq!(owner.final_answer_refusals()?, 2);
    assert_eq!(calls.requests().len(), 4);
    timeout(Duration::from_secs(/*secs*/ 5), issuer).await???;
    host.shutdown().await;
    Ok(())
}
