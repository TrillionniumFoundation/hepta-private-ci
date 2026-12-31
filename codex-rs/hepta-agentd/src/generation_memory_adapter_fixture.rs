//! Test-only denied content sources and real model-configuration owners.
//! No fixture tokenizer, fake worker, content permission or utility is supplied.

use std::path::Path;
use std::path::PathBuf;
use std::sync::Mutex;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use codex_extension_api::ExtensionData;
use codex_extension_api::HostedModelConfigurationOwnerV1;
use codex_extension_api::HostedModelConfigurationV1;
use codex_extension_api::HostedModelRequestEncodingV1;
use codex_extension_api::ModelProviderRequestKind;
use codex_extension_api::ModelProviderSha256Digest;
use codex_extension_api::ModelProviderTransport;

use super::super::*;

pub(super) fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

pub(super) struct Materials {
    pub(super) selection_calls: AtomicUsize,
    pub(super) attempt_calls: AtomicUsize,
    pub(super) refuse_attempt: AtomicBool,
    pub(super) content_calls: AtomicUsize,
    pub(super) refuse_selection: AtomicBool,
    pub(super) changed_verifier: AtomicBool,
    pub(super) after_selection: Mutex<Option<Box<dyn FnOnce() + Send>>>,
}

impl Materials {
    pub(super) fn new() -> Arc<Self> {
        Arc::new(Self {
            selection_calls: AtomicUsize::new(0),
            attempt_calls: AtomicUsize::new(0),
            refuse_attempt: AtomicBool::new(false),
            content_calls: AtomicUsize::new(0),
            refuse_selection: AtomicBool::new(false),
            changed_verifier: AtomicBool::new(false),
            after_selection: Mutex::new(None),
        })
    }
}

impl ContextAdmissionVerifierV2 for Materials {
    fn verifier_digest(&self) -> Digest32 {
        if self.changed_verifier.load(Ordering::SeqCst) {
            digest("qualification.changed-material-owner")
        } else {
            digest("qualification.denied-content-owner")
        }
    }

    fn verify_record(&self, _record: &ContextAdmissionRecordV2) -> bool {
        self.content_calls.fetch_add(1, Ordering::SeqCst);
        false
    }

    fn verify_snapshot(&self, _snapshot: &ContextAdmissionSnapshotV2) -> bool {
        self.content_calls.fetch_add(1, Ordering::SeqCst);
        false
    }
}

impl AgentdGenerationMemoryMaterialOwnerV1 for Materials {
    fn for_physical_attempt(
        self: Arc<Self>,
        _attempt: &codex_hepta_types::StableId,
        _configuration: &HostedModelConfigurationObservationV1,
        _selection: &GenerationTokenizerSelectionV1,
        _profile: &ContextModelProfileV2,
    ) -> Result<Arc<Self>, AgentdError> {
        self.attempt_calls.fetch_add(1, Ordering::SeqCst);
        if self.refuse_attempt.load(Ordering::SeqCst) {
            return Err(invalid("qualification attempt factory refused"));
        }
        Ok(self)
    }

    fn require_current_generation_selection(
        &self,
        configuration: &HostedModelConfigurationObservationV1,
        selection: &GenerationTokenizerSelectionV1,
        profile: &ContextModelProfileV2,
    ) -> Result<(), AgentdError> {
        self.selection_calls.fetch_add(1, Ordering::SeqCst);
        if self.refuse_selection.load(Ordering::SeqCst)
            || configuration.configuration().provider_id != selection.provider_id
            || configuration.configuration().model != selection.model
            || profile.provider_id_digest != digest(&selection.provider_id)
            || profile.provider_model_digest != digest(&selection.model)
        {
            return Err(invalid("qualification selection refused"));
        }
        if let Some(callback) = self
            .after_selection
            .lock()
            .expect("fixture callback")
            .take()
        {
            callback();
        }
        Ok(())
    }

    fn compilation_materials(
        &self,
        _memory: &AgentdOwnedMemoryCandidatesV1,
        _predictions: &AgentdMemoryRankPredictionsV1,
        _request: &EphemeralModelInputContext<'_>,
        _identity: &ExactTokenizerIdentityV2,
    ) -> Result<AgentdMemoryPhysicalMaterialsV1, AgentdError> {
        self.content_calls.fetch_add(1, Ordering::SeqCst);
        Err(invalid("qualification has no admitted content or utility"))
    }

