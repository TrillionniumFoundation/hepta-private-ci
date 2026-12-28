//! Process endpoint with no ledger writer or signing authority. The only
//! prepared handle is one live connection to the owner's retained Arc value.

use std::path::Component;
use std::path::Path;
use std::path::PathBuf;
use std::time::Duration;

use codex_hepta_types::Digest32;
use codex_uds::UnixStream;
use tokio::time::timeout;

use crate::AgentdError;
use crate::NativeCapturePreflightReceiptV1;
use crate::NativeCapturePreflightV1;
use crate::NativeTerminalCaptureBindingV1;
use crate::NativeTerminalObservationV1;
use crate::NativeTerminalSignedOutcomeWireV1;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeRecoveryV1 as Recovery;
use crate::SharedTerminalRuntimeReplyV1 as RuntimeReply;
use crate::SignedNativeTerminalOutcomeV1;
use crate::decode_native_terminal_capture_payload_v1;
use crate::native_capture_process_io as frame;
use crate::native_capture_process_wire::*;

/// Retain Fleet's compact per-agent socket key. Agent run roots and control
/// socket directories are distinct; a shared fixed basename would collide.
pub fn native_capture_socket_path_v1(agentd_control_socket: &Path) -> PathBuf {
    agentd_control_socket.with_extension("cap")
}

#[derive(Clone)]
pub struct NativeCaptureProcessClientV1 {
    socket: PathBuf,
    owner_binding: Digest32,
    timeout: Duration,
}

pub struct PreparedNativeCaptureProcessV1 {
    stream: UnixStream,
    owner_binding: Digest32,
    request_digest: Digest32,
    binding: NativeTerminalCaptureBindingV1,
    ledger_binding: Digest32,
    predecessor: Digest32,
}

impl PreparedNativeCaptureProcessV1 {
    pub fn binding(&self) -> &NativeTerminalCaptureBindingV1 {
        &self.binding
    }
    pub fn ledger_binding_digest(&self) -> Digest32 {
        self.ledger_binding
    }
    pub fn expected_predecessor(&self) -> Digest32 {
        self.predecessor
    }
}

impl NativeCaptureProcessClientV1 {
    pub fn new(socket: PathBuf, owner_binding: Digest32, timeout: Duration) -> Result<Self, Error> {
        if !socket.is_absolute()
            || socket
                .components()
                .any(|part| matches!(part, Component::ParentDir | Component::CurDir))
            || owner_binding.is_zero()
            || timeout.is_zero()
            || timeout > Duration::from_secs(30)
        {
            return Err(Error::Binding("capture process endpoint bounds"));
        }
        #[cfg(unix)]
        {
            Ok(Self {
                socket,
                owner_binding,
                timeout,
            })
        }
        #[cfg(not(unix))]
        {
            Err(Error::Binding("native capture process requires Unix"))
        }
    }

    async fn connect(&self) -> Result<UnixStream, Error> {
        #[cfg(unix)]
        let before = self.endpoint_identity()?;
        let stream = UnixStream::connect(&self.socket)
            .await
            .map_err(AgentdError::Io)?;
        #[cfg(unix)]
        {
            stream.ensure_current_user_peer().map_err(AgentdError::Io)?;
            if self.endpoint_identity()? != before {
                return Err(Error::Binding("capture endpoint changed during connection"));
            }
        }
        Ok(stream)
    }

    #[cfg(unix)]
    fn endpoint_identity(&self) -> Result<(u64, u64), Error> {
        use std::os::unix::fs::FileTypeExt;
        use std::os::unix::fs::MetadataExt;
        let parent = self
            .socket
            .parent()
            .ok_or(Error::Binding("capture socket parent"))?;
        let directory = std::fs::symlink_metadata(parent).map_err(AgentdError::Io)?;
        let socket = std::fs::symlink_metadata(&self.socket).map_err(AgentdError::Io)?;
        if !directory.is_dir()
            || directory.mode() & 0o077 != 0
            || parent.canonicalize().map_err(AgentdError::Io)? != parent
            || !socket.file_type().is_socket()
            || socket.mode() & 0o077 != 0
            || socket.uid() != directory.uid()
        {
            return Err(Error::Binding(
                "capture endpoint must remain in its private owner directory",
            ));
        }
        Ok((socket.dev(), socket.ino()))
    }

    async fn start(&self, value: Request) -> Result<(UnixStream, Digest32, Reply), Error> {
        let request_digest = request_digest(&value).map_err(AgentdError::Json)?;
        let mut stream = self.connect().await?;
        frame::write(
            &mut stream,
            &Packet {
                schema: NATIVE_CAPTURE_PROCESS_SCHEMA_V1,
                owner_binding: self.owner_binding,
                request_digest,
                value,
            },
        )
        .await?;
        let reply = read_reply(&mut stream, self.owner_binding, request_digest).await?;
        Ok((stream, request_digest, reply))
    }

    /// Submit one existing, complete Generator-signed intent. The caller must
    /// retain that intent durably before invoking this operation. This method
    /// never retries, rebases a predecessor or dispatches a provider request.
    pub async fn admit_decision(
        &self,
        request: NativeCaptureDecisionAdmissionV1,
    ) -> Result<RuntimeReply, Error> {
        timeout(self.timeout, async {
            let (_, _, reply) = self
                .start(Request::AdmitDecision {
                    request: Box::new(request),
                })
                .await?;
            runtime_reply(reply)
        })
        .await
        .map_err(|_| Error::Closed)?
    }

