//! Host-selected local provider composition. Recovery never resubmits a packet.
use super::pon_chain::parse_pon_chain_observation;
use codex_hepta_agent_protocol::AutomationEffectChainObservationV3;
use codex_hepta_contracts::ProviderEffectAck;
use codex_hepta_contracts::ProviderEffectAckStatus;
use codex_hepta_contracts::ProviderEffectAdapter;
use codex_hepta_contracts::ProviderEffectDispatch;
use codex_hepta_contracts::ProviderEffectFuture;
use codex_hepta_contracts::ProviderEffectIdempotencyCapability;
use codex_hepta_contracts::ProviderEffectIntent;
use codex_hepta_contracts::ProviderEffectKey;
use codex_hepta_contracts::ProviderEffectLookup;
use codex_hepta_contracts::Sha256Digest;
use codex_model_provider::HttpProviderEffectAdapter;
use serde_json::Value;
use std::fs;
use std::path::Path;
use std::path::PathBuf;
use std::process::Command;
use std::process::Stdio;
use std::time::Duration;

pub(super) const MAX_PON_PACKET_BYTES: usize =
    codex_hepta_automation::MAX_EFFECT_RECONCILIATION_PAYLOAD_BYTES;
pub(super) const MAX_PON_PROCESS_OUTPUT_BYTES: usize = 64 * 1024;

#[derive(Clone)]
pub(super) enum AgentdProviderEffectAdapter {
    #[cfg(test)]
    Hcsn(super::hcsn::HcsnProvider),
    Http(HttpProviderEffectAdapter),
    Pon(PonLocalProviderEffectAdapter),
}

impl std::fmt::Debug for AgentdProviderEffectAdapter {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            #[cfg(test)]
            Self::Hcsn(adapter) => formatter.debug_tuple("Hcsn").field(adapter).finish(),
            Self::Http(adapter) => formatter.debug_tuple("Http").field(adapter).finish(),
            Self::Pon(adapter) => formatter.debug_tuple("Pon").field(adapter).finish(),
        }
    }
}

impl ProviderEffectAdapter for AgentdProviderEffectAdapter {
    fn requires_reconciliation_payload(&self) -> bool {
        match self {
            #[cfg(test)]
            Self::Hcsn(_) => false,
            Self::Http(adapter) => adapter.requires_reconciliation_payload(),
            Self::Pon(adapter) => adapter.requires_reconciliation_payload(),
        }
    }

    fn capability(&self) -> ProviderEffectIdempotencyCapability {
        match self {
            #[cfg(test)]
            Self::Hcsn(_) => ProviderEffectIdempotencyCapability::Unsupported,
            Self::Http(adapter) => adapter.capability(),
            Self::Pon(adapter) => adapter.capability(),
        }
    }

