//! Concrete protected Unix transport to an already authorized Observer service.
//! This client holds no private key. Its peer check protects the request's
//! confidentiality; the original learning owner authenticates returned claims.

use std::path::Component;
use std::path::PathBuf;
use std::time::Duration;

use codex_hepta_infer_core::durable_control::capture::MAX_CAPTURE_REQUEST_BYTES_V1;
#[cfg(unix)]
use codex_hepta_infer_core::durable_control::capture::MAX_CAPTURE_RESPONSE_BYTES_V1;
use codex_hepta_infer_core::durable_control::capture::NativeCaptureRequestV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use tokio::time::Instant;
use tokio::time::timeout_at;
use tokio_util::sync::CancellationToken;

use super::Result;
use super::observer_wire::NATIVE_OBSERVER_SCHEMA_V1;
use super::observer_wire::NativeObserverOperationV1;
use super::observer_wire::NativeObserverRequestV1;
use super::observer_wire::NativeObserverResponseStateV1;
use super::observer_wire::NativeObserverResponseV1;

/// Trusted host composition, never accepted from a model or learning request.
/// The named Observer must already exist in the learning owner's active trust.
#[derive(Clone, Debug)]
pub struct UnixNativeObserverConfigV1 {
    pub socket: PathBuf,
    pub uid: u32,
    pub principal_id: StableId,
    pub timeout: Duration,
}

#[derive(Clone)]
pub struct UnixNativeTerminalObserverV1 {
    config: UnixNativeObserverConfigV1,
    endpoint_digest: Digest32,
}

pub(super) struct ObserverResponse {
    pub(super) decoded: NativeObserverResponseV1,
    pub(super) exact_json: String,
}

impl UnixNativeTerminalObserverV1 {
    pub fn new(config: UnixNativeObserverConfigV1) -> Result<Self> {
        if !cfg!(unix) {
            return Err("native Observer transport requires Unix".into());
        }
        if !config.socket.is_absolute()
            || config
                .socket
                .components()
                .any(|part| !matches!(part, Component::RootDir | Component::Normal(_)))
            || config.socket.to_str().is_none()
            || config.timeout.is_zero()
            || config.timeout > Duration::from_secs(30)
        {
            return Err("invalid native Observer endpoint or timeout".into());
        }
        let endpoint = serde_json::to_vec(&(
            config
                .socket
                .to_str()
                .ok_or("Observer socket must be UTF-8")?,
            config.uid,
            config.principal_id.as_str(),
        ))?;
        let endpoint_digest =
            Digest32::of_parts(&[b"hepta.native-capture.observer-endpoint.v1\0", &endpoint]);
        Ok(Self {
            config,
            endpoint_digest,
        })
    }

    pub fn endpoint_digest(&self) -> Digest32 {
        self.endpoint_digest
    }

    pub fn principal_id(&self) -> &StableId {
        &self.config.principal_id
    }

    pub(super) async fn submit(
        &self,
        request: &NativeCaptureRequestV1,
        deadline: Instant,
        cancellation: &CancellationToken,
    ) -> Result<ObserverResponse> {
        self.exchange(
            request,
            NativeObserverOperationV1::Submit,
            deadline,
            cancellation,
        )
        .await
    }

    pub(super) async fn query(
        &self,
        request: &NativeCaptureRequestV1,
        deadline: Instant,
        cancellation: &CancellationToken,
    ) -> Result<ObserverResponse> {
        self.exchange(
            request,
            NativeObserverOperationV1::Query,
            deadline,
            cancellation,
        )
        .await
    }

    async fn exchange(
        &self,
        request: &NativeCaptureRequestV1,
        operation: NativeObserverOperationV1,
        deadline: Instant,
        cancellation: &CancellationToken,
    ) -> Result<ObserverResponse> {
        if request.observer_endpoint_digest != self.endpoint_digest.to_string() {
            return Err("Observer endpoint differs from durable attempt".into());
        }
        let outgoing = NativeObserverRequestV1 {
            schema_version: NATIVE_OBSERVER_SCHEMA_V1,
            operation,
            attempt_id: request.attempt_id.clone(),
            request_digest: request.request_digest.clone(),
            request_json: match operation {
                NativeObserverOperationV1::Submit => Some(request.request_json.clone()),
                NativeObserverOperationV1::Query => None,
            },
        };
        // JSON string escaping can expand the original bounded request.
        let bytes = serde_json::to_vec(&outgoing)?;
        if bytes.is_empty() || bytes.len() > MAX_CAPTURE_REQUEST_BYTES_V1 * 6 + 4096 {
            return Err("Observer request frame exceeds bound".into());
        }
        let deadline = deadline.min(Instant::now() + self.config.timeout);
        let exchange = self.exchange_bytes(bytes);
        let response = tokio::select! {
            biased;
            _ = cancellation.cancelled() => return Err("Observer request cancelled; query original attempt".into()),
            result = timeout_at(deadline, exchange) => result.map_err(|_| "Observer request timed out; query original attempt")??,
        };
        let exact_json = String::from_utf8(response)?;
        let decoded: NativeObserverResponseV1 = serde_json::from_str(&exact_json)?;
        if decoded.schema_version != NATIVE_OBSERVER_SCHEMA_V1
            || decoded.attempt_id != request.attempt_id
            || decoded.request_digest != request.request_digest
            || matches!(&decoded.result, NativeObserverResponseStateV1::Refused { reason }
                if reason.is_empty() || reason.len() > 1024)
        {
            return Err("Observer response identity, version, or bounds".into());
        }
        Ok(ObserverResponse {
            decoded,
            exact_json,
        })
    }

