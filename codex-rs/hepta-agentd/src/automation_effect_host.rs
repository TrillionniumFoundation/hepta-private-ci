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
use std::sync::Arc;
use std::sync::Mutex;
use std::thread;
use std::time::Duration;

use codex_hepta_automation::AuthorizedEffectDriver;
use codex_hepta_automation::AuthorizedEffectDriverError;
use codex_hepta_automation::AuthorizedEffectExecutionInput;
use codex_hepta_automation::AuthorizedEffectExecutionRequest;
use codex_hepta_automation::AuthorizedEffectIntent;
use codex_hepta_automation::AuthorizedEffectOutcome;
use codex_hepta_automation::AuthorizedEffectPending;
use codex_hepta_automation::AuthorizedEffectProviderReceipt;
use codex_hepta_automation::AuthorizedEffectRecovery;
use codex_hepta_automation::AuthorizedEffectRecoveryResult;
use codex_hepta_automation::AuthorizedEffectRequest;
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

use crate::AgentdError;
use crate::AgentdIdentity;

#[path = "automation_effect_host_pon_task_acceptance.rs"]
mod pon_task_acceptance;

#[path = "automation_effect_host_pon_adapter.rs"]
mod pon_adapter;
#[path = "automation_effect_host_pon_config.rs"]
mod pon_config;
#[path = "automation_effect_host_pon_executable.rs"]
mod pon_executable;
#[path = "automation_effect_host_pon_observation.rs"]
mod pon_observation;
#[path = "automation_effect_host_pon_process.rs"]
mod pon_process;
#[path = "automation_effect_host_provider_adapter.rs"]
mod provider_adapter;
use pon_config::AUTOMATION_EFFECT_HOST_PON_SCHEMA_VERSION;
use pon_config::AutomationEffectHostFileV3;
use provider_adapter::AgentdProviderEffectAdapter;

#[cfg(all(test, unix))]
use pon_adapter::MAX_PON_PROCESS_OUTPUT_BYTES;
#[cfg(all(test, unix))]
use pon_adapter::PonInvocation;
#[cfg(all(test, unix))]
use pon_adapter::PonLocalProviderEffectAdapter;
#[cfg(all(test, unix))]
use pon_observation::parse_pon_chain_observation;
#[cfg(all(test, unix))]
use serde_json::Value;
#[cfg(all(test, unix))]
use std::time::Instant;

#[cfg(all(test, unix))]
use tests as original_tests;

#[cfg(all(test, unix))]
#[path = "automation_effect_host_config_tests.rs"]
mod config_tests;
#[cfg(all(test, unix))]
#[path = "automation_effect_host_pon_tests.rs"]
mod pon_lifecycle_tests;
#[cfg(test)]
#[path = "automation_effect_host_pon_observation_tests.rs"]
mod pon_observation_tests;

#[path = "automation_effect_host_original_recovery.rs"]
mod original_recovery;
#[cfg(target_os = "linux")]
#[path = "automation_effect_host_pq.rs"]
mod pq;

#[path = "automation_hcsn_host.rs"]
mod hcsn;
#[cfg(target_os = "linux")]
#[path = "automation_hcsn_pq.rs"]
mod hcsn_pq;
#[cfg(target_os = "linux")]
#[path = "automation_hcsn_source.rs"]
mod hcsn_source;
#[cfg(all(test, unix))]
#[path = "automation_effect_host_identity_tests.rs"]
#[allow(
    clippy::expect_used,
    reason = "retained owner identity fixtures fail immediately on invalid setup"
)]
mod identity_tests;
#[cfg(all(test, unix))]
#[path = "automation_effect_recovery_tests.rs"]
mod recovery_tests;
#[cfg(all(test, unix))]
#[path = "automation_effect_host_restored_tests.rs"]
pub(crate) mod restored_contract_tests;

#[derive(Clone, Debug)]
enum EffectProvider {
    Adapter(AgentdProviderEffectAdapter),
    Hcsn(hcsn::HcsnProvider),
}

