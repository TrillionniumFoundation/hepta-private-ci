use super::*;

#[path = "prompt_delivery_text_fixture.rs"]
mod fixture;

use fixture::RecordingTokenizer;
use fixture::TextFixture;
use fixture::digest;
use fixture::id;

fn current_fixture(payload: &[u8]) -> (tempfile::TempDir, TextFixture) {
    let temporary = tempfile::tempdir().expect("private registry fixture");
    let fixture = TextFixture::new(
        &temporary.path().join("registry"),
        payload,
        PromptRoleV2::DeveloperInstruction,
    );
    (temporary, fixture)
}

fn compile_current(
    fixture: &TextFixture,
    tokenizer: &RecordingTokenizer,
) -> Result<PromptRegistryCompiledContextV2, PromptRegistryCompilationErrorV2> {
    let selected = fixture.selection();
    compile_prompt_registry_text_v3(
        &fixture.registry,
        &selected.portfolio,
        &selected.exercise_request,
        fixture.request(),
        tokenizer,
    )
}

#[test]
fn explicit_text_profile_preserves_utf8_bytes_and_counts_complete_framing_twice() {
    let payload = "检查原文🙂\nitem 0 schema 999\n原始换行".as_bytes();
    let (_temporary, fixture) = current_fixture(payload);
    let tokenizer = RecordingTokenizer::default();
    let output =
        compile_current(&fixture, &tokenizer).expect("actual signed registry text profile");
    let mut expected = format!(
        "hepta.context-canonical-text.v3\nitems 1\n\nitem 18 trusted-instruction {}\nrealization:text:0\n",
        payload.len(),
    ).into_bytes();
    expected.extend_from_slice(payload);
    assert_eq!(output.serialized_payload, expected);
    assert_eq!(
        std::str::from_utf8(&output.serialized_payload)
            .expect("strict UTF-8")
            .as_bytes(),
        expected
    );
    assert_eq!(output.model_profile, fixture.profile);
    assert_eq!(
        output.compiled.receipt().selected_item_ids(),
        vec![id("realization:text:0")]
    );
    assert_eq!(output.selected_deliveries.len(), 1);
    assert_eq!(output.selected_deliveries[0].payload, payload);
    assert_eq!(
        output.selected_deliveries[0].binding.role,
        PromptRoleV2::DeveloperInstruction
    );
    assert_eq!(
        output.serialization.serialized_token_count(),
        u64::try_from(expected.len()).expect("size")
    );
    assert!(
        output.serialization.serialized_token_count() > u64::try_from(payload.len()).expect("size")
    );
    assert_eq!(
        output.serialization.payload_digest(),
        Digest32::of_bytes(&expected)
    );
    assert_eq!(
        output.attachment.payload_digest(),
        output.serialization.payload_digest()
    );
    assert_eq!(output.authority, AuthorityPosture::DENY_ALL);
    let calls = tokenizer.calls.borrow();
    assert_eq!(
        calls
            .iter()
            .filter(|bytes| bytes.as_slice() == expected.as_slice())
            .count(),
        2
    );
    assert!(calls.iter().any(|bytes| bytes.as_slice() == payload));
    output.validate().expect("original full result validator");
}

#[test]
fn exact_prompt_roles_remain_bound_to_the_original_context_projection() {
    for role in [
        PromptRoleV2::SystemInstruction,
        PromptRoleV2::DeveloperInstruction,
        PromptRoleV2::UserTemplate,
        PromptRoleV2::ToolSchemaFragment,
    ] {
        let temporary = tempfile::tempdir().expect("private registry fixture");
        let payload = b"exact-role-payload";
        let fixture = TextFixture::new(&temporary.path().join("registry"), payload, role);
        let selected = fixture.selection();
        let output =
            compile_current(&fixture, &RecordingTokenizer::default()).expect("role preserved");
        let projected = match role {
            PromptRoleV2::ToolSchemaFragment => "schema",
            _ => "trusted-instruction",
        };
        let mut expected = format!(
            "hepta.context-canonical-text.v3\nitems 1\n\nitem 18 {projected} {}\nrealization:text:0\n",
            payload.len(),
        ).into_bytes();
        expected.extend_from_slice(payload);
        assert_eq!(output.serialized_payload, expected);
        assert_eq!(output.selected_deliveries[0].binding.role, role);
        assert_eq!(
            output.selected_deliveries[0].binding.digest(),
            selected.portfolio.selected[0].binding_digest
        );
        assert_eq!(
            output.portfolio_receipt_digest,
            selected.portfolio.receipt.receipt_digest
        );
        output
            .validate()
            .expect("full Prompt role/source/result binding");
    }
}

#[test]
fn text_entry_rejects_profile_tuple_and_observation_time_drift_before_counting() {
    let (_temporary, fixture) = current_fixture(b"current prompt");
    let selected = fixture.selection();
    for changed in [
        "serializer",
        "template",
        "model",
        "tool-schema",
        "tuple",
        "now",
    ] {
        let mut request = fixture.request();
        match changed {
            "serializer" => {
                request.context_model_profile.serializer_digest = digest("legacy-serializer")
            }
            "template" => request.context_model_profile.template_digest = digest("legacy-template"),
            "model" => request.context_model_profile.model_digest = digest("different-model"),
            "tool-schema" => {
                request.context_model_profile.tool_schema_digest = digest("different-tools")
            }
            "tuple" => {
                request.registry_model_tuple.model_digest = digest("different-registry-model")
            }
            "now" => request.now_unix_ms += 1,
            _ => unreachable!("fixed cases"),
        }
        let tokenizer = RecordingTokenizer::default();
        let result = compile_prompt_registry_text_v3(
            &fixture.registry,
            &selected.portfolio,
            &selected.exercise_request,
            request,
            &tokenizer,
        );
        assert!(result.is_err(), "accepted drift: {changed}");
        assert!(
            tokenizer.calls.borrow().is_empty(),
            "counted bytes after drift: {changed}"
        );
    }
}

