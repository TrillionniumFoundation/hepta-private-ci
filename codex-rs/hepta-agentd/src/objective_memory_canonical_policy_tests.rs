//! Explicit test selections, not deployed calibration or tokenizer artifacts.
//! The real ModelClient/Prompt/Memory route is a separate qualification obligation.

use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_extension_api::HostedGenerationSelectionV1;
use codex_extension_api::HostedGenerationTokenizerIdentityV1;
use codex_extension_api::HostedModelConfigurationOwnerV1;
use codex_extension_api::HostedModelConfigurationV1;
use codex_extension_api::HostedModelRequestEncodingV1;
use codex_extension_api::ModelProviderRequestKind;
use codex_extension_api::ModelProviderSha256Digest;
use codex_hepta_context_compiler::ContextModelProfileV2;
use codex_hepta_context_compiler::ExactTokenizerIdentityV2;
use codex_hepta_context_compiler::GenerationTokenizerSelectionV1;
use codex_hepta_context_compiler::canonical_context_text_serializer_digest_v3;
use codex_hepta_context_compiler::canonical_context_text_template_digest_v3;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use super::identity;

struct SelectedGeneration {
    host: HostedGenerationSelectionV1,
    request: GenerationTokenizerSelectionV1,
    profile: ContextModelProfileV2,
    identity: ExactTokenizerIdentityV2,
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn host_digest(value: Digest32) -> ModelProviderSha256Digest {
    ModelProviderSha256Digest::parse(value.to_string()).unwrap()
}

fn selected() -> SelectedGeneration {
    let identity = ExactTokenizerIdentityV2::new(
        "explicit-test-provider".to_owned(),
        "explicit-test-model".to_owned(),
        "test-counting-v1".to_owned(),
        digest("binary"),
        digest("vocabulary"),
        digest("normalization"),
    )
    .unwrap();
    let profile = ContextModelProfileV2 {
        model_digest: digest("model"),
        provider_id_digest: digest("explicit-test-provider"),
        provider_model_digest: digest("explicit-test-model"),
        tokenizer_digest: identity.identity_digest(),
        serializer_digest: canonical_context_text_serializer_digest_v3(),
        template_digest: canonical_context_text_template_digest_v3(),
        tool_schema_digest: digest("tools"),
        maximum_context_tokens: 4096,
    };
    let request = GenerationTokenizerSelectionV1 {
        provider_id: "explicit-test-provider".to_owned(),
        model: "explicit-test-model".to_owned(),
        revision: "b".repeat(40),
        manifest_sha256: digest("manifest"),
        counting_profile_sha256: digest("counting-profile"),
    };
    let now = u64::try_from(
        SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_millis(),
    )
    .unwrap();
    let host = HostedGenerationSelectionV1 {
        provider_id: request.provider_id.clone(),
        model: request.model.clone(),
        purpose: ModelProviderRequestKind::Turn,
        encoding: HostedModelRequestEncodingV1::ResponsesJson,
        revision: request.revision.clone(),
        manifest_sha256: host_digest(request.manifest_sha256),
        counting_profile_sha256: host_digest(request.counting_profile_sha256),
        model_profile_sha256: host_digest(profile.digest()),
        tokenizer: HostedGenerationTokenizerIdentityV1 {
            provider_id: request.provider_id.clone(),
            model: request.model.clone(),
            tokenizer_version: "test-counting-v1".to_owned(),
            tokenizer_binary_sha256: host_digest(digest("binary")),
            vocabulary_sha256: host_digest(digest("vocabulary")),
            normalization_policy_sha256: host_digest(digest("normalization")),
            identity_sha256: host_digest(identity.identity_digest()),
        },
        expires_unix_ms: now.checked_add(60_000).unwrap(),
    };
    SelectedGeneration {
        host,
        request,
        profile,
        identity,
    }
}

#[test]
fn canonical_policy_uses_full_original_profile_and_selected_worker_identity() {
    let fixture = selected();
    let owner = HostedModelConfigurationOwnerV1::default();
    let original = owner.select_generation(fixture.host.clone()).unwrap();
    let actual = owner
        .observe(HostedModelConfigurationV1 {
            provider_id: fixture.request.provider_id.clone(),
            model: fixture.request.model.clone(),
            purpose: Some(ModelProviderRequestKind::Turn),
            encoding: HostedModelRequestEncodingV1::ResponsesJson,
            model_info_sha256: host_digest(digest("catalog")),
            instructions_sha256: host_digest(digest("instructions")),
            tools_sha256: host_digest(digest("tools")),
            request_settings_sha256: host_digest(digest("settings")),
        })
        .unwrap();
    let bound = original.bind_configuration(&actual).unwrap();
    assert_eq!(
        identity::selected_identity(original.selection(), &fixture.request, &fixture.profile)
            .unwrap(),
        fixture.identity,
    );
    bound.revalidate().unwrap();
    owner.retire_generation_selection().unwrap();
    // Matching metadata remains historical; the original capability alone
    // supplies currentness, and it now rejects those same bytes.
    assert!(
        identity::selected_identity(original.selection(), &fixture.request, &fixture.profile)
            .is_ok()
    );
    assert!(bound.revalidate().is_err());
}

#[test]
fn canonical_policy_rejects_each_changed_full_tokenizer_and_selection_field() {
    let fixture = selected();
    let mutations: [fn(&mut HostedGenerationSelectionV1); 12] = [
        |row| row.provider_id = "foreign".to_owned(),
        |row| row.model = "foreign".to_owned(),
        |row| row.revision = "c".repeat(40),
        |row| row.manifest_sha256 = host_digest(digest("foreign")),
        |row| row.counting_profile_sha256 = host_digest(digest("foreign")),
        |row| row.model_profile_sha256 = host_digest(digest("foreign")),
        |row| row.tokenizer.tokenizer_version = "foreign".to_owned(),
        |row| row.tokenizer.tokenizer_binary_sha256 = host_digest(digest("foreign")),
        |row| row.tokenizer.vocabulary_sha256 = host_digest(digest("foreign")),
        |row| row.tokenizer.normalization_policy_sha256 = host_digest(digest("foreign")),
        |row| row.tokenizer.identity_sha256 = host_digest(digest("foreign")),
        |row| row.purpose = ModelProviderRequestKind::Prewarm,
    ];
    for mutate in mutations {
        let mut different = fixture.host.clone();
        mutate(&mut different);
        assert!(
            identity::selected_identity(&different, &fixture.request, &fixture.profile).is_err()
        );
    }
    let mut different = fixture.host.clone();
    different.encoding = HostedModelRequestEncodingV1::ResponsesLiteJson;
    assert!(identity::selected_identity(&different, &fixture.request, &fixture.profile).is_err());
}

#[test]
fn canonical_policy_does_not_adopt_a_different_prompt_profile_or_requested_manifest() {
    let fixture = selected();
    let mutations: [fn(&mut ContextModelProfileV2); 8] = [
        |row| row.model_digest = digest("foreign"),
        |row| row.provider_id_digest = digest("foreign"),
        |row| row.provider_model_digest = digest("foreign"),
        |row| row.tokenizer_digest = digest("foreign"),
        |row| row.serializer_digest = digest("foreign"),
        |row| row.template_digest = digest("foreign"),
        |row| row.tool_schema_digest = digest("foreign"),
        |row| row.maximum_context_tokens += 1,
    ];
    for mutate in mutations {
        let mut different = fixture.profile.clone();
        mutate(&mut different);
        assert!(identity::selected_identity(&fixture.host, &fixture.request, &different).is_err());
    }
    let mutations: [fn(&mut GenerationTokenizerSelectionV1); 5] = [
        |row| row.provider_id = "foreign".to_owned(),
        |row| row.model = "foreign".to_owned(),
        |row| row.revision = "c".repeat(40),
        |row| row.manifest_sha256 = digest("foreign"),
        |row| row.counting_profile_sha256 = digest("foreign"),
    ];
    assert!(identity::same_selection(
        &fixture.request,
        &fixture.request.clone()
    ));
    for mutate in mutations {
        let mut different = fixture.request.clone();
        mutate(&mut different);
        assert!(!identity::same_selection(&fixture.request, &different));
        assert!(identity::selected_identity(&fixture.host, &different, &fixture.profile).is_err());
    }
}

#[test]
fn canonical_admission_identity_tracks_original_run_publication_attempt_and_revision() {
    let run = StableId::new("original-run").unwrap();
    let attempt = StableId::new("physical-attempt").unwrap();
    let publication = digest("original-publication");
    let content = digest("original-content");
    let original =
        identity::admission_id(&run, publication, &attempt, "memory", 7, content).unwrap();
    assert_eq!(
        original,
        identity::admission_id(&run, publication, &attempt, "memory", 7, content).unwrap()
    );
    let changed = [
        identity::admission_id(
            &StableId::new("other-run").unwrap(),
            publication,
            &attempt,
            "memory",
            7,
            content,
        )
        .unwrap(),
        identity::admission_id(
            &run,
            digest("other-publication"),
            &attempt,
            "memory",
            7,
            content,
        )
        .unwrap(),
        identity::admission_id(
            &run,
            publication,
            &StableId::new("other-attempt").unwrap(),
            "memory",
            7,
            content,
        )
        .unwrap(),
        identity::admission_id(&run, publication, &attempt, "other-memory", 7, content).unwrap(),
        identity::admission_id(&run, publication, &attempt, "memory", 8, content).unwrap(),
        identity::admission_id(
            &run,
            publication,
            &attempt,
            "memory",
            7,
            digest("other-content"),
        )
        .unwrap(),
    ];
    for actual in changed {
        assert_ne!(actual, original);
    }
    assert!(identity::admission_id(&run, publication, &attempt, "memory", 0, content).is_err());
    assert!(identity::admission_id(&run, Digest32::ZERO, &attempt, "memory", 7, content).is_err());
    assert!(
        identity::admission_id(&run, publication, &attempt, "memory", 7, Digest32::ZERO).is_err()
    );
    let compilation = identity::compilation_id(&run, publication, &attempt).unwrap();
    assert_ne!(compilation, original);
    assert_eq!(
        compilation,
        identity::compilation_id(&run, publication, &attempt).unwrap()
    );
    assert_ne!(
        compilation,
        identity::compilation_id(&run, publication, &StableId::new("next-attempt").unwrap())
            .unwrap()
    );
}
