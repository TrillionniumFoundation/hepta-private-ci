use std::cell::Cell;
use std::error::Error;
use std::time::Duration;

use codex_hepta_contracts::AgentId;
use codex_hepta_matrix_protocol::MATRIX_BINDING_SCHEMA_VERSION;
use codex_hepta_matrix_protocol::MatrixBindingV1;
use codex_hepta_matrix_protocol::MatrixDeviceId;
use codex_hepta_matrix_protocol::MatrixHomeserverUrl;
use codex_hepta_matrix_protocol::MatrixRoomId;
use codex_hepta_matrix_protocol::MatrixUserId;
use codex_hepta_paths::HeptaAgentLayout;
use codex_hepta_paths::HeptaFleetRoot;
use matrix_sdk::SessionMeta;
use matrix_sdk::SessionTokens;
use pretty_assertions::assert_eq;

use super::MATRIX_STARTUP_TIMEOUT;
use super::MatrixSdkClient;
use super::MatrixSdkError;
use super::MatrixSession;
use super::MatrixSidecarConfig;
use super::load_session;
use super::persist_session;
use super::startup;
use super::startup::RequestFailure;

fn fixture() -> Result<(tempfile::TempDir, HeptaAgentLayout, MatrixSidecarConfig), Box<dyn Error>> {
    let root = tempfile::tempdir()?;
    let agent_id = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
    let layout = HeptaFleetRoot::parse(root.path().canonicalize()?)?
        .layout()
        .agent(&agent_id);
    let config = MatrixSidecarConfig {
        binding: MatrixBindingV1 {
            schema_version: MATRIX_BINDING_SCHEMA_VERSION,
            agent_id,
            revision: 1,
            homeserver: MatrixHomeserverUrl::parse("https://example.test")?,
            expected_mxid: MatrixUserId::parse("@deadline:example.test")?,
            expected_device_id: MatrixDeviceId::parse("DEADLINE")?,
            allowed_rooms: vec![MatrixRoomId::parse("!deadline:example.test")?],
            allowed_senders: vec![MatrixUserId::parse("@owner:example.test")?],
            require_explicit_mention: true,
        },
        matrix_generation: 1,
        sync_timeline_limit: 32,
        sync_timeout: Duration::from_secs(/*secs*/ 1),
    };
    config.validate(&layout)?;
    Ok((root, layout, config))
}

#[tokio::test]
async fn fresh_login_cannot_renew_expired_startup_budget() -> Result<(), Box<dyn Error>> {
    let (_root, layout, config) = fixture()?;
    let result = MatrixSdkClient::login_password_until(
        &layout,
        config,
        "must not be sent after the original startup deadline",
        Some("full-strength human passphrase"),
        /*device_display_name*/ None,
        tokio::time::Instant::now(),
    )
    .await;
    assert!(matches!(
        result,
        Err(MatrixSdkError::Initialization {
            stage: "login_password.build.timeout",
            source: None,
        })
    ));
    assert!(!layout.matrix_root().exists());
    Ok(())
}

#[tokio::test]
async fn expired_authentication_does_not_poll_the_request() {
    let polled = Cell::new(/*value*/ false);
    let result = startup::request_until(tokio::time::Instant::now(), async {
        polled.set(/*val*/ true);
        Ok::<_, ()>("a request must not start after its startup budget")
    })
    .await;
    assert!(matches!(result, Err(RequestFailure::Expired)));
    assert!(!polled.get());
}

#[tokio::test]
async fn authentication_returning_late_ready_cannot_activate_a_session() {
    let polled = Cell::new(/*value*/ false);
    let startup_deadline = tokio::time::Instant::now() + Duration::from_secs(/*secs*/ 1);
    let result = startup::request_until(startup_deadline, async {
        polled.set(/*val*/ true);
        // Model a synchronous SDK operation that returns Ready in its first
        // poll, after the shared deadline. Tokio's timer cannot preempt it.
        std::thread::sleep(Duration::from_millis(/*millis*/ 1_100));
        Ok::<_, ()>("late session")
    })
    .await;
    assert!(polled.get());
    assert!(matches!(result, Err(RequestFailure::Expired)));
}

#[tokio::test]
async fn expired_finalization_rejects_success_without_erasing_a_written_session()
-> Result<(), Box<dyn Error>> {
    let (_root, layout, config) = fixture()?;
    let sidecar = startup::build_until(
        &layout,
        config,
        Some("full-strength human passphrase"),
        tokio::time::Instant::now() + MATRIX_STARTUP_TIMEOUT,
        "test.finalization.build.timeout",
    )
    .await
    .map_err(|error| format!("build finalization fixture: {error}"))?;
    let session = MatrixSession {
        meta: SessionMeta {
            user_id: "@deadline:example.test".try_into()?,
            device_id: "DEADLINE".into(),
        },
        tokens: SessionTokens {
            access_token: "local-deadline-test-access-token".to_string(),
            refresh_token: Some("local-deadline-test-refresh-token".to_string()),
        },
    };
    let startup_deadline = tokio::time::Instant::now();
    persist_session(sidecar.paths.session(), &session)
        .map_err(|error| format!("persist session before finalization: {error}"))?;
    assert!(matches!(
        startup::finish(&sidecar, startup_deadline),
        Err(MatrixSdkError::Initialization {
            stage: "startup.finalize.deadline",
            source: None,
        })
    ));
    assert_eq!(
        load_session(sidecar.paths.session())
            .map_err(|error| format!("reload session after finalization: {error}"))?,
        Some(session)
    );
    assert!(sidecar.client.user_id().is_none());
    Ok(())
}

#[tokio::test]
async fn sdk_020_cache_is_ready_before_finalization_without_authorizing_a_session()
-> Result<(), Box<dyn Error>> {
    let (_root, layout, config) = fixture()?;
    let sidecar = startup::build_until(
        &layout,
        config,
        Some("full-strength human passphrase"),
        tokio::time::Instant::now() + MATRIX_STARTUP_TIMEOUT,
        "test.event_cache.build.timeout",
    )
    .await?;
    assert!(sidecar.client.event_cache().is_some());
    sidecar.enable_event_cache()?;
    sidecar.enable_event_cache()?;
    assert!(sidecar.client.user_id().is_none());
    assert!(matches!(
        startup::finish(
            &sidecar,
            tokio::time::Instant::now() + MATRIX_STARTUP_TIMEOUT,
        ),
        Err(MatrixSdkError::Authentication)
    ));
    assert!(!sidecar.paths.session().exists());
    Ok(())
}

#[tokio::test]
async fn sdk_020_disabled_cache_cannot_report_readiness() -> Result<(), Box<dyn Error>> {
    let (_root, layout, config) = fixture()?;
    let paths = super::MatrixSdkPaths::prepare(&layout, &config)?;
    let client = matrix_sdk::Client::builder()
        .homeserver_url(config.binding.homeserver.as_str())
        .with_event_cache(false)
        .build()
        .await?;
    let sidecar = MatrixSdkClient {
        client,
        config,
        paths,
        sync_fenced: std::sync::atomic::AtomicBool::new(false),
    };
    assert!(sidecar.client.event_cache().is_none());
    assert!(matches!(
        sidecar.enable_event_cache(),
        Err(MatrixSdkError::Initialization {
            stage: "event_cache.unavailable",
            source: None,
        })
    ));
    assert!(sidecar.client.user_id().is_none());
    assert!(!sidecar.paths.session().exists());
    Ok(())
}