#[test]
fn text_entry_rejects_a_different_tokenizer_owner() {
    let (_temporary, fixture) = current_fixture(b"current prompt");
    let mut tokenizer = RecordingTokenizer::default();
    tokenizer.wrong_identity = true;
    assert!(compile_current(&fixture, &tokenizer).is_err());
    assert!(tokenizer.calls.borrow().is_empty());
}

#[test]
fn text_entry_rejects_invalid_utf8_in_actual_stored_realization_bytes() {
    let payload = b"invalid prompt: \xff\xc0\x80";
    let (_temporary, fixture) = current_fixture(payload);
    let tokenizer = RecordingTokenizer::default();
    assert!(matches!(
        compile_current(&fixture, &tokenizer),
        Err(PromptRegistryCompilationErrorV2::Pipeline(_))
    ));
    let calls = tokenizer.calls.borrow();
    assert!(calls.iter().any(|bytes| bytes.as_slice() == payload));
    assert!(
        !calls
            .iter()
            .any(|bytes| bytes.starts_with(b"hepta.context-canonical-text.v3\n"))
    );
}

#[test]
fn text_entry_does_not_spend_only_the_item_sum_for_full_bundle_framing() {
    let payload = b"current prompt";
    let (_temporary, fixture) = current_fixture(payload);
    let selected = fixture.selection();
    let mut request = fixture.request();
    request.token_budget = u64::try_from(payload.len()).expect("size");
    let tokenizer = RecordingTokenizer::default();
    let result = compile_prompt_registry_text_v3(
        &fixture.registry,
        &selected.portfolio,
        &selected.exercise_request,
        request,
        &tokenizer,
    );
    assert!(matches!(
        result,
        Err(PromptRegistryCompilationErrorV2::Pipeline(_))
    ));
    assert!(tokenizer.calls.borrow().iter().any(|bytes| {
        bytes.starts_with(b"hepta.context-canonical-text.v3\n") && bytes.len() > payload.len()
    }));
}

#[test]
fn text_entry_preserves_current_registry_revocation_after_selection() {
    let (_temporary, mut fixture) = current_fixture(b"current prompt");
    let selected = fixture.selection();
    crate::prompt_delivery::tests::revoke_registry(
        &mut fixture.registry,
        &fixture.authority,
        &fixture.signing_key,
        fixture.grant_now,
    );
    let tokenizer = RecordingTokenizer::default();
    let result = compile_prompt_registry_text_v3(
        &fixture.registry,
        &selected.portfolio,
        &selected.exercise_request,
        fixture.request(),
        &tokenizer,
    );
    assert!(matches!(
        result,
        Err(PromptRegistryCompilationErrorV2::Pipeline(_))
    ));
    assert!(tokenizer.calls.borrow().is_empty());
}

#[test]
fn text_entry_preserves_the_original_exercised_portfolio_expiry() {
    let (_temporary, fixture) = current_fixture(b"current prompt");
    let mut selected = fixture.selection();
    selected.exercise_request.now_unix_ms = 9_001;
    let mut request = fixture.request();
    request.now_unix_ms = 9_001;
    let tokenizer = RecordingTokenizer::default();
    assert!(matches!(
        compile_prompt_registry_text_v3(
            &fixture.registry,
            &selected.portfolio,
            &selected.exercise_request,
            request,
            &tokenizer,
        ),
        Err(PromptRegistryCompilationErrorV2::Pipeline(_))
    ));
    assert!(tokenizer.calls.borrow().is_empty());
}

#[test]
fn text_entry_rejects_full_payload_measurement_drift_at_original_delivery_recheck() {
    let (_temporary, fixture) = current_fixture(b"current prompt");
    let mut tokenizer = RecordingTokenizer::default();
    tokenizer.drift_full_count = true;
    assert!(matches!(
        compile_current(&fixture, &tokenizer),
        Err(PromptRegistryCompilationErrorV2::Integrity)
    ));
    assert_eq!(
        tokenizer
            .calls
            .borrow()
            .iter()
            .filter(|bytes| bytes.starts_with(b"hepta.context-canonical-text.v3\n"))
            .count(),
        2
    );
}

#[test]
fn text_result_rejects_payload_role_and_profile_tampering() {
    let (_temporary, fixture) = current_fixture(b"current prompt");
    let output =
        compile_current(&fixture, &RecordingTokenizer::default()).expect("current delivery");
    let mut payload = output.clone();
    *payload
        .serialized_payload
        .last_mut()
        .expect("nonempty payload") ^= 1;
    assert!(payload.validate().is_err());
    let mut role = output.clone();
    role.selected_deliveries[0].binding.role = PromptRoleV2::SystemInstruction;
    assert!(role.validate().is_err());
    let mut profile = output;
    profile.model_profile.provider_id_digest = digest("different-provider");
    assert!(profile.validate().is_err());
}
