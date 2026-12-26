use codex_http_client::Request;
use codex_http_client::TransportError;
use rand::Rng;
use std::future::Future;
use std::time::Duration;

#[derive(Debug, Clone)]
pub struct RetryPolicy {
    pub max_attempts: u64,
    pub base_delay: Duration,
    pub retry_on: RetryOn,
}

#[derive(Debug, Clone)]
pub struct RetryOn {
    pub retry_429: bool,
    pub retry_5xx: bool,
    pub retry_transport: bool,
}

impl RetryOn {
    /// Selects the next retry index, or stops when the error or budget forbids it.
    ///
    /// The maximum is a retry index: zero still permits the initial request.
    /// Native boundary failures are errors and must not be converted into a
    /// normal stop or another transport attempt.
    pub fn next_retry_attempt(
        &self,
        err: &TransportError,
        attempt: u64,
        max_attempts: u64,
    ) -> Result<Option<u64>, TransportError> {
        #[cfg(feature = "hia-native")]
        {
            crate::hia_request_retry::next_attempt(self, err, attempt, max_attempts)
        }
        #[cfg(not(feature = "hia-native"))]
        {
            if attempt >= max_attempts {
                return Ok(None);
            }
            let retry = match err {
                TransportError::Http { status, .. } => {
                    (self.retry_429 && status.as_u16() == 429)
                        || (self.retry_5xx && status.is_server_error())
                }
                TransportError::Timeout
                | TransportError::Connection(_)
                | TransportError::Network(_) => self.retry_transport,
                TransportError::Build(_) | TransportError::RetryLimit => false,
            };
            Ok(retry.then_some(attempt + 1))
        }
    }
}

pub fn backoff(base: Duration, attempt: u64) -> Duration {
    if attempt == 0 {
        return base;
    }
    let exp = 2u64.saturating_pow(attempt as u32 - 1);
    let millis = base.as_millis() as u64;
    let raw = millis.saturating_mul(exp);
    let jitter: f64 = rand::rng().random_range(0.9..1.1);
    Duration::from_millis((raw as f64 * jitter) as u64)
}

/// Identifies a retry path and its associated trace-event layer.
#[derive(Debug, Clone, Copy)]
pub enum RetryOperation {
    HttpRequest,
    Sampling,
    RemoteCompactionV2,
}

/// Emits retry telemetry at the caller's source location without adding it to normal OTEL logs.
#[macro_export]
macro_rules! record_retry {
    ($attempt:expr, $delay:expr, $operation:expr $(,)?) => {{
        let (layer, operation) = match $operation {
            $crate::RetryOperation::HttpRequest => ("http", "request"),
            $crate::RetryOperation::Sampling => ("stream", "sampling"),
            $crate::RetryOperation::RemoteCompactionV2 => ("stream", "remote_compaction_v2"),
        };

        ::tracing::event!(
            target: "codex_otel.trace_safe",
            ::tracing::Level::TRACE,
            event.name = "codex.retry",
            retry.attempt = $attempt,
            retry.delay_ms = ($delay).as_millis() as u64,
            retry.layer = layer,
            retry.operation = operation,
        );
    }};
}

pub async fn run_with_retry<T, F, Fut>(
    policy: RetryPolicy,
    mut make_req: impl FnMut() -> Request,
    op: F,
) -> Result<T, TransportError>
where
    F: Fn(Request, u64) -> Fut,
    Fut: Future<Output = Result<T, TransportError>>,
{
    let mut attempt = 0;
    loop {
        let req = make_req();
        match op(req, attempt).await {
            Ok(resp) => return Ok(resp),
            Err(err) => {
                let Some(retry_attempt) =
                    policy
                        .retry_on
                        .next_retry_attempt(&err, attempt, policy.max_attempts)?
                else {
                    return Err(err);
                };
                let delay = backoff(policy.base_delay, retry_attempt);
                crate::record_retry!(retry_attempt, delay, RetryOperation::HttpRequest);
                tokio::time::sleep(delay).await;
                attempt = retry_attempt;
            }
        }
    }
}
