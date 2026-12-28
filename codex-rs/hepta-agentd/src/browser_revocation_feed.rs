//! Opt-in trusted-host revocation updates for the browser authority.
//!
//! The feed never obtains authority from a provider response. Its private
//! directory is supplied by the host, and the existing FinalUseAuthority owns
//! persistence, monotonicity, dispatch exclusion and the external frontier.
//! This module does not install a browser admission path. A host must propagate
//! refresh failures at its admission boundary; polling success alone is not an
//! authorization token or a guarantee about a later dispatch.

use std::collections::BTreeSet;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::Condvar;
use std::sync::Mutex;
use std::thread;
use std::thread::JoinHandle;
use std::time::Duration;

use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseError;
use codex_hepta_contracts::FinalUseRevocations;
use serde::Deserialize;
use thiserror::Error;

#[cfg(unix)]
#[path = "browser_revocation_feed_unix.rs"]
mod secure_file;
#[cfg(windows)]
#[path = "browser_revocation_feed_windows.rs"]
mod secure_file;

const FEED_SCHEMA: &str = "hepta.browser.revocation-feed.v1";
const FEED_VERSION: u64 = 1;
const MAX_FEED_BYTES: u64 = 1_048_576;
const MAX_REVOKED_GRANTS: usize = 65_536;
const POLL_INTERVAL: Duration = Duration::from_millis(/*millis*/ 20);

