//! Qualification-only host/admission/tokenizer facts around real SQLite,
//! Objective and Bellman owners. This fixture is not a production producer.

use std::collections::BTreeMap;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::OnceLock;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use codex_api::EncodedRequestBodyObserver;
use codex_extension_api::EphemeralModelInputContext;
use codex_extension_api::EphemeralModelInputFinalUseBinding;
use codex_extension_api::EphemeralModelInputFinalUseGuard;
use codex_extension_api::EphemeralModelInputProposal;
use codex_extension_api::ExtensionData;
use codex_extension_api::HostedModelConfigurationOwnerV1;
use codex_extension_api::HostedModelConfigurationV1;
use codex_extension_api::HostedModelRequestEncodingV1;
use codex_extension_api::ModelProviderRequestKind;
use codex_extension_api::ModelProviderSha256Digest;
use codex_extension_api::ModelProviderTransport;
use codex_hepta_context_compiler::ContextAdmissionBindingV2;
use codex_hepta_context_compiler::ContextAdmissionRecordV2;
use codex_hepta_context_compiler::ContextAdmissionSnapshotV2;
use codex_hepta_context_compiler::ContextAdmissionVerifierV2;
use codex_hepta_context_compiler::ContextCompilationRequestV2;
use codex_hepta_context_compiler::ContextCompilerV2Error;
use codex_hepta_context_compiler::ContextModelProfileV2;
use codex_hepta_context_compiler::ContextRoleV2;
use codex_hepta_context_compiler::ExactProviderRequestTokenizerV2;
use codex_hepta_context_compiler::ExactTokenizerIdentityV2;
use codex_hepta_context_compiler::ExactTokenizerV2;
use codex_hepta_context_compiler::MandatoryContextGroupV2;
use codex_hepta_context_compiler::ProviderRequestProofErrorV2;
use codex_hepta_context_compiler::VerifiedAdmissionSnapshotV2;
use codex_hepta_context_compiler::canonical_context_text_serializer_digest_v3;
use codex_hepta_context_compiler::canonical_context_text_template_digest_v3;
use codex_hepta_context_compiler::verify_admission_snapshot_v2;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_protocol::models::ContentItem;
use codex_protocol::models::ResponseItem;
use pretty_assertions::assert_eq;
use serde_json::Value;

use crate::AgentdError;
use crate::AgentdMemoryContextAdmissionV1;
use crate::AgentdMemoryPhysicalAdaptersV1;
use crate::AgentdMemoryPhysicalMaterialsV1;
use crate::AgentdMemoryPhysicalScopeV1;
use crate::AgentdMemoryRankPredictionsV1;
use crate::AgentdOwnedMemoryCandidatesV1;

use super::*;

#[derive(Default)]
struct AdmissionState {
    records: Vec<ContextAdmissionRecordV2>,
    snapshots: Vec<ContextAdmissionSnapshotV2>,
    successors: BTreeMap<String, ContextAdmissionSnapshotV2>,
}

pub(super) struct Adapters {
    state: Mutex<AdmissionState>,
    pub(super) revoked: AtomicBool,
    pub(super) context_tokenizer_digest: Digest32,
    pub(super) after_provider_tokenization: Mutex<Option<Box<dyn FnOnce() + Send>>>,
    pub(super) after_successor_read: Mutex<Option<Box<dyn FnMut() + Send>>>,
    pub(super) after_record_verification: Mutex<Option<Box<dyn FnMut() + Send>>>,
    identity: ExactTokenizerIdentityV2,
    pub(super) canonical_prompt: OnceLock<(ContextModelProfileV2, Digest32)>,
    pub(super) wrong_canonical_profile: AtomicBool,
    pub(super) final_request_bytes: AtomicUsize,
}

impl Adapters {
    pub(super) fn new() -> Self {
        Self::for_provider("qualification-provider", "qualification-model")
    }

