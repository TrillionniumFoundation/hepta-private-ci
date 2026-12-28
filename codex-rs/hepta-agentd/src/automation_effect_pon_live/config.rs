//! Startup-only bindings for the existing native live owner and signed endpoint.

use std::net::SocketAddr;
use std::path::PathBuf;
use std::process::Command;
use std::sync::Arc;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_agent_protocol::MAX_PON_NATIVE_LIVE_CONTROL_FRAME_BYTES;
use codex_hepta_agent_protocol::MAX_PON_NATIVE_LIVE_PACKET_BYTES;
use codex_hepta_agent_protocol::PonLiveEndpointV1;
use codex_hepta_contracts::Sha256Digest;
use serde::Deserialize;
use serde::Serialize;
use tokio::sync::Semaphore;

use super::invalid;
use super::pins::FilePin;
use super::pins::hex32;
use crate::AgentdError;
use crate::automation_effect_pon::DEVELOPMENT_GENESIS;
use crate::automation_effect_pon::DEVELOPMENT_NETWORK;
use crate::automation_effect_pon::DEVELOPMENT_PARAMETERS;
use crate::automation_effect_pon::digest_hex;

pub(crate) const NATIVE_LIVE_TRANSPORT_PROFILE: &str =
    "public-protected-native-observation-development-v1";

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct PonLiveHostFileV3 {
    pub(crate) schema_version: u32,
    pub(crate) provider_kind: String,
    pub(crate) final_use_scope_sha256: Sha256Digest,
    pub(crate) final_use_signer_id: String,
    pub(crate) final_use_verifying_key_hex: String,
    pub(crate) final_use_revocations_file: PathBuf,
    pub(crate) pon: PonLiveProfileV1,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct PonLiveProfileV1 {
    pub(crate) profile: String,
    pub(crate) executable: PathBuf,
    pub(crate) executable_sha256: Sha256Digest,
    pub(crate) peer: SocketAddr,
    pub(crate) server_public: String,
    pub(crate) resource_profile_sha256: Sha256Digest,
    pub(crate) client_secret_file: PathBuf,
    pub(crate) client_public: String,
    pub(crate) network: Sha256Digest,
    pub(crate) parameters: Sha256Digest,
    pub(crate) genesis: Sha256Digest,
    pub(crate) genesis_time_ms: u64,
    pub(crate) admission_bits: u8,
    pub(crate) admission_ttl_ms: u64,
    pub(crate) packet_max_bytes: usize,
    pub(crate) control_frame_max_bytes: u64,
    pub(crate) timeout_ms: u64,
}

#[derive(Clone, Copy, Debug)]
pub(super) enum Operation {
    Submit,
    Status,
}

impl Operation {
    pub(super) fn command(self) -> &'static str {
        match self {
            Self::Submit => "push",
            Self::Status => "packet-status",
        }
    }

    pub(super) fn response_name(self) -> &'static str {
        match self {
            Self::Submit => "submit",
            Self::Status => "native_packet_status_v1",
        }
    }
}

#[derive(Debug)]
pub(crate) struct LiveNativeProfile {
    pub(crate) configuration: PonLiveProfileV1,
    pub(crate) contract_digest: Sha256Digest,
    pub(crate) destination_id: String,
    pub(super) gate: Arc<Semaphore>,
    executable: FilePin,
    client_key: FilePin,
    #[cfg(test)]
    pub(super) run_entries: std::sync::atomic::AtomicUsize,
}