    fn dispatch<'a>(
        &'a self,
        intent: &'a ProviderEffectIntent,
    ) -> ProviderEffectFuture<'a, ProviderEffectDispatch> {
        match self {
            // HCSN requires the complete signed effect request, never this generic seam.
            #[cfg(test)]
            Self::Hcsn(_) => Box::pin(async {
                ProviderEffectDispatch::NotDispatched {
                    reason_code: "hcsn_authorized_request_required".to_string(),
                }
            }),
            Self::Http(adapter) => adapter.dispatch(intent),
            Self::Pon(adapter) => adapter.dispatch(intent),
        }
    }

    fn dispatch_with_payload<'a>(
        &'a self,
        intent: &'a ProviderEffectIntent,
        wire_payload: &'a [u8],
    ) -> ProviderEffectFuture<'a, ProviderEffectDispatch> {
        match self {
            // HCSN requires the complete signed effect request, never this generic seam.
            #[cfg(test)]
            Self::Hcsn(_) => Box::pin(async {
                ProviderEffectDispatch::NotDispatched {
                    reason_code: "hcsn_authorized_request_required".to_string(),
                }
            }),
            Self::Http(adapter) => adapter.dispatch_with_payload(intent, wire_payload),
            Self::Pon(adapter) => adapter.dispatch_with_payload(intent, wire_payload),
        }
    }

    fn lookup<'a>(
        &'a self,
        key: &'a ProviderEffectKey,
    ) -> ProviderEffectFuture<'a, ProviderEffectLookup> {
        match self {
            #[cfg(test)]
            Self::Hcsn(_) => Box::pin(async { ProviderEffectLookup::Unknown }),
            Self::Http(adapter) => adapter.lookup(key),
            Self::Pon(adapter) => adapter.lookup(key),
        }
    }

    fn lookup_for_intent<'a>(
        &'a self,
        intent: &'a ProviderEffectIntent,
    ) -> ProviderEffectFuture<'a, ProviderEffectLookup> {
        match self {
            #[cfg(test)]
            Self::Hcsn(_) => Box::pin(async { ProviderEffectLookup::Unknown }),
            Self::Http(adapter) => adapter.lookup_for_intent(intent),
            Self::Pon(adapter) => adapter.lookup_for_intent(intent),
        }
    }

    fn lookup_for_reconciliation<'a>(
        &'a self,
        intent: &'a ProviderEffectIntent,
        wire_payload: Option<&'a [u8]>,
    ) -> ProviderEffectFuture<'a, ProviderEffectLookup> {
        match self {
            #[cfg(test)]
            Self::Hcsn(_) => Box::pin(async { ProviderEffectLookup::Unknown }),
            Self::Http(adapter) => adapter.lookup_for_reconciliation(intent, wire_payload),
            Self::Pon(adapter) => adapter.lookup_for_reconciliation(intent, wire_payload),
        }
    }
}

#[derive(Clone)]
pub(super) struct PonLocalProviderEffectAdapter {
    pub(super) binary: PathBuf,
    pub(super) binary_sha256: Sha256Digest,
    pub(super) store: PathBuf,
    pub(super) state_backend: String,
    pub(super) genesis_time: u64,
    pub(super) evaluation_policy: String,
    pub(super) task_profile: String,
    pub(super) model_profile: String,
    pub(super) workers: u64,
    pub(super) min_confirmation_depth: u64,
    pub(super) min_confirmation_work_depth_hex: String,
    pub(super) timeout: Duration,
}

impl std::fmt::Debug for PonLocalProviderEffectAdapter {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter
            .debug_struct("PonLocalProviderEffectAdapter")
            .field("binary", &self.binary)
            .field("binary_sha256", &self.binary_sha256)
            .field("store", &self.store)
            .field("state_backend", &self.state_backend)
            .field("genesis_time", &self.genesis_time)
            .field("evaluation_policy", &self.evaluation_policy)
            .field("task_profile", &self.task_profile)
            .field("model_profile", &self.model_profile)
            .field("workers", &self.workers)
            .field("min_confirmation_depth", &self.min_confirmation_depth)
            .field(
                "min_confirmation_work_depth_hex",
                &self.min_confirmation_work_depth_hex,
            )
            .field("timeout", &self.timeout)
            .finish()
    }
}

pub(super) enum PonInvocation {
    BeforeStart,
    Unknown,
    Value(Value),
}

impl PonLocalProviderEffectAdapter {
    pub(super) fn validate_paths(&self) -> Result<(), ()> {
        let canonical_store = self.store.canonicalize().map_err(|_| ())?;
        if canonical_store != self.store || !canonical_store.is_dir() {
            return Err(());
        }
        let database = self.store.join("native.sqlite");
        let metadata = fs::symlink_metadata(&database).map_err(|_| ())?;
        if metadata.file_type().is_symlink() || !metadata.is_file() {
            return Err(());
        }
        Ok(())
    }