    /// Qualification tokenizer identity explicitly names the real host selector;
    /// its byte-count algorithm still is not a production provider tokenizer.
    pub(super) fn for_provider(provider: &str, model: &str) -> Self {
        let identity = ExactTokenizerIdentityV2::new(
            provider,
            model,
            "qualification.utf8-byte-count.v1",
            digest("qualification.tokenizer-program"),
            digest("qualification.vocabulary"),
            digest("qualification.normalization"),
        )
        .expect("explicit fixture tokenizer identity");
        Self {
            state: Mutex::new(AdmissionState::default()),
            revoked: AtomicBool::new(false),
            context_tokenizer_digest: identity.identity_digest(),
            after_provider_tokenization: Mutex::new(None),
            after_successor_read: Mutex::new(None),
            after_record_verification: Mutex::new(None),
            identity,
            canonical_prompt: OnceLock::new(),
            wrong_canonical_profile: AtomicBool::new(false),
            final_request_bytes: AtomicUsize::new(0),
        }
    }

    pub(super) fn qualification_profile(&self) -> ContextModelProfileV2 {
        ContextModelProfileV2 {
            model_digest: digest("qualification.explicit-model-profile"),
            provider_id_digest: Digest32::of_bytes(self.identity.provider_id().as_bytes()),
            provider_model_digest: Digest32::of_bytes(self.identity.model().as_bytes()),
            tokenizer_digest: self.tokenizer_digest(),
            serializer_digest: canonical_context_text_serializer_digest_v3(),
            template_digest: canonical_context_text_template_digest_v3(),
            tool_schema_digest: digest("qualification.explicit-empty-tools"),
            maximum_context_tokens: 65_536,
        }
    }
}

impl ContextAdmissionVerifierV2 for Adapters {
    fn verifier_digest(&self) -> Digest32 {
        digest("qualification.physical-admission-authority")
    }
    fn verify_record(&self, record: &ContextAdmissionRecordV2) -> bool {
        let current = !self.revoked.load(Ordering::SeqCst)
            && self
                .state
                .lock()
                .expect("fixture authority")
                .records
                .contains(record);
        if let Some(callback) = self
            .after_record_verification
            .lock()
            .expect("record boundary")
            .as_mut()
        {
            callback();
        }
        current
    }
    fn verify_snapshot(&self, snapshot: &ContextAdmissionSnapshotV2) -> bool {
        !self.revoked.load(Ordering::SeqCst)
            && self
                .state
                .lock()
                .expect("fixture authority")
                .snapshots
                .contains(snapshot)
    }
}

impl ExactTokenizerV2 for Adapters {
    fn tokenizer_digest(&self) -> Digest32 {
        self.context_tokenizer_digest
    }
    fn count_tokens(&self, bytes: &[u8]) -> Result<u64, ContextCompilerV2Error> {
        std::str::from_utf8(bytes).map_err(|_| {
            ContextCompilerV2Error::TokenizerMismatch("qualification requires UTF-8".to_owned())
        })?;
        u64::try_from(bytes.len()).map_err(|_| ContextCompilerV2Error::Arithmetic)
    }
}

impl ExactProviderRequestTokenizerV2 for Adapters {
    fn identity(&self) -> Result<ExactTokenizerIdentityV2, ProviderRequestProofErrorV2> {
        Ok(self.identity.clone())
    }
    fn count_final_request_tokens(&self, bytes: &[u8]) -> Result<u64, ProviderRequestProofErrorV2> {
        let _: Value = serde_json::from_slice(bytes)
            .map_err(|_| ProviderRequestProofErrorV2::FinalRequestMismatch)?;
        let count =
            u64::try_from(bytes.len()).map_err(|_| ProviderRequestProofErrorV2::Arithmetic)?;
        self.final_request_bytes
            .store(bytes.len(), Ordering::SeqCst);
        if let Some(callback) = self
            .after_provider_tokenization
            .lock()
            .expect("tokenization boundary")
            .take()
        {
            callback();
        }
        Ok(count)
    }
}

