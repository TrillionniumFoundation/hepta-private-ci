//! Local qualification Observer endpoint. Its existing fixture keys never
//! claim that the physical provider's completion is independently useful.
use std::fs::OpenOptions;
use std::io::Write;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Duration;

use codex_hepta_agentd::NativeTerminalSignedOutcomeWireV1;
use codex_hepta_infer_worker_host::native_app_server::*;
use codex_hepta_types::Digest32;
use tokio::io::AsyncReadExt;
use tokio::io::AsyncWriteExt;
use tokio::net::UnixListener;
use tokio::sync::Notify;

use super::TestResult;
use super::observer::Observer;

pub(super) enum ReplyMode {
    Immediate,
    HoldAfterPersist,
}

pub(super) struct Endpoint {
    pub socket: PathBuf,
    pub submits: Arc<AtomicUsize>,
    pub queries: Arc<AtomicUsize>,
    pub saved: Arc<Notify>,
    pub release: Arc<Notify>,
    task: tokio::task::JoinHandle<TestResult<()>>,
}

impl Endpoint {
    pub async fn start(
        directory: &Path,
        observer: Arc<Observer>,
        mode: ReplyMode,
    ) -> TestResult<Self> {
        std::fs::create_dir_all(directory)?;
        std::fs::set_permissions(directory, std::fs::Permissions::from_mode(0o700))?;
        let directory = directory.canonicalize()?;
        let socket = directory.join("observer.sock");
        let listener = UnixListener::bind(&socket)?;
        std::fs::set_permissions(&socket, std::fs::Permissions::from_mode(0o600))?;
        let submits = Arc::new(AtomicUsize::new(0));
        let queries = Arc::new(AtomicUsize::new(0));
        let saved = Arc::new(Notify::new());
        let release = Arc::new(Notify::new());
        let counts = (Arc::clone(&submits), Arc::clone(&queries));
        let persisted = Arc::clone(&saved);
        let resume = Arc::clone(&release);
        let task = tokio::spawn(async move {
            loop {
                let (mut stream, _) = listener.accept().await?;
                let mut prefix = [0_u8; 4];
                stream.read_exact(&mut prefix).await?;
                let size = usize::try_from(u32::from_be_bytes(prefix))?;
                if size == 0 || size > 64 * 1024 * 6 + 4096 {
                    return Err("fixture request frame bound".into());
                }
                let mut bytes = vec![0; size];
                stream.read_exact(&mut bytes).await?;
                let request: NativeObserverRequestV1 = serde_json::from_slice(&bytes)?;
                if request.schema_version != NATIVE_OBSERVER_SCHEMA_V1 {
                    return Err("fixture schema".into());
                }
                let attempt: Digest32 = request.attempt_id.parse()?;
                let digest: Digest32 = request.request_digest.parse()?;
                let path = directory.join(format!("{attempt}.json"));
                let response = match request.operation {
                    NativeObserverOperationV1::Submit => {
                        counts.0.fetch_add(1, Ordering::SeqCst);
                        let json = request
                            .request_json
                            .as_deref()
                            .ok_or("submit body missing")?;
                        if digest != Digest32::of_bytes(json.as_bytes()) {
                            return Err("fixture exact request hash".into());
                        }
                        if path.exists() {
                            return Err("fixture saw a repeated Submit".into());
                        }
                        let version = serde_json::from_str::<serde_json::Value>(json)?
                            .get("schema_version")
                            .and_then(serde_json::Value::as_u64)
                            .ok_or("fixture missing capture payload version")?;
                        let signed = match version {
                            1 => {
                                let payload: NativeObserverPayloadV1 = serde_json::from_str(json)?;
                                let binding = payload.binding()?;
                                observer
                                    .attest(
                                        &binding,
                                        payload.expected_predecessor.parse()?,
                                        &payload.output,
                                    )
                                    .await
                                    .map_err(std::io::Error::other)?
                            }
                            2 => {
                                let payload: NativeRetrievalObserverPayloadV2 =
                                    serde_json::from_str(json)?;
                                let binding = payload.binding()?;
                                observer
                                    .attest_retrieval(
                                        &binding,
                                        payload.expected_predecessor.parse()?,
                                        &payload.output,
                                    )
                                    .await
                                    .map_err(std::io::Error::other)?
                            }
                            _ => return Err("fixture unsupported capture payload version".into()),
                        };
                        let response = NativeObserverResponseV1 {
                            schema_version: NATIVE_OBSERVER_SCHEMA_V1,
                            attempt_id: request.attempt_id.clone(),
                            request_digest: request.request_digest.clone(),
                            result: NativeObserverResponseStateV1::Signed {
                                signed: Box::new(NativeTerminalSignedOutcomeWireV1::from_signed(
                                    &signed,
                                )),
                            },
                        };
                        let bytes = serde_json::to_vec(&response)?;
                        // The fixture's independent query survives endpoint restart.
                        let mut file = OpenOptions::new()
                            .write(true)
                            .create_new(true)
                            .open(&path)?;
                        file.set_permissions(std::fs::Permissions::from_mode(0o600))?;
                        file.write_all(&bytes)?;
                        file.sync_all()?;
                        std::fs::File::open(&directory)?.sync_all()?;
                        persisted.notify_one();
                        if matches!(mode, ReplyMode::HoldAfterPersist) {
                            resume.notified().await;
                        }
                        bytes
                    }
                    NativeObserverOperationV1::Query => {
                        counts.1.fetch_add(1, Ordering::SeqCst);
                        if request.request_json.is_some() {
                            return Err("Query must not replay a task body".into());
                        }
                        if path.exists() {
                            let bytes = std::fs::read(&path)?;
                            let response: NativeObserverResponseV1 =
                                serde_json::from_slice(&bytes)?;
                            if response.attempt_id != request.attempt_id
                                || response.request_digest != request.request_digest
                            {
                                return Err("fixture query identity mismatch".into());
                            }
                            bytes
                        } else {
                            serde_json::to_vec(&NativeObserverResponseV1 {
                                schema_version: NATIVE_OBSERVER_SCHEMA_V1,
                                attempt_id: request.attempt_id,
                                request_digest: request.request_digest,
                                result: NativeObserverResponseStateV1::Pending,
                            })?
                        }
                    }
                };
                // A timed-out client may have dropped its connected stream.
                // The already persisted signed response remains queryable.
                let sent = async {
                    stream
                        .write_all(&u32::try_from(response.len())?.to_be_bytes())
                        .await?;
                    stream.write_all(&response).await?;
                    stream.flush().await?;
                    // Keep the fixture connected until the client validates the
                    // response and its live peer credentials, then drops the stream.
                    let mut trailing = [0_u8; 1];
                    if tokio::time::timeout(Duration::from_secs(5), stream.read(&mut trailing))
                        .await??
                        != 0
                    {
                        return Err("fixture received data after its response".into());
                    }
                    Ok::<(), Box<dyn std::error::Error + Send + Sync>>(())
                }
                .await;
                if sent.is_err() && !matches!(mode, ReplyMode::HoldAfterPersist) {
                    sent?;
                }
            }
        });
        Ok(Self {
            socket,
            submits,
            queries,
            saved,
            release,
            task,
        })
    }

    pub fn client(
        &self,
        principal_id: codex_hepta_types::StableId,
    ) -> TestResult<UnixNativeTerminalObserverV1> {
        UnixNativeTerminalObserverV1::new(UnixNativeObserverConfigV1 {
            socket: self.socket.clone(),
            uid: std::fs::symlink_metadata(&self.socket)?.uid(),
            principal_id,
            timeout: Duration::from_secs(5),
        })
    }

    pub async fn stop(self) -> TestResult<()> {
        self.task.abort();
        let _ = self.task.await;
        std::fs::remove_file(self.socket)?;
        Ok(())
    }
}