    pub(super) fn command(&self, operation: &str, executable: &Path) -> Command {
        let mut command = Command::new(executable);
        command
            .arg(operation)
            .arg("--development")
            .arg("--store")
            .arg(&self.store)
            .arg("--state-backend")
            .arg(&self.state_backend)
            .arg("--genesis-time")
            .arg(self.genesis_time.to_string())
            .arg("--evaluation-policy")
            .arg(&self.evaluation_policy)
            .arg("--task-profile")
            .arg(&self.task_profile)
            .arg("--model-profile")
            .arg(&self.model_profile)
            .arg("--workers")
            .arg(self.workers.to_string())
            .arg("--packet-stdin")
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped());
        command
    }

    fn invoke(&self, operation: &str, wire_payload: &[u8]) -> PonInvocation {
        let Ok(runtime) = tokio::runtime::Handle::try_current() else {
            return PonInvocation::BeforeStart;
        };
        // Legacy inline/status paths retain their existing spawn_blocking scope.
        runtime.block_on(self.invoke_guarded(operation, wire_payload, /*guard*/ None))
    }

    fn block_digest(value: &Value) -> Option<Sha256Digest> {
        let block = value.get("result")?.get("block")?.as_str()?;
        if block.len() != 64
            || !block
                .bytes()
                .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
        {
            return None;
        }
        let mut binding = b"trillionnium.pon.block.v1\0".to_vec();
        binding.extend_from_slice(block.as_bytes());
        Some(Sha256Digest::for_bytes(&binding))
    }

    fn dispatch_blocking(
        &self,
        intent: ProviderEffectIntent,
        wire_payload: Vec<u8>,
    ) -> ProviderEffectDispatch {
        if Sha256Digest::for_bytes(&wire_payload) != intent.payload_sha256 {
            return ProviderEffectDispatch::NotDispatched {
                reason_code: "pon_packet_payload_binding_invalid".to_string(),
            };
        }
        Self::dispatch_result(intent, self.invoke("submit", &wire_payload))
    }

    pub(super) fn dispatch_result(
        intent: ProviderEffectIntent,
        invocation: PonInvocation,
    ) -> ProviderEffectDispatch {
        match invocation {
            PonInvocation::BeforeStart => ProviderEffectDispatch::NotDispatched {
                reason_code: "pon_local_owner_unavailable_before_start".to_string(),
            },
            PonInvocation::Unknown => ProviderEffectDispatch::Unknown,
            PonInvocation::Value(value) => {
                let Some(operation) = Self::block_digest(&value) else {
                    return ProviderEffectDispatch::Unknown;
                };
                ProviderEffectDispatch::Ack(ProviderEffectAck::new(
                    intent.key,
                    intent.payload_sha256,
                    operation,
                    ProviderEffectAckStatus::Completed,
                ))
            }
        }
    }

    fn observe_blocking(
        &self,
        intent: ProviderEffectIntent,
        wire_payload: Vec<u8>,
    ) -> Option<AutomationEffectChainObservationV3> {
        if Sha256Digest::for_bytes(&wire_payload) != intent.payload_sha256 {
            return None;
        }
        let PonInvocation::Value(value) = self.invoke("packet-status", &wire_payload) else {
            return None;
        };
        let observation = parse_pon_chain_observation(
            &value,
            self.min_confirmation_depth,
            &self.min_confirmation_work_depth_hex,
            &intent,
        )?;
        Some(observation)
    }

    fn lookup_blocking(
        &self,
        intent: ProviderEffectIntent,
        wire_payload: Vec<u8>,
    ) -> ProviderEffectLookup {
        if Sha256Digest::for_bytes(&wire_payload) != intent.payload_sha256 {
            return ProviderEffectLookup::Conflict {
                observed_payload_sha256: Some(Sha256Digest::for_bytes(&wire_payload)),
            };
        }
        let PonInvocation::Value(value) = self.invoke("packet-status", &wire_payload) else {
            return ProviderEffectLookup::Unknown;
        };
        let Some(observation) = parse_pon_chain_observation(
            &value,
            self.min_confirmation_depth,
            &self.min_confirmation_work_depth_hex,
            &intent,
        ) else {
            return ProviderEffectLookup::Unknown;
        };
        if !observation.stored_exact {
            // Local absence cannot prove NotDispatched on another peer and must
            // never authorize a second physical send.
            return ProviderEffectLookup::Unknown;
        }
        let Some(operation) = Self::block_digest(&value) else {
            return ProviderEffectLookup::Unknown;
        };
        ProviderEffectLookup::Ack(ProviderEffectAck::new(
            intent.key,
            intent.payload_sha256,
            operation,
            ProviderEffectAckStatus::Completed,
        ))
    }
}
impl ProviderEffectAdapter for PonLocalProviderEffectAdapter {
    fn requires_reconciliation_payload(&self) -> bool {
        true
    }