impl AgentdMemoryPhysicalAdaptersV1 for Adapters {
    fn compilation_materials(
        &self,
        memory: &AgentdOwnedMemoryCandidatesV1,
        predictions: &AgentdMemoryRankPredictionsV1,
        input: &EphemeralModelInputContext<'_>,
    ) -> Result<AgentdMemoryPhysicalMaterialsV1, AgentdError> {
        assert_eq!(predictions.original_observation(), memory.observation());
        let observation = memory.observation();
        let now = now_ms().expect("actual fixture clock");
        let scope = digest("qualification.physical-scope");
        let domain = digest("qualification.physical-domain");
        let generation = digest("qualification.physical-generation");
        let records: Vec<_> = observation
            .candidates
            .iter()
            .enumerate()
            .map(|(index, item)| {
                ContextAdmissionRecordV2::new(
                    id(&format!("admission-{}-{index}", input.attempt_id)),
                    ContextAdmissionBindingV2 {
                        item_id: id(&item.memory_id),
                        role: ContextRoleV2::UntrustedEvidence,
                        content_digest: Digest32::of_bytes(item.content.as_bytes()),
                        source_digest: observation
                            .candidate_receipt_digest
                            .parse()
                            .expect("actual receipt"),
                        generation_vector_digest: generation,
                        scope_digest: scope,
                        authority_domain_digest: domain,
                        contains_secret: false,
                    },
                    now - 1,
                    (now + 5000).min(observation.input.deadline_unix_ms),
                )
                .expect("explicit fixture admission")
            })
            .collect();
        let raw = ContextAdmissionSnapshotV2::new(
            id(&format!("snapshot-{}", input.attempt_id)),
            scope,
            domain,
            now,
            /*revocation_epoch*/ 1,
            Vec::new(),
            /*revocation_set_complete*/ true,
            /*predecessor_snapshot_digest*/ None,
        )
        .expect("explicit fixture snapshot");
        {
            let mut state = self.state.lock().expect("fixture authority");
            state.records.extend(records.iter().cloned());
            state.snapshots.push(raw.clone());
        }
        let snapshot = verify_admission_snapshot_v2(raw, self)
            .map_err(|error| AgentdError::Invalid(error.to_string()))?;
        let mut request = ContextCompilationRequestV2 {
            compilation_id: id(&format!("context-{}", input.attempt_id)),
            objective_digest: observation
                .input
                .objective_digest
                .parse()
                .expect("actual Objective"),
            prompt_portfolio_digest: digest("qualification.independent-prompt-portfolio"),
            generation_vector_digest: generation,
            scope_digest: scope,
            authority_domain_digest: domain,
            admission_verifier_digest: self.verifier_digest(),
            model_profile: ContextModelProfileV2 {
                model_digest: digest("qualification.explicit-model-profile"),
                provider_id_digest: Digest32::of_bytes(input.provider_id.as_bytes()),
                provider_model_digest: Digest32::of_bytes(input.model.as_bytes()),
                tokenizer_digest: self.tokenizer_digest(),
                serializer_digest: canonical_context_text_serializer_digest_v3(),
                template_digest: canonical_context_text_template_digest_v3(),
                tool_schema_digest: digest("qualification.explicit-empty-tools"),
                maximum_context_tokens: 65_536,
            },
            token_budget: 16_384,
            truncation_policy_digest: digest("qualification.no-truncation"),
            candidates: Vec::new(),
            mandatory_groups: vec![MandatoryContextGroupV2 {
                group_id: id("qualification.all-memory-required"),
                item_ids: records
                    .iter()
                    .map(|record| record.item_id.clone())
                    .collect(),
                reason_digest: digest("qualification.required-memory-set"),
            }],
        };
        if let Some((profile, portfolio)) = self.canonical_prompt.get() {
            request.model_profile = profile.clone();
            request.prompt_portfolio_digest = *portfolio;
            if self.wrong_canonical_profile.load(Ordering::SeqCst) {
                request.model_profile.model_digest =
                    digest("qualification.changed-after-canonical-profile");
            }
        }
        Ok(AgentdMemoryPhysicalMaterialsV1 {
            request,
            // Canonical host fixtures account for the complete encoded request.
            maximum_final_request_tokens: self
                .canonical_prompt
                .get()
                .map_or(16_384, |(profile, _)| profile.maximum_context_tokens),
            snapshot,
            provider_tokenizer_identity: self.identity.clone(),
            // These are explicit fixture values, independent of the raw targets.
            admissions: records
                .into_iter()
                .map(|admission| AgentdMemoryContextAdmissionV1 {
                    admission,
                    expected_value: FixedQ32::ONE,
                })
                .collect(),
        })
    }

