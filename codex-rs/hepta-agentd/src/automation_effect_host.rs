//! Host-owned composition for final-use-authorized automation effects.
//!
//! The TaskFlow owner persists intent/attempt/reconciliation state. Agentd owns
//! the selected provider contract and final-use verifier. Control callers can
//! transport a signed grant and exact provider bytes, but they cannot select a
//! provider endpoint, destination, final-use scope, subject, or TaskFlow fence.

use std::collections::BTreeMap;
use std::fs;
use std::io;
use std::io::Read;
use std::path::Path;
use std::path::PathBuf;
use std::process::Command;
use std::process::Stdio;
use std::sync::Arc;
use std::sync::Mutex;
use std::thread;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_automation::AuthorizedEffectDriver;
use codex_hepta_automation::AuthorizedEffectDriverError;
use codex_hepta_automation::AuthorizedEffectExecutionInput;
use codex_hepta_automation::AuthorizedEffectIntent;
use codex_hepta_automation::AuthorizedEffectOutcome;
use codex_hepta_automation::AuthorizedEffectPending;
use codex_hepta_automation::AuthorizedEffectProviderReceipt;
use codex_hepta_automation::AuthorizedEffectRecovery;
use codex_hepta_automation::AuthorizedEffectRecoveryResult;
use codex_hepta_automation::AuthorizedEffectRequest;
#[cfg(test)]
use codex_hepta_automation::AuthorizedTaskFlowEffectRequest;
use codex_hepta_automation::AutomationStore;
use codex_hepta_automation::TaskFlowFence;
use codex_hepta_automation::TaskFlowStepObservation;
use codex_hepta_automation::TaskFlowStepReceipt;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::ProviderEffectAck;
use codex_hepta_contracts::ProviderEffectAckSource;
use codex_hepta_contracts::ProviderEffectAckStatus;
use codex_hepta_contracts::ProviderEffectAdapter;
use codex_hepta_contracts::ProviderEffectDispatch;
use codex_hepta_contracts::ProviderEffectFuture;
use codex_hepta_contracts::ProviderEffectIdempotencyCapability;
use codex_hepta_contracts::ProviderEffectIntent;
use codex_hepta_contracts::ProviderEffectKey;
use codex_hepta_contracts::ProviderEffectLookup;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_model_provider::HttpProviderEffectAdapter;
use codex_model_provider::HttpProviderEffectConfig;
use codex_model_provider::HttpProviderEffectContractAttestation;
use http::HeaderMap;
use http::HeaderName;
use http::HeaderValue;
use serde::Deserialize;
use serde_json::Value;
use sha2::Digest;
use sha2::Sha256;

use crate::AgentdError;
use crate::AgentdIdentity;

#[path = "automation_effect_host_pq.rs"]
mod pq;

#[path = "automation_effect_host_pon_task_acceptance.rs"]
mod pon_task_acceptance;

#[path = "automation_effect_host_pon_executable.rs"]
mod pon_executable;
#[path = "automation_effect_host_pon_process.rs"]
mod pon_process;

#[cfg(all(test, unix))]
#[path = "automation_effect_host_config_tests.rs"]
mod config_tests;
#[cfg(all(test, unix))]
#[path = "automation_effect_host_pon_config_tests.rs"]
mod pon_config_tests;
#[cfg(all(test, unix))]
#[path = "automation_effect_host_pon_tests.rs"]
mod pon_lifecycle_tests;

const AUTOMATION_EFFECT_HOST_SCHEMA_VERSION: u32 = 1;
const MAX_AUTOMATION_EFFECT_HOST_FILE_BYTES: u64 = 64 * 1024;
const MAX_AUTOMATION_EFFECT_REVOCATIONS_FILE_BYTES: u64 = 4 * 1024 * 1024;
const MAX_PROVIDER_HEADERS: usize = 64;
const AUTOMATION_EFFECT_HOST_PON_SCHEMA_VERSION: u32 = 3;
const PON_PROVIDER_KIND: &str = "trillionnium-pon-local-v1";
const MAX_PON_BINARY_BYTES: u64 = 256 * 1024 * 1024;
const MAX_PON_PROCESS_OUTPUT_BYTES: usize = 64 * 1024;

#[derive(Clone, Copy, Eq, PartialEq)]
enum EffectHostEntry {
    OrdinaryPq,
    #[cfg(test)]
    ClassicalQualification,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct AutomationEffectHostFileV3 {
    schema_version: u32,
    provider_kind: String,
    provider_scope: String,
    destination_id: String,
    final_use_scope_sha256: String,
    chain_binary: PathBuf,
    chain_binary_sha256: String,
    chain_store: PathBuf,
    chain_state_backend: String,
    chain_genesis_time: u64,
    chain_evaluation_policy: String,
    chain_task_profile: String,
    chain_model_profile: String,
    chain_workers: u64,
    chain_min_confirmation_depth: u64,
    chain_min_confirmation_work_depth_hex: String,
    timeout_ms: u64,
    contract_id: String,
    contract_sha256: String,
    contract_authority_epoch: u64,
    contract_signature_hex: String,
    contract_verifying_key_hex: String,
    final_use_signer_id: String,
    final_use_verifying_key_hex: String,
    final_use_revocations_file: PathBuf,
}

enum AutomationEffectHostFile {
    Http(AutomationEffectHostFileV1),
    Pon(AutomationEffectHostFileV3),
}

#[derive(Clone)]
enum AgentdProviderEffectAdapter {
    Http(HttpProviderEffectAdapter),
    Pon(PonLocalProviderEffectAdapter),
}

impl std::fmt::Debug for AgentdProviderEffectAdapter {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::Http(adapter) => formatter.debug_tuple("Http").field(adapter).finish(),
            Self::Pon(adapter) => formatter.debug_tuple("Pon").field(adapter).finish(),
        }
    }
}

impl ProviderEffectAdapter for AgentdProviderEffectAdapter {
    fn capability(&self) -> ProviderEffectIdempotencyCapability {
        match self {
            Self::Http(adapter) => adapter.capability(),
            Self::Pon(adapter) => adapter.capability(),
        }
    }

    fn dispatch<'a>(
        &'a self,
        intent: &'a ProviderEffectIntent,
    ) -> ProviderEffectFuture<'a, ProviderEffectDispatch> {
        match self {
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
            Self::Http(adapter) => adapter.dispatch_with_payload(intent, wire_payload),
            Self::Pon(adapter) => adapter.dispatch_with_payload(intent, wire_payload),
        }
    }

    fn lookup<'a>(
        &'a self,
        key: &'a ProviderEffectKey,
    ) -> ProviderEffectFuture<'a, ProviderEffectLookup> {
        match self {
            Self::Http(adapter) => adapter.lookup(key),
            Self::Pon(adapter) => adapter.lookup(key),
        }
    }

    fn lookup_for_intent<'a>(
        &'a self,
        intent: &'a ProviderEffectIntent,
    ) -> ProviderEffectFuture<'a, ProviderEffectLookup> {
        match self {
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
            Self::Http(adapter) => adapter.lookup_for_reconciliation(intent, wire_payload),
            Self::Pon(adapter) => adapter.lookup_for_reconciliation(intent, wire_payload),
        }
    }
}