/// A refused read or authority update. Errors never weaken the existing head.
#[derive(Debug, Error)]
pub enum BrowserRevocationFeedError {
    #[error("browser revocation feed I/O: {0}")]
    Io(#[from] std::io::Error),
    #[error("browser revocation feed JSON: {0}")]
    Json(#[from] serde_json::Error),
    #[error("browser revocation feed rejected: {0}")]
    Invalid(&'static str),
    #[error("browser revocation authority rejected the head: {0}")]
    Authority(#[from] FinalUseError),
    #[error("browser revocation feed synchronization is unavailable")]
    Unavailable,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct WireHead {
    schema: String,
    version: u64,
    authority_epoch: u64,
    revision: u64,
    revoked_grant_ids: BTreeSet<String>,
}

impl WireHead {
    fn into_head(self) -> Result<FinalUseRevocations, BrowserRevocationFeedError> {
        if self.schema != FEED_SCHEMA || self.version != FEED_VERSION {
            return Err(BrowserRevocationFeedError::Invalid(
                "unsupported schema or version",
            ));
        }
        if self.authority_epoch == 0 || self.revision == 0 {
            return Err(BrowserRevocationFeedError::Invalid(
                "epoch and revision must be nonzero",
            ));
        }
        if self.revoked_grant_ids.len() > MAX_REVOKED_GRANTS {
            return Err(BrowserRevocationFeedError::Invalid(
                "revoked-grant capacity exceeded",
            ));
        }
        Ok(FinalUseRevocations {
            authority_epoch: self.authority_epoch,
            revision: self.revision,
            revoked_grant_ids: self.revoked_grant_ids,
        })
    }
}

struct SharedState {
    authority: FinalUseAuthority,
    source: secure_file::Source,
    refresh_lock: Mutex<()>,
    last_error: Mutex<Option<String>>,
}

impl SharedState {
    fn open(
        authority: FinalUseAuthority,
        path: PathBuf,
    ) -> Result<Self, BrowserRevocationFeedError> {
        Ok(Self {
            authority,
            source: secure_file::Source::open(path)?,
            refresh_lock: Mutex::new(()),
            last_error: Mutex::new(/*t*/ None),
        })
    }

    fn refresh(&self) -> Result<FinalUseRevocations, BrowserRevocationFeedError> {
        let _serial = self
            .refresh_lock
            .lock()
            .map_err(|_| BrowserRevocationFeedError::Unavailable)?;
        let result: Result<_, BrowserRevocationFeedError> = (|| {
            let bytes = self.source.read()?;
            let next = serde_json::from_slice::<WireHead>(&bytes)?.into_head()?;
            // Compare the actual owner every time, including an unchanged file.
            // A caller-supplied bootstrap or previous poll cannot hide a newer
            // external update, a failed store or a changed control profile.
            if next != self.authority.revocation_head()? {
                self.authority.update_revocations(next.clone())?;
            }
            Ok(next)
        })();
        *self
            .last_error
            .lock()
            .map_err(|_| BrowserRevocationFeedError::Unavailable)? =
            result.as_ref().err().map(ToString::to_string);
        result
    }
}

/// A retained private feed and its polling worker.
///
/// Start validates and applies one complete snapshot before creating the worker.
/// The worker keeps the last error observable and never clears revocations on an
/// error. Call refresh_now at a host-owned admission boundary and propagate its
/// result; neither the background poll nor last_error authorizes an operation.
/// Dropping the feed requests shutdown and joins its retained worker. The byte
/// limit bounds each read, but does not claim a deadline for filesystem I/O.
pub struct BrowserRevocationFeed {
    shared: Arc<SharedState>,
    stop: Arc<(Mutex<bool>, Condvar)>,
    worker: Option<JoinHandle<()>>,
}

impl BrowserRevocationFeed {
    /// Start against an absolute, existing private file.
    ///
    /// The host must use the same authority owner as its final-use path. Signed
    /// control profiles continue to reject direct updates; this wrapper never
    /// bypasses their existing control envelope.
    pub fn start(
        authority: FinalUseAuthority,
        path: PathBuf,
    ) -> Result<Self, BrowserRevocationFeedError> {
        let shared = Arc::new(SharedState::open(authority, path)?);
        shared.refresh()?;
        let stop = Arc::new((Mutex::new(/*t*/ false), Condvar::new()));
        let worker_shared = Arc::clone(&shared);
        let worker_stop = Arc::clone(&stop);
        let worker = thread::Builder::new()
            .name("hepta-browser-revocation-feed".into())
            .spawn(move || {
                let (lock, wake) = &*worker_stop;
                loop {
                    let stopped = match lock.lock() {
                        Ok(stopped) => stopped,
                        Err(_) => return,
                    };
                    let stopped = match wake
                        .wait_timeout_while(stopped, POLL_INTERVAL, |stopped| !*stopped)
                    {
                        Ok((stopped, _)) => stopped,
                        Err(_) => return,
                    };
                    if *stopped {
                        return;
                    }
                    drop(stopped);
                    // refresh records its error before returning. The next
                    // attempt is a new bounded read, never an authority bypass.
                    let _ = worker_shared.refresh();
                }
            })?;
        Ok(Self {
            shared,
            stop,
            worker: Some(worker),
        })
    }

    /// Observe and apply one bounded snapshot using the current authority head.
    ///
    /// The returned head was accepted at this refresh's linearization point.
    /// Later authority updates remain possible; final-use admission must still
    /// perform its own live owner check.
    pub fn refresh_now(&self) -> Result<FinalUseRevocations, BrowserRevocationFeedError> {
        self.shared.refresh()
    }

    /// Last completed refresh failure, for host health reporting only.
    pub fn last_error(&self) -> Result<Option<String>, BrowserRevocationFeedError> {
        self.shared
            .last_error
            .lock()
            .map(|error| error.clone())
            .map_err(|_| BrowserRevocationFeedError::Unavailable)
    }
}

impl Drop for BrowserRevocationFeed {
    fn drop(&mut self) {
        let (lock, wake) = &*self.stop;
        let mut stopped = match lock.lock() {
            Ok(stopped) => stopped,
            Err(poisoned) => poisoned.into_inner(),
        };
        *stopped = true;
        wake.notify_all();
        drop(stopped);
        if let Some(worker) = self.worker.take() {
            let _ = worker.join();
        }
    }
}

#[cfg(test)]
#[path = "browser_revocation_feed_tests.rs"]
mod tests;