    /// Read only the original signed Decision/predecessor. Missing history does
    /// not prove an in-flight append cannot finish and never grants redispatch.
    pub async fn historical_decision(
        &self,
        ledger_binding: Digest32,
        decision: NativeCaptureDecisionWireV1,
    ) -> Result<RuntimeReply, Error> {
        timeout(self.timeout, async {
            let (_, _, reply) = self
                .start(Request::HistoricalDecision {
                    ledger_binding,
                    decision,
                })
                .await?;
            runtime_reply(reply)
        })
        .await
        .map_err(|_| Error::Closed)?
    }

    pub async fn preflight(
        &self,
        request: NativeCapturePreflightV1,
    ) -> Result<NativeCapturePreflightReceiptV1, Error> {
        let deadline = request.deadline_ms;
        timeout(self.timeout, async {
            let (_, digest, reply) = self
                .start(Request::Preflight {
                    request: Box::new(request),
                })
                .await?;
            match reply {
                Reply::Preflight { receipt }
                    if receipt.owner_binding == self.owner_binding
                        && receipt.request_digest == digest
                        && receipt.deadline_ms == deadline
                        && !receipt.admission_digest.is_zero() =>
                {
                    Ok(receipt)
                }
                Reply::Refused { reason } => Err(refused(reason)),
                _ => Err(Error::Binding("capture preflight response")),
            }
        })
        .await
        .map_err(|_| Error::Closed)?
    }

    pub async fn prepare(
        &self,
        admission: NativeCapturePreflightReceiptV1,
        observation: NativeTerminalObservationV1,
    ) -> Result<PreparedNativeCaptureProcessV1, Error> {
        timeout(self.timeout, async {
            let (stream, request_digest, reply) = self
                .start(Request::Prepare {
                    admission,
                    observation: observation.clone(),
                })
                .await?;
            match reply {
                Reply::Prepared {
                    binding_bytes,
                    ledger_binding,
                    predecessor,
                } => {
                    let binding = decode_native_terminal_capture_payload_v1(&binding_bytes)
                        .map_err(|_| Error::Binding("capture prepared binding shape"))?;
                    if binding.observation != observation || ledger_binding.is_zero() {
                        return Err(Error::Binding("capture prepared observation changed"));
                    }
                    Ok(PreparedNativeCaptureProcessV1 {
                        stream,
                        owner_binding: self.owner_binding,
                        request_digest,
                        binding,
                        ledger_binding,
                        predecessor,
                    })
                }
                Reply::Refused { reason } => Err(refused(reason)),
                _ => Err(Error::Binding("capture prepared response")),
            }
        })
        .await
        .map_err(|_| Error::Closed)?
    }

    pub async fn commit(
        &self,
        mut prepared: PreparedNativeCaptureProcessV1,
        signed: SignedNativeTerminalOutcomeV1,
    ) -> Result<RuntimeReply, Error> {
        if prepared.owner_binding != self.owner_binding {
            return Err(Error::Binding("capture process prepared owner"));
        }
        timeout(self.timeout, async {
            let request_digest = prepared.request_digest;
            frame::write(
                &mut prepared.stream,
                &Packet {
                    schema: NATIVE_CAPTURE_PROCESS_SCHEMA_V1,
                    owner_binding: self.owner_binding,
                    request_digest,
                    value: Commit {
                        request_digest,
                        signed: NativeTerminalSignedOutcomeWireV1::from_signed(&signed),
                    },
                },
            )
            .await?;
            runtime_reply(
                read_reply(&mut prepared.stream, self.owner_binding, request_digest).await?,
            )
        })
        .await
        .map_err(|_| Error::Closed)?
    }

    /// This sends only the original signed journal intent. It never prepares,
    /// signs, grants permission or dispatches a provider call on recovery.
    pub async fn historical(
        &self,
        ledger_binding: Digest32,
        predecessor: Digest32,
        signed: SignedNativeTerminalOutcomeV1,
    ) -> Result<RuntimeReply, Error> {
        timeout(self.timeout, async {
            let (_, _, reply) = self
                .start(Request::Historical {
                    ledger_binding,
                    predecessor,
                    signed: NativeTerminalSignedOutcomeWireV1::from_signed(&signed),
                })
                .await?;
            runtime_reply(reply)
        })
        .await
        .map_err(|_| Error::Closed)?
    }
}

async fn read_reply(
    stream: &mut UnixStream,
    owner_binding: Digest32,
    request_digest: Digest32,
) -> Result<Reply, Error> {
    let reply: Packet<Reply> = frame::read(stream).await?;
    if reply.schema != NATIVE_CAPTURE_PROCESS_SCHEMA_V1
        || reply.owner_binding != owner_binding
        || reply.request_digest != request_digest
    {
        return Err(Error::Binding("capture process response identity"));
    }
    Ok(reply.value)
}

fn refused(reason: String) -> Error {
    Error::CaptureRefused(Box::new(Error::Agentd(AgentdError::Protocol(reason))))
}

fn runtime_reply(reply: Reply) -> Result<RuntimeReply, Error> {
    match reply {
        Reply::Appended { receipt } => Ok(RuntimeReply::Append(Box::new(receipt))),
        Reply::CommittedUnacknowledged { receipt } => Err(Error::AdmissionChanged {
            recovery: Some(Box::new(Recovery::LedgerCommittedUnacknowledged(receipt))),
        }),
        Reply::Historical { receipt } => {
            Ok(RuntimeReply::HistoricalAppend(Some(Box::new(receipt))))
        }
        Reply::NoReceiptObserved => Ok(RuntimeReply::HistoricalAppend(None)),
        Reply::Refused { reason } => Err(refused(reason)),
        _ => Err(Error::Binding("capture process unexpected response")),
    }
}