#[derive(Clone)]
struct PonLocalProviderEffectAdapter {
    binary: PathBuf,
    binary_sha256: Sha256Digest,
    store: PathBuf,
    state_backend: String,
    genesis_time: u64,
    evaluation_policy: String,
    task_profile: String,
    model_profile: String,
    workers: u64,
    min_confirmation_depth: u64,
    min_confirmation_work_depth_hex: String,
    timeout: Duration,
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

enum PonInvocation {
    BeforeStart,
    Unknown,
    Value(Value),
}

impl PonLocalProviderEffectAdapter {
    fn validate_paths(&self) -> Result<(), ()> {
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

    fn command(&self, operation: &str, executable: &Path) -> Command {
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
        let Some(deadline) = Instant::now().checked_add(self.timeout) else {
            return PonInvocation::BeforeStart;
        };
        if wire_payload.len() > 1024 * 1024 || self.validate_paths().is_err() {
            return PonInvocation::BeforeStart;
        }
        let Ok(executable) = pon_executable::PinnedExecutable::prepare(
            &self.binary,
            self.binary_sha256.as_str(),
            deadline,
        ) else {
            return PonInvocation::BeforeStart;
        };
        let Ok(runtime) = tokio::runtime::Handle::try_current() else {
            return PonInvocation::BeforeStart;
        };
        // Provider methods enter here via their existing spawn_blocking scope.
        // Hash/path verification is not preemptible, but no child may start if
        // it consumed the original deadline. The entire pipe exchange uses the
        // same deadline; stdout and stderr limits are equally authoritative.
        match runtime.block_on(pon_process::run(
            self.command(operation, executable.path()),
            wire_payload,
            deadline,
            MAX_PON_PROCESS_OUTPUT_BYTES,
        )) {
            pon_process::Outcome::BeforeStart => PonInvocation::BeforeStart,
            pon_process::Outcome::Unknown => PonInvocation::Unknown,
            pon_process::Outcome::Complete(stdout) => match serde_json::from_slice(&stdout) {
                Ok(value) => PonInvocation::Value(value),
                Err(_) => PonInvocation::Unknown,
            },
        }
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
        match self.invoke("submit", &wire_payload) {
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
    ) -> Option<crate::AutomationEffectChainObservation> {
        if Sha256Digest::for_bytes(&wire_payload) != intent.payload_sha256 {
            return None;
        }
        let PonInvocation::Value(value) = self.invoke("packet-status", &wire_payload) else {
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

impl AgentdProviderEffectAdapter {
    async fn current_chain_observation(
        &self,
        intent: &ProviderEffectIntent,
        wire_payload: Option<&[u8]>,
    ) -> Option<crate::AutomationEffectChainObservation> {
        let Self::Pon(adapter) = self else {
            return None;
        };
        let wire_payload = wire_payload?;
        if wire_payload.len() > 1024 * 1024 {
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
        chain_observation_matches_intent(&observation, &expected).then_some(observation)
    }
}

fn chain_observation_matches_intent(
    observation: &crate::AutomationEffectChainObservation,
    intent: &ProviderEffectIntent,
) -> bool {
    observation.provider_effect_key.as_deref() == Some(intent.key.as_str())
        && observation.payload_sha256.as_deref() == Some(intent.payload_sha256.as_str())
}

fn lower_hex_32(value: &str) -> bool {
    value.len() == 64
        && value
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
}

fn lower_hex_64(value: &str) -> bool {
    value.len() == 128
        && value
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
}

fn work_bytes(value: &str) -> Option<[u8; 64]> {
    if !lower_hex_64(value) {
        return None;
    }
    let mut bytes = [0_u8; 64];
    for (index, byte) in bytes.iter_mut().enumerate() {
        let offset = index * 2;
        *byte = u8::from_str_radix(&value[offset..offset + 2], 16).ok()?;
    }
    Some(bytes)
}

fn work_difference_hex(tip: &str, block: &str) -> Option<String> {
    let tip = work_bytes(tip)?;
    let block = work_bytes(block)?;
    if tip < block {
        return None;
    }
    let mut out = [0_u8; 64];
    let mut borrow = 0_u16;
    for index in (0..64).rev() {
        let left = u16::from(tip[index]);
        let right = u16::from(block[index]) + borrow;
        if left >= right {
            out[index] = (left - right) as u8;
            borrow = 0;
        } else {
            out[index] = (256 + left - right) as u8;
            borrow = 1;
        }
    }
    if borrow != 0 {
        return None;
    }
    const HEX: &[u8; 16] = b"0123456789abcdef";
    let mut encoded = String::with_capacity(128);
    for byte in out {
        encoded.push(char::from(HEX[usize::from(byte >> 4)]));
        encoded.push(char::from(HEX[usize::from(byte & 0x0f)]));
    }
    Some(encoded)
}

fn parse_pon_chain_observation(
    value: &Value,
    min_confirmation_depth: u64,
    min_confirmation_work_depth_hex: &str,
) -> Option<crate::AutomationEffectChainObservation> {
    if !(1..=4096).contains(&min_confirmation_depth)
        || !lower_hex_64(min_confirmation_work_depth_hex)
        || min_confirmation_work_depth_hex
            .bytes()
            .all(|byte| byte == b'0')
    {
        return None;
    }
    let result = value.get("result")?;
    if result.get("schema")?.as_str()? != "pon-native-exact-packet-observation-v3"
        || !result.get("local_target_only")?.as_bool()?
        || result.get("global_absence_authority")?.as_bool()?
        || result.get("confirmation_authority")?.as_bool()?
        || result.get("finality_authority")?.as_bool()?
        || result.get("execution_authority")?.as_bool()?
        || result.get("production_activation")?.as_bool()?
    {
        return None;
    }
    let block_id = result.get("block")?.as_str()?.to_string();
    let active_tip = result.get("active_tip")?.as_str()?.to_string();
    let active_tip_chainwork_hex = result
        .get("active_tip_chainwork_hex")?
        .as_str()?
        .to_string();
    if !lower_hex_32(&block_id)
        || !lower_hex_32(&active_tip)
        || !lower_hex_64(&active_tip_chainwork_hex)
    {
        return None;
    }
    let stored_exact = result.get("stored_exact")?.as_bool()?;
    let active_chain_member = result.get("active_chain_member")?.as_bool()?;
    let block_height = match result.get("block_height")? {
        Value::Null => None,
        value => Some(value.as_u64()?),
    };
    let block_chainwork_hex = match result.get("block_chainwork_hex")? {
        Value::Null => None,
        value => {
            let value = value.as_str()?.to_string();
            if !lower_hex_64(&value) {
                return None;
            }
            Some(value)
        }
    };
    let active_depth = match result.get("active_depth")? {
        Value::Null => None,
        value => Some(value.as_u64()?),
    };
    let active_work_depth_hex = match result.get("active_work_depth_hex")? {
        Value::Null => None,
        value => {
            let value = value.as_str()?.to_string();
            if !lower_hex_64(&value) {
                return None;
            }
            Some(value)
        }
    };
    let active_tip_height = result.get("active_tip_height")?.as_u64()?;
    let active_membership_sql_budget = result.get("active_membership_sql_budget")?.as_u64()?;
    let active_membership_sql_lookups = match result.get("active_membership_sql_lookups")? {
        Value::Null => None,
        value => Some(value.as_u64()?),
    };
    let owner_generation = result.get("generation")?.as_u64()?;
    if owner_generation == 0
        || active_membership_sql_budget != 1024
        || (!stored_exact
            && (block_height.is_some()
                || block_chainwork_hex.is_some()
                || active_chain_member
                || active_depth.is_some()
                || active_work_depth_hex.is_some()
                || active_membership_sql_lookups.is_some()))
        || (stored_exact
            && (block_height.is_none()
                || block_chainwork_hex.is_none()
                || !active_membership_sql_lookups
                    .is_some_and(|lookups| (2..=active_membership_sql_budget).contains(&lookups))))
        || (active_chain_member != active_depth.is_some())
        || (active_chain_member != active_work_depth_hex.is_some())
        || block_height.is_some_and(|height| height > active_tip_height && active_chain_member)
    {
        return None;
    }
    // Height, identity and work are distinct checked facts. A plausible depth
    // must not bypass the signed consumer's minimum-height policy.
    let expected_depth = if active_chain_member {
        Some(active_tip_height.checked_sub(block_height?)?)
    } else {
        None
    };
    if active_depth != expected_depth
        || (block_id == active_tip && !active_chain_member)
        || (active_chain_member
            && ((block_id == active_tip) != (block_height == Some(active_tip_height))))
    {
        return None;
    }
    if active_chain_member {
        let expected =
            work_difference_hex(&active_tip_chainwork_hex, block_chainwork_hex.as_deref()?)?;
        if active_work_depth_hex.as_deref()? != expected
            || (expected.bytes().all(|byte| byte == b'0') != (active_depth == Some(0)))
        {
            return None;
        }
    }
    let confirmation_policy_satisfied = active_chain_member
        && active_depth.is_some_and(|depth| depth >= min_confirmation_depth)
        && active_work_depth_hex
            .as_deref()
            .is_some_and(|depth| depth >= min_confirmation_work_depth_hex);
    let accepted_task = pon_task_acceptance::parse(result)?;
    if accepted_task.is_some() && (!stored_exact || !active_chain_member) {
        return None;
    }
    Some(crate::AutomationEffectChainObservation {
        schema_version: codex_hepta_agent_protocol::AUTOMATION_EFFECT_CHAIN_OBSERVATION_VERSION,
        block_id,
        stored_exact,
        block_height,
        block_chainwork_hex,
        active_tip,
        active_tip_height,
        active_tip_chainwork_hex,
        active_chain_member,
        active_depth,
        active_work_depth_hex,
        active_membership_sql_lookups,
        active_membership_sql_budget,
        confirmation_policy_min_depth: min_confirmation_depth,
        confirmation_policy_min_work_depth_hex: min_confirmation_work_depth_hex.to_string(),
        confirmation_policy_satisfied,
        provider_effect_key: None,
        payload_sha256: None,
        accepted_task,
        owner_generation,
        local_target_only: true,
        global_absence_authority: false,
        confirmation_authority: false,
        finality_authority: false,
        execution_authority: false,
    })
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

fn verify_pinned_binary(path: &Path, expected: &Sha256Digest) -> Result<(), AgentdError> {
    if !path.is_absolute() || path.canonicalize()? != path {
        return Err(AgentdError::Invalid(
            "PoN binary must be absolute, canonical and symlink-free".to_string(),
        ));
    }
    // Use the same non-following, non-blocking descriptor for metadata and bytes.
    // Executable mode permits reads, but never group/world writes.
    let mut file = open_protected_file(path)?;
    let metadata = file.metadata()?;
    if !metadata.is_file() || metadata.len() == 0 || metadata.len() > MAX_PON_BINARY_BYTES {
        return Err(AgentdError::Invalid(
            "PoN binary identity is invalid".to_string(),
        ));
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        if metadata.permissions().mode() & 0o022 != 0 || metadata.permissions().mode() & 0o111 == 0
        {
            return Err(AgentdError::Invalid(
                "PoN binary permissions are unsafe".to_string(),
            ));
        }
    }
    let mut hasher = Sha256::new();
    let mut buffer = [0_u8; 64 * 1024];
    let mut observed_size = 0_u64;
    let mut bounded = (&mut file).take(MAX_PON_BINARY_BYTES + 1);
    loop {
        let read = bounded.read(&mut buffer)?;
        if read == 0 {
            break;
        }
        observed_size =
            observed_size
                .checked_add(u64::try_from(read).map_err(|_| {
                    AgentdError::Invalid("PoN binary length is invalid".to_string())
                })?)
                .ok_or_else(|| AgentdError::Invalid("PoN binary length overflow".to_string()))?;
        hasher.update(&buffer[..read]);
    }
    let final_metadata = file.metadata()?;
    let named_metadata = fs::symlink_metadata(path)?;
    let unchanged = observed_size > 0
        && observed_size <= MAX_PON_BINARY_BYTES
        && observed_size == metadata.len()
        && final_metadata.len() == observed_size
        && final_metadata.modified()? == metadata.modified()?
        && named_metadata.is_file();
    #[cfg(unix)]
    let unchanged = {
        use std::os::unix::fs::MetadataExt;
        unchanged
            && named_metadata.dev() == metadata.dev()
            && named_metadata.ino() == metadata.ino()
            && final_metadata.mode() == metadata.mode()
            && final_metadata.ctime() == metadata.ctime()
            && final_metadata.ctime_nsec() == metadata.ctime_nsec()
    };
    #[cfg(windows)]
    let unchanged = {
        let named = open_protected_file(path)?;
        let named = winapi_util::file::information(&named)?;
        let opened = winapi_util::file::information(&file)?;
        unchanged
            && named.volume_serial_number() == opened.volume_serial_number()
            && named.file_index() == opened.file_index()
    };
    if !unchanged {
        return Err(AgentdError::Invalid(
            "PoN binary changed during its bounded read".to_string(),
        ));
    }
    let observed =
        Sha256Digest::parse(format!("{:x}", hasher.finalize())).map_err(AgentdError::Invalid)?;
    if &observed != expected {
        return Err(AgentdError::GenerationFenced(
            "PoN binary digest changed".to_string(),
        ));
    }
    Ok(())
}

fn pon_contract_digest(config: &AutomationEffectHostFileV3) -> Result<Sha256Digest, AgentdError> {
    let value = serde_json::json!({
        "schema":"hepta-agentd-pon-provider-contract-v2",
        "provider_kind":config.provider_kind,
        "provider_scope":config.provider_scope,
        "destination_id":config.destination_id,
        "chain_binary":config.chain_binary,
        "chain_binary_sha256":config.chain_binary_sha256,
        "chain_store":config.chain_store,
        "chain_state_backend":config.chain_state_backend,
        "chain_genesis_time":config.chain_genesis_time,
        "chain_evaluation_policy":config.chain_evaluation_policy,
        "chain_task_profile":config.chain_task_profile,
        "chain_model_profile":config.chain_model_profile,
        "chain_workers":config.chain_workers,
        "chain_min_confirmation_depth":config.chain_min_confirmation_depth,
        "chain_min_confirmation_work_depth_hex":config.chain_min_confirmation_work_depth_hex,
        "timeout_ms":config.timeout_ms,
    });
    let mut bytes = b"hepta.agentd.pon-provider-contract.v2\0".to_vec();
    bytes.extend_from_slice(&serde_json::to_vec(&value)?);
    Ok(Sha256Digest::for_bytes(&bytes))
}

#[derive(Clone, Debug)]
pub(crate) enum AgentdAutomationEffectReconcileOutcome {
    Observed {
        receipt: Box<TaskFlowStepReceipt>,
        chain: Option<Box<crate::AutomationEffectChainObservation>>,
    },
    Indeterminate,
    ProvenAbsent,
}

#[cfg(test)]
#[test]
fn reconciliation_outcome_keeps_receipts_out_of_line() {
    let size = std::mem::size_of::<AgentdAutomationEffectReconcileOutcome>();
    assert!(size <= 32, "reconciliation outcome occupied {size} bytes");
}

#[derive(Clone)]
pub(crate) struct AgentdAutomationEffectHost {
    agent_id: codex_hepta_contracts::AgentId,
    provider_scope: String,
    destination_id: String,
    final_use_scope_digest: Sha256Digest,
    authority: FinalUseAuthority,
    revocations_file: PathBuf,
    // Serialize refreshes; the existing durable authority owns the only head.
    #[cfg(test)]
    revocation_refresh: Arc<Mutex<()>>,
    adapter: AgentdProviderEffectAdapter,
    pq: Option<Arc<pq::PqEffectRuntime>>,
}

impl std::fmt::Debug for AgentdAutomationEffectHost {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter
            .debug_struct("AgentdAutomationEffectHost")
            .field("agent_id", &self.agent_id)
            .field("provider_scope", &self.provider_scope)
            .field("destination_id", &self.destination_id)
            .field("final_use_scope_digest", &self.final_use_scope_digest)
            .field("adapter", &self.adapter)
            .finish_non_exhaustive()
    }
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct AutomationEffectHostFileV1 {
    schema_version: u32,
    provider_scope: String,
    destination_id: String,
    final_use_scope_sha256: String,
    dispatch_url: String,
    lookup_url_template: String,
    #[serde(default)]
    headers: BTreeMap<String, String>,
    timeout_ms: u64,
    contract_id: String,
    contract_sha256: String,
    contract_authority_epoch: u64,
    contract_signature_hex: String,
    contract_verifying_key_hex: String,
    final_use_signer_id: String,
    final_use_verifying_key_hex: String,
    final_use_revocations_file: PathBuf,
}

impl AgentdAutomationEffectHost {
    pub(crate) fn open(identity: &AgentdIdentity, path: &Path) -> Result<Self, AgentdError> {
        Self::open_with_entry(identity, path, EffectHostEntry::OrdinaryPq)
    }

    #[cfg(test)]
    fn open_classical_qualification(
        identity: &AgentdIdentity,
        path: &Path,
    ) -> Result<Self, AgentdError> {
        Self::open_with_entry(identity, path, EffectHostEntry::ClassicalQualification)
    }

    fn open_with_entry(
        identity: &AgentdIdentity,
        path: &Path,
        entry: EffectHostEntry,
    ) -> Result<Self, AgentdError> {
        let bytes = read_protected_file(path, 256 * 1024, "automation effect host file")?;
        let selector: Value = serde_json::from_slice(&bytes)?;
        if selector.get("schema_version").and_then(Value::as_u64) == Some(4) {
            return pq::open(identity, &bytes);
        }
        if entry == EffectHostEntry::OrdinaryPq {
            return Err(AgentdError::Invalid(
                "ordinary automation effects require explicit PQ host schema 4".into(),
            ));
        }
        let config = match read_host_file(path)? {
            AutomationEffectHostFile::Http(config) => config,
            AutomationEffectHostFile::Pon(config) => return Self::open_pon(identity, config),
        };
        if config.schema_version != AUTOMATION_EFFECT_HOST_SCHEMA_VERSION {
            return Err(AgentdError::Invalid(
                "unsupported automation effect host schema".to_string(),
            ));
        }
        validate_host_identifier("provider_scope", &config.provider_scope)?;
        validate_host_identifier("destination_id", &config.destination_id)?;
        if config.timeout_ms == 0 || config.timeout_ms > 30_000 {
            return Err(AgentdError::Invalid(
                "automation effect timeout_ms must be 1..=30000".to_string(),
            ));
        }
        if config.headers.len() > MAX_PROVIDER_HEADERS {
            return Err(AgentdError::Invalid(
                "automation effect provider header bound exceeded".to_string(),
            ));
        }

        let final_use_scope_digest = Sha256Digest::parse(config.final_use_scope_sha256.clone())
            .map_err(AgentdError::Invalid)?;
        let declared_contract_digest =
            Sha256Digest::parse(config.contract_sha256.clone()).map_err(AgentdError::Invalid)?;
        let contract_signature =
            decode_hex_array::<64>(&config.contract_signature_hex, "contract_signature_hex")?;
        let contract_verifying_key = decode_hex_array::<32>(
            &config.contract_verifying_key_hex,
            "contract_verifying_key_hex",
        )?;
        let final_use_verifying_key = decode_hex_array::<32>(
            &config.final_use_verifying_key_hex,
            "final_use_verifying_key_hex",
        )?;

        let mut headers = HeaderMap::new();
        for (name, value) in config.headers {
            let name = HeaderName::from_bytes(name.as_bytes()).map_err(|error| {
                AgentdError::Invalid(format!("invalid provider header name: {error}"))
            })?;
            let value = HeaderValue::from_bytes(value.as_bytes()).map_err(|error| {
                AgentdError::Invalid(format!("invalid provider header value: {error}"))
            })?;
            headers.append(name, value);
        }

        let attestation = HttpProviderEffectContractAttestation::verify_signed(
            config.contract_id.clone(),
            declared_contract_digest,
            config.contract_authority_epoch,
            &contract_signature,
            &contract_verifying_key,
        )
        .map_err(AgentdError::Invalid)?;
        let provider_config = HttpProviderEffectConfig {
            dispatch_url: config.dispatch_url,
            lookup_url_template: config.lookup_url_template,
            headers,
            timeout: Duration::from_millis(config.timeout_ms),
            contract_id: config.contract_id,
            attestation: Some(attestation),
        };
        let adapter =
            HttpProviderEffectAdapter::new(provider_config).map_err(AgentdError::Invalid)?;

        if !config.final_use_revocations_file.is_absolute() {
            return Err(AgentdError::Invalid(
                "final_use_revocations_file must be absolute".to_string(),
            ));
        }
        let initial_revocations = read_revocations_file(&config.final_use_revocations_file)?;

        let authority_root = identity
            .layout
            .automation_root()
            .join("final-use-authority");
        fs::create_dir_all(&authority_root)?;
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            fs::set_permissions(&authority_root, fs::Permissions::from_mode(0o700))?;
        }
        let authority = FinalUseAuthority::open_state_dir(
            &authority_root,
            config.final_use_signer_id,
            final_use_verifying_key,
            initial_revocations,
        )
        .map_err(|error| {
            AgentdError::Protocol(format!(
                "open automation final-use authority state: {error}"
            ))
        })?;

        Ok(Self {
            agent_id: identity.agent_id.clone(),
            provider_scope: config.provider_scope,
            destination_id: config.destination_id,
            final_use_scope_digest,
            authority,
            revocations_file: config.final_use_revocations_file,
            #[cfg(test)]
            revocation_refresh: Arc::new(Mutex::new(())),
            adapter: AgentdProviderEffectAdapter::Http(adapter),
            pq: None,
        })
    }

    fn open_pon(
        identity: &AgentdIdentity,
        config: AutomationEffectHostFileV3,
    ) -> Result<Self, AgentdError> {
        if config.schema_version != AUTOMATION_EFFECT_HOST_PON_SCHEMA_VERSION
            || config.provider_kind != PON_PROVIDER_KIND
        {
            return Err(AgentdError::Invalid(
                "unsupported PoN automation effect host schema".to_string(),
            ));
        }
        validate_host_identifier("provider_scope", &config.provider_scope)?;
        validate_host_identifier("destination_id", &config.destination_id)?;
        validate_host_identifier("chain_evaluation_policy", &config.chain_evaluation_policy)?;
        validate_host_identifier("chain_task_profile", &config.chain_task_profile)?;
        validate_host_identifier("chain_model_profile", &config.chain_model_profile)?;
        if !matches!(
            config.chain_state_backend.as_str(),
            "legacy-v2" | "authenticated-v1"
        ) || config.chain_genesis_time == 0
            || !(1..=64).contains(&config.chain_workers)
            || !(1..=4096).contains(&config.chain_min_confirmation_depth)
            || !lower_hex_64(&config.chain_min_confirmation_work_depth_hex)
            || config
                .chain_min_confirmation_work_depth_hex
                .bytes()
                .all(|byte| byte == b'0')
            || config.timeout_ms == 0
            || config.timeout_ms > 30_000
        {
            return Err(AgentdError::Invalid(
                "PoN automation effect host limits are invalid".to_string(),
            ));
        }
        let final_use_scope_digest = Sha256Digest::parse(config.final_use_scope_sha256.clone())
            .map_err(AgentdError::Invalid)?;
        let binary_digest = Sha256Digest::parse(config.chain_binary_sha256.clone())
            .map_err(AgentdError::Invalid)?;
        verify_pinned_binary(&config.chain_binary, &binary_digest)?;
        if !config.chain_store.is_absolute()
            || config.chain_store.canonicalize()? != config.chain_store
            || !config.chain_store.join("native.sqlite").is_file()
        {
            return Err(AgentdError::Invalid(
                "PoN store must be an existing canonical Node namespace".to_string(),
            ));
        }
        let declared_contract_digest =
            Sha256Digest::parse(config.contract_sha256.clone()).map_err(AgentdError::Invalid)?;
        if pon_contract_digest(&config)? != declared_contract_digest {
            return Err(AgentdError::Invalid(
                "PoN provider contract digest mismatch".to_string(),
            ));
        }
        let contract_signature =
            decode_hex_array::<64>(&config.contract_signature_hex, "contract_signature_hex")?;
        let contract_verifying_key = decode_hex_array::<32>(
            &config.contract_verifying_key_hex,
            "contract_verifying_key_hex",
        )?;
        HttpProviderEffectContractAttestation::verify_signed(
            config.contract_id.clone(),
            declared_contract_digest,
            config.contract_authority_epoch,
            &contract_signature,
            &contract_verifying_key,
        )
        .map_err(AgentdError::Invalid)?;

        if !config.final_use_revocations_file.is_absolute() {
            return Err(AgentdError::Invalid(
                "final_use_revocations_file must be absolute".to_string(),
            ));
        }
        let initial_revocations = read_revocations_file(&config.final_use_revocations_file)?;
        let final_use_verifying_key = decode_hex_array::<32>(
            &config.final_use_verifying_key_hex,
            "final_use_verifying_key_hex",
        )?;
        let authority_root = identity
            .layout
            .automation_root()
            .join("final-use-authority");
        fs::create_dir_all(&authority_root)?;
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            fs::set_permissions(&authority_root, fs::Permissions::from_mode(0o700))?;
        }
        let authority = FinalUseAuthority::open_state_dir(
            &authority_root,
            config.final_use_signer_id,
            final_use_verifying_key,
            initial_revocations,
        )
        .map_err(|error| {
            AgentdError::Protocol(format!(
                "open automation final-use authority state: {error}"
            ))
        })?;
        let adapter = PonLocalProviderEffectAdapter {
            binary: config.chain_binary,
            binary_sha256: binary_digest,
            store: config.chain_store,
            state_backend: config.chain_state_backend,
            genesis_time: config.chain_genesis_time,
            evaluation_policy: config.chain_evaluation_policy,
            task_profile: config.chain_task_profile,
            model_profile: config.chain_model_profile,
            workers: config.chain_workers,
            min_confirmation_depth: config.chain_min_confirmation_depth,
            min_confirmation_work_depth_hex: config.chain_min_confirmation_work_depth_hex,
            timeout: Duration::from_millis(config.timeout_ms),
        };
        Ok(Self {
            agent_id: identity.agent_id.clone(),
            provider_scope: config.provider_scope,
            destination_id: config.destination_id,
            final_use_scope_digest,
            authority,
            revocations_file: config.final_use_revocations_file,
            #[cfg(test)]
            revocation_refresh: Arc::new(Mutex::new(())),
            adapter: AgentdProviderEffectAdapter::Pon(adapter),
            pq: None,
        })
    }

    /// The ordinary entry reuses the live Agentd generation fence after every
    /// awaited store operation, immediately before the original provider call.
    pub(crate) async fn execute_ordinary(
        &self,
        state: &crate::AgentdState,
        store: &AutomationStore,
        intent: &AuthorizedEffectIntent,
        wire_payload: &[u8],
        signed_grant: &SignedFinalUseGrant,
        command_id: &str,
    ) -> Result<TaskFlowStepReceipt, AgentdError> {
        let runtime = self.pq.as_ref().ok_or_else(|| {
            AgentdError::Invalid("ordinary effect cannot use a classical authority".into())
        })?;
        let boundary = || {
            if !state.automation_admission_ready()? {
                return Err(AgentdError::GenerationFenced(
                    "effect generation is no longer current".into(),
                ));
            }
            runtime.validate_grant(&self.authority, &self.revocations_file, signed_grant)
        };
        self.execute_at_boundary(
            EffectHostInput {
                store,
                intent,
                wire_payload,
                signed_grant,
                command_id,
                now_ms: crate::authbus_ingress::now_ms()?,
            },
            &boundary,
        )
        .await
    }

    #[cfg(test)]
    pub(crate) async fn execute(
        &self,
        store: &AutomationStore,
        intent: &AuthorizedEffectIntent,
        wire_payload: &[u8],
        signed_grant: &SignedFinalUseGrant,
        command_id: &str,
        now_ms: u64,
    ) -> Result<TaskFlowStepReceipt, AgentdError> {
        let boundary = || self.refresh_revocations();
        self.execute_at_boundary(
            EffectHostInput {
                store,
                intent,
                wire_payload,
                signed_grant,
                command_id,
                now_ms,
            },
            &boundary,
        )
        .await
    }

    async fn execute_at_boundary(
        &self,
        input: EffectHostInput<'_>,
        before_dispatch: &(dyn Fn() -> Result<(), AgentdError> + Sync),
    ) -> Result<TaskFlowStepReceipt, AgentdError> {
        let EffectHostInput {
            store,
            intent,
            wire_payload,
            signed_grant,
            command_id,
            now_ms,
        } = input;
        if store.owner_agent_id() != &self.agent_id {
            return Err(AgentdError::GenerationFenced(
                "automation effect store is owned by a different Agent".to_string(),
            ));
        }
        self.validate_intent(intent, wire_payload)?;
        before_dispatch()?;
        if let Some(receipt) = store
            .read_authorized_taskflow_effect_receipt(intent, command_id)
            .await
            .map_err(|error| {
                AgentdError::Protocol(format!("read terminal effect receipt: {error}"))
            })?
        {
            return Ok(receipt);
        }
        let run = store
            .taskflow_run(&intent.run_id)
            .await
            .map_err(|error| AgentdError::Protocol(format!("read effect TaskFlow run: {error}")))?
            .ok_or_else(|| {
                AgentdError::Invalid("effect TaskFlow run does not exist".to_string())
            })?;
        let fence = self.current_fence(&run, now_ms)?;
        let binding = intent
            .final_use_binding()
            .map_err(|error| AgentdError::Invalid(error.to_string()))?;
        let mut driver = AgentdAuthorizedEffectDriver {
            adapter: self.adapter.clone(),
            provider_scope: self.provider_scope.clone(),
            destination_id: self.destination_id.clone(),
            before_dispatch,
        };
        store
            .execute_original_authorized_taskflow_effect(
                &self.authority,
                &mut driver,
                AuthorizedEffectExecutionInput {
                    intent,
                    wire_payload,
                    fence: &fence,
                    signed_grant,
                    expected_binding: &binding,
                    command_id,
                    now_ms,
                },
            )
            .await
            .map_err(|error| {
                AgentdError::Protocol(format!("automation authorized effect dispatch: {error}"))
            })
    }

    #[cfg(test)]
    async fn execute_current_qualification(
        &self,
        store: &AutomationStore,
        intent: &AuthorizedEffectIntent,
        wire_payload: &[u8],
        signed_grant: &SignedFinalUseGrant,
        command_id: &str,
        now_ms: u64,
    ) -> Result<TaskFlowStepReceipt, AgentdError> {
        self.validate_intent(intent, wire_payload)?;
        self.refresh_revocations()?;
        if let Some(receipt) = store
            .read_authorized_taskflow_effect_receipt(intent, command_id)
            .await
            .map_err(|error| {
                AgentdError::Protocol(format!("read terminal effect receipt: {error}"))
            })?
        {
            return Ok(receipt);
        }
        let run = store
            .taskflow_run(&intent.run_id)
            .await
            .map_err(|error| AgentdError::Protocol(format!("read effect TaskFlow run: {error}")))?
            .ok_or_else(|| {
                AgentdError::Invalid("effect TaskFlow run does not exist".to_string())
            })?;
        let fence = self.current_fence(&run, now_ms)?;
        let binding = intent
            .final_use_binding()
            .map_err(|error| AgentdError::Invalid(error.to_string()))?;
        let mut driver = HttpAuthorizedEffectDriver {
            adapter: self.adapter.clone(),
            provider_scope: self.provider_scope.clone(),
            destination_id: self.destination_id.clone(),
        };
        store
            .execute_authorized_taskflow_effect(
                &self.authority,
                &mut driver,
                AuthorizedTaskFlowEffectRequest {
                    intent,
                    wire_payload,
                    fence: &fence,
                    signed_grant,
                    expected_binding: &binding,
                    command_id,
                    now_ms,
                },
            )
            .await
            .map_err(|error| {
                AgentdError::Protocol(format!("automation authorized effect dispatch: {error}"))
            })
    }

    pub(crate) async fn reconcile_ordinary(
        &self,
        state: &crate::AgentdState,
        store: &AutomationStore,
        run_id: &str,
        step_id: &str,
        attempt: u32,
        now_ms: u64,
    ) -> Result<AgentdAutomationEffectReconcileOutcome, AgentdError> {
        let runtime = self.pq.as_ref().ok_or_else(|| {
            AgentdError::Invalid("ordinary reconciliation cannot use a classical authority".into())
        })?;
        let boundary = || {
            if !state.automation_admission_ready()? {
                return Err(AgentdError::GenerationFenced(
                    "reconciliation generation is no longer current".into(),
                ));
            }
            runtime
                .refresh(&self.authority, &self.revocations_file)
                .map(|_| ())
        };
        self.reconcile_at_boundary(store, run_id, step_id, attempt, now_ms, &boundary)
            .await
    }

    #[cfg(test)]
    pub(crate) async fn reconcile(
        &self,
        store: &AutomationStore,
        run_id: &str,
        step_id: &str,
        attempt: u32,
        now_ms: u64,
    ) -> Result<AgentdAutomationEffectReconcileOutcome, AgentdError> {
        self.reconcile_at_boundary(store, run_id, step_id, attempt, now_ms, &|| Ok(()))
            .await
    }

    async fn observe_chain_at_boundary(
        &self,
        pending: &AuthorizedEffectPending,
        before_lookup: &(dyn Fn() -> Result<(), AgentdError> + Sync),
    ) -> Option<crate::AutomationEffectChainObservation> {
        self.observe_chain_with_wire_at_boundary(
            pending,
            pending.wire_payload.as_deref(),
            before_lookup,
        )
        .await
    }

    async fn observe_chain_with_wire_at_boundary(
        &self,
        pending: &AuthorizedEffectPending,
        wire_payload: Option<&[u8]>,
        before_lookup: &(dyn Fn() -> Result<(), AgentdError> + Sync),
    ) -> Option<crate::AutomationEffectChainObservation> {
        // The durable terminal receipt remains readable when optional current
        // chain observation is unavailable. This never manufactures absence.
        if !matches!(self.adapter, AgentdProviderEffectAdapter::Pon(_)) {
            return None;
        }
        before_lookup().ok()?;
        let intent = self.provider_intent(pending).ok()?;
        let observation = self
            .adapter
            .current_chain_observation(&intent, wire_payload)
            .await;
        // Optional current chain data cannot outlive the generation/trust
        // boundary crossed by the real external status read.
        before_lookup().ok()?;
        observation
    }

    async fn reconcile_at_boundary(
        &self,
        store: &AutomationStore,
        run_id: &str,
        step_id: &str,
        attempt: u32,
        now_ms: u64,
        before_lookup: &(dyn Fn() -> Result<(), AgentdError> + Sync),
    ) -> Result<AgentdAutomationEffectReconcileOutcome, AgentdError> {
        if store.owner_agent_id() != &self.agent_id {
            return Err(AgentdError::GenerationFenced(
                "automation effect store is owned by a different Agent".into(),
            ));
        }
        let pending = store
            .authorized_taskflow_effect_attempt(run_id, step_id, attempt)
            .await
            .map_err(|error| {
                AgentdError::Protocol(format!("read pending authorized effect: {error}"))
            })?
            .ok_or_else(|| {
                AgentdError::Invalid("authorized effect is not pending reconciliation".to_string())
            })?;
        if pending.owner_agent_id != self.agent_id || pending.destination_id != self.destination_id
        {
            return Err(AgentdError::GenerationFenced(
                "pending effect destination differs from the configured provider".to_string(),
            ));
        }
        if !pending.exact_recovery {
            return self
                .reconcile_current_profile_at_boundary(store, &pending, now_ms, before_lookup)
                .await;
        }
        if let Some(receipt) = store
            .read_terminal_authorized_taskflow_effect(run_id, step_id, attempt)
            .await
            .map_err(|error| {
                AgentdError::Protocol(format!("read settled provider occurrence: {error}"))
            })?
        {
            let chain = if pending.provider_effect_key.is_some() && pending.wire_payload.is_some() {
                self.observe_chain_at_boundary(&pending, before_lookup)
                    .await
            } else {
                None
            };
            return Ok(AgentdAutomationEffectReconcileOutcome::Observed {
                receipt: Box::new(receipt),
                chain: chain.map(Box::new),
            });
        }
        if store
            .read_settled_authorized_taskflow_effect_absence(run_id, step_id, attempt)
            .await
            .map_err(|error| {
                AgentdError::Protocol(format!("read settled provider absence: {error}"))
            })?
            .is_some()
        {
            return Ok(AgentdAutomationEffectReconcileOutcome::ProvenAbsent);
        }
        let run = store
            .taskflow_run(run_id)
            .await
            .map_err(|error| AgentdError::Protocol(format!("read effect TaskFlow run: {error}")))?
            .ok_or_else(|| {
                AgentdError::Invalid("effect TaskFlow run does not exist".to_string())
            })?;
        let fence = self.owner_fence(&run)?;
        // The profile is not authority: before any external status I/O, read
        // the real immutable step under its original owner/generation fence.
        let step = store
            .read_taskflow_step(run_id, step_id, attempt, &fence)
            .await
            .map_err(|error| AgentdError::Protocol(format!("read original effect fence: {error}")))?
            .ok_or_else(|| AgentdError::Protocol("original effect step is missing".into()))?;
        if step.intent_digest != pending.intent_digest
            || step.payload_digest != pending.payload_digest
        {
            return Err(AgentdError::GenerationFenced(
                "original effect differs from its immutable step bytes".into(),
            ));
        }
        if let Some(local) = store
            .settle_authorized_taskflow_effect_observation(run_id, step_id, attempt, &fence)
            .await
            .map_err(|error| {
                AgentdError::Protocol(format!(
                    "settle durable authorized effect observation: {error}"
                ))
            })?
        {
            match local {
                AuthorizedEffectRecoveryResult::Observed(receipt)
                    if receipt.final_outcome.is_some()
                        || matches!(
                            receipt.observation,
                            Some(
                                TaskFlowStepObservation::Succeeded
                                    | TaskFlowStepObservation::Failed
                            )
                        ) =>
                {
                    let chain = if pending.provider_effect_key.is_some()
                        && pending.wire_payload.is_some()
                    {
                        self.observe_chain_at_boundary(&pending, before_lookup)
                            .await
                    } else {
                        None
                    };
                    return Ok(AgentdAutomationEffectReconcileOutcome::Observed {
                        receipt,
                        chain: chain.map(Box::new),
                    });
                }
                AuthorizedEffectRecoveryResult::ProvenAbsent => {
                    return Ok(AgentdAutomationEffectReconcileOutcome::ProvenAbsent);
                }
                AuthorizedEffectRecoveryResult::Observed(_) => {}
            }
        }
        if pending.provider_effect_key.is_none() || pending.wire_payload.is_none() {
            return Ok(AgentdAutomationEffectReconcileOutcome::Indeterminate);
        }
        let provider_intent = self.provider_intent(&pending)?;
        before_lookup()?;
        let observation = self
            .adapter
            .lookup_for_reconciliation(&provider_intent, pending.wire_payload.as_deref())
            .await;
        before_lookup()?;
        match observation {
            ProviderEffectLookup::Ack(ack) => {
                if ack.validate_for(&provider_intent).is_err() {
                    return Ok(AgentdAutomationEffectReconcileOutcome::Indeterminate);
                }
                let receipt = AuthorizedEffectProviderReceipt::from_provider_ack(
                    ack,
                    ProviderEffectAckSource::StatusLookup,
                );
                match store
                    .recover_authorized_taskflow_effect(
                        run_id,
                        step_id,
                        attempt,
                        &fence,
                        AuthorizedEffectRecovery::Observed(receipt),
                        now_ms,
                    )
                    .await
                    .map_err(|error| {
                        AgentdError::Protocol(format!(
                            "reconcile authorized effect terminal observation: {error}"
                        ))
                    })? {
                    AuthorizedEffectRecoveryResult::Observed(receipt) => {
                        let chain = self
                            .observe_chain_at_boundary(&pending, before_lookup)
                            .await;
                        Ok(AgentdAutomationEffectReconcileOutcome::Observed {
                            receipt,
                            chain: chain.map(Box::new),
                        })
                    }
                    AuthorizedEffectRecoveryResult::ProvenAbsent => Err(AgentdError::Protocol(
                        "status lookup cannot manufacture provider absence".to_string(),
                    )),
                }
            }
            ProviderEffectLookup::Conflict { .. } => Err(AgentdError::Protocol(
                "provider reports a same-key payload conflict".to_string(),
            )),
            ProviderEffectLookup::NotFound | ProviderEffectLookup::Unknown => {
                Ok(AgentdAutomationEffectReconcileOutcome::Indeterminate)
            }
        }
    }

    async fn reconcile_current_profile_at_boundary(
        &self,
        store: &AutomationStore,
        pending: &AuthorizedEffectPending,
        now_ms: u64,
        before_lookup: &(dyn Fn() -> Result<(), AgentdError> + Sync),
    ) -> Result<AgentdAutomationEffectReconcileOutcome, AgentdError> {
        let run_id = pending.run_id.as_str();
        let step_id = pending.step_id.as_str();
        let attempt = pending.attempt;
        let run = store
            .taskflow_run(run_id)
            .await
            .map_err(|error| AgentdError::Protocol(format!("read effect TaskFlow run: {error}")))?
            .ok_or_else(|| {
                AgentdError::Invalid("effect TaskFlow run does not exist".to_string())
            })?;
        // This is an owner-local result from verified historical evidence.
        // New reconciliation and any provider contact still require a live fence.
        if run.owner_agent_id == self.agent_id
            && store
                .read_settled_authorized_taskflow_effect_absence(run_id, step_id, attempt)
                .await
                .map_err(|error| {
                    AgentdError::Protocol(format!("read settled provider absence: {error}"))
                })?
                .is_some()
        {
            return Ok(AgentdAutomationEffectReconcileOutcome::ProvenAbsent);
        }
        let fence = self.current_fence(&run, now_ms)?;
        // Legacy PoN attempts retain their exact packet in the original
        // immutable payload table. This read cannot backfill or redispatch.
        let wire_payload = if matches!(self.adapter, AgentdProviderEffectAdapter::Pon(_)) {
            store
                .authorized_taskflow_effect_wire_payload(pending)
                .await
                .map_err(|error| {
                    AgentdError::Protocol(format!("read immutable effect wire payload: {error}"))
                })?
        } else {
            None
        };
        if let Some(local) = store
            .settle_authorized_taskflow_effect_observation(run_id, step_id, attempt, &fence)
            .await
            .map_err(|error| {
                AgentdError::Protocol(format!(
                    "settle durable authorized effect observation: {error}"
                ))
            })?
        {
            match local {
                AuthorizedEffectRecoveryResult::Observed(receipt)
                    if receipt.observation != Some(TaskFlowStepObservation::Indeterminate) =>
                {
                    let chain = self
                        .observe_chain_with_wire_at_boundary(
                            pending,
                            wire_payload.as_deref(),
                            before_lookup,
                        )
                        .await;
                    return Ok(AgentdAutomationEffectReconcileOutcome::Observed {
                        receipt,
                        chain: chain.map(Box::new),
                    });
                }
                AuthorizedEffectRecoveryResult::ProvenAbsent => {
                    return Ok(AgentdAutomationEffectReconcileOutcome::ProvenAbsent);
                }
                AuthorizedEffectRecoveryResult::Observed(_) => {}
            }
        }
        let provider_intent = self.provider_intent(&pending)?;
        before_lookup()?;
        let observation = self
            .adapter
            .lookup_for_reconciliation(&provider_intent, wire_payload.as_deref())
            .await;
        before_lookup()?;
        match observation {
            ProviderEffectLookup::Ack(ack) => {
                if ack.validate_for(&provider_intent).is_err() {
                    return Ok(AgentdAutomationEffectReconcileOutcome::Indeterminate);
                }
                let Some(receipt) = terminal_receipt_from_ack(&ack) else {
                    return Ok(AgentdAutomationEffectReconcileOutcome::Indeterminate);
                };
                match store
                    .recover_authorized_taskflow_effect(
                        run_id,
                        step_id,
                        attempt,
                        &fence,
                        AuthorizedEffectRecovery::Observed(receipt),
                        now_ms,
                    )
                    .await
                    .map_err(|error| {
                        AgentdError::Protocol(format!(
                            "reconcile authorized effect terminal observation: {error}"
                        ))
                    })? {
                    AuthorizedEffectRecoveryResult::Observed(receipt) => {
                        let chain = self
                            .observe_chain_with_wire_at_boundary(
                                pending,
                                wire_payload.as_deref(),
                                before_lookup,
                            )
                            .await;
                        Ok(AgentdAutomationEffectReconcileOutcome::Observed {
                            receipt,
                            chain: chain.map(Box::new),
                        })
                    }
                    AuthorizedEffectRecoveryResult::ProvenAbsent => Err(AgentdError::Protocol(
                        "status lookup cannot manufacture provider absence".to_string(),
                    )),
                }
            }
            ProviderEffectLookup::Conflict { .. } => Err(AgentdError::Protocol(
                "provider reports a same-key payload conflict".to_string(),
            )),
            ProviderEffectLookup::NotFound | ProviderEffectLookup::Unknown => {
                Ok(AgentdAutomationEffectReconcileOutcome::Indeterminate)
            }
        }
    }

    #[cfg(test)]
    fn refresh_revocations(&self) -> Result<(), AgentdError> {
        if let Some(runtime) = &self.pq {
            return runtime
                .refresh(&self.authority, &self.revocations_file)
                .map(|_| ());
        }
        // A numeric (epoch, revision) cache cannot detect same-head content
        // drift or a head advanced through another clone of the authority.
        // Keep only refresh serialization here, never a second trust frontier.
        let _refresh = self.revocation_refresh.lock().map_err(|_| {
            AgentdError::Protocol(
                "automation effect revocation refresh lock is poisoned".to_string(),
            )
        })?;
        let head = read_revocations_file(&self.revocations_file)?;
        let current = self.authority.revocation_head().map_err(|error| {
            AgentdError::GenerationFenced(format!(
                "automation effect revocation head unavailable: {error}"
            ))
        })?;
        if head == current {
            return Ok(());
        }
        // The authority atomically enforces revision monotonicity, complete
        // revocation-set inclusion, entered-effect fencing and durable writes.
        // A changed head with unchanged numbers reaches that check and rejects.
        self.authority.update_revocations(head).map_err(|error| {
            AgentdError::GenerationFenced(format!(
                "automation effect revocation refresh rejected: {error}"
            ))
        })
    }

    fn validate_intent(
        &self,
        intent: &AuthorizedEffectIntent,
        wire_payload: &[u8],
    ) -> Result<(), AgentdError> {
        if wire_payload.is_empty() || wire_payload.len() > crate::MAX_AUTOMATION_EFFECT_WIRE_BYTES {
            return Err(AgentdError::Invalid(
                "automation effect wire payload is empty or too large".to_string(),
            ));
        }
        if intent.subject_id != self.agent_id.as_str()
            || intent.destination_id != self.destination_id
            || intent.final_use_scope_digest != self.final_use_scope_digest
        {
            return Err(AgentdError::GenerationFenced(
                "automation effect intent is outside the host-owned subject/destination/scope"
                    .to_string(),
            ));
        }
        if Sha256Digest::for_bytes(wire_payload) != intent.payload_digest {
            return Err(AgentdError::Invalid(
                "automation effect wire payload digest mismatch".to_string(),
            ));
        }
        if crate::automation_effect_payload::requires_action_skill_host(wire_payload) {
            return Err(AgentdError::Invalid(
                "action skill invocation requires a registered goal-checking host".to_string(),
            ));
        }
        Ok(())
    }

    fn current_fence(
        &self,
        run: &codex_hepta_automation::TaskFlowRun,
        now_ms: u64,
    ) -> Result<TaskFlowFence, AgentdError> {
        let fence = self.owner_fence(run)?;
        if run
            .lease_expires_at_ms
            .is_none_or(|expires_at| expires_at <= now_ms)
        {
            return Err(AgentdError::Protocol(
                "TaskFlow owner lease is not current".to_string(),
            ));
        }
        Ok(fence)
    }

    // Observation may outlive the lease. The store checks this existing tuple
    // against the immutable original step before persisting any provider fact.
    fn owner_fence(
        &self,
        run: &codex_hepta_automation::TaskFlowRun,
    ) -> Result<TaskFlowFence, AgentdError> {
        if run.owner_agent_id != self.agent_id {
            return Err(AgentdError::GenerationFenced(
                "TaskFlow run is owned by a different Agent".to_string(),
            ));
        }
        TaskFlowFence::new(
            run.owner_agent_id.clone(),
            run.owner_id
                .clone()
                .ok_or_else(|| AgentdError::Protocol("TaskFlow owner id is missing".to_string()))?,
            run.owner_epoch.ok_or_else(|| {
                AgentdError::Protocol("TaskFlow owner epoch is missing".to_string())
            })?,
            run.generation.ok_or_else(|| {
                AgentdError::Protocol("TaskFlow owner generation is missing".to_string())
            })?,
            run.fencing_token.clone().ok_or_else(|| {
                AgentdError::Protocol("TaskFlow fencing token is missing".to_string())
            })?,
        )
        .map_err(|error| AgentdError::Protocol(format!("rebuild TaskFlow fence: {error}")))
    }

    fn provider_intent(
        &self,
        pending: &AuthorizedEffectPending,
    ) -> Result<ProviderEffectIntent, AgentdError> {
        if self.pq.is_some() {
            pq::verify_pending_binding(self, pending)?;
        }
        if !pending.exact_recovery {
            return self.current_provider_intent(pending);
        }
        if pending.owner_agent_id != self.agent_id {
            return Err(AgentdError::GenerationFenced(
                "pending effect owner differs from this host".to_string(),
            ));
        }
        let expected = ProviderEffectKey::for_taskflow_v2(
            &self.provider_scope,
            &self.agent_id,
            &pending.run_id,
            &pending.step_id,
        )
        .map_err(|error| {
            AgentdError::Invalid(format!("derive owner-scoped provider key: {error:?}"))
        })?;
        let legacy = ProviderEffectKey::for_operation(
            &self.provider_scope,
            &pending.run_id,
            &pending.step_id,
        )
        .map_err(|error| AgentdError::Invalid(format!("derive provider effect key: {error:?}")))?;
        let key = match pending.provider_effect_key.as_ref() {
            Some(durable) if durable == &expected || durable == &legacy => durable.clone(),
            Some(_) => {
                return Err(AgentdError::GenerationFenced(
                    "pending effect provider key differs from the current host configuration"
                        .to_string(),
                ));
            }
            None => return Err(AgentdError::GenerationFenced(
                "legacy effect has no durable provider key and requires original-owner recovery"
                    .to_string(),
            )),
        };
        Ok(ProviderEffectIntent::new(
            key,
            pending.payload_digest.clone(),
        ))
    }

    fn current_provider_intent(
        &self,
        pending: &AuthorizedEffectPending,
    ) -> Result<ProviderEffectIntent, AgentdError> {
        if pending.owner_agent_id != self.agent_id || pending.destination_id != self.destination_id
        {
            return Err(AgentdError::GenerationFenced(
                "pending legacy effect differs from its actual owner or destination".into(),
            ));
        }
        let key = ProviderEffectKey::for_operation(
            &self.provider_scope,
            &pending.run_id,
            &pending.step_id,
        )
        .map_err(|error| AgentdError::Invalid(format!("derive provider effect key: {error:?}")))?;
        if pending
            .provider_effect_key
            .as_ref()
            .is_some_and(|durable| durable != &key)
        {
            return Err(AgentdError::GenerationFenced(
                "pending effect provider identity differs from the configured provider".to_string(),
            ));
        }
        Ok(ProviderEffectIntent::new(
            key,
            pending.payload_digest.clone(),
        ))
    }
}

struct EffectHostInput<'a> {
    store: &'a AutomationStore,
    intent: &'a AuthorizedEffectIntent,
    wire_payload: &'a [u8],
    signed_grant: &'a SignedFinalUseGrant,
    command_id: &'a str,
    now_ms: u64,
}

struct AgentdAuthorizedEffectDriver<'a> {
    adapter: AgentdProviderEffectAdapter,
    provider_scope: String,
    destination_id: String,
    before_dispatch: &'a (dyn Fn() -> Result<(), AgentdError> + Sync),
}

impl AuthorizedEffectDriver for AgentdAuthorizedEffectDriver<'_> {
    fn recovery_key(
        &self,
        owner_agent_id: &codex_hepta_contracts::AgentId,
        intent: &AuthorizedEffectIntent,
    ) -> Result<ProviderEffectKey, AuthorizedEffectDriverError> {
        if intent.destination_id != self.destination_id {
            return Err(AuthorizedEffectDriverError::BeforeProviderContact);
        }
        ProviderEffectKey::for_taskflow_v2(
            &self.provider_scope,
            owner_agent_id,
            &intent.run_id,
            &intent.step_id,
        )
        .map_err(|_| AuthorizedEffectDriverError::BeforeProviderContact)
    }

    fn dispatch(
        &mut self,
        request: &AuthorizedEffectRequest<'_>,
    ) -> Result<AuthorizedEffectProviderReceipt, AuthorizedEffectDriverError> {
        if request.intent.destination_id != self.destination_id {
            return Err(AuthorizedEffectDriverError::BeforeProviderContact);
        }
        let expected = self.recovery_key(request.owner_agent_id, request.intent)?;
        let legacy = ProviderEffectKey::for_operation(
            &self.provider_scope,
            &request.intent.run_id,
            &request.intent.step_id,
        )
        .map_err(|_| AuthorizedEffectDriverError::BeforeProviderContact)?;
        let key = request
            .provider_effect_key
            .filter(|key| *key == &expected || *key == &legacy)
            .ok_or(AuthorizedEffectDriverError::BeforeProviderContact)?;
        if !request.exact_recovery {
            return Err(AuthorizedEffectDriverError::BeforeProviderContact);
        }
        (self.before_dispatch)().map_err(|_| AuthorizedEffectDriverError::BeforeProviderContact)?;
        let provider_intent =
            ProviderEffectIntent::new(key.clone(), request.intent.payload_digest.clone());
        let adapter = self.adapter.clone();
        let wire_payload = request.wire_payload.to_vec();
        let thread_intent = provider_intent.clone();
        let spawn = thread::Builder::new()
            .name("hepta-automation-provider-effect".to_string())
            .spawn(move || {
                let runtime = match tokio::runtime::Builder::new_current_thread()
                    .enable_all()
                    .build()
                {
                    Ok(runtime) => runtime,
                    Err(_) => return ProviderThreadOutcome::BeforeContact,
                };
                ProviderThreadOutcome::Dispatch(
                    runtime.block_on(adapter.dispatch_with_payload(&thread_intent, &wire_payload)),
                )
            })
            .map_err(|_| AuthorizedEffectDriverError::BeforeProviderContact)?;
        match spawn.join() {
            Ok(ProviderThreadOutcome::BeforeContact) => {
                Err(AuthorizedEffectDriverError::BeforeProviderContact)
            }
            Ok(ProviderThreadOutcome::Dispatch(ProviderEffectDispatch::NotDispatched {
                ..
            })) => Err(AuthorizedEffectDriverError::BeforeProviderContact),
            Ok(ProviderThreadOutcome::Dispatch(dispatch)) => {
                Ok(receipt_from_dispatch(&provider_intent, &dispatch))
            }
            Err(_) => Ok(AuthorizedEffectProviderReceipt {
                outcome: AuthorizedEffectOutcome::Indeterminate,
                receipt_digest: Sha256Digest::for_bytes(
                    b"hepta.agentd.provider-effect.worker-panic.v1",
                ),
                provider_ack: None,
            }),
        }
    }
}

#[cfg(test)]
struct HttpAuthorizedEffectDriver {
    adapter: AgentdProviderEffectAdapter,
    provider_scope: String,
    destination_id: String,
}

#[cfg(test)]
impl AuthorizedEffectDriver for HttpAuthorizedEffectDriver {
    fn provider_effect_key(
        &self,
        intent: &AuthorizedEffectIntent,
    ) -> Result<Option<ProviderEffectKey>, AuthorizedEffectDriverError> {
        if intent.destination_id != self.destination_id {
            return Err(AuthorizedEffectDriverError::BeforeProviderContact);
        }
        ProviderEffectKey::for_operation(&self.provider_scope, &intent.run_id, &intent.step_id)
            .map(Some)
            .map_err(|_| AuthorizedEffectDriverError::BeforeProviderContact)
    }

    fn dispatch(
        &mut self,
        request: &AuthorizedEffectRequest<'_>,
    ) -> Result<AuthorizedEffectProviderReceipt, AuthorizedEffectDriverError> {
        let expected = self.provider_effect_key(request.intent)?;
        let key = request
            .provider_effect_key
            .filter(|key| Some(*key) == expected.as_ref())
            .cloned()
            .ok_or(AuthorizedEffectDriverError::BeforeProviderContact)?;
        let provider_intent = ProviderEffectIntent::new(key, request.intent.payload_digest.clone());
        let adapter = self.adapter.clone();
        let wire_payload = request.wire_payload.to_vec();
        let spawn = thread::Builder::new()
            .name("hepta-automation-provider-effect".to_string())
            .spawn(move || {
                let runtime = match tokio::runtime::Builder::new_current_thread()
                    .enable_all()
                    .build()
                {
                    Ok(runtime) => runtime,
                    Err(_) => return ProviderThreadOutcome::BeforeContact,
                };
                ProviderThreadOutcome::Dispatch(
                    runtime
                        .block_on(adapter.dispatch_with_payload(&provider_intent, &wire_payload)),
                )
            })
            .map_err(|_| AuthorizedEffectDriverError::BeforeProviderContact)?;
        match spawn.join() {
            Ok(ProviderThreadOutcome::BeforeContact) => {
                Err(AuthorizedEffectDriverError::BeforeProviderContact)
            }
            Ok(ProviderThreadOutcome::Dispatch(ProviderEffectDispatch::NotDispatched {
                ..
            })) => Err(AuthorizedEffectDriverError::BeforeProviderContact),
            Ok(ProviderThreadOutcome::Dispatch(dispatch)) => {
                Ok(legacy_receipt_from_dispatch(&dispatch))
            }
            Err(_) => Ok(AuthorizedEffectProviderReceipt {
                provider_ack: None,
                outcome: AuthorizedEffectOutcome::Indeterminate,
                receipt_digest: Sha256Digest::for_bytes(
                    b"hepta.agentd.provider-effect.worker-panic.v1",
                ),
            }),
        }
    }
}

enum ProviderThreadOutcome {
    BeforeContact,
    Dispatch(ProviderEffectDispatch),
}

fn receipt_from_dispatch(
    intent: &ProviderEffectIntent,
    dispatch: &ProviderEffectDispatch,
) -> AuthorizedEffectProviderReceipt {
    if let ProviderEffectDispatch::Ack(ack) = dispatch
        && ack.validate_for(intent).is_ok()
    {
        return AuthorizedEffectProviderReceipt::from_provider_ack(
            ack.clone(),
            ProviderEffectAckSource::DispatchResponse,
        );
    }
    let outcome = match dispatch {
        ProviderEffectDispatch::Ack(_) => AuthorizedEffectOutcome::Indeterminate,
        ProviderEffectDispatch::Rejected { .. } => AuthorizedEffectOutcome::Failed,
        ProviderEffectDispatch::Unknown => AuthorizedEffectOutcome::Indeterminate,
        ProviderEffectDispatch::NotDispatched { .. } => AuthorizedEffectOutcome::Indeterminate,
    };
    AuthorizedEffectProviderReceipt {
        outcome,
        receipt_digest: serialized_observation_digest(
            b"hepta.agentd.provider-effect.dispatch.v1\0",
            dispatch,
        ),
        provider_ack: None,
    }
}

#[cfg(test)]
fn legacy_receipt_from_dispatch(
    dispatch: &ProviderEffectDispatch,
) -> AuthorizedEffectProviderReceipt {
    let outcome = match dispatch {
        ProviderEffectDispatch::Ack(ack) => match ack.status {
            ProviderEffectAckStatus::Completed => AuthorizedEffectOutcome::Succeeded,
            ProviderEffectAckStatus::Rejected => AuthorizedEffectOutcome::Failed,
            ProviderEffectAckStatus::Accepted => AuthorizedEffectOutcome::Indeterminate,
        },
        ProviderEffectDispatch::Rejected { .. } => AuthorizedEffectOutcome::Failed,
        ProviderEffectDispatch::Unknown => AuthorizedEffectOutcome::Indeterminate,
        ProviderEffectDispatch::NotDispatched { .. } => AuthorizedEffectOutcome::Indeterminate,
    };
    AuthorizedEffectProviderReceipt {
        provider_ack: None,
        outcome,
        receipt_digest: serialized_observation_digest(
            b"hepta.agentd.provider-effect.dispatch.v1\0",
            dispatch,
        ),
    }
}

fn terminal_receipt_from_ack(ack: &ProviderEffectAck) -> Option<AuthorizedEffectProviderReceipt> {
    let outcome = match ack.status {
        ProviderEffectAckStatus::Completed => AuthorizedEffectOutcome::Succeeded,
        ProviderEffectAckStatus::Rejected => AuthorizedEffectOutcome::Failed,
        ProviderEffectAckStatus::Accepted => return None,
    };
    Some(AuthorizedEffectProviderReceipt {
        provider_ack: None,
        outcome,
        receipt_digest: serialized_observation_digest(
            b"hepta.agentd.provider-effect.lookup.v1\0",
            ack,
        ),
    })
}

fn serialized_observation_digest(domain: &[u8], value: &impl serde::Serialize) -> Sha256Digest {
    let mut bytes = domain.to_vec();
    if let Ok(encoded) = serde_json::to_vec(value) {
        bytes.extend_from_slice(&encoded);
    } else {
        bytes.extend_from_slice(b"serialization-unavailable");
    }
    Sha256Digest::for_bytes(&bytes)
}

fn read_host_file(path: &Path) -> Result<AutomationEffectHostFile, AgentdError> {
    let bytes = read_protected_file(
        path,
        MAX_AUTOMATION_EFFECT_HOST_FILE_BYTES,
        "automation effect host file",
    )?;
    let value: Value = serde_json::from_slice(&bytes)?;
    match value.get("schema_version").and_then(Value::as_u64) {
        Some(version) if version == AUTOMATION_EFFECT_HOST_SCHEMA_VERSION as u64 => Ok(
            AutomationEffectHostFile::Http(serde_json::from_slice(&bytes)?),
        ),
        Some(version) if version == AUTOMATION_EFFECT_HOST_PON_SCHEMA_VERSION as u64 => Ok(
            AutomationEffectHostFile::Pon(serde_json::from_slice(&bytes)?),
        ),
        _ => Err(AgentdError::Invalid(
            "unsupported automation effect host schema".to_string(),
        )),
    }
}

fn read_revocations_file(path: &Path) -> Result<FinalUseRevocations, AgentdError> {
    let bytes = read_protected_file(
        path,
        MAX_AUTOMATION_EFFECT_REVOCATIONS_FILE_BYTES,
        "automation effect revocations file",
    )?;
    Ok(serde_json::from_slice(&bytes)?)
}

fn read_protected_file(path: &Path, max_bytes: u64, label: &str) -> Result<Vec<u8>, AgentdError> {
    if !path.is_absolute() {
        return Err(AgentdError::Invalid(format!("{label} must be absolute")));
    }
    let canonical = path.canonicalize()?;
    if canonical != path {
        return Err(AgentdError::Invalid(format!(
            "{label} must be canonical and symlink-free"
        )));
    }
    let mut file = open_protected_file(path)?;
    let metadata = file.metadata()?;
    if !metadata.is_file() {
        return Err(AgentdError::Invalid(format!(
            "{label} must be a regular non-symlink file"
        )));
    }
    if metadata.len() == 0 || metadata.len() > max_bytes {
        return Err(AgentdError::Invalid(format!(
            "{label} is empty or too large"
        )));
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        if metadata.permissions().mode() & 0o077 != 0 {
            return Err(AgentdError::Invalid(format!(
                "{label} must not be group/world accessible"
            )));
        }
    }
    let mut bytes = Vec::new();
    // The byte limit applies to the actual read, not only the first stat.
    (&mut file)
        .take(max_bytes.saturating_add(1))
        .read_to_end(&mut bytes)?;
    let observed_size = u64::try_from(bytes.len()).unwrap_or(u64::MAX);
    let final_metadata = file.metadata()?;
    let named_metadata = fs::symlink_metadata(path)?;
    let unchanged = observed_size == metadata.len()
        && final_metadata.len() == observed_size
        && final_metadata.modified()? == metadata.modified()?
        && named_metadata.is_file();
    #[cfg(unix)]
    let unchanged = {
        use std::os::unix::fs::MetadataExt;

        unchanged
            && named_metadata.dev() == metadata.dev()
            && named_metadata.ino() == metadata.ino()
            && final_metadata.mode() == metadata.mode()
            && final_metadata.ctime() == metadata.ctime()
            && final_metadata.ctime_nsec() == metadata.ctime_nsec()
    };
    #[cfg(windows)]
    let unchanged = {
        let named = open_protected_file(path)?;
        let named = winapi_util::file::information(&named)?;
        let opened = winapi_util::file::information(&file)?;
        unchanged
            && named.volume_serial_number() == opened.volume_serial_number()
            && named.file_index() == opened.file_index()
    };
    if !unchanged {
        return Err(AgentdError::Invalid(format!(
            "{label} changed during its bounded read"
        )));
    }
    Ok(bytes)
}

#[cfg(unix)]
fn open_protected_file(path: &Path) -> io::Result<fs::File> {
    use rustix::fs::Mode;
    use rustix::fs::OFlags;

    let descriptor = rustix::fs::open(
        path,
        OFlags::RDONLY | OFlags::NOFOLLOW | OFlags::NONBLOCK | OFlags::CLOEXEC,
        Mode::empty(),
    )
    .map_err(io::Error::from)?;
    Ok(fs::File::from(descriptor))
}

#[cfg(windows)]
fn open_protected_file(path: &Path) -> io::Result<fs::File> {
    use std::os::windows::fs::OpenOptionsExt;

    const FILE_FLAG_OPEN_REPARSE_POINT: u32 = 0x0020_0000;
    const FILE_ATTRIBUTE_REPARSE_POINT: u64 = 0x0400;
    let file = fs::OpenOptions::new()
        .read(true)
        .custom_flags(FILE_FLAG_OPEN_REPARSE_POINT)
        .open(path)?;
    if winapi_util::file::information(&file)?.file_attributes() & FILE_ATTRIBUTE_REPARSE_POINT != 0
    {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "protected file cannot be a reparse point",
        ));
    }
    Ok(file)
}

#[cfg(not(any(unix, windows)))]
fn open_protected_file(path: &Path) -> io::Result<fs::File> {
    fs::File::open(path)
}

fn validate_host_identifier(label: &str, value: &str) -> Result<(), AgentdError> {
    if value.is_empty()
        || value.len() > 128
        || !value
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || b"_-.:/".contains(&byte))
    {
        return Err(AgentdError::Invalid(format!(
            "{label} must be a bounded identifier"
        )));
    }
    Ok(())
}