#[derive(Clone, Copy, Eq, PartialEq)]
enum EffectHostEntry {
    OrdinaryPq,
    #[cfg(test)]
    ClassicalQualification,
}

enum AutomationEffectHostFile {
    #[cfg(target_os = "linux")]
    OrdinaryPq(Vec<u8>),
    Http(AutomationEffectHostFileV1),
    Pon(AutomationEffectHostFileV3),
    Hcsn(Box<hcsn::HcsnHostFileV2>),
    #[cfg(target_os = "linux")]
    HcsnPq(Box<hcsn_pq::HcsnPqHostFileV3>),
}

const AUTOMATION_EFFECT_HOST_SCHEMA_VERSION: u32 = 1;
const MAX_AUTOMATION_EFFECT_HOST_FILE_BYTES: u64 = 64 * 1024;
const MAX_HCSN_HOST_FILE_BYTES: u64 = 256 * 1024;
const MAX_AUTOMATION_EFFECT_REVOCATIONS_FILE_BYTES: u64 = 4 * 1024 * 1024;
const MAX_PROVIDER_HEADERS: usize = 64;

#[derive(Clone, Debug)]
pub(crate) enum AgentdAutomationEffectReconcileOutcome {
    Observed(Box<TaskFlowStepReceipt>),
    ObservedWithChain(Box<AgentdAutomationEffectObservedChain>),
    Indeterminate,
    ProvenAbsent,
}

#[derive(Clone, Debug)]
pub(crate) struct AgentdAutomationEffectObservedChain {
    pub(crate) receipt: TaskFlowStepReceipt,
    pub(crate) chain: crate::AutomationEffectChainObservation,
}

