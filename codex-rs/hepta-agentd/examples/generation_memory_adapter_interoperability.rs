//! Qualification-only actual HF engine through the production Agentd adapter.
//! The asset is a private synthetic causal fixture. Content remains denied;
//! this executable does not qualify a Memory or production provider request.

use std::error::Error;
use std::io::Read;
use std::io::Write;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::time::Duration;
use std::time::Instant;

use codex_extension_api::EphemeralModelInputContext;
use codex_extension_api::ExtensionData;
use codex_extension_api::HostedModelConfigurationObservationV1;
use codex_extension_api::HostedModelConfigurationOwnerV1;
use codex_extension_api::HostedModelConfigurationV1;
use codex_extension_api::HostedModelRequestEncodingV1;
use codex_extension_api::ModelProviderPolicyError;
use codex_extension_api::ModelProviderRequestKind;
use codex_extension_api::ModelProviderSha256Digest;
use codex_extension_api::ModelProviderTransport;
use codex_hepta_agentd::AgentdError;
use codex_hepta_agentd::AgentdGenerationMemoryAdaptersV1;
use codex_hepta_agentd::AgentdGenerationMemoryMaterialOwnerV1;
use codex_hepta_agentd::AgentdMemoryPhysicalAdaptersV1;
use codex_hepta_agentd::AgentdMemoryPhysicalMaterialsV1;
use codex_hepta_agentd::AgentdMemoryRankPredictionsV1;
use codex_hepta_agentd::AgentdOwnedMemoryCandidatesV1;
use codex_hepta_context_compiler::ContextAdmissionRecordV2;
use codex_hepta_context_compiler::ContextAdmissionSnapshotV2;
use codex_hepta_context_compiler::ContextAdmissionVerifierV2;
use codex_hepta_context_compiler::ContextModelProfileV2;
use codex_hepta_context_compiler::ExactProviderRequestTokenizerV2;
use codex_hepta_context_compiler::ExactTokenizerIdentityV2;
use codex_hepta_context_compiler::ExactTokenizerV2;
use codex_hepta_context_compiler::GenerationTokenizerArtifactRuntimeV1;
use codex_hepta_context_compiler::GenerationTokenizerArtifactV1;
use codex_hepta_context_compiler::GenerationTokenizerSelectionV1;
use codex_hepta_context_compiler::VerifiedAdmissionSnapshotV2;
use codex_hepta_context_compiler::canonical_context_text_serializer_digest_v3;
use codex_hepta_context_compiler::canonical_context_text_template_digest_v3;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde_json::json;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct QualificationInput {
    python: PathBuf,
    python_sha256: String,
    producer: PathBuf,
    runtime_root: PathBuf,
    artifact_root: PathBuf,
    manifest: PathBuf,
    manifest_sha256: String,
    profile_sha256: String,
    attempt_id: String,
    mode: String,
    cases: Vec<Case>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Case {
    payload: String,
    expected_tokens: u64,
}

fn digest(value: &str) -> Result<Digest32, Box<dyn Error>> {
    if value.len() != 64
        || !value
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
    {
        return Err("invalid qualification digest".into());
    }
    let mut bytes = [0_u8; 32];
    for (index, byte) in bytes.iter_mut().enumerate() {
        *byte = u8::from_str_radix(&value[index * 2..index * 2 + 2], 16)?;
    }
    Ok(Digest32::from_array(bytes))
}

fn policy_error(error: ModelProviderPolicyError) -> AgentdError {
    AgentdError::Protocol(format!("{}: {}", error.reason_code(), error.detail()))
}

fn denied() -> AgentdError {
    AgentdError::Protocol(
        "qualification has no admitted Memory content, utility or snapshot".to_owned(),
    )
}

struct FixtureSelection {
    configuration: HostedModelConfigurationObservationV1,
    selection: GenerationTokenizerSelectionV1,
    profile: ContextModelProfileV2,
}

impl ContextAdmissionVerifierV2 for FixtureSelection {
    fn verifier_digest(&self) -> Digest32 {
        Digest32::of_bytes(b"qualification-denied-content-owner")
    }
    fn verify_record(&self, _: &ContextAdmissionRecordV2) -> bool {
        false
    }
    fn verify_snapshot(&self, _: &ContextAdmissionSnapshotV2) -> bool {
        false
    }
}

impl AgentdGenerationMemoryMaterialOwnerV1 for FixtureSelection {
    fn require_current_generation_selection(
        &self,
        configuration: &HostedModelConfigurationObservationV1,
        selection: &GenerationTokenizerSelectionV1,
        profile: &ContextModelProfileV2,
    ) -> Result<(), AgentdError> {
        self.configuration
            .require_same_observation(configuration)
            .map_err(policy_error)?;
        if selection.provider_id != self.selection.provider_id
            || selection.model != self.selection.model
            || selection.revision != self.selection.revision
            || selection.manifest_sha256 != self.selection.manifest_sha256
            || selection.counting_profile_sha256 != self.selection.counting_profile_sha256
            || profile != &self.profile
        {
            return Err(denied());
        }
        Ok(())
    }

    fn compilation_materials(
        &self,
        _: &AgentdOwnedMemoryCandidatesV1,
        _: &AgentdMemoryRankPredictionsV1,
        _: &EphemeralModelInputContext<'_>,
        _: &ExactTokenizerIdentityV2,
    ) -> Result<AgentdMemoryPhysicalMaterialsV1, AgentdError> {
        Err(denied())
    }

    fn current_admission_successor(
        &self,
        _: &VerifiedAdmissionSnapshotV2,
    ) -> Result<ContextAdmissionSnapshotV2, AgentdError> {
        Err(denied())
    }
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn Error>> {
    let mut arguments = std::env::args_os().skip(1);
    let path = PathBuf::from(
        arguments
            .next()
            .ok_or("explicit qualification input required")?,
    );
    if arguments.next().is_some() {
        return Err("one qualification input required".into());
    }
    let input: QualificationInput = serde_json::from_slice(&std::fs::read(path)?)?;
    if input.cases.is_empty()
        || input.cases.len() > 32
        || !matches!(input.mode.as_str(), "positive" | "mutation")
    {
        return Err("invalid qualification case inventory".into());
    }
    let selection = GenerationTokenizerSelectionV1 {
        provider_id: "qualification-real-engine".to_owned(),
        model: "synthetic-causal-bpe".to_owned(),
        revision: "1".repeat(40),
        manifest_sha256: digest(&input.manifest_sha256)?,
        counting_profile_sha256: digest(&input.profile_sha256)?,
    };
    let runtime = GenerationTokenizerArtifactRuntimeV1 {
        python: input.python,
        python_sha256: digest(&input.python_sha256)?,
        producer: input.producer,
        runtime_root: input.runtime_root,
        artifact_root: input.artifact_root,
        manifest: input.manifest,
    };
    // An independent, explicitly closed qualification observation supplies the
    // fixture's expected identity. It is not production model admission or a
    // restart of the physical attempt below, and starts no Memory read window.
    let reference = GenerationTokenizerArtifactV1::prepare_for_attempt_until(
        runtime.clone(),
        selection.clone(),
        StableId::new("qualification-profile-observation")?,
        Instant::now() + Duration::from_secs(30),
        &AtomicBool::new(false),
    )?;
    let identity = reference.identity()?;
    reference.close()?;
    let hash = |value: &[u8]| {
        ModelProviderSha256Digest::parse(Digest32::of_bytes(value).to_string())
            .map_err(policy_error)
    };
    let host = HostedModelConfigurationOwnerV1::default();
    let selected = HostedModelConfigurationV1 {
        provider_id: selection.provider_id.clone(),
        model: selection.model.clone(),
        purpose: Some(ModelProviderRequestKind::Turn),
        encoding: HostedModelRequestEncodingV1::ResponsesJson,
        model_info_sha256: hash(b"qualification-selector-only")?,
        instructions_sha256: hash(b"qualification-instructions")?,
        tools_sha256: hash(b"[]")?,
        request_settings_sha256: hash(b"qualification-settings")?,
    };
    let configuration = host.observe(selected.clone()).map_err(policy_error)?;
    let profile = ContextModelProfileV2 {
        model_digest: Digest32::of_bytes(b"qualification-not-model-weight-admission"),
        provider_id_digest: Digest32::of_bytes(selection.provider_id.as_bytes()),
        provider_model_digest: Digest32::of_bytes(selection.model.as_bytes()),
        tokenizer_digest: identity.identity_digest(),
        serializer_digest: canonical_context_text_serializer_digest_v3(),
        template_digest: canonical_context_text_template_digest_v3(),
        tool_schema_digest: Digest32::of_bytes(b"[]"),
        maximum_context_tokens: 16_384,
    };
    let materials = Arc::new(FixtureSelection {
        configuration: configuration.clone(),
        selection: selection.clone(),
        profile: profile.clone(),
    });
    let template = AgentdGenerationMemoryAdaptersV1::new(runtime, selection, profile, materials)?;
    assert_eq!(template.tokenizer_digest(), Digest32::ZERO);
    assert!(template.count_tokens(b"unprepared").is_err());
    let session = ExtensionData::new("qualification-session");
    let thread = ExtensionData::new("qualification-thread");
    let turn = ExtensionData::new("qualification-turn");
    turn.insert(configuration.clone());
    let base = hash(b"qualification-base-request")?;
    let cwd = std::env::current_dir()?;
    let request = EphemeralModelInputContext {
        schema_version: 1,
        session_store: &session,
        thread_store: &thread,
        turn_store: &turn,
        attempt_id: &input.attempt_id,
        base_logical_request_sha256: &base,
        thread_id: "qualification-thread",
        turn_id: "qualification-turn",
        cwd: &cwd,
        request_kind: ModelProviderRequestKind::Turn,
        provider_id: &selected.provider_id,
        model: &selected.model,
        transport: ModelProviderTransport::Http,
        generate: true,
        model_context_window: Some(16_384),
        max_content_bytes: 999,
        max_content_tokens: 999,
    };
    let started = Instant::now();
    let prepared = template
        .prepare_for_physical_attempt(
            &request,
            Instant::now() + Duration::from_secs(30),
            Arc::new(AtomicBool::new(false)),
        )
        .await
        .map_err(policy_error)?;
    let prepared_ns = started.elapsed().as_nanos();
    prepared.require_ready_for_physical_attempt(&input.attempt_id, &configuration)?;
    assert_eq!(prepared.tokenizer_digest(), identity.identity_digest());
    assert_eq!(prepared.identity()?, identity);
    assert!(
        prepared
            .require_ready_for_physical_attempt("another-attempt", &configuration)
            .is_err()
    );
    let other_host = HostedModelConfigurationOwnerV1::default();
    let other_configuration = other_host.observe(selected.clone()).map_err(policy_error)?;
    assert!(
        prepared
            .require_ready_for_physical_attempt(&input.attempt_id, &other_configuration)
            .is_err()
    );
    let same = Arc::clone(&prepared)
        .prepare_for_physical_attempt(
            &request,
            Instant::now() + Duration::from_secs(30),
            Arc::new(AtomicBool::new(false)),
        )
        .await
        .map_err(policy_error)?;
    assert!(Arc::ptr_eq(&prepared, &same));
    drop(same);
    if input.mode == "mutation" {
        println!(
            "{}",
            json!({"phase":"prepared", "qualified_production_model":false})
        );
        std::io::stdout().flush()?;
        let mut control = [0_u8; 1];
        std::io::stdin().read_exact(&mut control)?;
        if control != [b'1'] {
            return Err("unexpected qualification control".into());
        }
        assert!(
            prepared
                .require_ready_for_physical_attempt(&input.attempt_id, &configuration)
                .is_err()
        );
        assert!(
            prepared
                .count_tokens(b"after actual input mutation")
                .is_err()
        );
        prepared.close_prepared()?;
        println!(
            "{}",
            json!({"schema":"hepta.generation-memory-adapter-interoperation.v1",
            "passed_functional":true, "mutation_rejected":true, "checked_close":true,
            "actual_agentd_generation_adapter":true, "production_model_binding_qualified":false,
            "actual_memory_consumer_qualified":false})
        );
        return Ok(());
    }
    let burst_started = Instant::now();
    let mut cases = Vec::new();
    for case in &input.cases {
        let bytes = case.payload.as_bytes();
        let context = prepared.count_tokens(bytes)?;
        let provider = prepared.count_final_request_tokens(bytes)?;
        assert_eq!(context, case.expected_tokens);
        assert_eq!(provider, case.expected_tokens);
        cases.push(json!({"payload_sha256":Digest32::of_bytes(bytes).to_string(), "payload_bytes":bytes.len(),
            "context_tokens":context, "provider_tokens":provider}));
    }
    let burst = burst_started.elapsed();
    let mut changed = selected;
    changed.tools_sha256 = hash(b"changed actual tool configuration")?;
    host.observe(changed).map_err(policy_error)?;
    assert!(
        prepared
            .count_tokens(b"after actual configuration change")
            .is_err()
    );
    assert!(
        prepared
            .require_ready_for_physical_attempt(&input.attempt_id, &configuration)
            .is_err()
    );
    prepared.close_prepared()?;
    assert!(prepared.count_tokens(b"after explicit close").is_err());
    println!(
        "{}",
        json!({"schema":"hepta.generation-memory-adapter-interoperation.v1",
        "passed_functional":true, "checked_close":true, "actual_agentd_generation_adapter":true,
        "independent_profile_observation_checked_close":true, "same_prepared_instance_reused":true,
        "other_configuration_owner_rejected":true, "actual_configuration_change_rejected":true,
        "prepared_outside_memory_window_ns":prepared_ns, "both_trait_count_burst_ns":burst.as_nanos(),
        "both_trait_count_burst_within_one_second":burst < Duration::from_secs(1), "cases":cases,
        "production_model_binding_qualified":false, "actual_memory_consumer_qualified":false})
    );
    Ok(())
}