fn decode_hex_array<const N: usize>(value: &str, label: &str) -> Result<[u8; N], AgentdError> {
    if value.len() != N * 2 {
        return Err(AgentdError::Invalid(format!(
            "{label} must contain exactly {} hex characters",
            N * 2
        )));
    }
    let mut output = [0_u8; N];
    for (index, pair) in value.as_bytes().chunks_exact(2).enumerate() {
        let high = hex_nibble(pair[0])
            .ok_or_else(|| AgentdError::Invalid(format!("{label} contains non-hex data")))?;
        let low = hex_nibble(pair[1])
            .ok_or_else(|| AgentdError::Invalid(format!("{label} contains non-hex data")))?;
        output[index] = (high << 4) | low;
    }
    Ok(output)
}

fn hex_nibble(value: u8) -> Option<u8> {
    match value {
        b'0'..=b'9' => Some(value - b'0'),
        b'a'..=b'f' => Some(value - b'a' + 10),
        b'A'..=b'F' => Some(value - b'A' + 10),
        _ => None,
    }
}

#[cfg(all(test, unix))]
#[path = "automation_effect_host_identity_tests.rs"]
mod identity_tests;

#[cfg(all(test, unix))]
#[path = "automation_effect_host_recovery_tests.rs"]
mod recovery_tests;