impl AgentdAutomationEffectReconcileOutcome {
    fn observed(
        receipt: Box<TaskFlowStepReceipt>,
        chain: Option<crate::AutomationEffectChainObservation>,
    ) -> Self {
        match chain {
            Some(chain) => Self::ObservedWithChain(Box::new(AgentdAutomationEffectObservedChain {
                receipt: *receipt,
                chain,
            })),
            None => Self::Observed(receipt),
        }
    }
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
    // Serialize refreshes; the durable authority owns the trusted head.
    revocation_refresh: Arc<Mutex<()>>,
    #[cfg(target_os = "linux")]
    pq_gate: Option<Arc<crate::pq_final_use::PqFinalUseGate>>,
    #[cfg(target_os = "linux")]
    pq: Option<Arc<pq::PqEffectRuntime>>,
    #[cfg(all(test, unix))]
    retain_predispatch_fixture: bool,
    adapter: EffectProvider,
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

struct EffectHostInput<'a> {
    store: &'a AutomationStore,
    intent: &'a AuthorizedEffectIntent,
    wire_payload: &'a [u8],
    signed_grant: &'a SignedFinalUseGrant,
    command_id: &'a str,
    now_ms: u64,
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
        let config = match read_host_file_for_entry(path, entry)? {
            #[cfg(target_os = "linux")]
            AutomationEffectHostFile::OrdinaryPq(bytes) => return pq::open(identity, &bytes),
            AutomationEffectHostFile::Http(config) => config,
            AutomationEffectHostFile::Pon(config) => return Self::open_pon(identity, config),
            AutomationEffectHostFile::Hcsn(config) => return Self::open_hcsn(identity, *config),
            #[cfg(target_os = "linux")]
            AutomationEffectHostFile::HcsnPq(config) => {
                return Self::open_hcsn_pq(identity, *config);
            }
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
            revocation_refresh: Arc::new(Mutex::new(())),
            #[cfg(target_os = "linux")]
            pq_gate: None,
            #[cfg(target_os = "linux")]
            pq: None,
            #[cfg(all(test, unix))]
            retain_predispatch_fixture: false,
            adapter: EffectProvider::Adapter(AgentdProviderEffectAdapter::Http(adapter)),
        })
    }

    fn uses_original_recovery(&self) -> bool {
        #[cfg(target_os = "linux")]
        {
            self.pq.is_some()
        }
        #[cfg(not(target_os = "linux"))]
        {
            false
        }
    }

    #[cfg(all(test, unix))]
    pub(crate) fn enable_predispatch_shadow_fixture(&mut self) {
        self.retain_predispatch_fixture = true;
    }

    fn open_final_use_authority(
        authority_root: &Path,
        signer_id: String,
        verifying_key: [u8; 32],
        revocations: FinalUseRevocations,
    ) -> Result<FinalUseAuthority, AgentdError> {
        FinalUseAuthority::open_state_dir(authority_root, signer_id, verifying_key, revocations)
            .map_err(|error| {
                AgentdError::Protocol(format!(
                    "open automation final-use authority state: {error}"
                ))
            })
    }

    pub(crate) async fn execute(
        &self,
        store: &AutomationStore,
        intent: &AuthorizedEffectIntent,
        wire_payload: &[u8],
        signed_grant: &SignedFinalUseGrant,
        command_id: &str,
        now_ms: u64,
    ) -> Result<TaskFlowStepReceipt, AgentdError> {
        #[cfg(not(test))]
        if self.uses_original_recovery() {
            return Err(AgentdError::Invalid(
                "ordinary PQ execution requires its live Agentd owner".into(),
            ));
        }
        self.execute_at_boundary(
            EffectHostInput {
                store,
                intent,
                wire_payload,
                signed_grant,
                command_id,
                now_ms,
            },
            &|| Ok(()),
        )
        .await
    }

    pub(crate) async fn execute_ordinary(
        &self,
        state: &crate::AgentdState,
        store: &AutomationStore,
        intent: &AuthorizedEffectIntent,
        wire_payload: &[u8],
        signed_grant: &SignedFinalUseGrant,
        command_id: &str,
    ) -> Result<TaskFlowStepReceipt, AgentdError> {
        let boundary = || {
            self.require_live_state(state)?;
            #[cfg(target_os = "linux")]
            if let Some(runtime) = &self.pq {
                let lease = runtime.authenticate_grant(
                    &self.authority,
                    &self.revocations_file,
                    signed_grant,
                )?;
                self.require_live_state(state)?;
                return lease
                    .check()
                    .map_err(|error| AgentdError::GenerationFenced(error.to_string()));
            }
            self.refresh_revocations()?;
            self.require_live_state(state)
        };
        self.execute_at_boundary(
            EffectHostInput {
                store,
                intent,
                wire_payload,
                signed_grant,
                command_id,
                now_ms: crate::state::unix_now_ms()?,
            },
            &boundary,
        )
        .await
    }

    fn require_live_state(&self, state: &crate::AgentdState) -> Result<(), AgentdError> {
        #[cfg(target_os = "linux")]
        if self
            .pq
            .as_ref()
            .is_some_and(|runtime| runtime.spawn_generation != state.identity().spawn_generation)
        {
            return Err(AgentdError::GenerationFenced(
                "PQ effect signed generation differs from the live Agentd owner".into(),
            ));
        }
        if state.identity().agent_id != self.agent_id || !state.automation_admission_ready()? {
            return Err(AgentdError::GenerationFenced(
                "automation effect requires its current ready Agentd owner".to_string(),
            ));
        }
        Ok(())
    }

    async fn execute_at_boundary(
        &self,
        input: EffectHostInput<'_>,
        before_dispatch: &(dyn Fn() -> Result<(), AgentdError> + Sync),
    ) -> Result<TaskFlowStepReceipt, AgentdError> {
        self.execute_at_boundary_with_profile(input, before_dispatch, self.uses_original_recovery())
            .await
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
        self.execute_at_boundary_with_profile(
            EffectHostInput {
                store,
                intent,
                wire_payload,
                signed_grant,
                command_id,
                now_ms,
            },
            &|| self.refresh_revocations(),
            false,
        )
        .await
    }

    async fn execute_at_boundary_with_profile(
        &self,
        input: EffectHostInput<'_>,
        before_dispatch: &(dyn Fn() -> Result<(), AgentdError> + Sync),
        exact_recovery: bool,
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
                "automation effect store is owned by a different Agent".into(),
            ));
        }
        self.validate_intent(intent, wire_payload)?;
        before_dispatch()?;
        if !matches!(&self.adapter, EffectProvider::Hcsn(_)) {
            self.refresh_revocations()?;
        }
        if let Some(receipt) = store
            .read_authorized_taskflow_effect_receipt(intent, command_id)
            .await
            .map_err(|error| {
                AgentdError::Protocol(format!("read terminal effect receipt: {error}"))
            })?
        {
            return Ok(receipt);
        }
        if matches!(&self.adapter, EffectProvider::Hcsn(_)) {
            self.refresh_revocations()?;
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
        let adapter = match &self.adapter {
            EffectProvider::Adapter(adapter) => adapter.clone(),
            EffectProvider::Hcsn(provider) => {
                let mut driver = provider.driver(&intent.operation_id)?;
                #[cfg(target_os = "linux")]
                if let Some(gate) = &self.pq_gate {
                    let lease = gate
                        .authenticate(&self.authority, &self.revocations_file, signed_grant)
                        .map_err(|error| AgentdError::GenerationFenced(error.to_string()))?;
                    driver = provider.driver_with_lease(
                        &intent.operation_id,
                        lease,
                        Arc::clone(gate),
                        self.authority.clone(),
                        self.revocations_file.clone(),
                        signed_grant.clone(),
                    )?;
                }
                return store
                    .execute_authorized_taskflow_effect(
                        &self.authority,
                        &mut driver,
                        AuthorizedEffectExecutionRequest {
                            intent,
                            wire_payload,
                            fence: &fence,
                            command_id,
                            now_ms,
                        },
                        signed_grant,
                        &binding,
                    )
                    .await
                    .map_err(|error| {
                        AgentdError::Protocol(format!(
                            "automation HCSN authorized effect dispatch: {error}"
                        ))
                    });
            }
        };
        #[cfg(all(test, unix))]
        if self.retain_predispatch_fixture {
            crate::automation_predispatch_export::observe(store, intent, &fence, now_ms).await;
        }
        #[cfg(target_os = "linux")]
        let pq_lease = self
            .pq
            .as_ref()
            .map(|runtime| {
                runtime.authenticate_grant(&self.authority, &self.revocations_file, signed_grant)
            })
            .transpose()?;
        let mut driver = AgentdAuthorizedEffectDriver {
            #[cfg(target_os = "linux")]
            pq_lease,
            adapter: adapter.clone(),
            provider_scope: self.provider_scope.clone(),
            destination_id: self.destination_id.clone(),
            before_dispatch,
        };
        let request = AuthorizedEffectExecutionRequest {
            intent,
            wire_payload,
            fence: &fence,
            command_id,
            now_ms,
        };
        if exact_recovery {
            return store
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
                });
        }
        let result = match &adapter {
            AgentdProviderEffectAdapter::Http(_) => {
                store
                    .execute_authorized_taskflow_effect_retaining_wire(
                        &self.authority,
                        &mut driver,
                        request,
                        signed_grant,
                        &binding,
                    )
                    .await
            }
            AgentdProviderEffectAdapter::Pon(_) => {
                store
                    .execute_authorized_taskflow_effect_retaining_wire(
                        &self.authority,
                        &mut driver,
                        request,
                        signed_grant,
                        &binding,
                    )
                    .await
            }
        };
        result.map_err(|error| {
            AgentdError::Protocol(format!("automation authorized effect dispatch: {error}"))
        })
    }

    pub(crate) async fn reconcile(
        &self,
        store: &AutomationStore,
        run_id: &str,
        step_id: &str,
        attempt: u32,
        now_ms: u64,
    ) -> Result<AgentdAutomationEffectReconcileOutcome, AgentdError> {
        #[cfg(not(test))]
        if self.uses_original_recovery() {
            return Err(AgentdError::Invalid(
                "ordinary PQ reconciliation requires its live Agentd owner".into(),
            ));
        }
        self.reconcile_at_boundary(store, run_id, step_id, attempt, now_ms, &|| Ok(()))
            .await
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
        let boundary = || {
            self.require_live_state(state)?;
            self.refresh_revocations()?;
            self.require_live_state(state)
        };
        self.reconcile_at_boundary(store, run_id, step_id, attempt, now_ms, &boundary)
            .await
    }

    async fn reconcile_at_boundary(
        &self,
        store: &AutomationStore,
        run_id: &str,
        step_id: &str,
        attempt: u32,
        now_ms: u64,
        before_contact: &(dyn Fn() -> Result<(), AgentdError> + Sync),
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
        if pending.exact_recovery {
            return self
                .reconcile_original_at_boundary(store, &pending, now_ms, before_contact)
                .await;
        }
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
        let retained_wire = match &self.adapter {
            EffectProvider::Adapter(AgentdProviderEffectAdapter::Http(_))
            | EffectProvider::Hcsn(_) => None,
            EffectProvider::Adapter(AgentdProviderEffectAdapter::Pon(_)) => store
                .authorized_taskflow_effect_wire_payload(&pending)
                .await
                .map_err(|error| {
                    AgentdError::Protocol(format!("read exact effect recovery payload: {error}"))
                })?,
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
                    if receipt.final_outcome.is_some()
                        || receipt.observation != Some(TaskFlowStepObservation::Indeterminate) =>
                {
                    let chain = self
                        .observe_chain_with_wire_at_boundary(
                            &pending,
                            retained_wire.as_deref(),
                            before_contact,
                        )
                        .await;
                    return Ok(AgentdAutomationEffectReconcileOutcome::observed(
                        receipt, chain,
                    ));
                }
                AuthorizedEffectRecoveryResult::ProvenAbsent => {
                    return Ok(AgentdAutomationEffectReconcileOutcome::ProvenAbsent);
                }
                AuthorizedEffectRecoveryResult::Observed(_) => {}
            }
        }
        let adapter = match &self.adapter {
            EffectProvider::Adapter(adapter) => adapter,
            EffectProvider::Hcsn(provider) => {
                before_contact()?;
                #[cfg(target_os = "linux")]
                let trust = self
                    .pq_gate
                    .clone()
                    .map(|gate| (gate, self.authority.clone(), self.revocations_file.clone()));
                let lookup = provider.lookup(&pending, move || {
                    #[cfg(target_os = "linux")]
                    if let Some((gate, authority, path)) = &trust {
                        gate.refresh(authority, path).map_err(|_| {
                            codex_hepta_automation::HcsnSupervisorError::BeforeContact
                        })?;
                    }
                    Ok(())
                });
                let receipt = match lookup {
                    codex_hepta_automation::AuthorizedProviderEffectLookup::Observed(receipt) => {
                        receipt
                    }
                    codex_hepta_automation::AuthorizedProviderEffectLookup::Unresolved => {
                        return Ok(AgentdAutomationEffectReconcileOutcome::Indeterminate);
                    }
                    codex_hepta_automation::AuthorizedProviderEffectLookup::ProvenAbsent {
                        ..
                    } => {
                        return Err(AgentdError::Protocol(
                            "HCSN lookup cannot prove absence".to_string(),
                        ));
                    }
                };
                return match store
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
                        Ok(AgentdAutomationEffectReconcileOutcome::Observed(receipt))
                    }
                    AuthorizedEffectRecoveryResult::ProvenAbsent => Err(AgentdError::Protocol(
                        "status lookup cannot manufacture provider absence".to_string(),
                    )),
                };
            }
        };
        let provider_intent = self.provider_intent(&pending)?;
        let observation = adapter
            .lookup_for_reconciliation_at_contact(
                &provider_intent,
                retained_wire.as_deref(),
                before_contact,
            )
            .await?;
        before_contact()?;
        match observation {
            ProviderEffectLookup::Ack(ack) => {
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
                                &pending,
                                retained_wire.as_deref(),
                                before_contact,
                            )
                            .await;
                        Ok(AgentdAutomationEffectReconcileOutcome::observed(
                            receipt, chain,
                        ))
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

    fn refresh_revocations(&self) -> Result<(), AgentdError> {
        // A numeric (epoch, revision) cache cannot detect same-head content
        // drift or a head advanced through another clone of the authority.
        // Keep only refresh serialization here, never a second trust frontier.
        let _refresh = self.revocation_refresh.lock().map_err(|_| {
            AgentdError::Protocol(
                "automation effect revocation refresh lock is poisoned".to_string(),
            )
        })?;
        #[cfg(target_os = "linux")]
        if let Some(gate) = &self.pq_gate {
            return gate
                .refresh(&self.authority, &self.revocations_file)
                .map_err(|error| AgentdError::GenerationFenced(error.to_string()));
        }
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
        if matches!(
            &self.adapter,
            EffectProvider::Adapter(AgentdProviderEffectAdapter::Http(_))
        ) && crate::automation_effect_payload::requires_action_skill_host(wire_payload)
        {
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
        #[cfg(target_os = "linux")]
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

struct AgentdAuthorizedEffectDriver<'a> {
    #[cfg(target_os = "linux")]
    pq_lease: Option<crate::pq_final_use::PqDispatchLease>,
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
        let legacy = self.provider_effect_key(request.intent)?;
        let exact = if request.exact_recovery {
            Some(self.recovery_key(request.owner_agent_id, request.intent)?)
        } else {
            None
        };
        let key = request
            .provider_effect_key
            .filter(|key| {
                Some(*key) == legacy.as_ref()
                    || exact.as_ref().is_some_and(|expected| *key == expected)
            })
            .cloned()
            .ok_or(AuthorizedEffectDriverError::BeforeProviderContact)?;
        #[cfg(target_os = "linux")]
        let admitted = self
            .pq_lease
            .clone()
            .map(|lease| lease.check_claim_head(request.claimed_revocation_head_sha256()))
            .transpose()
            .map_err(|_| AuthorizedEffectDriverError::BeforeProviderContact)?;
        let provider_intent = ProviderEffectIntent::new(key, request.intent.payload_digest.clone());
        let adapter = self.adapter.clone();
        let wire_payload = request.wire_payload.to_vec();
        let before_dispatch = self.before_dispatch;
        let exact_recovery = request.exact_recovery;
        let receipt_intent = provider_intent.clone();
        thread::scope(|scope| {
            let spawn = thread::Builder::new()
                .name("hepta-automation-provider-effect".to_string())
                .spawn_scoped(scope, move || {
                    let runtime = match tokio::runtime::Builder::new_current_thread()
                        .enable_all()
                        .build()
                    {
                        Ok(runtime) => runtime,
                        Err(_) => return ProviderThreadOutcome::BeforeContact,
                    };
                    match runtime.block_on(adapter.dispatch_with_payload_at_contact(
                        &provider_intent,
                        &wire_payload,
                        || {
                            #[cfg(target_os = "linux")]
                            if let Some(lease) = &admitted {
                                lease.check().map_err(|error| {
                                    AgentdError::GenerationFenced(error.to_string())
                                })?;
                            }
                            before_dispatch()
                        },
                    )) {
                        Ok(dispatch) => ProviderThreadOutcome::Dispatch(dispatch),
                        Err(_) => ProviderThreadOutcome::BeforeContact,
                    }
                })
                .map_err(|_| AuthorizedEffectDriverError::BeforeProviderContact)?;
            match spawn.join() {
                Ok(ProviderThreadOutcome::BeforeContact) => {
                    Err(AuthorizedEffectDriverError::BeforeProviderContact)
                }
                Ok(ProviderThreadOutcome::Dispatch(ProviderEffectDispatch::NotDispatched {
                    ..
                })) => Err(AuthorizedEffectDriverError::BeforeProviderContact),
                Ok(ProviderThreadOutcome::Dispatch(dispatch)) => Ok(if exact_recovery {
                    receipt_from_original_dispatch(&receipt_intent, &dispatch)
                } else {
                    receipt_from_dispatch(&dispatch)
                }),
                Err(_) => Ok(AuthorizedEffectProviderReceipt {
                    provider_ack: None,
                    outcome: AuthorizedEffectOutcome::Indeterminate,
                    receipt_digest: Sha256Digest::for_bytes(
                        b"hepta.agentd.provider-effect.worker-panic.v1",
                    ),
                }),
            }
        })
    }
}

enum ProviderThreadOutcome {
    BeforeContact,
    Dispatch(ProviderEffectDispatch),
}

fn receipt_from_original_dispatch(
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

fn receipt_from_dispatch(dispatch: &ProviderEffectDispatch) -> AuthorizedEffectProviderReceipt {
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

#[cfg(all(test, unix))]
fn read_host_file(path: &Path) -> Result<AutomationEffectHostFile, AgentdError> {
    read_host_file_for_entry(path, EffectHostEntry::ClassicalQualification)
}

fn read_host_file_for_entry(
    path: &Path,
    entry: EffectHostEntry,
) -> Result<AutomationEffectHostFile, AgentdError> {
    let bytes = read_protected_file(
        path,
        MAX_HCSN_HOST_FILE_BYTES,
        "automation effect host file",
    )?;
    let value: serde_json::Value = serde_json::from_slice(&bytes)?;
    let schema = value
        .get("schema_version")
        .and_then(serde_json::Value::as_u64);
    if schema == Some(4) {
        // Pass the same bounded snapshot to the strict typed decoder so it
        // still rejects duplicate fields, including schema and provider keys.
        #[cfg(target_os = "linux")]
        {
            return Ok(AutomationEffectHostFile::OrdinaryPq(bytes));
        }
        #[cfg(not(target_os = "linux"))]
        {
            return Err(AgentdError::Invalid(
                "ordinary PQ automation effect hosts require Linux".into(),
            ));
        }
    }
    if value.get("provider").is_some() {
        if value.get("provider_kind").is_some()
            || value.get("provider").and_then(serde_json::Value::as_str) != Some("hcsn_process_v1")
        {
            return Err(AgentdError::Invalid(
                "ambiguous or unsupported effect provider".to_string(),
            ));
        }
        #[cfg(target_os = "linux")]
        if crate::protected_file::read(path, MAX_HCSN_HOST_FILE_BYTES)? != bytes {
            return Err(AgentdError::Invalid(
                "HCSN host file changed during private observation".to_string(),
            ));
        }
        return match schema {
            Some(2) => Ok(AutomationEffectHostFile::Hcsn(serde_json::from_slice(
                &bytes,
            )?)),
            #[cfg(target_os = "linux")]
            Some(3) => Ok(AutomationEffectHostFile::HcsnPq(serde_json::from_slice(
                &bytes,
            )?)),
            _ => Err(AgentdError::Invalid(
                "unsupported HCSN host schema".to_string(),
            )),
        };
    }
    if entry == EffectHostEntry::OrdinaryPq {
        return Err(AgentdError::Invalid(
            "ordinary automation effects require explicit PQ host schema 4".into(),
        ));
    }
    // Signed PQ/HCSN files never enlarge the legacy HTTP or PoN bound.
    if bytes.len() as u64 > MAX_AUTOMATION_EFFECT_HOST_FILE_BYTES {
        return Err(AgentdError::Invalid(
            "automation effect host file is empty or too large".to_string(),
        ));
    }
    match schema {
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
    for (index, pair) in value.as_bytes().as_chunks::<2>().0.iter().enumerate() {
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
#[allow(
    clippy::expect_used,
    reason = "test assertions and fixture setup must fail the test immediately"
)]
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
            .execute(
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
            .execute(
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
                    AuthorizedEffectExecutionRequest {
                        intent: &absent,
                        wire_payload: WIRE,
                        fence: &fence,
                        command_id: "settled-absent-dispatch",
                        now_ms: now_ms + 25,
                    },
                    &absent_grant,
                    &binding,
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