    fn current_admission_successor(
        &self,
        predecessor: &VerifiedAdmissionSnapshotV2,
    ) -> Result<ContextAdmissionSnapshotV2, AgentdError> {
        if self.revoked.load(Ordering::SeqCst) {
            return Err(AgentdError::Invalid(
                "fixture authority withdrawn".to_owned(),
            ));
        }
        let mut state = self.state.lock().expect("fixture authority");
        let key = predecessor.snapshot_digest().to_string();
        let raw = if let Some(snapshot) = state.successors.get(&key) {
            snapshot.clone()
        } else {
            let raw = ContextAdmissionSnapshotV2::new(
                id(&format!("successor-{key}")),
                predecessor.scope_digest(),
                predecessor.authority_domain_digest(),
                now_ms().expect("actual fixture clock"),
                /*revocation_epoch*/ 2,
                Vec::new(),
                /*revocation_set_complete*/ true,
                Some(predecessor.snapshot_digest()),
            )
            .expect("explicit fixture successor");
            state.snapshots.push(raw.clone());
            state.successors.insert(key, raw.clone());
            raw
        };
        drop(state);
        if let Some(callback) = self
            .after_successor_read
            .lock()
            .expect("successor boundary")
            .as_mut()
        {
            callback();
        }
        Ok(raw)
    }
}

pub(super) struct Host {
    pub(super) owner: HostedModelConfigurationOwnerV1,
    pub(super) selected: HostedModelConfigurationV1,
    session: ExtensionData,
    thread: ExtensionData,
    turn: ExtensionData,
    cwd: PathBuf,
    base: ModelProviderSha256Digest,
}

impl Host {
    pub(super) fn new() -> Self {
        let owner = HostedModelConfigurationOwnerV1::default();
        let selected = HostedModelConfigurationV1 {
            provider_id: "qualification-provider".to_owned(),
            model: "qualification-model".to_owned(),
            purpose: Some(ModelProviderRequestKind::Turn),
            encoding: HostedModelRequestEncodingV1::ResponsesJson,
            model_info_sha256: sha("qualification.catalog"),
            instructions_sha256: sha("qualification.instructions"),
            tools_sha256: sha("qualification.tools"),
            request_settings_sha256: sha("qualification.settings"),
        };
        let turn = ExtensionData::new("physical-turn");
        turn.insert(
            owner
                .observe(selected.clone())
                .expect("real fixture host owner"),
        );
        Self {
            owner,
            selected,
            session: ExtensionData::new("physical-session"),
            thread: ExtensionData::new("physical-thread"),
            turn,
            cwd: if cfg!(windows) {
                PathBuf::from(r"C:\workspace")
            } else {
                PathBuf::from("/workspace")
            },
            base: sha("qualification.actual-base-request"),
        }
    }

    pub(super) fn scope(&self) -> AgentdMemoryPhysicalScopeV1 {
        AgentdMemoryPhysicalScopeV1 {
            thread_id: "physical-thread".to_owned(),
            turn_id: "physical-turn".to_owned(),
            cwd: self.cwd.clone(),
        }
    }