#[cfg(all(test, unix))]
mod original_tests {
    use std::collections::BTreeSet;
    use std::os::unix::fs::PermissionsExt;
    use std::time::SystemTime;
    use std::time::UNIX_EPOCH;

    use anyhow::Context;
    use codex_hepta_automation::AuthorizedEffectIntent;
    use codex_hepta_automation::TaskFlowCommand;
    use codex_hepta_automation::TaskFlowDefinition;
    use codex_hepta_automation::TaskFlowEdgeSpec;
    use codex_hepta_automation::TaskFlowNodeKind;
    use codex_hepta_automation::TaskFlowNodeSpec;
    use codex_hepta_automation::TaskFlowReconcileOutcome;
    use codex_hepta_automation::TaskFlowStepObservation;
    use codex_hepta_automation::TaskFlowStepState;
    use codex_hepta_automation::TaskFlowTransition;
    use codex_hepta_contracts::FinalUseGrant;
    use codex_hepta_contracts::ProviderEffectKey;
    use codex_hepta_contracts::SignedFinalUseGrant;
    use codex_hepta_fleet::AgentManifest;
    use codex_hepta_fleet::FleetRegistry;
    use codex_hepta_fleet::ResourceBudget;
    use codex_hepta_fleet::WorkspaceBinding;
    use codex_hepta_paths::HeptaFleetRoot;
    use codex_model_provider::PROVIDER_EFFECT_IDEMPOTENCY_KEY_HEADER;
    use codex_model_provider::PROVIDER_EFFECT_PAYLOAD_SHA256_HEADER;
    use ed25519_dalek::Signer;
    use ed25519_dalek::SigningKey;
    use wiremock::Mock;
    use wiremock::MockServer;
    use wiremock::ResponseTemplate;
    use wiremock::matchers::body_bytes;
    use wiremock::matchers::header;
    use wiremock::matchers::method;
    use wiremock::matchers::path;
    use wiremock::matchers::path_regex;

