use super::*;
use crate::auth::AuthError;
use crate::auth::AuthProvider;
use crate::auth::AuthProviderFuture;
use crate::provider::RetryConfig;
use codex_client::Request;
use codex_client::Response;
use codex_client::StreamResponse;
use codex_client::TransportError;
use http::StatusCode;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Duration;

struct CurrentGuard {
    current: Arc<AtomicU64>,
    checks: Arc<AtomicUsize>,
}
impl RequestDispatchGuard for CurrentGuard {
    fn revalidate(&self) -> Result<(), String> {
        self.checks.fetch_add(1, Ordering::SeqCst);
        if self.current.load(Ordering::SeqCst) == 1 {
            Ok(())
        } else {
            Err("configuration changed".into())
        }
    }
}

struct AwaitingAuth {
    current: Arc<AtomicU64>,
    change: bool,
    fail: bool,
}
impl AuthProvider for AwaitingAuth {
    fn add_auth_headers(&self, _headers: &mut HeaderMap) {}
    fn apply_auth(&self, request: Request) -> AuthProviderFuture<'_> {
        Box::pin(async move {
            tokio::task::yield_now().await;
            if self.change {
                self.current.store(2, Ordering::SeqCst);
            }
            if self.fail {
                return Err(AuthError::Build("original auth rejection".into()));
            }
            Ok(request)
        })
    }
}

struct CountingTransport {
    calls: Arc<AtomicUsize>,
    current: Arc<AtomicU64>,
    fail_first: bool,
    change_after_first: bool,
}
impl HttpTransport for CountingTransport {
    async fn execute(&self, _request: Request) -> Result<Response, TransportError> {
        Err(TransportError::Build("unexpected unary transport".into()))
    }
    async fn stream(&self, _request: Request) -> Result<StreamResponse, TransportError> {
        let count = self.calls.fetch_add(1, Ordering::SeqCst);
        if count == 0 && self.fail_first {
            if self.change_after_first {
                self.current.store(2, Ordering::SeqCst);
            }
            return Err(TransportError::Network(
                "retryable first transport failure".into(),
            ));
        }
        Ok(StreamResponse {
            status: StatusCode::OK,
            headers: HeaderMap::new(),
            bytes: Box::pin(futures::stream::empty()),
        })
    }
}

fn provider() -> Provider {
    Provider {
        name: "test-provider".into(),
        base_url: "https://example.invalid/v1".into(),
        query_params: None,
        headers: HeaderMap::new(),
        retry: RetryConfig {
            max_attempts: 1,
            base_delay: Duration::ZERO,
            retry_429: false,
            retry_5xx: false,
            retry_transport: true,
        },
        stream_idle_timeout: Duration::from_secs(1),
    }
}

fn request() -> ResponsesApiRequest {
    ResponsesApiRequest {
        model: "test-model".into(),
        instructions: String::new(),
        input: Vec::new(),
        tools: None,
        tool_choice: "auto".into(),
        parallel_tool_calls: false,
        reasoning: None,
        store: false,
        stream: true,
        stream_options: None,
        include: Vec::new(),
        service_tier: None,
        prompt_cache_key: None,
        text: None,
        client_metadata: None,
    }
}

#[tokio::test]
async fn current_configuration_is_checked_after_auth_await_before_http_invocation() {
    for fail in [false, true] {
        let current = Arc::new(AtomicU64::new(1));
        let checks = Arc::new(AtomicUsize::new(0));
        let calls = Arc::new(AtomicUsize::new(0));
        let client = ResponsesClient::new(
            CountingTransport {
                calls: Arc::clone(&calls),
                current: Arc::clone(&current),
                fail_first: false,
                change_after_first: false,
            },
            provider(),
            Arc::new(AwaitingAuth {
                current: Arc::clone(&current),
                change: true,
                fail,
            }),
        )
        .with_dispatch_guard(Arc::new(CurrentGuard {
            current,
            checks: Arc::clone(&checks),
        }));
        let witness = RequestDispatchMetadata::new();
        let result = client
            .stream_request_single_attempt(request(), ResponsesOptions::default(), witness.clone())
            .await;
        let Err(ApiError::Transport(TransportError::Build(message))) = result else {
            panic!("must reject before transport")
        };
        assert_eq!(
            message,
            if fail {
                "original auth rejection"
            } else {
                "configuration changed"
            }
        );
        assert_eq!(checks.load(Ordering::SeqCst), usize::from(!fail));
        assert_eq!(calls.load(Ordering::SeqCst), 0);
        assert!(!witness.transport_invoked());
    }
}

#[tokio::test]
async fn ordinary_http_retry_policy_is_preserved_but_old_observation_cannot_refresh() {
    for change_after_first in [false, true] {
        let current = Arc::new(AtomicU64::new(1));
        let checks = Arc::new(AtomicUsize::new(0));
        let calls = Arc::new(AtomicUsize::new(0));
        let client = ResponsesClient::new(
            CountingTransport {
                calls: Arc::clone(&calls),
                current: Arc::clone(&current),
                fail_first: true,
                change_after_first,
            },
            provider(),
            Arc::new(AwaitingAuth {
                current: Arc::clone(&current),
                change: false,
                fail: false,
            }),
        )
        .with_dispatch_guard(Arc::new(CurrentGuard {
            current,
            checks: Arc::clone(&checks),
        }));
        let result = client
            .stream_request(request(), ResponsesOptions::default())
            .await;
        assert_eq!(result.is_err(), change_after_first);
        assert_eq!(checks.load(Ordering::SeqCst), 2);
        assert_eq!(
            calls.load(Ordering::SeqCst),
            if change_after_first { 1 } else { 2 }
        );
    }
}

#[derive(Debug)]
struct ChangingEncodedObserver(Arc<AtomicU64>);
impl EncodedRequestBodyObserver for ChangingEncodedObserver {
    fn observe_encoded_body<'a>(
        &'a self,
        body: &'a [u8],
    ) -> futures::future::BoxFuture<'a, Result<(), String>> {
        Box::pin(async move {
            let value: serde_json::Value =
                serde_json::from_slice(body).expect("actual canonical encoded body");
            assert_eq!(value["model"], "test-model");
            tokio::task::yield_now().await;
            self.0.store(2, Ordering::SeqCst);
            Ok(())
        })
    }
}

#[tokio::test]
async fn current_configuration_is_rechecked_after_exact_encoded_observer() {
    let current = Arc::new(AtomicU64::new(1));
    let calls = Arc::new(AtomicUsize::new(0));
    let client = ResponsesClient::new(
        CountingTransport {
            calls: Arc::clone(&calls),
            current: Arc::clone(&current),
            fail_first: false,
            change_after_first: false,
        },
        provider(),
        Arc::new(AwaitingAuth {
            current: Arc::clone(&current),
            change: false,
            fail: false,
        }),
    )
    .with_dispatch_guard(Arc::new(CurrentGuard {
        current: Arc::clone(&current),
        checks: Arc::new(AtomicUsize::new(0)),
    }));
    let options = ResponsesOptions {
        encoded_body_observer: Some(Arc::new(ChangingEncodedObserver(current))),
        ..Default::default()
    };
    assert!(client.stream_request(request(), options).await.is_err());
    assert_eq!(calls.load(Ordering::SeqCst), 0);
}
