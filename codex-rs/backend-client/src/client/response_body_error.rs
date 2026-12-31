use codex_http_client::HttpError;
use http::StatusCode;
use std::fmt;

/// A received HTTP status remains available when reading its body fails.
#[derive(Debug)]
pub(super) struct ResponseBodyError {
    pub(super) status: StatusCode,
    method: String,
    url: String,
    content_type: String,
    source: HttpError,
}

impl ResponseBodyError {
    pub(super) fn new(
        method: &str,
        url: &str,
        status: StatusCode,
        content_type: &str,
        source: HttpError,
    ) -> Self {
        Self {
            status,
            method: method.to_string(),
            url: url.to_string(),
            content_type: content_type.to_string(),
            source,
        }
    }
}

impl fmt::Display for ResponseBodyError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(
            f,
            "Failed reading response body for {} {}: {}; content-type={}",
            self.method, self.url, self.status, self.content_type,
        )
    }
}

impl std::error::Error for ResponseBodyError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        Some(&self.source)
    }
}