    use super::*;

    const AGENT_ID: &str = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c52";
    pub(super) const WIRE: &[u8] = b"{\"effect\":\"deliver\"}";

    pub(super) struct Fixture {
        _temp: tempfile::TempDir,
        pub(super) identity: AgentdIdentity,
        pub(super) store: AutomationStore,
    }

    impl Fixture {
        pub(super) async fn new() -> anyhow::Result<Self> {
            Self::for_agent(codex_hepta_contracts::AgentId::parse(AGENT_ID).context("agent id")?)
                .await
        }

        pub(super) async fn for_agent(
            agent_id: codex_hepta_contracts::AgentId,
        ) -> anyhow::Result<Self> {
            let temp = tempfile::tempdir().context("temp root")?;
            let root = temp.path().canonicalize().context("canonical temp root")?;
            let fleet_path = root.join("fleet");
            let fleet_root = HeptaFleetRoot::parse(fleet_path.clone()).context("fleet root")?;
            let registry =
                FleetRegistry::initialize(fleet_root.clone()).context("fleet registry")?;
            let workspace = root.join("workspace");
            fs::create_dir(&workspace).context("workspace")?;
            let workspace = workspace.canonicalize().context("canonical workspace")?;
            let resources = ResourceBudget::local_default();
            let manifest = AgentManifest::new(
                agent_id.clone(),
                WorkspaceBinding::new(workspace.clone(), &fleet_root)
                    .context("workspace binding")?,
                resources.clone(),
            )
            .context("manifest")?;
            let layout = registry
                .register(manifest)
                .context("register agent")?
                .layout;
            let identity = AgentdIdentity {
                agent_id: agent_id.clone(),
                layout: layout.clone(),
                spawn_generation: 1,
                fleet_root: fleet_path,
                workspace,
                resources,
                home_root: layout.home_root().to_path_buf(),
                run_root: layout.run_root().to_path_buf(),
                control_socket: layout.agentd_control_socket().to_path_buf(),
                app_server_socket: layout.app_server_socket().to_path_buf(),
            };
            let store = AutomationStore::open(&layout)
                .await
                .context("automation store")?;
            Ok(Self {
                _temp: temp,
                identity,
                store,
            })
        }
    }

    fn definition() -> anyhow::Result<TaskFlowDefinition> {
        TaskFlowDefinition::new(
            "agentd-product-effect",
            1,
            "effect",
            vec![
                TaskFlowNodeSpec::effect("effect", "provider.deliver", "provider-key-v1"),
                TaskFlowNodeSpec::new("success", TaskFlowNodeKind::TerminalSuccess),
                TaskFlowNodeSpec::new("failure", TaskFlowNodeKind::TerminalFailure),
            ],
            vec![
                TaskFlowEdgeSpec::new("effect", "success"),
                TaskFlowEdgeSpec::new("effect", "failure"),
            ],
            vec!["provider.deliver".to_string()],
            Sha256Digest::for_bytes(b"agentd-product-effect-policy"),
        )
        .context("definition")
    }