    /// Check the protected endpoint before a provider dispatch, without sending
    /// a capture, signing challenge, or admission claim to the Observer.
    pub(super) async fn preflight_endpoint(
        &self,
        deadline: Instant,
        cancellation: &CancellationToken,
    ) -> Result<()> {
        #[cfg(unix)]
        {
            let connect = async {
                let before = self.check_path()?;
                let stream = tokio::net::UnixStream::connect(&self.config.socket).await?;
                if stream.peer_cred()?.uid() != self.config.uid || self.check_path()? != before {
                    return Err("Observer peer or endpoint changed before dispatch".into());
                }
                Ok(())
            };
            tokio::select! {
                biased;
                _ = cancellation.cancelled() => Err("Observer preflight cancelled".into()),
                result = timeout_at(deadline.min(Instant::now() + self.config.timeout), connect) =>
                    result.map_err(|_| "Observer preflight timed out")?,
            }
        }
        #[cfg(not(unix))]
        {
            let _ = (deadline, cancellation);
            Err("native Observer transport requires Unix".into())
        }
    }

    #[cfg(unix)]
    fn check_path(&self) -> Result<(u64, u64)> {
        use std::os::unix::fs::FileTypeExt;
        use std::os::unix::fs::MetadataExt;
        let socket = std::fs::symlink_metadata(&self.config.socket)?;
        if !socket.file_type().is_socket()
            || socket.uid() != self.config.uid
            || socket.mode() & 0o077 != 0
        {
            return Err("Observer socket identity or private mode".into());
        }
        let parent = self
            .config
            .socket
            .parent()
            .ok_or("Observer socket parent")?;
        let caller = rustix::process::geteuid().as_raw();
        for directory in parent.ancestors() {
            let metadata = std::fs::symlink_metadata(directory)?;
            let uid = metadata.uid();
            let trusted = uid == 0 || uid == caller || uid == self.config.uid;
            let sticky_root = uid == 0 && metadata.mode() & 0o1000 != 0;
            if !metadata.is_dir() || !trusted || (metadata.mode() & 0o022 != 0 && !sticky_root) {
                return Err("Observer socket ancestry is not protected".into());
            }
        }
        Ok((socket.dev(), socket.ino()))
    }

    #[cfg(unix)]
    async fn exchange_bytes(&self, request: Vec<u8>) -> Result<Vec<u8>> {
        use tokio::io::AsyncReadExt;
        use tokio::io::AsyncWriteExt;

        let before = self.check_path()?;
        let mut stream = tokio::net::UnixStream::connect(&self.config.socket).await?;
        let peer = stream.peer_cred()?;
        if peer.uid() != self.config.uid || self.check_path()? != before {
            return Err("connected Observer peer or socket changed".into());
        }
        stream
            .write_all(&u32::try_from(request.len())?.to_be_bytes())
            .await?;
        stream.write_all(&request).await?;
        stream.flush().await?;
        let mut prefix = [0_u8; 4];
        stream.read_exact(&mut prefix).await?;
        let size = usize::try_from(u32::from_be_bytes(prefix))?;
        if size == 0 || size > MAX_CAPTURE_RESPONSE_BYTES_V1 {
            return Err("Observer response frame exceeds bound".into());
        }
        let mut response = vec![0; size];
        stream.read_exact(&mut response).await?;
        if stream.peer_cred()?.uid() != self.config.uid || self.check_path()? != before {
            return Err("Observer peer or socket changed during response".into());
        }
        Ok(response)
    }

    #[cfg(not(unix))]
    async fn exchange_bytes(&self, _request: Vec<u8>) -> Result<Vec<u8>> {
        Err("native Observer transport requires Unix".into())
    }
}
