#![allow(clippy::expect_used)]

use codex_client::CodexHttpClient;
use codex_client::Request;
use codex_client::RequestCompression;
use codex_client::RetryOn;
use codex_client::RetryPolicy;
use codex_client::TransportError;
use codex_client::run_with_retry;
use http::HeaderMap;
use http::Method;
use http::StatusCode;
use pretty_assertions::assert_eq;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Duration;

#[allow(dead_code)]
#[path = "fixtures/request_retry_original.rs"]
mod original;

// The immutable original's telemetry macro resolves its own operation type.
use original::RetryOperation;

fn flags(bits: u8) -> RetryOn {
    RetryOn {
        retry_429: bits & 1 != 0,
        retry_5xx: bits & 2 != 0,
        retry_transport: bits & 4 != 0,
    }
}

#[tokio::test]
async fn complete_original_retry_owner_agrees_across_status_flags_and_u64_budgets()
-> Result<(), TransportError> {
    let mut errors = (100..=999)
        .map(|status| TransportError::Http {
            status: StatusCode::from_u16(status).expect("valid complete HTTP status domain"),
            url: Some("https://example.invalid/original".into()),
            headers: Some(HeaderMap::new()),
            body: Some("original error payload".into()),
        })
        .collect::<Vec<_>>();
    errors.extend([
        TransportError::RetryLimit,
        TransportError::Timeout,
        TransportError::Network("offline".into()),
        TransportError::Build("invalid request".into()),
    ]);
    // This invalid URL fails during request construction and makes no network
    // request. The original policy classifies the Connection variant itself.
    let connection = CodexHttpClient::new(Default::default())
        .get("not a URL")
        .send()
        .await
        .expect_err("invalid URL must fail before network dispatch");
    errors.push(TransportError::Connection(connection));
    let budgets = [
        (0, 0),
        (0, 1),
        (1, 1),
        (1, 2),
        (1_u64 << 32, (1_u64 << 32) + 1),
        (u64::MAX - 1, u64::MAX),
        (u64::MAX, u64::MAX),
        (u64::MAX, 0),
    ];
    for bits in 0..8 {
        let current = flags(bits);
        let reference = original::RetryOn {
            retry_429: current.retry_429,
            retry_5xx: current.retry_5xx,
            retry_transport: current.retry_transport,
        };
        for error in &errors {
            for (attempt, maximum) in budgets {
                let expected = if reference.should_retry(error, attempt, maximum) {
                    Some(attempt + 1)
                } else {
                    None
                };
                assert_eq!(
                    current.next_retry_attempt(error, attempt, maximum)?,
                    expected,
                    "bits={bits}; attempt={attempt}; maximum={maximum}; error={error:?}"
                );
            }
        }
    }
    Ok(())
}

#[derive(Clone, Copy)]
enum Owner {
    Current,
    Original,
}

#[derive(Clone, Copy)]
enum Failure {
    Timeout,
    Build,
    RateLimit,
    ServerError,
    NonstandardStatus,
}

impl Failure {
    fn error(self) -> TransportError {
        match self {
            Self::Timeout => TransportError::Timeout,
            Self::Build => TransportError::Build("request could not be built".into()),
            Self::RateLimit | Self::ServerError | Self::NonstandardStatus => {
                let status = match self {
                    Self::RateLimit => StatusCode::TOO_MANY_REQUESTS,
                    Self::ServerError => StatusCode::SERVICE_UNAVAILABLE,
                    Self::NonstandardStatus => {
                        StatusCode::from_u16(600).expect("valid nonstandard status")
                    }
                    Self::Timeout | Self::Build => unreachable!("outer HTTP variant"),
                };
                TransportError::Http {
                    status,
                    url: Some("https://example.invalid/retry".into()),
                    headers: Some(HeaderMap::new()),
                    body: Some("preserved terminal body".into()),
                }
            }
        }
    }
}

async fn observe_run(
    owner: Owner,
    bits: u8,
    maximum: u64,
    success_at: Option<u64>,
    failure: Failure,
) -> (Result<u64, String>, Vec<u64>, usize) {
    let made = Arc::new(AtomicUsize::new(0));
    let attempts = Arc::new(Mutex::new(Vec::new()));
    let make_req = || {
        made.fetch_add(1, Ordering::SeqCst);
        Request {
            method: Method::POST,
            url: "https://example.invalid/retry".into(),
            headers: HeaderMap::new(),
            body: None,
            compression: RequestCompression::None,
            timeout: None,
        }
    };
    let op = |req: Request, attempt: u64| {
        let attempts = Arc::clone(&attempts);
        async move {
            assert_eq!(req.method, Method::POST);
            assert_eq!(req.url, "https://example.invalid/retry");
            attempts.lock().expect("record attempts").push(attempt);
            if success_at == Some(attempt) {
                Ok(attempt)
            } else {
                Err(failure.error())
            }
        }
    };
    let current = flags(bits);
    let result = match owner {
        Owner::Current => {
            run_with_retry(
                RetryPolicy {
                    max_attempts: maximum,
                    base_delay: Duration::ZERO,
                    retry_on: current,
                },
                make_req,
                op,
            )
            .await
        }
        Owner::Original => {
            original::run_with_retry(
                original::RetryPolicy {
                    max_attempts: maximum,
                    base_delay: Duration::ZERO,
                    retry_on: original::RetryOn {
                        retry_429: current.retry_429,
                        retry_5xx: current.retry_5xx,
                        retry_transport: current.retry_transport,
                    },
                },
                make_req,
                op,
            )
            .await
        }
    };
    let observed = attempts.lock().expect("read attempts").clone();
    (
        result.map_err(|error| error.to_string()),
        observed,
        made.load(Ordering::SeqCst),
    )
}

#[tokio::test]
async fn ordinary_request_loop_matches_complete_original_effects() {
    for bits in [0, 1, 2, 4, 7] {
        for maximum in [0, 1, 3] {
            for success_at in [None, Some(0), Some(2)] {
                for failure in [
                    Failure::Timeout,
                    Failure::Build,
                    Failure::RateLimit,
                    Failure::ServerError,
                    Failure::NonstandardStatus,
                ] {
                    let current =
                        observe_run(Owner::Current, bits, maximum, success_at, failure).await;
                    let original =
                        observe_run(Owner::Original, bits, maximum, success_at, failure).await;
                    assert_eq!(current, original);
                    assert_eq!(current.1.len(), current.2);
                    assert!(!current.1.is_empty());
                    assert!(current.1.len() as u64 <= maximum + 1);
                }
            }
        }
    }
}