    pub(super) fn effect_intent(scope: &Sha256Digest) -> AuthorizedEffectIntent {
        AuthorizedEffectIntent {
            run_id: "agentd-product-effect-run".to_string(),
            step_id: "effect".to_string(),
            attempt: 1,
            operation_id: "provider.deliver".to_string(),
            subject_id: AGENT_ID.to_string(),
            destination_id: "provider:fixture".to_string(),
            payload_digest: Sha256Digest::for_bytes(WIRE),
            final_use_scope_digest: scope.clone(),
            policy_generation: 1,
            expected_predecessor_digest: None,
            dependencies: Vec::new(),
            compensation_for: None,
        }
    }

    pub(super) async fn prepare_effect(
        fixture: &Fixture,
        now_ms: u64,
        intent: &AuthorizedEffectIntent,
    ) -> anyhow::Result<TaskFlowFence> {
        let definition = definition()?;
        let fence = TaskFlowFence::new(
            fixture.identity.agent_id.clone(),
            "agentd-product-effect-owner",
            1,
            1,
            "agentd-product-effect-fence",
        )
        .context("fence")?;
        fixture
            .store
            .register_taskflow_definition(&definition, &fence, now_ms)
            .await
            .context("register definition")?;
        fixture
            .store
            .create_taskflow_run(
                &intent.run_id,
                &definition.workflow_id,
                definition.version,
                definition.definition_digest(),
                "thread-product-effect",
                now_ms,
            )
            .await
            .context("create run")?;
        let claimed = fixture
            .store
            .claim_taskflow_run(&intent.run_id, &fence, now_ms + 1, 60_000)
            .await
            .context("claim run")?;
        fixture
            .store
            .apply_taskflow_command(
                &TaskFlowCommand::new(
                    &intent.run_id,
                    "agentd-product-effect-start",
                    fence.clone(),
                    claimed.revision,
                    TaskFlowTransition::Start,
                    now_ms + 2,
                )
                .context("start command")?,
            )
            .await
            .context("start run")?;
        let digest = intent.digest().context("intent digest")?;
        fixture
            .store
            .prepare_taskflow_step(
                &intent.run_id,
                &intent.step_id,
                intent.attempt,
                &fence,
                &digest,
                &intent.payload_digest,
                "agentd-product-effect-prepare",
                now_ms + 3,
            )
            .await
            .context("prepare step")?;
        fixture
            .store
            .claim_taskflow_step(
                &intent.run_id,
                &intent.step_id,
                intent.attempt,
                &fence,
                &digest,
                &intent.payload_digest,
                "agentd-product-effect-claim",
                now_ms + 4,
            )
            .await
            .context("claim step")?;
        Ok(fence)
    }

    pub(super) fn signed_final_use(
        intent: &AuthorizedEffectIntent,
        now_ms: u64,
        signing_key: &SigningKey,
    ) -> anyhow::Result<SignedFinalUseGrant> {
        let binding = intent.final_use_binding().context("final-use binding")?;
        let grant = FinalUseGrant {
            schema_version: 1,
            signer_id: "automation-security-owner".to_string(),
            authority_epoch: 9,
            grant_id: "agentd-product-effect-grant".to_string(),
            nonce: digest_bytes_for_test(&Sha256Digest::for_bytes(b"agentd-product-effect-nonce"))?,
            binding,
            not_before_unix_ms: now_ms.saturating_sub(1_000),
            expires_at_unix_ms: now_ms + 30_000,
        };
        let signature = signing_key
            .sign(&grant.signing_bytes().context("signing bytes")?)
            .to_bytes()
            .to_vec();
        Ok(SignedFinalUseGrant { grant, signature })
    }

    fn digest_bytes_for_test(digest: &Sha256Digest) -> anyhow::Result<[u8; 32]> {
        decode_hex_array::<32>(digest.as_str(), "digest").context("digest bytes")
    }

    fn hex(bytes: &[u8]) -> String {
        const HEX: &[u8; 16] = b"0123456789abcdef";
        let mut output = String::with_capacity(bytes.len() * 2);
        for byte in bytes {
            output.push(char::from(HEX[usize::from(byte >> 4)]));
            output.push(char::from(HEX[usize::from(byte & 0x0f)]));
        }
        output
    }

    #[test]
    fn pon_chain_observation_keeps_reorg_state_separate_from_terminal_effect() {
        let block = "11".repeat(32);
        let tip = "22".repeat(32);
        let block_work = format!("{}01", "00".repeat(63));
        let tip_work = format!("{}05", "00".repeat(63));
        let value = serde_json::json!({
            "result": {
                "schema": "pon-native-exact-packet-observation-v3",
                "block": block,
                "stored_exact": true,
                "block_height": 7,
                "block_chainwork_hex": block_work,
                "active_tip": tip,
                "active_tip_height": 11,
                "active_tip_chainwork_hex": tip_work,
                "active_chain_member": false,
                "active_depth": null,
                "active_work_depth_hex": null,
                "active_membership_sql_lookups": 2,
                "active_membership_sql_budget": 1024,
                "generation": 9,
                "local_target_only": true,
                "global_absence_authority": false,
                "confirmation_authority": false,
                "finality_authority": false,
                "execution_authority": false,
                "production_activation": false
            }
        });
        let observation = parse_pon_chain_observation(&value, 3, &format!("{}03", "00".repeat(63)))
            .expect("valid reorg observation");
        assert!(observation.stored_exact);
        assert!(!observation.active_chain_member);
        assert_eq!(observation.active_depth, None);
        assert_eq!(observation.active_work_depth_hex, None);
        assert_eq!(observation.active_membership_sql_lookups, Some(2));
        assert_eq!(observation.active_membership_sql_budget, 1024);
        assert!(!observation.confirmation_policy_satisfied);
        assert!(!observation.confirmation_authority);
        assert!(!observation.finality_authority);

        let mut active = value.clone();
        let expected_work_depth = format!("{}04", "00".repeat(63));
        active["result"]["active_chain_member"] = Value::Bool(true);
        active["result"]["active_depth"] = Value::from(4_u64);
        active["result"]["active_work_depth_hex"] = Value::String(expected_work_depth.clone());
        let observed = parse_pon_chain_observation(&active, 3, &format!("{}03", "00".repeat(63)))
            .expect("valid work depth");
        assert_eq!(observed.schema_version, 4);
        assert_eq!(observed.provider_effect_key, None);
        assert_eq!(observed.payload_sha256, None);
        assert_eq!(
            observed.active_work_depth_hex.as_deref(),
            Some(expected_work_depth.as_str())
        );
        assert_eq!(observed.confirmation_policy_min_depth, 3);
        assert!(observed.confirmation_policy_satisfied);

        let under_depth =
            parse_pon_chain_observation(&active, 5, &format!("{}03", "00".repeat(63)))
                .expect("valid observation below configured depth");
        assert!(!under_depth.confirmation_policy_satisfied);
        let under_work = parse_pon_chain_observation(&active, 3, &format!("{}05", "00".repeat(63)))
            .expect("valid observation below configured work");
        assert!(!under_work.confirmation_policy_satisfied);

        let mut forged_work = active;
        forged_work["result"]["active_work_depth_hex"] =
            Value::String(format!("{}03", "00".repeat(63)));
        assert!(
            parse_pon_chain_observation(&forged_work, 3, &format!("{}03", "00".repeat(63)))
                .is_none()
        );

        let mut invalid_lookup = value.clone();
        invalid_lookup["result"]["active_membership_sql_lookups"] = Value::from(1025_u64);
        assert!(
            parse_pon_chain_observation(&invalid_lookup, 3, &format!("{}03", "00".repeat(63)))
                .is_none()
        );

        let mut invalid_budget = value.clone();
        invalid_budget["result"]["active_membership_sql_budget"] = Value::from(2048_u64);
        assert!(
            parse_pon_chain_observation(&invalid_budget, 3, &format!("{}03", "00".repeat(63)))
                .is_none()
        );

        let mut invalid_work = value.clone();
        invalid_work["result"]["block_chainwork_hex"] = Value::String("00".into());
        assert!(
            parse_pon_chain_observation(&invalid_work, 3, &format!("{}03", "00".repeat(63)))
                .is_none()
        );

        let mut invalid_depth = value.clone();
        invalid_depth["result"]["active_work_depth_hex"] = Value::String("gg".repeat(64));
        assert!(
            parse_pon_chain_observation(&invalid_depth, 3, &format!("{}03", "00".repeat(63)))
                .is_none()
        );

        let mut invalid = value.clone();
        invalid["result"]["confirmation_authority"] = Value::Bool(true);
        assert!(
            parse_pon_chain_observation(&invalid, 3, &format!("{}03", "00".repeat(63))).is_none()
        );

        let mut inconsistent = value;
        inconsistent["result"]["active_chain_member"] = Value::Bool(true);
        assert!(
            parse_pon_chain_observation(&inconsistent, 3, &format!("{}03", "00".repeat(63)))
                .is_none()
        );
    }

    #[test]
    fn pon_chain_observation_binding_requires_exact_durable_effect_and_payload() {
        let value = serde_json::json!({
            "result": {
                "schema": "pon-native-exact-packet-observation-v3",
                "block": "11".repeat(32),
                "stored_exact": true,
                "block_height": 7,
                "block_chainwork_hex": format!("{}01", "00".repeat(63)),
                "active_tip": "22".repeat(32),
                "active_tip_height": 11,
                "active_tip_chainwork_hex": format!("{}05", "00".repeat(63)),
                "active_chain_member": true,
                "active_depth": 4,
                "active_work_depth_hex": format!("{}04", "00".repeat(63)),
                "active_membership_sql_lookups": 2,
                "active_membership_sql_budget": 1024,
                "generation": 9,
                "local_target_only": true,
                "global_absence_authority": false,
                "confirmation_authority": false,
                "finality_authority": false,
                "execution_authority": false,
                "production_activation": false
            }
        });
        let mut observation =
            parse_pon_chain_observation(&value, 3, &format!("{}03", "00".repeat(63)))
                .expect("valid observation");
        let key = ProviderEffectKey::for_operation("provider/fixture-v1", "run-1", "step-1")
            .expect("provider key");
        let intent = ProviderEffectIntent::new(key, Sha256Digest::for_bytes(b"exact-durable-wire"));
        assert!(!chain_observation_matches_intent(&observation, &intent));
        observation.provider_effect_key = Some(intent.key.as_str().to_owned());
        observation.payload_sha256 = Some(intent.payload_sha256.as_str().to_owned());
        assert!(chain_observation_matches_intent(&observation, &intent));

        let mut wrong_key = observation.clone();
        wrong_key.provider_effect_key = Some("provider/fixture-v1:other".to_string());
        assert!(!chain_observation_matches_intent(&wrong_key, &intent));
        let mut wrong_payload = observation;
        wrong_payload.payload_sha256 =
            Some(Sha256Digest::for_bytes(b"other-wire").as_str().to_owned());
        assert!(!chain_observation_matches_intent(&wrong_payload, &intent));
    }

    pub(super) fn open_http_effect_host(
        fixture: &Fixture,
        server: &MockServer,
        scope: &Sha256Digest,
    ) -> anyhow::Result<(AgentdAutomationEffectHost, SigningKey, PathBuf)> {
        let contract_signer = SigningKey::from_bytes(&[23_u8; 32]);
        let final_use_signer = SigningKey::from_bytes(&[29_u8; 32]);
        let unsigned_provider_config = HttpProviderEffectConfig {
            dispatch_url: format!("{}/dispatch", server.uri()),
            lookup_url_template: format!("{}/status/{{key}}", server.uri()),
            headers: HeaderMap::new(),
            timeout: Duration::from_secs(2),
            contract_id: "agentd-product-effect-contract".to_string(),
            attestation: None,
        };
        let contract_digest = unsigned_provider_config
            .contract_sha256()
            .map_err(anyhow::Error::msg)
            .context("contract digest")?;
        let statement = HttpProviderEffectContractAttestation::statement_for(
            "agentd-product-effect-contract",
            &contract_digest,
            1,
        );
        let contract_signature = contract_signer.sign(&statement).to_bytes();
        let revocations_file = fixture
            .identity
            .layout
            .automation_root()
            .join("effect-revocations.json");
        fs::write(
            &revocations_file,
            serde_json::to_vec(&FinalUseRevocations {
                authority_epoch: 9,
                revision: 1,
                revoked_grant_ids: BTreeSet::new(),
            })
            .context("revocations json")?,
        )
        .context("write revocations file")?;
        fs::set_permissions(&revocations_file, fs::Permissions::from_mode(0o600))
            .context("revocations file permissions")?;

        let host_file = fixture
            .identity
            .layout
            .automation_root()
            .join("effect-host.json");
        let host_json = serde_json::json!({
            "schema_version": 1,
            "provider_scope": "provider/fixture-v1",
            "destination_id": "provider:fixture",
            "final_use_scope_sha256": scope.as_str(),
            "dispatch_url": format!("{}/dispatch", server.uri()),
            "lookup_url_template": format!("{}/status/{{key}}", server.uri()),
            "headers": {},
            "timeout_ms": 2000,
            "contract_id": "agentd-product-effect-contract",
            "contract_sha256": contract_digest.as_str(),
            "contract_authority_epoch": 1,
            "contract_signature_hex": hex(&contract_signature),
            "contract_verifying_key_hex": hex(&contract_signer.verifying_key().to_bytes()),
            "final_use_signer_id": "automation-security-owner",
            "final_use_verifying_key_hex": hex(&final_use_signer.verifying_key().to_bytes()),
            "final_use_revocations_file": revocations_file
        });
        fs::write(
            &host_file,
            serde_json::to_vec(&host_json).context("host json")?,
        )
        .context("write host file")?;
        fs::set_permissions(&host_file, fs::Permissions::from_mode(0o600))
            .context("host file permissions")?;

        let host =
            AgentdAutomationEffectHost::open_classical_qualification(&fixture.identity, &host_file)
                .context("effect host")?;
        Ok((host, final_use_signer, revocations_file))
    }