    pub(super) fn input<'a>(&'a self, attempt: &'a str) -> EphemeralModelInputContext<'a> {
        EphemeralModelInputContext {
            schema_version: 1,
            session_store: &self.session,
            thread_store: &self.thread,
            turn_store: &self.turn,
            attempt_id: attempt,
            base_logical_request_sha256: &self.base,
            thread_id: "physical-thread",
            turn_id: "physical-turn",
            cwd: &self.cwd,
            request_kind: ModelProviderRequestKind::Turn,
            provider_id: &self.selected.provider_id,
            model: &self.selected.model,
            transport: ModelProviderTransport::Http,
            generate: true,
            model_context_window: Some(65_536),
            max_content_bytes: 999,
            max_content_tokens: 999,
        }
    }
}

pub(super) struct Prepared {
    pub(super) body: Vec<u8>,
    pub(super) binding: EphemeralModelInputFinalUseBinding,
    pub(super) guard: Box<dyn EphemeralModelInputFinalUseGuard>,
    pub(super) observer: Arc<dyn EncodedRequestBodyObserver>,
}

pub(super) fn prepared(proposal: EphemeralModelInputProposal, instructions: &str) -> Prepared {
    let attempt = proposal.attempt_id().to_owned();
    let thread = proposal.thread_id().to_owned();
    let turn = proposal.turn_id().to_owned();
    let (content, guard, observer) = proposal.into_attempt_parts();
    let escaped = serde_json::to_string(&content)
        .expect("JSON string")
        .replace('&', "\\u0026")
        .replace('<', "\\u003c")
        .replace('>', "\\u003e");
    let text = format!(
        "<hepta_memory_reference schema=\"1\">\n{{\"trust\":\"quoted_untrusted_reference\",\"summary\":{escaped}}}\n</hepta_memory_reference>"
    );
    let item = serde_json::to_value(ResponseItem::Message {
        id: None,
        role: "user".to_owned(),
        content: vec![ContentItem::InputText { text }],
        phase: None,
        internal_chat_message_metadata_passthrough: None,
    })
    .expect("real protocol user item");
    let input_digest = ModelProviderSha256Digest::parse(
        Digest32::of_bytes(
            &serde_json::to_vec(&canonical(Value::Array(vec![item.clone()])))
                .expect("canonical item"),
        )
        .to_string(),
    )
    .expect("digest");
    let body = serde_json::to_vec(&serde_json::json!({"model":"qualification-model", "store":false, "input":[item], "instructions":instructions})).expect("actual encoded fixture body");
    Prepared {
        body,
        binding: EphemeralModelInputFinalUseBinding {
            attempt_id: attempt.clone(),
            request_binding_id: format!("request-{attempt}"),
            thread_id: thread,
            turn_id: turn,
            request_kind: ModelProviderRequestKind::Turn,
            provider_id: "qualification-provider".to_owned(),
            provider_config_sha256: sha("qualification.provider-selector"),
            model: "qualification-model".to_owned(),
            transport: ModelProviderTransport::Http,
            logical_request_sha256: sha("qualification.final-logical-request"),
            wire_semantic_sha256: sha("qualification.final-wire-semantic"),
            ephemeral_input_sha256: Some(input_digest),
            ephemeral_input_witness_sha256: Some(sha("qualification.host-witness")),
            previous_response_id_sha256: None,
            generate: true,
        },
        guard: guard.expect("mandatory source guard"),
        observer: observer.expect("mandatory exact-byte observer"),
    }
}

fn canonical(value: Value) -> Value {
    match value {
        Value::Array(values) => Value::Array(values.into_iter().map(canonical).collect()),
        Value::Object(values) => {
            let mut entries: Vec<_> = values.into_iter().collect();
            entries.sort_by(|left, right| left.0.cmp(&right.0));
            Value::Object(
                entries
                    .into_iter()
                    .map(|(key, value)| (key, canonical(value)))
                    .collect(),
            )
        }
        scalar => scalar,
    }
}

pub(super) fn sha(value: &str) -> ModelProviderSha256Digest {
    ModelProviderSha256Digest::parse(digest(value).to_string()).expect("fixture digest")
}
