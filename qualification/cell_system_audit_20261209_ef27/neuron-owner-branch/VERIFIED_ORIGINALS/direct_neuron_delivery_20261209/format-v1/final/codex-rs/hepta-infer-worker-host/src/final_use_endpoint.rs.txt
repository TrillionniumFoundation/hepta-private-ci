//! Private bounded transport shared by two explicit authority operations.
//! It neither claims grants nor accepts a caller-selected operation string.

use super::*;

#[derive(Clone, Copy)]
pub(super) enum AuthorityOperationV1 {
    CodexTurnStart,
    NeuronMicrobatch,
}

#[cfg(unix)]
pub(super) struct BoundedReply {
    pub(super) bytes: Vec<u8>,
    #[cfg(target_os = "linux")]
    pub(super) pinned_peer: Option<IssuerProcessSnapshot>,
}

pub(super) struct UnixAuthorityEndpointV1 {
    issuer_socket: PathBuf,
    issuer_uid: u32,
    issuer_timeout: Duration,
    #[cfg(target_os = "linux")]
    issuer_process_identity: Option<IssuerProcessIdentityConfig>,
}

impl UnixAuthorityEndpointV1 {
    pub(super) fn new(
        issuer_socket: PathBuf,
        issuer_uid: u32,
        issuer_timeout_ms: u64,
        issuer_process_identity: Option<IssuerProcessIdentityConfig>,
    ) -> Result<Self> {
        if !issuer_socket.is_absolute() {
            return Err("final-use authority socket must be absolute".into());
        }
        let issuer_timeout = Duration::from_millis(issuer_timeout_ms);
        if issuer_timeout.is_zero() || issuer_timeout > MAX_ISSUER_TIMEOUT {
            return Err("final-use issuer timeout must be 1..=30000 ms".into());
        }
        if let Some(expected) = &issuer_process_identity {
            if !cfg!(target_os = "linux") {
                return Err("final-use issuer process pinning requires Linux".into());
            }
            validate_process_identity_config(expected)?;
        }
        Ok(Self {
            issuer_socket,
            issuer_uid,
            issuer_timeout,
            #[cfg(target_os = "linux")]
            issuer_process_identity,
        })
    }

    #[cfg(unix)]
    pub(super) async fn request(
        &self,
        operation: AuthorityOperationV1,
        binding: &FinalUseBinding,
    ) -> Result<IssuerResponse> {
        let request = IssuerRequest {
            schema_version: AUTHORITY_PORT_SCHEMA_VERSION,
            operation: match operation {
                AuthorityOperationV1::CodexTurnStart => AUTHORITY_PORT_OPERATION,
                AuthorityOperationV1::NeuronMicrobatch => "neuron.microbatch.worker.v1",
            }
            .to_owned(),
            binding: binding.clone(),
        };
        let response = self.exchange(&request).await?;
        Ok(serde_json::from_slice(&response)?)
    }

    /// Bounded private transport only. The typed callers own all operations and response schemas.
    #[cfg(unix)]
    pub(super) async fn exchange(&self, request: &IssuerRequest) -> Result<Vec<u8>> {
        Ok(self.exchange_observed(request).await?.bytes)
    }

    #[cfg(unix)]
    pub(super) async fn exchange_observed(&self, request: &IssuerRequest) -> Result<BoundedReply> {
        validate_issuer_socket(&self.issuer_socket, self.issuer_uid)?;
        #[cfg(target_os = "linux")]
        if self.issuer_process_identity.is_some() {
            let parent = self
                .issuer_socket
                .parent()
                .ok_or("issuer socket has no parent directory")?;
            validate_pinned_issuer_ancestors(parent, self.issuer_uid)?;
        }
        let request_bytes = serde_json::to_vec(request)?;
        if request_bytes.is_empty() || request_bytes.len() > MAX_REQUEST_BYTES {
            return Err("final-use authority request exceeds its bound".into());
        }
        let request_len = u32::try_from(request_bytes.len())?;
        let exchange = async {
            let mut stream = tokio::net::UnixStream::connect(&self.issuer_socket).await?;
            let peer = stream.peer_cred()?;
            validate_issuer_peer_uid(peer.uid(), self.issuer_uid)?;
            #[cfg(target_os = "linux")]
            let process_guard = if let Some(expected) = self.issuer_process_identity.clone() {
                let pid = peer.pid().map(u32::try_from).transpose()?;
                tokio::task::spawn_blocking(move || {
                    validate_connected_issuer_process(pid, Some(&expected))
                })
                .await??
            } else {
                None
            };
            stream.write_all(&request_len.to_be_bytes()).await?;
            stream.write_all(&request_bytes).await?;
            stream.flush().await?;
            let mut length = [0_u8; 4];
            stream.read_exact(&mut length).await?;
            let response_len = usize::try_from(u32::from_be_bytes(length))?;
            if response_len == 0 || response_len > MAX_RESPONSE_BYTES {
                return Err::<BoundedReply, Box<dyn StdError + Send + Sync>>(
                    "final-use authority response exceeds its bound".into(),
                );
            }
            let mut response = vec![0_u8; response_len];
            stream.read_exact(&mut response).await?;
            #[cfg(target_os = "linux")]
            let pinned_peer = if let Some(guard) = process_guard {
                Some(
                    tokio::task::spawn_blocking(move || {
                        guard.revalidate()?;
                        Ok::<_, Box<dyn StdError + Send + Sync>>(guard.initial)
                    })
                    .await??,
                )
            } else {
                None
            };
            Ok(BoundedReply {
                bytes: response,
                #[cfg(target_os = "linux")]
                pinned_peer,
            })
        };
        let response = timeout(self.issuer_timeout, exchange)
            .await
            .map_err(|_| "final-use authority request timed out")??;
        Ok(response)
    }

    #[cfg(not(unix))]
    pub(super) async fn request(
        &self,
        _operation: AuthorityOperationV1,
        _binding: &FinalUseBinding,
    ) -> Result<IssuerResponse> {
        Err("runtime.codex final-use Unix authority port is unsupported on this platform".into())
    }
}
