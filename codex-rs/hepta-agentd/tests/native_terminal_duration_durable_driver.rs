#![cfg(unix)]
//! Real public daemon/driver/journal/Observer flow with a local fixture provider.
//! Explicit synthetic labels exercise source plumbing, not learned usefulness.
use codex_hepta_agentd::SharedTerminalRuntimeRecoveryV1;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_worker_host::native_app_server::*;
use codex_hepta_types::AuthorityPosture;
use core_test_support::responses;
use std::sync::Arc;
use std::sync::atomic::Ordering;
use std::time::Duration;
use tokio_util::sync::CancellationToken;

type TestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;
#[path = "support/native_capture_effect.rs"]
mod effect;
#[path = "support/native_capture_observer_endpoint.rs"]
mod endpoint;
#[path = "support/native_capture_driver_host.rs"]
mod host;
#[path = "support/native_capture_observer.rs"]
mod observer;
#[path = "../src/native_terminal_owners_test_support.rs"]
mod owners;
#[path = "support/native_capture_durable_response.rs"]
mod response;

// CODEX_HOME is a process OnceLock: exactly one Host::start per binary.
#[path = "support/native_terminal_duration_cases.rs"]
mod cases;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn live_terminal_has_one_correlated_duration_and_current_signed_label() -> TestResult<()> {
    cases::live_capture(
        observer::ObserverMode::SyntheticTerminal,
        /*has_label*/ true,
    )
    .await
}
