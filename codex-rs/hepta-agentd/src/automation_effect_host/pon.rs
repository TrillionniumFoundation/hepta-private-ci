//! Explicit local Chain effect adapter. The original TaskFlow owns all effects.
//! This profile targets a configured closed development store; it creates no
//! chain, funds, production profile, packet, grant, or model-use authority.

use std::fs;
use std::io::Read;
use std::path::PathBuf;
use std::process::Stdio;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_automation::AuthorizedEffectPayloadRetentionV1;
use codex_hepta_contracts::ProviderEffectAck;
use codex_hepta_contracts::ProviderEffectAckStatus;
use codex_hepta_contracts::ProviderEffectAdapter;
use codex_hepta_contracts::ProviderEffectDispatch;
use codex_hepta_contracts::ProviderEffectIntent;
use codex_hepta_contracts::ProviderEffectLookup;
use codex_hepta_contracts::Sha256Digest;
use codex_model_provider::HttpProviderEffectAdapter;
use serde::Deserialize;
use serde::Serialize;
use sha2::Digest;
use sha2::Sha256;
use tokio::io::AsyncRead;
use tokio::io::AsyncReadExt;
use tokio::io::AsyncWriteExt;

use super::AgentdAutomationEffectHost;
use super::AgentdError;
use super::AgentdIdentity;
use super::pon_deadline::BoundedDeadline;
use super::pon_deadline::EffectWindow;
use super::pon_observation;
#[cfg(any(target_os = "linux", target_os = "macos"))]
use super::pon_process_group::OwnedProcessGroup;