    fn current_admission_successor(
        &self,
        _predecessor: &VerifiedAdmissionSnapshotV2,
    ) -> Result<ContextAdmissionSnapshotV2, AgentdError> {
        self.content_calls.fetch_add(1, Ordering::SeqCst);
        Err(invalid("qualification has no admitted successor"))
    }
}

pub(super) fn parameters(
    root: &Path,
) -> (
    GenerationTokenizerArtifactRuntimeV1,
    GenerationTokenizerSelectionV1,
    ContextModelProfileV2,
) {
    (
        GenerationTokenizerArtifactRuntimeV1 {
            python: root.join("absent-python"),
            python_sha256: digest("qualification.absent-python"),
            producer: root.join("absent-producer.py"),
            runtime_root: root.join("absent-runtime"),
            artifact_root: root.join("absent-artifacts"),
            manifest: root.join("absent-manifest.json"),
        },
        GenerationTokenizerSelectionV1 {
            provider_id: "qualification-provider".to_owned(),
            model: "qualification-model".to_owned(),
            revision: "1".repeat(40),
            manifest_sha256: digest("qualification.unavailable-manifest"),
            counting_profile_sha256: digest("qualification.explicit-counting-profile"),
        },
        ContextModelProfileV2 {
            model_digest: digest("qualification.independent-model"),
            provider_id_digest: digest("qualification-provider"),
            provider_model_digest: digest("qualification-model"),
            tokenizer_digest: digest("qualification.unavailable-tokenizer"),
            serializer_digest: canonical_context_text_serializer_digest_v3(),
            template_digest: canonical_context_text_template_digest_v3(),
            tool_schema_digest: digest("qualification.tools"),
            maximum_context_tokens: 4096,
        },
    )
}

pub(super) fn adapter(
    root: &Path,
    materials: Arc<Materials>,
) -> Arc<AgentdGenerationMemoryAdaptersV1<Materials>> {
    let (runtime, selection, profile) = parameters(root);
    AgentdGenerationMemoryAdaptersV1::new(runtime, selection, profile, materials)
        .expect("explicit template shape")
}

pub(super) struct Host {
    pub(super) owner: Option<HostedModelConfigurationOwnerV1>,
    pub(super) selected: HostedModelConfigurationV1,
    session: ExtensionData,
    thread: ExtensionData,
    pub(super) turn: ExtensionData,
    cwd: PathBuf,
    base: ModelProviderSha256Digest,
}

impl Host {
    pub(super) fn new() -> Self {
        let owner = HostedModelConfigurationOwnerV1::default();
        let hash = |text: &str| {
            ModelProviderSha256Digest::parse(digest(text).to_string()).expect("fixture hash")
        };
        let selected = HostedModelConfigurationV1 {
            provider_id: "qualification-provider".to_owned(),
            model: "qualification-model".to_owned(),
            purpose: Some(ModelProviderRequestKind::Turn),
            encoding: HostedModelRequestEncodingV1::ResponsesJson,
            model_info_sha256: hash("qualification.catalog"),
            instructions_sha256: hash("qualification.instructions"),
            tools_sha256: hash("qualification.tools"),
            request_settings_sha256: hash("qualification.settings"),
        };
        let turn = ExtensionData::new("generation-turn");
        turn.insert(
            owner
                .observe(selected.clone())
                .expect("actual host configuration owner"),
        );
        Self {
            owner: Some(owner),
            selected,
            session: ExtensionData::new("generation-session"),
            thread: ExtensionData::new("generation-thread"),
            turn,
            cwd: std::env::temp_dir(),
            base: hash("qualification.base-request"),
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
            thread_id: "generation-thread",
            turn_id: "generation-turn",
            cwd: &self.cwd,
            request_kind: ModelProviderRequestKind::Turn,
            provider_id: &self.selected.provider_id,
            model: &self.selected.model,
            transport: ModelProviderTransport::Http,
            generate: true,
            model_context_window: Some(8192),
            max_content_bytes: 999,
            max_content_tokens: 999,
        }
    }
}