impl LiveNativeProfile {
    pub(crate) fn open(configuration: PonLiveProfileV1) -> Result<Arc<Self>, AgentdError> {
        if configuration.profile != "native-live-owner"
            || configuration.network.as_str() != DEVELOPMENT_NETWORK
            || configuration.parameters.as_str() != DEVELOPMENT_PARAMETERS
            || configuration.genesis.as_str() != DEVELOPMENT_GENESIS
            || configuration.genesis_time_ms != 1
            || configuration.peer.port() == 0
            || configuration.peer.ip().is_unspecified()
            || configuration.peer.ip().is_multicast()
            || hex32(&configuration.server_public).is_none()
            || hex32(&configuration.client_public).is_none()
            || !digest_hex(&configuration.resource_profile_sha256)
            || !(8..=20).contains(&configuration.admission_bits)
            || !(100..=2_000).contains(&configuration.admission_ttl_ms)
            || !(1_000..=30_000).contains(&configuration.timeout_ms)
            || configuration.packet_max_bytes != MAX_PON_NATIVE_LIVE_PACKET_BYTES
            || configuration.control_frame_max_bytes != MAX_PON_NATIVE_LIVE_CONTROL_FRAME_BYTES
        {
            return Err(invalid(
                "unsupported native live PoN profile, endpoint, context or bounds",
            ));
        }
        let executable =
            FilePin::executable(&configuration.executable, &configuration.executable_sha256)?;
        let client_key = FilePin::client_key(
            &configuration.client_secret_file,
            &configuration.client_public,
        )?;
        #[derive(Serialize)]
        struct Contract<'a> {
            schema: &'static str,
            transport_profile: &'static str,
            configuration: &'a PonLiveProfileV1,
            executable_file: super::pins::FileIdentity,
            client_key_file: super::pins::FileIdentity,
        }
        let mut encoded = b"hepta.agentd.pon-native-live.contract.v1\0".to_vec();
        encoded.extend(serde_json::to_vec(&Contract {
            schema: "pon-native-live-contract-v1",
            transport_profile: NATIVE_LIVE_TRANSPORT_PROFILE,
            configuration: &configuration,
            executable_file: executable.identity(),
            client_key_file: client_key.identity(),
        })?);
        let contract_digest = Sha256Digest::for_bytes(&encoded);
        let destination_id = format!("pon-native-live-v1:{}", contract_digest.as_str());
        let value = Arc::new(Self {
            configuration,
            contract_digest,
            destination_id,
            gate: Arc::new(Semaphore::new(1)),
            executable,
            client_key,
            #[cfg(test)]
            run_entries: std::sync::atomic::AtomicUsize::new(0),
        });
        value.check_identity()?;
        Ok(value)
    }

    pub(crate) fn check_identity(&self) -> Result<(), AgentdError> {
        self.executable.check()?;
        self.client_key.check()
    }

    pub(crate) fn timeout(&self) -> Duration {
        Duration::from_millis(self.configuration.timeout_ms)
    }

    pub(super) fn command(&self, operation: Operation, deadline: Instant) -> Option<Command> {
        let remaining =
            u64::try_from(deadline.checked_duration_since(Instant::now())?.as_millis()).ok()?;
        if remaining == 0 {
            return None;
        }
        let mut command = self.executable.command();
        command
            .current_dir("/")
            .env_clear()
            .args([
                operation.command(),
                "--development",
                "--admission-profile",
                NATIVE_LIVE_TRANSPORT_PROFILE,
                "--genesis-time",
                "1",
                "--peer",
                &self.configuration.peer.to_string(),
                "--server-public",
                &self.configuration.server_public,
                "--resource-profile-sha256",
                self.configuration.resource_profile_sha256.as_str(),
                "--admission-bits",
                &self.configuration.admission_bits.to_string(),
                "--admission-ttl-ms",
                &self.configuration.admission_ttl_ms.to_string(),
                "--request-deadline-ms",
                &remaining.min(30_000).to_string(),
                "--packet-stdin",
            ])
            .arg("--auth-secret")
            .arg(&self.configuration.client_secret_file);
        Some(command)
    }

    pub(super) fn endpoint(&self) -> PonLiveEndpointV1 {
        PonLiveEndpointV1 {
            transport_profile: NATIVE_LIVE_TRANSPORT_PROFILE.to_string(),
            peer: self.configuration.peer.to_string(),
            server_public: self.configuration.server_public.clone(),
            resource_profile_sha256: self.configuration.resource_profile_sha256.clone(),
        }
    }
}

#[cfg(test)]
#[path = "config_tests.rs"]
mod tests;