    fn capability(&self) -> ProviderEffectIdempotencyCapability {
        ProviderEffectIdempotencyCapability::KeyAndStatusLookup
    }

    fn dispatch<'a>(
        &'a self,
        _intent: &'a ProviderEffectIntent,
    ) -> ProviderEffectFuture<'a, ProviderEffectDispatch> {
        Box::pin(async {
            ProviderEffectDispatch::NotDispatched {
                reason_code: "pon_exact_packet_bytes_required".to_string(),
            }
        })
    }

    fn dispatch_with_payload<'a>(
        &'a self,
        intent: &'a ProviderEffectIntent,
        wire_payload: &'a [u8],
    ) -> ProviderEffectFuture<'a, ProviderEffectDispatch> {
        if wire_payload.is_empty() || wire_payload.len() > MAX_PON_PACKET_BYTES {
            return Box::pin(async {
                ProviderEffectDispatch::NotDispatched {
                    reason_code: "pon_exact_packet_too_large".to_string(),
                }
            });
        }
        let adapter = self.clone();
        let intent = intent.clone();
        let wire_payload = wire_payload.to_vec();
        Box::pin(async move {
            tokio::task::spawn_blocking(move || adapter.dispatch_blocking(intent, wire_payload))
                .await
                .unwrap_or(ProviderEffectDispatch::Unknown)
        })
    }

    fn lookup<'a>(
        &'a self,
        _key: &'a ProviderEffectKey,
    ) -> ProviderEffectFuture<'a, ProviderEffectLookup> {
        Box::pin(async { ProviderEffectLookup::Unknown })
    }

    fn lookup_for_reconciliation<'a>(
        &'a self,
        intent: &'a ProviderEffectIntent,
        wire_payload: Option<&'a [u8]>,
    ) -> ProviderEffectFuture<'a, ProviderEffectLookup> {
        let Some(wire_payload) = wire_payload else {
            return Box::pin(async { ProviderEffectLookup::Unknown });
        };
        if wire_payload.is_empty() || wire_payload.len() > MAX_PON_PACKET_BYTES {
            return Box::pin(async { ProviderEffectLookup::Unknown });
        }
        let adapter = self.clone();
        let intent = intent.clone();
        let wire_payload = wire_payload.to_vec();
        Box::pin(async move {
            tokio::task::spawn_blocking(move || adapter.lookup_blocking(intent, wire_payload))
                .await
                .unwrap_or(ProviderEffectLookup::Unknown)
        })
    }
}

impl AgentdProviderEffectAdapter {
    pub(super) async fn current_chain_observation(
        &self,
        intent: &ProviderEffectIntent,
        wire_payload: Option<&[u8]>,
    ) -> Option<AutomationEffectChainObservationV3> {
        let Self::Pon(adapter) = self else {
            return None;
        };
        let wire_payload = wire_payload?;
        if wire_payload.is_empty() || wire_payload.len() > MAX_PON_PACKET_BYTES {
            return None;
        }
        let wire_payload = wire_payload.to_vec();
        let adapter = adapter.clone();
        let intent = intent.clone();
        let expected = intent.clone();
        let observation =
            tokio::task::spawn_blocking(move || adapter.observe_blocking(intent, wire_payload))
                .await
                .ok()
                .flatten()?;
        (observation.provider_effect_key == expected.key
            && observation.payload_sha256 == expected.payload_sha256)
            .then_some(observation)
    }
}

#[cfg(all(
    test,
    target_os = "linux",
    any(target_arch = "x86_64", target_arch = "aarch64")
))]
#[path = "automation_effect_host_pon_provider_tests.rs"]
pub(super) mod tests;

#[cfg(all(
    test,
    target_os = "linux",
    any(target_arch = "x86_64", target_arch = "aarch64")
))]
#[path = "automation_effect_host_pon_chain_tests.rs"]
mod native_chain_tests;