const MAX_BINARY_BYTES: u64 = 256 * 1_048_576;
const MAX_PACKET_BYTES: usize = codex_hepta_automation::MAX_AUTHORIZED_EFFECT_PUBLIC_PACKET_BYTES;
const MAX_OUTPUT_BYTES: u64 = 65_536;

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct PonHostFileV2 {
    schema_version: u32,
    provider_kind: String,
    provider_scope: String,
    destination_id: String,
    final_use_scope_sha256: String,
    final_use_signer_id: String,
    final_use_verifying_key_hex: String,
    final_use_revocations_file: PathBuf,
    native: PonNativeConfigV1,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct PonNativeConfigV1 {
    profile: String,
    binary: PathBuf,
    binary_sha256: String,
    store: PathBuf,
    state_backend: String,
    genesis_time: u64,
    evaluation_policy: String,
    task_profile: String,
    model_profile: String,
    workers: u32,
    timeout_ms: u64,
}

#[derive(Clone, Debug)]
pub(super) enum AgentdProviderAdapter {
    Http(HttpProviderEffectAdapter),
    Pon(PonLocalAdapter),
}

impl AgentdProviderAdapter {
    pub(super) fn retention(&self) -> AuthorizedEffectPayloadRetentionV1 {
        match self {
            Self::Http(_) => AuthorizedEffectPayloadRetentionV1::DigestOnly,
            Self::Pon(_) => AuthorizedEffectPayloadRetentionV1::ExactPublicPacket,
        }
    }

    pub(super) async fn dispatch_with_payload(
        &self,
        intent: &ProviderEffectIntent,
        payload: &[u8],
        window: EffectWindow,
    ) -> ProviderEffectDispatch {
        match self {
            Self::Http(adapter) => adapter.dispatch_with_payload(intent, payload).await,
            Self::Pon(adapter) => adapter.dispatch(intent, payload, window).await,
        }
    }

    pub(super) async fn lookup(
        &self,
        intent: &ProviderEffectIntent,
        payload: Option<&[u8]>,
        window: EffectWindow,
    ) -> ProviderEffectLookup {
        match self {
            Self::Http(adapter) => adapter.lookup_for_intent(intent).await,
            Self::Pon(adapter) => match payload {
                Some(payload) => adapter.lookup(intent, payload, window).await,
                None => ProviderEffectLookup::Unknown,
            },
        }
    }
}

pub(super) fn open_host(
    identity: &AgentdIdentity,
    config: PonHostFileV2,
) -> Result<AgentdAutomationEffectHost, AgentdError> {
    if !cfg!(any(target_os = "linux", target_os = "macos")) {
        return Err(AgentdError::Invalid(
            "native PoN local profile requires Linux or macOS waitable process-group ownership"
                .to_string(),
        ));
    }
    if config.schema_version != 2 || config.provider_kind != "trillionnium-pon-local-v3" {
        return Err(AgentdError::Invalid(
            "unsupported native PoN host profile".to_string(),
        ));
    }
    super::validate_host_identifier("provider_scope", &config.provider_scope)?;
    super::validate_host_identifier("destination_id", &config.destination_id)?;
    let scope = Sha256Digest::parse(config.final_use_scope_sha256).map_err(AgentdError::Invalid)?;
    let key = super::decode_hex_array::<32>(
        &config.final_use_verifying_key_hex,
        "final_use_verifying_key_hex",
    )?;
    let adapter = PonLocalAdapter::new(config.native)?;
    // A human label alone cannot bind recovery to the original native target.
    // Any configured target/pin/profile change must not adopt an old attempt.
    let mut target_binding = b"hepta.pon.configured-target.v1\0".to_vec();
    target_binding.extend_from_slice(
        &serde_json::to_vec(&(
            &config.provider_scope,
            &adapter.config,
            adapter.store_identity,
        ))
        .map_err(|_| AgentdError::Invalid("native target binding is not encodable".to_string()))?,
    );
    let provider_scope = format!(
        "pon-local:v1:{}",
        Sha256Digest::for_bytes(&target_binding).as_str()
    );
    let authority = super::open_authority(
        identity,
        config.final_use_signer_id,
        key,
        &config.final_use_revocations_file,
    )?;
    Ok(AgentdAutomationEffectHost {
        agent_id: identity.agent_id.clone(),
        provider_scope,
        destination_id: config.destination_id,
        final_use_scope_digest: scope,
        authority,
        revocations_file: config.final_use_revocations_file,
        revocation_refresh: std::sync::Arc::new(std::sync::Mutex::new(())),
        adapter: AgentdProviderAdapter::Pon(adapter),
    })
}

#[derive(Clone, Debug)]
pub(super) struct PonLocalAdapter {
    config: PonNativeConfigV1,
    binary_digest: Sha256Digest,
    store_identity: [u64; 4],
}

enum Invocation {
    BeforeStart,
    Unknown,
    Completed(Vec<u8>),
}

impl PonLocalAdapter {
    fn new(config: PonNativeConfigV1) -> Result<Self, AgentdError> {
        if config.profile != "closed-development-store-v1"
            || !matches!(
                config.state_backend.as_str(),
                "legacy-v2" | "authenticated-v1"
            )
            || !(1..=30_000).contains(&config.timeout_ms)
            || !(1..=16).contains(&config.workers)
            || config.genesis_time == 0
        {
            return Err(AgentdError::Invalid(
                "invalid native PoN execution profile".to_string(),
            ));
        }
        for value in [
            &config.evaluation_policy,
            &config.task_profile,
            &config.model_profile,
        ] {
            super::validate_host_identifier("native profile", value)?;
        }
        let binary_digest =
            Sha256Digest::parse(config.binary_sha256.clone()).map_err(AgentdError::Invalid)?;
        #[cfg(unix)]
        let store_identity = {
            use std::os::unix::fs::MetadataExt;
            let directory = fs::symlink_metadata(&config.store)
                .map_err(|_| AgentdError::Invalid("native PoN store is unavailable".to_string()))?;
            let database =
                fs::symlink_metadata(config.store.join("native.sqlite")).map_err(|_| {
                    AgentdError::Invalid("native PoN database is unavailable".to_string())
                })?;
            [
                directory.dev(),
                directory.ino(),
                database.dev(),
                database.ino(),
            ]
        };
        #[cfg(not(unix))]
        let store_identity = [0; 4];
        let adapter = Self {
            config,
            binary_digest,
            store_identity,
        };
        adapter
            .validate_paths(Instant::now() + Duration::from_millis(adapter.config.timeout_ms))
            .map_err(|_| {
                AgentdError::Invalid(
                    "native PoN executable or existing store is unavailable".to_string(),
                )
            })?;
        Ok(adapter)
    }

    fn validate_paths(&self, deadline: Instant) -> Result<(), ()> {
        if !self.config.binary.is_absolute()
            || !self.config.store.is_absolute()
            || self.config.binary.canonicalize().map_err(|_| ())? != self.config.binary
            || self.config.store.canonicalize().map_err(|_| ())? != self.config.store
            || !self.config.store.is_dir()
        {
            return Err(());
        }
        let database =
            fs::symlink_metadata(self.config.store.join("native.sqlite")).map_err(|_| ())?;
        if !database.file_type().is_file() {
            return Err(());
        }
        let mut file = super::open_protected_file(&self.config.binary).map_err(|_| ())?;
        let before = file.metadata().map_err(|_| ())?;
        if !before.is_file() || before.len() == 0 || before.len() > MAX_BINARY_BYTES {
            return Err(());
        }
        #[cfg(unix)]
        {
            use std::os::unix::fs::MetadataExt;
            let directory = fs::symlink_metadata(&self.config.store).map_err(|_| ())?;
            if before.mode() & 0o022 != 0
                || before.mode() & 0o6000 != 0
                || before.mode() & 0o111 == 0
                || database.mode() & 0o022 != 0
                || directory.mode() & 0o022 != 0
                || [
                    directory.dev(),
                    directory.ino(),
                    database.dev(),
                    database.ino(),
                ] != self.store_identity
            {
                return Err(());
            }
        }
        let mut hash = Sha256::new();
        let mut buffer = [0_u8; 65_536];
        let mut total = 0_u64;
        loop {
            if Instant::now() >= deadline {
                return Err(());
            }
            let read = file.read(&mut buffer).map_err(|_| ())?;
            if read == 0 {
                break;
            }
            total = total.checked_add(read as u64).ok_or(())?;
            if total > MAX_BINARY_BYTES {
                return Err(());
            }
            hash.update(&buffer[..read]);
        }
        let after = file.metadata().map_err(|_| ())?;
        let named = fs::symlink_metadata(&self.config.binary).map_err(|_| ())?;
        if total != before.len()
            || after.len() != total
            || !named.is_file()
            || before.modified().map_err(|_| ())? != after.modified().map_err(|_| ())?
            || format!("{:x}", hash.finalize()) != self.binary_digest.as_str()
        {
            return Err(());
        }
        #[cfg(unix)]
        {
            use std::os::unix::fs::MetadataExt;
            if (
                before.dev(),
                before.ino(),
                before.mode(),
                before.ctime(),
                before.ctime_nsec(),
            ) != (
                after.dev(),
                after.ino(),
                after.mode(),
                after.ctime(),
                after.ctime_nsec(),
            ) || (before.dev(), before.ino()) != (named.dev(), named.ino())
            {
                return Err(());
            }
        }
        #[cfg(windows)]
        {
            let named_file = super::open_protected_file(&self.config.binary).map_err(|_| ())?;
            let named_info = winapi_util::file::information(&named_file).map_err(|_| ())?;
            let opened_info = winapi_util::file::information(&file).map_err(|_| ())?;
            if named_info.volume_serial_number() != opened_info.volume_serial_number()
                || named_info.file_index() != opened_info.file_index()
            {
                return Err(());
            }
        }
        Ok(())
    }

    async fn invoke(
        &self,
        operation: &str,
        payload: &[u8],
        deadline: BoundedDeadline,
    ) -> Invocation {
        if self.validate_paths(deadline.instant).is_err() || !deadline.is_current() {
            return Invocation::BeforeStart;
        }
        let mut command = tokio::process::Command::new(&self.config.binary);
        command
            .arg(operation)
            .arg("--development")
            .arg("--store")
            .arg(&self.config.store)
            .arg("--state-backend")
            .arg(&self.config.state_backend)
            .arg("--genesis-time")
            .arg(self.config.genesis_time.to_string())
            .arg("--evaluation-policy")
            .arg(&self.config.evaluation_policy)
            .arg("--task-profile")
            .arg(&self.config.task_profile)
            .arg("--model-profile")
            .arg(&self.config.model_profile)
            .arg("--workers")
            .arg(self.config.workers.to_string())
            .arg("--packet-stdin")
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .kill_on_drop(false);
        // Keep host and sandbox environment intact. Only this child drops
        // dynamic-loader overrides that could substitute code for the pin.
        for (key, _) in std::env::vars_os() {
            let name = key.to_string_lossy();
            if name.starts_with("LD_") || name.starts_with("DYLD_") || name == "GLIBC_TUNABLES" {
                command.env_remove(key);
            }
        }
        #[cfg(unix)]
        command.process_group(0);
        if !deadline.is_current() {
            return Invocation::BeforeStart;
        }
        let Ok(mut child) = command.spawn() else {
            return Invocation::BeforeStart;
        };
        #[cfg(any(target_os = "linux", target_os = "macos"))]
        let Some(mut group) = OwnedProcessGroup::from_child(&child) else {
            let _ = child.start_kill();
            return Invocation::Unknown;
        };
        let (Some(mut input), Some(output), Some(error)) =
            (child.stdin.take(), child.stdout.take(), child.stderr.take())
        else {
            return Invocation::Unknown;
        };
        let transfer = async {
            #[cfg(any(target_os = "linux", target_os = "macos"))]
            let exit = group.wait_for_exit();
            #[cfg(not(any(target_os = "linux", target_os = "macos")))]
            let exit = std::future::ready(Err::<(), _>(std::io::Error::other(
                "unsupported native process owner",
            )));
            let (_, stdout, _, ()) = tokio::try_join!(
                async move {
                    input.write_all(payload).await?;
                    input.shutdown().await?;
                    drop(input);
                    Ok(())
                },
                bounded_output(output),
                bounded_output(error),
                exit,
            )?;
            Ok::<_, std::io::Error>(stdout)
        };
        let transferred =
            tokio::time::timeout_at(tokio::time::Instant::from_std(deadline.instant), transfer)
                .await;
        // No wait/try_wait has reaped the leader yet: even an exited leader
        // keeps its identity reserved until the process group is closed.
        #[cfg(any(target_os = "linux", target_os = "macos"))]
        let closed = group.terminate_before_reap();
        #[cfg(not(any(target_os = "linux", target_os = "macos")))]
        let closed = false;
        let status = tokio::time::timeout(Duration::from_secs(1), child.wait()).await;
        match (transferred, status) {
            (Ok(Ok(bytes)), Ok(Ok(status)))
                if closed && status.success() && deadline.is_current() =>
            {
                Invocation::Completed(bytes)
            }
            _ => Invocation::Unknown,
        }
    }

    async fn dispatch(
        &self,
        intent: &ProviderEffectIntent,
        payload: &[u8],
        window: EffectWindow,
    ) -> ProviderEffectDispatch {
        if payload.is_empty()
            || payload.len() > MAX_PACKET_BYTES
            || Sha256Digest::for_bytes(payload) != intent.payload_sha256
        {
            return ProviderEffectDispatch::NotDispatched {
                reason_code: "native_packet_binding".to_string(),
            };
        }
        let Some(deadline) = window.bound(self.config.timeout_ms) else {
            return ProviderEffectDispatch::NotDispatched {
                reason_code: "native_original_deadline".to_string(),
            };
        };
        match self.invoke("submit", payload, deadline).await {
            Invocation::BeforeStart => ProviderEffectDispatch::NotDispatched {
                reason_code: "native_owner_before_start".to_string(),
            },
            Invocation::Unknown => ProviderEffectDispatch::Unknown,
            Invocation::Completed(_) => {
                // A zero child exit does not establish retained exact bytes.
                // The same original deadline also covers this read-only query.
                match self.observe(intent, payload, deadline).await {
                    ProviderEffectLookup::Ack(ack) => ProviderEffectDispatch::Ack(ack),
                    ProviderEffectLookup::Unknown
                    | ProviderEffectLookup::NotFound
                    | ProviderEffectLookup::Conflict { .. } => ProviderEffectDispatch::Unknown,
                }
            }
        }
    }

    async fn lookup(
        &self,
        intent: &ProviderEffectIntent,
        payload: &[u8],
        window: EffectWindow,
    ) -> ProviderEffectLookup {
        let Some(deadline) = window.bound(self.config.timeout_ms) else {
            return ProviderEffectLookup::Unknown;
        };
        self.observe(intent, payload, deadline).await
    }

    async fn observe(
        &self,
        intent: &ProviderEffectIntent,
        payload: &[u8],
        deadline: BoundedDeadline,
    ) -> ProviderEffectLookup {
        if payload.is_empty()
            || payload.len() > MAX_PACKET_BYTES
            || Sha256Digest::for_bytes(payload) != intent.payload_sha256
        {
            return ProviderEffectLookup::Unknown;
        }
        let Invocation::Completed(bytes) = self.invoke("packet-status", payload, deadline).await
        else {
            return ProviderEffectLookup::Unknown;
        };
        let Some(observation) = pon_observation::parse(&bytes) else {
            return ProviderEffectLookup::Unknown;
        };
        if !observation.stored_exact {
            // Local missing data never becomes global absence or redispatch.
            return ProviderEffectLookup::Unknown;
        }
        ProviderEffectLookup::Ack(ProviderEffectAck::new(
            intent.key.clone(),
            intent.payload_sha256.clone(),
            observation.operation_digest(),
            ProviderEffectAckStatus::Completed,
        ))
    }
}

pub(super) async fn bounded_output(stream: impl AsyncRead + Unpin) -> std::io::Result<Vec<u8>> {
    let mut bytes = Vec::new();
    stream
        .take(MAX_OUTPUT_BYTES + 1)
        .read_to_end(&mut bytes)
        .await?;
    if bytes.len() as u64 > MAX_OUTPUT_BYTES {
        return Err(std::io::Error::other("native output limit"));
    }
    Ok(bytes)
}