    #[tokio::test(flavor = "multi_thread", worker_threads = 2)]
    async fn host_provider_receipt_survives_unknown_and_rejects_operation_substitution()
    -> anyhow::Result<()> {
        let fixture = Fixture::new().await?;
        let now_ms = u64::try_from(SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis())?;
        let scope = Sha256Digest::for_bytes(b"provider-fixture-scope");
        let intent = effect_intent(&scope);
        prepare_effect(&fixture, now_ms, &intent).await?;
        let server = MockServer::start().await;
        let key = ProviderEffectKey::for_taskflow_v2(
            "provider/fixture-v1",
            &fixture.identity.agent_id,
            &intent.run_id,
            &intent.step_id,
        )
        .expect("key");
        let operation = Sha256Digest::for_bytes(b"original-http-operation");
        let wire_ack = serde_json::json!({
            "effect_key": key.as_str(), "payload_sha256": intent.payload_digest.as_str(),
            "provider_operation_id_sha256": operation.as_str(), "status": "accepted"
        });
        Mock::given(method("POST"))
            .and(path("/dispatch"))
            .and(header(PROVIDER_EFFECT_IDEMPOTENCY_KEY_HEADER, key.as_str()))
            .and(body_bytes(WIRE.to_vec()))
            .respond_with(ResponseTemplate::new(200).set_body_json(wire_ack.clone()))
            .expect(1)
            .mount(&server)
            .await;
        let (host, signer, _) = open_http_effect_host(&fixture, &server, &scope)?;
        let grant = signed_final_use(&intent, now_ms, &signer)?;
        let first = host
            .execute(
                &fixture.store,
                &intent,
                WIRE,
                &grant,
                "provider-receipt-http",
                now_ms + 5,
            )
            .await?;
        assert_eq!(
            first.observation,
            Some(TaskFlowStepObservation::Indeterminate)
        );
        fixture.store.close().await;
        let reopened = AutomationStore::open(&fixture.identity.layout).await?;
        let pending = reopened
            .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, intent.attempt)
            .await?
            .expect("pending");
        assert_eq!(
            pending
                .provider_ack
                .as_ref()
                .map(|ack| &ack.provider_operation_id_sha256),
            Some(&operation)
        );
        {
            let _missing = Mock::given(method("GET"))
                .and(path_regex(r"/status/.+"))
                .and(header(PROVIDER_EFFECT_IDEMPOTENCY_KEY_HEADER, key.as_str()))
                .and(header(
                    PROVIDER_EFFECT_PAYLOAD_SHA256_HEADER,
                    intent.payload_digest.as_str(),
                ))
                .respond_with(ResponseTemplate::new(404))
                .expect(1)
                .mount_as_scoped(&server)
                .await;
            assert!(matches!(
                host.reconcile(
                    &reopened,
                    &intent.run_id,
                    &intent.step_id,
                    intent.attempt,
                    now_ms + 6
                )
                .await?,
                AgentdAutomationEffectReconcileOutcome::Indeterminate
            ));
        }
        let mut wrong = wire_ack.clone();
        wrong["status"] = serde_json::json!("completed");
        wrong["provider_operation_id_sha256"] =
            serde_json::json!(Sha256Digest::for_bytes(b"substituted-http-operation").as_str());
        {
            let _substitution = Mock::given(method("GET"))
                .and(path_regex(r"/status/.+"))
                .and(header(PROVIDER_EFFECT_IDEMPOTENCY_KEY_HEADER, key.as_str()))
                .and(header(
                    PROVIDER_EFFECT_PAYLOAD_SHA256_HEADER,
                    intent.payload_digest.as_str(),
                ))
                .respond_with(ResponseTemplate::new(200).set_body_json(wrong))
                .expect(1)
                .mount_as_scoped(&server)
                .await;
            assert!(
                host.reconcile(
                    &reopened,
                    &intent.run_id,
                    &intent.step_id,
                    intent.attempt,
                    now_ms + 7
                )
                .await
                .is_err()
            );
        }
        let mut complete = wire_ack;
        complete["status"] = serde_json::json!("completed");
        {
            let _completion = Mock::given(method("GET"))
                .and(path_regex(r"/status/.+"))
                .and(header(PROVIDER_EFFECT_IDEMPOTENCY_KEY_HEADER, key.as_str()))
                .and(header(
                    PROVIDER_EFFECT_PAYLOAD_SHA256_HEADER,
                    intent.payload_digest.as_str(),
                ))
                .respond_with(ResponseTemplate::new(200).set_body_json(complete))
                .expect(1)
                .mount_as_scoped(&server)
                .await;
            assert!(
                matches!(host.reconcile(&reopened, &intent.run_id, &intent.step_id, intent.attempt, now_ms + 8).await?,
                AgentdAutomationEffectReconcileOutcome::Observed { receipt, .. }
                if receipt.state == TaskFlowStepState::Reconciled
                    && receipt.observation == Some(TaskFlowStepObservation::Indeterminate)
                    && receipt.final_outcome == Some(TaskFlowReconcileOutcome::Succeeded))
            );
        }
        assert!(matches!(
            host.reconcile(&reopened, &intent.run_id, &intent.step_id, intent.attempt, now_ms + 9).await?,
            AgentdAutomationEffectReconcileOutcome::Observed { receipt, .. }
                if receipt.final_outcome == Some(TaskFlowReconcileOutcome::Succeeded)
        ));
        let requests = server.received_requests().await.expect("requests");
        assert_eq!(
            requests
                .iter()
                .filter(|request| request.method.as_str() == "GET")
                .count(),
            3,
            "an already reconciled provider receipt needs no fresh HTTP status lookup"
        );
        assert_eq!(
            requests
                .iter()
                .filter(|request| request.method.as_str() == "POST")
                .count(),
            1
        );
        assert_eq!(host.authority.capacity().expect("capacity").used_nonces, 1);
        server.verify().await;
        Ok(())
    }

    #[tokio::test(flavor = "multi_thread", worker_threads = 2)]
    async fn host_dispatches_exact_wire_payload_once() -> anyhow::Result<()> {
        let fixture = Fixture::new().await?;
        let now_ms = u64::try_from(
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .expect("wall clock")
                .as_millis(),
        )
        .expect("millis");
        let scope = Sha256Digest::for_bytes(b"provider-fixture-scope");
        let intent = effect_intent(&scope);
        prepare_effect(&fixture, now_ms, &intent).await?;

        let server = MockServer::start().await;
        let provider_key = ProviderEffectKey::for_taskflow_v2(
            "provider/fixture-v1",
            &fixture.identity.agent_id,
            &intent.run_id,
            &intent.step_id,
        )
        .expect("provider key");
        let provider_operation = Sha256Digest::for_bytes(b"provider-operation");
        let ack = serde_json::json!({
            "effect_key": provider_key.as_str(),
            "payload_sha256": intent.payload_digest.as_str(),
            "provider_operation_id_sha256": provider_operation.as_str(),
            "status": "completed"
        });
        Mock::given(method("POST"))
            .and(path("/dispatch"))
            .and(header(
                PROVIDER_EFFECT_IDEMPOTENCY_KEY_HEADER,
                provider_key.as_str(),
            ))
            .and(body_bytes(WIRE.to_vec()))
            .respond_with(ResponseTemplate::new(200).set_body_json(ack))
            .expect(1)
            .mount(&server)
            .await;

        let (host, final_use_signer, revocations_file) =
            open_http_effect_host(&fixture, &server, &scope)?;
        let grant = signed_final_use(&intent, now_ms, &final_use_signer)?;
        let trusted_head = host.authority.revocation_head().expect("trusted head");
        let trusted_frontier = host.authority.frontier().expect("trusted frontier");
        let mut changed_same_revision = trusted_head.clone();
        changed_same_revision
            .revoked_grant_ids
            .insert(grant.grant.grant_id.clone());
        fs::write(
            &revocations_file,
            serde_json::to_vec(&changed_same_revision).expect("changed head json"),
        )
        .expect("write conflicting same-revision head");
        assert!(matches!(
            host.execute(
                &fixture.store,
                &intent,
                WIRE,
                &grant,
                "agentd-product-effect-dispatch",
                now_ms + 5,
            )
            .await,
            Err(AgentdError::GenerationFenced(_))
        ));
        assert_eq!(host.authority.revocation_head().unwrap(), trusted_head);
        assert_eq!(host.authority.frontier().unwrap(), trusted_frontier);
        assert_eq!(host.authority.capacity().unwrap().used_nonces, 0);
        assert!(server.received_requests().await.unwrap().is_empty());
        fs::write(
            &revocations_file,
            serde_json::to_vec(&trusted_head).expect("restore head json"),
        )
        .expect("restore exact trusted head");
        let receipt = host
            .execute(
                &fixture.store,
                &intent,
                WIRE,
                &grant,
                "agentd-product-effect-dispatch",
                now_ms + 5,
            )
            .await
            .expect("effect dispatch");
        assert_eq!(
            receipt.observation,
            Some(TaskFlowStepObservation::Succeeded)
        );
        let durable_attempt = fixture
            .store
            .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, intent.attempt)
            .await
            .expect("read durable provider attempt")
            .expect("provider attempt");
        assert_eq!(
            durable_attempt.provider_effect_key.as_ref(),
            Some(&provider_key)
        );
        assert_eq!(durable_attempt.wire_payload.as_deref(), Some(WIRE));

        // Another trusted handle may advance the existing durable owner.
        // A host-local numeric cache must not accept the old on-disk feed.
        let mut advanced_head = trusted_head.clone();
        advanced_head.revision += 1;
        advanced_head
            .revoked_grant_ids
            .insert(grant.grant.grant_id.clone());
        host.authority
            .update_revocations(advanced_head.clone())
            .expect("trusted authority advance");
        let advanced_frontier = host.authority.frontier().unwrap();
        assert!(matches!(
            host.clone().refresh_revocations(),
            Err(AgentdError::GenerationFenced(_))
        ));
        assert_eq!(host.authority.frontier().unwrap(), advanced_frontier);
        fs::write(
            &revocations_file,
            serde_json::to_vec(&advanced_head).expect("advanced head json"),
        )
        .expect("publish the exact advanced head");
        host.clone()
            .refresh_revocations()
            .expect("current cloned host");
        // Removing a revocation fails with either the same or a newer revision.
        // Neither refusal changes the durable head or refunds the used nonce.
        for revision in [advanced_head.revision, advanced_head.revision + 1] {
            let mut removed = advanced_head.clone();
            removed.revision = revision;
            removed.revoked_grant_ids.clear();
            fs::write(
                &revocations_file,
                serde_json::to_vec(&removed).expect("removed head json"),
            )
            .expect("write invalid revocation removal");
            assert!(matches!(
                host.refresh_revocations(),
                Err(AgentdError::GenerationFenced(_))
            ));
            assert_eq!(host.authority.revocation_head().unwrap(), advanced_head);
            assert_eq!(host.authority.frontier().unwrap(), advanced_frontier);
            assert_eq!(host.authority.capacity().unwrap().used_nonces, 1);
        }
        fs::write(
            &revocations_file,
            serde_json::to_vec(&advanced_head).expect("restore advanced json"),
        )
        .expect("restore advanced head");
        // A now-revoked grant does not erase the already completed effect. The
        // identical terminal read below still returns its original receipt.
        let replay = host
            .execute(
                &fixture.store,
                &intent,
                WIRE,
                &grant,
                "agentd-product-effect-dispatch",
                now_ms + 6,
            )
            .await
            .expect("settled replay");
        assert_eq!(replay.receipt_digest, receipt.receipt_digest);
        // A terminal read is not permission to substitute bytes or command
        // identity, even though the live lease has already been cleared.
        let mut substituted = intent.clone();
        substituted.operation_id.push_str("-substitution");
        assert!(
            host.execute(
                &fixture.store,
                &substituted,
                WIRE,
                &grant,
                "agentd-product-effect-dispatch",
                now_ms + 7
            )
            .await
            .is_err()
        );
        assert!(
            host.execute(
                &fixture.store,
                &intent,
                WIRE,
                &grant,
                "different-command",
                now_ms + 7
            )
            .await
            .is_err()
        );
        assert!(
            host.execute(
                &fixture.store,
                &intent,
                b"different-wire",
                &grant,
                "agentd-product-effect-dispatch",
                now_ms + 7
            )
            .await
            .is_err()
        );
        server.verify().await;
        Ok(())
    }
}

#[cfg(all(test, unix))]
mod tests {
    use std::collections::BTreeSet;
    use std::os::unix::fs::PermissionsExt;
    use std::time::SystemTime;
    use std::time::UNIX_EPOCH;

    use anyhow::Context;
    use codex_hepta_automation::AuthorizedEffectDriver;
    use codex_hepta_automation::AuthorizedEffectDriverError;
    use codex_hepta_automation::AuthorizedEffectError;
    use codex_hepta_automation::AuthorizedEffectIntent;
    use codex_hepta_automation::AuthorizedEffectProviderReceipt;
    use codex_hepta_automation::AuthorizedEffectRequest;
    use codex_hepta_automation::TaskFlowCommand;
    use codex_hepta_automation::TaskFlowDefinition;
    use codex_hepta_automation::TaskFlowEdgeSpec;
    use codex_hepta_automation::TaskFlowNodeKind;
    use codex_hepta_automation::TaskFlowNodeSpec;
    use codex_hepta_automation::TaskFlowStepObservation;
    use codex_hepta_automation::TaskFlowTransition;
    use codex_hepta_contracts::FinalUseGrant;
    use codex_hepta_contracts::ProviderEffectKey;
    use codex_hepta_contracts::SignedFinalUseGrant;
    use codex_hepta_fleet::AgentManifest;
    use codex_hepta_fleet::FleetRegistry;
    use codex_hepta_fleet::ResourceBudget;
    use codex_hepta_fleet::WorkspaceBinding;
    use codex_hepta_paths::HeptaFleetRoot;
    use codex_model_provider::PROVIDER_EFFECT_IDEMPOTENCY_KEY_HEADER;
    use ed25519_dalek::Signer;
    use ed25519_dalek::SigningKey;
    use wiremock::Mock;
    use wiremock::MockServer;
    use wiremock::ResponseTemplate;
    use wiremock::matchers::body_bytes;
    use wiremock::matchers::header;
    use wiremock::matchers::method;
    use wiremock::matchers::path;

    use super::*;

    const AGENT_ID: &str = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c52";
    const WIRE: &[u8] = b"{\"effect\":\"deliver\"}";

    struct Fixture {
        _temp: tempfile::TempDir,
        identity: AgentdIdentity,
        store: AutomationStore,
    }

    impl Fixture {
        async fn new() -> anyhow::Result<Self> {
            let temp = tempfile::tempdir().context("temp root")?;
            let root = temp.path().canonicalize().context("canonical temp root")?;
            let fleet_path = root.join("fleet");
            let fleet_root = HeptaFleetRoot::parse(fleet_path.clone()).context("fleet root")?;
            let registry =
                FleetRegistry::initialize(fleet_root.clone()).context("fleet registry")?;
            let workspace = root.join("workspace");
            fs::create_dir(&workspace).context("workspace")?;
            let workspace = workspace.canonicalize().context("canonical workspace")?;
            let agent_id = codex_hepta_contracts::AgentId::parse(AGENT_ID).context("agent id")?;
            let resources = ResourceBudget::local_default();
            let manifest = AgentManifest::new(
                agent_id.clone(),
                WorkspaceBinding::new(workspace.clone(), &fleet_root)
                    .context("workspace binding")?,
                resources.clone(),
            )
            .context("manifest")?;
            let layout = registry
                .register(manifest)
                .context("register agent")?
                .layout;
            let identity = AgentdIdentity {
                agent_id: agent_id.clone(),
                layout: layout.clone(),
                spawn_generation: 1,
                fleet_root: fleet_path,
                workspace,
                resources,
                home_root: layout.home_root().to_path_buf(),
                run_root: layout.run_root().to_path_buf(),
                control_socket: layout.agentd_control_socket().to_path_buf(),
                app_server_socket: layout.app_server_socket().to_path_buf(),
            };
            let store = AutomationStore::open(&layout)
                .await
                .context("automation store")?;
            Ok(Self {
                _temp: temp,
                identity,
                store,
            })
        }
    }

    fn definition() -> anyhow::Result<TaskFlowDefinition> {
        TaskFlowDefinition::new(
            "agentd-product-effect",
            /*version*/ 1,
            "effect",
            vec![
                TaskFlowNodeSpec::effect("effect", "provider.deliver", "provider-key-v1"),
                TaskFlowNodeSpec::new("success", TaskFlowNodeKind::TerminalSuccess),
                TaskFlowNodeSpec::new("failure", TaskFlowNodeKind::TerminalFailure),
            ],
            vec![
                TaskFlowEdgeSpec::new("effect", "success"),
                TaskFlowEdgeSpec::new("effect", "failure"),
            ],
            vec!["provider.deliver".to_string()],
            Sha256Digest::for_bytes(b"agentd-product-effect-policy"),
        )
        .context("definition")
    }

    fn effect_intent(scope: &Sha256Digest) -> AuthorizedEffectIntent {
        AuthorizedEffectIntent {
            run_id: "agentd-product-effect-run".to_string(),
            step_id: "effect".to_string(),
            attempt: 1,
            operation_id: "provider.deliver".to_string(),
            subject_id: AGENT_ID.to_string(),
            destination_id: "provider:fixture".to_string(),
            payload_digest: Sha256Digest::for_bytes(WIRE),
            final_use_scope_digest: scope.clone(),
            policy_generation: 1,
            expected_predecessor_digest: None,
            dependencies: Vec::new(),
            compensation_for: None,
        }
    }

    async fn prepare_effect(
        fixture: &Fixture,
        now_ms: u64,
        intent: &AuthorizedEffectIntent,
    ) -> anyhow::Result<TaskFlowFence> {
        let definition = definition()?;
        let fence = TaskFlowFence::new(
            fixture.identity.agent_id.clone(),
            "agentd-product-effect-owner",
            /*owner_epoch*/ 1,
            /*generation*/ 1,
            "agentd-product-effect-fence",
        )
        .context("fence")?;
        fixture
            .store
            .register_taskflow_definition(&definition, &fence, now_ms)
            .await
            .context("register definition")?;
        fixture
            .store
            .create_taskflow_run(
                &intent.run_id,
                &definition.workflow_id,
                definition.version,
                definition.definition_digest(),
                "thread-product-effect",
                now_ms,
            )
            .await
            .context("create run")?;
        let claimed = fixture
            .store
            .claim_taskflow_run(
                &intent.run_id,
                &fence,
                now_ms + 1,
                /*lease_duration_ms*/ 60_000,
            )
            .await
            .context("claim run")?;
        fixture
            .store
            .apply_taskflow_command(
                &TaskFlowCommand::new(
                    &intent.run_id,
                    format!("agentd-product-effect-start:{}", intent.run_id),
                    fence.clone(),
                    claimed.revision,
                    TaskFlowTransition::Start,
                    now_ms + 2,
                )
                .context("start command")?,
            )
            .await
            .context("start run")?;
        let digest = intent.digest().context("intent digest")?;
        fixture
            .store
            .prepare_taskflow_step(
                &intent.run_id,
                &intent.step_id,
                intent.attempt,
                &fence,
                &digest,
                &intent.payload_digest,
                &format!("agentd-product-effect-prepare:{}", intent.run_id),
                now_ms + 3,
            )
            .await
            .context("prepare step")?;
        fixture
            .store
            .claim_taskflow_step(
                &intent.run_id,
                &intent.step_id,
                intent.attempt,
                &fence,
                &digest,
                &intent.payload_digest,
                &format!("agentd-product-effect-claim:{}", intent.run_id),
                now_ms + 4,
            )
            .await
            .context("claim step")?;
        Ok(fence)
    }

