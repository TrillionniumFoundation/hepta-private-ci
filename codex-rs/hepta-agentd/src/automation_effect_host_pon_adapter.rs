//! Exact-byte local PoN adapter. Local absence is never authority to resend.
use super::pon_executable;
use super::pon_observation::parse_pon_chain_observation;
use super::pon_process;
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
use serde_json::Value;
use std::convert::Infallible;
use std::fs;
use std::path::Path;
use std::path::PathBuf;
use std::process::Command;
use std::process::Stdio;
use std::time::Duration;
use std::time::Instant;
pub(super) const MAX_PON_PROCESS_OUTPUT_BYTES: usize = 64 * 1024;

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

    pub(super) fn invoke(&self, operation: &str, wire_payload: &[u8]) -> PonInvocation {
        let Ok(runtime) = tokio::runtime::Handle::try_current() else {
            return PonInvocation::BeforeStart;
        };
        match runtime
            .block_on(self.invoke_at_contact(operation, wire_payload, || Ok::<(), Infallible>(())))
        {
            Ok(outcome) => outcome,
            Err(error) => match error {},
        }
    }

    async fn invoke_at_contact<E>(
        &self,
        operation: &str,
        wire_payload: &[u8],
        at_contact: impl FnOnce() -> Result<(), E> + Send,
    ) -> Result<PonInvocation, E> {
        let Some(deadline) = Instant::now().checked_add(self.timeout) else {
            return Ok(PonInvocation::BeforeStart);
        };
        if wire_payload.len() > 1024 * 1024 || self.validate_paths().is_err() {
            return Ok(PonInvocation::BeforeStart);
        }
        let Ok(executable) = pon_executable::PinnedExecutable::prepare(
            &self.binary,
            self.binary_sha256.as_str(),
            deadline,
        ) else {
            return Ok(PonInvocation::BeforeStart);
        };
        // Legacy provider methods enter through their spawn_blocking scope;
        // a guarded owner drives this future on its joined provider worker.
        // Hash/path verification is not preemptible, but no child may start if
        // it consumed the original deadline. The entire pipe exchange uses the
        // same deadline; stdout and stderr limits are equally authoritative.
        Ok(
            match pon_process::run_at_contact(
                self.command(operation, executable.path()),
                wire_payload,
                deadline,
                MAX_PON_PROCESS_OUTPUT_BYTES,
                at_contact,
            )
            .await?
            {
                pon_process::Outcome::BeforeStart => PonInvocation::BeforeStart,
                pon_process::Outcome::Unknown => PonInvocation::Unknown,
                pon_process::Outcome::Complete(stdout) => match serde_json::from_slice(&stdout) {
                    Ok(value) => PonInvocation::Value(value),
                    Err(_) => PonInvocation::Unknown,
                },
            },
        )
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

    pub(super) fn dispatch_blocking(
        &self,
        intent: ProviderEffectIntent,
        wire_payload: Vec<u8>,
    ) -> ProviderEffectDispatch {
        if Sha256Digest::for_bytes(&wire_payload) != intent.payload_sha256 {
            return ProviderEffectDispatch::NotDispatched {
                reason_code: "pon_packet_payload_binding_invalid".to_string(),
            };
        }
        Self::dispatch_observation(intent, self.invoke("submit", &wire_payload))
    }

    pub(super) async fn dispatch_with_payload_at_contact<E>(
        &self,
        intent: &ProviderEffectIntent,
        wire_payload: &[u8],
        at_contact: impl FnOnce() -> Result<(), E> + Send,
    ) -> Result<ProviderEffectDispatch, E> {
        if Sha256Digest::for_bytes(wire_payload) != intent.payload_sha256 {
            return Ok(ProviderEffectDispatch::NotDispatched {
                reason_code: "pon_packet_payload_binding_invalid".to_string(),
            });
        }
        let observation = self
            .invoke_at_contact("submit", wire_payload, at_contact)
            .await?;
        Ok(Self::dispatch_observation(intent.clone(), observation))
    }

    fn dispatch_observation(
        intent: ProviderEffectIntent,
        observation: PonInvocation,
    ) -> ProviderEffectDispatch {
        match observation {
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

    pub(super) fn observe_blocking(
        &self,
        intent: ProviderEffectIntent,
        wire_payload: Vec<u8>,
    ) -> Option<crate::AutomationEffectChainObservation> {
        if Sha256Digest::for_bytes(&wire_payload) != intent.payload_sha256 {
            return None;
        }
        self.chain_observation(intent, self.invoke("packet-status", &wire_payload))
    }

    pub(super) async fn observe_at_contact<E>(
        &self,
        intent: &ProviderEffectIntent,
        wire_payload: &[u8],
        at_contact: impl FnOnce() -> Result<(), E> + Send,
    ) -> Result<Option<crate::AutomationEffectChainObservation>, E> {
        if Sha256Digest::for_bytes(wire_payload) != intent.payload_sha256 {
            return Ok(None);
        }
        let observation = self
            .invoke_at_contact("packet-status", wire_payload, at_contact)
            .await?;
        Ok(self.chain_observation(intent.clone(), observation))
    }

    fn chain_observation(
        &self,
        intent: ProviderEffectIntent,
        observation: PonInvocation,
    ) -> Option<crate::AutomationEffectChainObservation> {
        let PonInvocation::Value(value) = observation else {
            return None;
        };
        let mut observation = parse_pon_chain_observation(
            &value,
            self.min_confirmation_depth,
            &self.min_confirmation_work_depth_hex,
        )?;
        observation.provider_effect_key = Some(intent.key.as_str().to_owned());
        observation.payload_sha256 = Some(intent.payload_sha256.as_str().to_owned());
        Some(observation)
    }

    pub(super) fn lookup_blocking(
        &self,
        intent: ProviderEffectIntent,
        wire_payload: Vec<u8>,
    ) -> ProviderEffectLookup {
        if Sha256Digest::for_bytes(&wire_payload) != intent.payload_sha256 {
            return ProviderEffectLookup::Conflict {
                observed_payload_sha256: Some(Sha256Digest::for_bytes(&wire_payload)),
            };
        }
        self.lookup_observation(intent, self.invoke("packet-status", &wire_payload))
    }

    pub(super) async fn lookup_at_contact<E>(
        &self,
        intent: &ProviderEffectIntent,
        wire_payload: &[u8],
        at_contact: impl FnOnce() -> Result<(), E> + Send,
    ) -> Result<ProviderEffectLookup, E> {
        if Sha256Digest::for_bytes(wire_payload) != intent.payload_sha256 {
            return Ok(ProviderEffectLookup::Conflict {
                observed_payload_sha256: Some(Sha256Digest::for_bytes(wire_payload)),
            });
        }
        let observation = self
            .invoke_at_contact("packet-status", wire_payload, at_contact)
            .await?;
        Ok(self.lookup_observation(intent.clone(), observation))
    }

    fn lookup_observation(
        &self,
        intent: ProviderEffectIntent,
        observation: PonInvocation,
    ) -> ProviderEffectLookup {
        let PonInvocation::Value(value) = observation else {
            return ProviderEffectLookup::Unknown;
        };
        let Some(observation) = parse_pon_chain_observation(
            &value,
            self.min_confirmation_depth,
            &self.min_confirmation_work_depth_hex,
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
        if wire_payload.len() > 1024 * 1024 {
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
        Self::lookup_for_reconciliation(self, intent, wire_payload)
    }
}

impl PonLocalProviderEffectAdapter {
    pub(super) fn lookup_for_reconciliation<'a>(
        &'a self,
        intent: &'a ProviderEffectIntent,
        wire_payload: Option<&'a [u8]>,
    ) -> ProviderEffectFuture<'a, ProviderEffectLookup> {
        let Some(wire_payload) = wire_payload else {
            return Box::pin(async { ProviderEffectLookup::Unknown });
        };
        if wire_payload.len() > 1024 * 1024 {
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