    struct NoProviderContact;

    impl AuthorizedEffectDriver for NoProviderContact {
        fn dispatch(
            &mut self,
            _request: &AuthorizedEffectRequest<'_>,
        ) -> Result<AuthorizedEffectProviderReceipt, AuthorizedEffectDriverError> {
            Err(AuthorizedEffectDriverError::BeforeProviderContact)
        }
    }

    fn signed_final_use(
        intent: &AuthorizedEffectIntent,
        now_ms: u64,
        signing_key: &SigningKey,
    ) -> anyhow::Result<SignedFinalUseGrant> {
        let binding = intent.final_use_binding().context("final-use binding")?;
        let grant = FinalUseGrant {
            schema_version: 1,
            signer_id: "automation-security-owner".to_string(),
            authority_epoch: 9,
            grant_id: format!("agentd-effect-grant:{}", intent.run_id),
            nonce: digest_bytes_for_test(&Sha256Digest::for_bytes(intent.run_id.as_bytes()))?,
            binding,
            not_before_unix_ms: now_ms.saturating_sub(1_000),
            expires_at_unix_ms: now_ms + 30_000,
        };
        let signature = signing_key
            .sign(&grant.signing_bytes().context("signing bytes")?)
            .to_bytes()
            .to_vec();
        Ok(SignedFinalUseGrant { grant, signature })
    }

    fn digest_bytes_for_test(digest: &Sha256Digest) -> anyhow::Result<[u8; 32]> {
        decode_hex_array::<32>(digest.as_str(), "digest").context("digest bytes")
    }

    fn hex(bytes: &[u8]) -> String {
        const HEX: &[u8; 16] = b"0123456789abcdef";
        let mut output = String::with_capacity(bytes.len() * 2);
        for byte in bytes {
            output.push(char::from(HEX[usize::from(byte >> 4)]));
            output.push(char::from(HEX[usize::from(byte & 0x0f)]));
        }
        output
    }

    #[test]
    fn protected_file_observes_only_bounded_private_regular_bytes() -> anyhow::Result<()> {
        let directory = tempfile::tempdir()?;
        let root = directory.path().canonicalize()?;
        let file = root.join("config.json");
        fs::write(&file, b"data")?;
        fs::set_permissions(&file, fs::Permissions::from_mode(0o600))?;
        assert_eq!(
            super::read_protected_file(&file, /*max_bytes*/ 4, "config")?,
            b"data"
        );
        assert!(super::read_protected_file(&file, /*max_bytes*/ 3, "config").is_err());
        assert!(super::read_protected_file(&root, /*max_bytes*/ 4, "config").is_err());
        let link = root.join("link.json");
        std::os::unix::fs::symlink(&file, &link)?;
        assert!(super::read_protected_file(&link, /*max_bytes*/ 4, "config").is_err());
        fs::set_permissions(&file, fs::Permissions::from_mode(0o640))?;
        assert!(super::read_protected_file(&file, /*max_bytes*/ 4, "config").is_err());
        Ok(())
    }

    #[tokio::test(flavor = "multi_thread", worker_threads = 2)]
    async fn host_dispatches_exact_wire_payload_once() -> anyhow::Result<()> {
        let fixture = Fixture::new().await?;
        let now_ms = u64::try_from(
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .context("wall clock")?
                .as_millis(),
        )
        .context("millis")?;
        let scope = Sha256Digest::for_bytes(b"provider-fixture-scope");
        let intent = effect_intent(&scope);
        prepare_effect(&fixture, now_ms, &intent).await?;

        let server = MockServer::start().await;
        let provider_key = ProviderEffectKey::for_operation(
            "provider/fixture-v1",
            &intent.run_id,
            &intent.step_id,
        )
        .map_err(|error| anyhow::anyhow!("provider key: {error:?}"))?;
        let provider_operation = Sha256Digest::for_bytes(b"provider-operation");
        let ack = serde_json::json!({
            "effect_key": provider_key.as_str(),
            "payload_sha256": intent.payload_digest.as_str(),
            "provider_operation_id_sha256": provider_operation.as_str(),
            "status": "completed"
        });
        Mock::given(method("POST"))
            .and(path("/dispatch"))
            .and(header(
                PROVIDER_EFFECT_IDEMPOTENCY_KEY_HEADER,
                provider_key.as_str(),
            ))
            .and(body_bytes(WIRE.to_vec()))
            .respond_with(ResponseTemplate::new(200).set_body_json(ack))
            .expect(1)
            .mount(&server)
            .await;

        let contract_signer = SigningKey::from_bytes(&[23_u8; 32]);
        let final_use_signer = SigningKey::from_bytes(&[29_u8; 32]);
        let unsigned_provider_config = HttpProviderEffectConfig {
            dispatch_url: format!("{}/dispatch", server.uri()),
            lookup_url_template: format!("{}/status/{{key}}", server.uri()),
            headers: HeaderMap::new(),
            timeout: Duration::from_secs(2),
            contract_id: "agentd-product-effect-contract".to_string(),
            attestation: None,
        };
        let contract_digest = unsigned_provider_config
            .contract_sha256()
            .map_err(|error| anyhow::anyhow!("contract digest: {error}"))?;
        let statement = HttpProviderEffectContractAttestation::statement_for(
            "agentd-product-effect-contract",
            &contract_digest,
            /*authority_epoch*/ 1,
        );
        let contract_signature = contract_signer.sign(&statement).to_bytes();
        let revocations_file = fixture
            .identity
            .layout
            .automation_root()
            .join("effect-revocations.json");
        fs::write(
            &revocations_file,
            serde_json::to_vec(&FinalUseRevocations {
                authority_epoch: 9,
                revision: 1,
                revoked_grant_ids: BTreeSet::new(),
            })
            .context("revocations json")?,
        )
        .context("write revocations file")?;
        fs::set_permissions(&revocations_file, fs::Permissions::from_mode(0o600))
            .context("revocations file permissions")?;

        let host_file = fixture
            .identity
            .layout
            .automation_root()
            .join("effect-host.json");
        let host_json = serde_json::json!({
            "schema_version": 1,
            "provider_scope": "provider/fixture-v1",
            "destination_id": "provider:fixture",
            "final_use_scope_sha256": scope.as_str(),
            "dispatch_url": format!("{}/dispatch", server.uri()),
            "lookup_url_template": format!("{}/status/{{key}}", server.uri()),
            "headers": {},
            "timeout_ms": 2000,
            "contract_id": "agentd-product-effect-contract",
            "contract_sha256": contract_digest.as_str(),
            "contract_authority_epoch": 1,
            "contract_signature_hex": hex(&contract_signature),
            "contract_verifying_key_hex": hex(&contract_signer.verifying_key().to_bytes()),
            "final_use_signer_id": "automation-security-owner",
            "final_use_verifying_key_hex": hex(&final_use_signer.verifying_key().to_bytes()),
            "final_use_revocations_file": revocations_file
        });
        fs::write(
            &host_file,
            serde_json::to_vec(&host_json).context("host json")?,
        )
        .context("write host file")?;
        fs::set_permissions(&host_file, fs::Permissions::from_mode(0o600))
            .context("host file permissions")?;

        let host =
            AgentdAutomationEffectHost::open_classical_qualification(&fixture.identity, &host_file)
                .context("effect host")?;
        let grant = signed_final_use(&intent, now_ms, &final_use_signer)?;
        let trusted_head = host.authority.revocation_head().expect("trusted head");
        let trusted_frontier = host.authority.frontier().expect("trusted frontier");
        let mut changed_same_revision = trusted_head.clone();
        changed_same_revision
            .revoked_grant_ids
            .insert(grant.grant.grant_id.clone());
        fs::write(
            &revocations_file,
            serde_json::to_vec(&changed_same_revision).expect("changed head json"),
        )
        .expect("write conflicting same-revision head");
        assert!(matches!(
            host.execute_current_qualification(
                &fixture.store,
                &intent,
                WIRE,
                &grant,
                "agentd-product-effect-dispatch",
                now_ms + 5,
            )
            .await,
            Err(AgentdError::GenerationFenced(_))
        ));
        assert_eq!(
            host.authority
                .revocation_head()
                .context("trusted revocation head")?,
            trusted_head
        );
        assert_eq!(
            host.authority
                .frontier()
                .context("durable revocation frontier")?,
            trusted_frontier
        );
        assert_eq!(
            host.authority
                .capacity()
                .context("authority nonce capacity")?
                .used_nonces,
            0
        );
        assert!(
            server
                .received_requests()
                .await
                .context("provider requests")?
                .is_empty()
        );
        fs::write(
            &revocations_file,
            serde_json::to_vec(&trusted_head).expect("restore head json"),
        )
        .expect("restore exact trusted head");
        let receipt = host
            .execute_current_qualification(
                &fixture.store,
                &intent,
                WIRE,
                &grant,
                "agentd-product-effect-dispatch",
                now_ms + 5,
            )
            .await
            .context("effect dispatch")?;
        assert_eq!(
            receipt.observation,
            Some(TaskFlowStepObservation::Succeeded)
        );

        let pending = fixture
            .store
            .authorized_taskflow_effect_attempt(&intent.run_id, &intent.step_id, intent.attempt)
            .await?
            .context("durable provider attempt")?;
        assert_eq!(pending.provider_effect_key.as_ref(), Some(&provider_key));
        assert_eq!(host.provider_intent(&pending)?.key, provider_key);
        let mut different_provider = pending.clone();
        different_provider.provider_effect_key = Some(
            ProviderEffectKey::for_operation(
                "provider/reconfigured",
                &intent.run_id,
                &intent.step_id,
            )
            .map_err(|error| anyhow::anyhow!("provider key: {error:?}"))?,
        );
        assert!(matches!(
            host.provider_intent(&different_provider),
            Err(AgentdError::GenerationFenced(_))
        ));
        let mut legacy = pending;
        legacy.provider_effect_key = None;
        assert_eq!(host.provider_intent(&legacy)?.key, provider_key);

        // Another trusted handle may advance the existing durable owner.
        // A host-local numeric cache must not accept the old on-disk feed.
        let mut advanced_head = trusted_head.clone();
        advanced_head.revision += 1;
        advanced_head
            .revoked_grant_ids
            .insert(grant.grant.grant_id.clone());
        host.authority
            .update_revocations(advanced_head.clone())
            .expect("trusted authority advance");
        let advanced_frontier = host
            .authority
            .frontier()
            .context("durable revocation frontier")?;
        assert!(matches!(
            host.clone().refresh_revocations(),
            Err(AgentdError::GenerationFenced(_))
        ));
        assert_eq!(
            host.authority
                .frontier()
                .context("durable revocation frontier")?,
            advanced_frontier
        );
        fs::write(
            &revocations_file,
            serde_json::to_vec(&advanced_head).expect("advanced head json"),
        )
        .expect("publish the exact advanced head");
        host.clone()
            .refresh_revocations()
            .expect("current cloned host");
        // Removing a revocation fails with either the same or a newer revision.
        // Neither refusal changes the durable head or refunds the used nonce.
        for revision in [advanced_head.revision, advanced_head.revision + 1] {
            let mut removed = advanced_head.clone();
            removed.revision = revision;
            removed.revoked_grant_ids.clear();
            fs::write(
                &revocations_file,
                serde_json::to_vec(&removed).expect("removed head json"),
            )
            .expect("write invalid revocation removal");
            assert!(matches!(
                host.refresh_revocations(),
                Err(AgentdError::GenerationFenced(_))
            ));
            assert_eq!(
                host.authority
                    .revocation_head()
                    .context("trusted revocation head")?,
                advanced_head
            );
            assert_eq!(
                host.authority
                    .frontier()
                    .context("durable revocation frontier")?,
                advanced_frontier
            );
            assert_eq!(
                host.authority
                    .capacity()
                    .context("authority nonce capacity")?
                    .used_nonces,
                1
            );
        }
        fs::write(
            &revocations_file,
            serde_json::to_vec(&advanced_head).expect("restore advanced json"),
        )
        .expect("restore advanced head");
        // A now-revoked grant does not erase the already completed effect. The
        // identical terminal read below still returns its original receipt.
        let replay = host
            .execute_current_qualification(
                &fixture.store,
                &intent,
                WIRE,
                &grant,
                "agentd-product-effect-dispatch",
                now_ms + 6,
            )
            .await
            .context("settled replay")?;
        assert_eq!(replay.receipt_digest, receipt.receipt_digest);
        // A terminal read is not permission to substitute bytes or command
        // identity, even though the live lease has already been cleared.
        let mut substituted = intent.clone();
        substituted.operation_id.push_str("-substitution");
        assert!(
            host.execute_current_qualification(
                &fixture.store,
                &substituted,
                WIRE,
                &grant,
                "agentd-product-effect-dispatch",
                now_ms + 7
            )
            .await
            .is_err()
        );
        assert!(
            host.execute_current_qualification(
                &fixture.store,
                &intent,
                WIRE,
                &grant,
                "different-command",
                now_ms + 7
            )
            .await
            .is_err()
        );
        assert!(
            host.execute_current_qualification(
                &fixture.store,
                &intent,
                b"different-wire",
                &grant,
                "agentd-product-effect-dispatch",
                now_ms + 7
            )
            .await
            .is_err()
        );
        // A signed local driver confirms it never contacted the provider.
        // The normal reconcile entry point must observe the already requeued
        // run without trying to regain a lease, consume another nonce or call
        // the HTTP provider for this finished attempt.
        let absent = AuthorizedEffectIntent {
            run_id: "agentd-product-effect-settled-absent".to_string(),
            ..intent
        };
        let fence = prepare_effect(&fixture, now_ms + 20, &absent).await?;
        let absent_grant = signed_final_use(&absent, now_ms + 20, &final_use_signer)?;
        let binding = absent
            .final_use_binding()
            .context("absent attempt binding")?;
        assert!(matches!(
            fixture
                .store
                .execute_authorized_taskflow_effect(
                    &host.authority,
                    &mut NoProviderContact,
                    AuthorizedTaskFlowEffectRequest {
                        intent: &absent,
                        wire_payload: WIRE,
                        fence: &fence,
                        signed_grant: &absent_grant,
                        expected_binding: &binding,
                        command_id: "settled-absent-dispatch",
                        now_ms: now_ms + 25,
                    },
                )
                .await,
            Err(AuthorizedEffectError::Driver(
                AuthorizedEffectDriverError::BeforeProviderContact
            ))
        ));
        let settled = fixture
            .store
            .taskflow_run(&absent.run_id)
            .await?
            .context("settled run")?;
        assert!(settled.lease_expires_at_ms.is_none());
        let used = host.authority.capacity()?.used_nonces;
        assert!(matches!(
            host.reconcile(
                &fixture.store,
                &absent.run_id,
                &absent.step_id,
                absent.attempt,
                now_ms + 26
            )
            .await?,
            AgentdAutomationEffectReconcileOutcome::ProvenAbsent
        ));
        assert_eq!(host.authority.capacity()?.used_nonces, used);
        assert_eq!(
            fixture
                .store
                .taskflow_run(&absent.run_id)
                .await?
                .context("read-only result")?
                .state_digest,
            settled.state_digest
        );
        assert_eq!(
            server
                .received_requests()
                .await
                .context("HTTP requests")?
                .len(),
            1
        );
        server.verify().await;
        Ok(())
    }
}
