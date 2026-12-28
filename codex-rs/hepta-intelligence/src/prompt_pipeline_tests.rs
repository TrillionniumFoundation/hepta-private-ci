use super::*;

use codex_hepta_context_compiler::ContextDeliveryDispositionV2;
use codex_hepta_context_compiler::ContextModelProfileV2;
use codex_hepta_prompt_optimizer::canonical::PromptExerciseRequestV1;
use codex_hepta_prompt_optimizer::canonical::SelectedPromptPortfolioV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

fn id(value: &str) -> StableId {
    StableId::new(value).unwrap_or_else(|error| panic!("valid id: {error}"))
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

use crate::prompt_delivery::tests::ByteTokenizer;
use crate::prompt_delivery::tests::admitted_registry;
use crate::prompt_delivery::tests::canonical_selection;
use crate::prompt_delivery::tests::revoke_registry;

fn fixture() -> (
    tempfile::TempDir,
    DurablePromptRegistry,
    SelectedPromptPortfolioV1,
    PromptExerciseRequestV1,
) {
    let temp = tempfile::tempdir().expect("tempdir");
    let (registry, tuple, _, _, _) = admitted_registry(&temp.path().join("registry"), b"payload:a");
    let selected = canonical_selection(&registry, &tuple, 100);
    (
        temp,
        registry,
        selected.portfolio,
        selected.exercise_request,
    )
}

fn compile_request(exercise: PromptExerciseRequestV1) -> PromptContextCompileRequestV1 {
    let tuple = &exercise.model_tuple;
    PromptContextCompileRequestV1 {
        model_profile: ContextModelProfileV2 {
            model_digest: tuple.model_digest,
            provider_id_digest: digest("provider"),
            provider_model_digest: tuple.model_digest,
            tokenizer_digest: tuple.tokenizer_digest,
            serializer_digest: digest("serializer"),
            template_digest: tuple.template_digest,
            tool_schema_digest: tuple.tool_schema_digest,
            maximum_context_tokens: 4096,
        },
        exercise,
        compilation_id: id("compilation:1"),
        token_budget: 128,
        truncation_policy_digest: digest("truncation"),
        base_candidates: Vec::new(),
        mandatory_groups: Vec::new(),
    }
}

#[test]
fn exercised_portfolio_counts_final_bytes_and_requires_provider_evidence() {
    let (_temp, registry, portfolio, exercise) = fixture();
    let prepared = compile_exercised_prompt_context_v1(
        &registry,
        &portfolio,
        compile_request(exercise.clone()),
        &ByteTokenizer,
    )
    .expect("compile exercised portfolio");
    assert_eq!(
        prepared.compiled.receipt().selected_item_ids(),
        vec![id("realization:verify")]
    );
    assert!(!prepared.compiled.receipt().authority().grants_any());
    assert_eq!(prepared.materialization.payloads.len(), 1);
    assert_eq!(
        prepared.materialization.payloads[0].payload,
        b"payload:a".to_vec()
    );
    assert!(!prepared.materialization.authority.grants_any());

    let serialized_payload = b"provider-prefix|payload:a|provider-suffix".to_vec();
    let payload_digest = Digest32::of_bytes(&serialized_payload);
    let delivery = prepare_prompt_delivery_v1(
        &registry,
        &portfolio,
        &prepared,
        PromptDeliveryPrepareRequestV1 {
            exercise,
            serialization_id: id("serialization:1"),
            serialized_payload: serialized_payload.clone(),
            attachment_id: id("attachment:1"),
        },
        &ByteTokenizer,
    )
    .expect("prepare delivery");
    assert_eq!(delivery.serialized_payload, serialized_payload);
    assert_eq!(delivery.materialization, prepared.materialization);
    assert_eq!(delivery.serialization.payload_digest(), payload_digest);
    assert_eq!(
        delivery.serialization.serialized_token_count(),
        serialized_payload.len() as u64
    );
    assert_eq!(delivery.serialization_proof.occurrences.len(), 1);
    assert_eq!(
        delivery.serialization_proof.occurrences[0].realization_id,
        id("realization:verify")
    );
    assert!(!delivery.serialization_proof.authority.grants_any());
    assert!(!delivery.attachment.authority().grants_any());

    let observation = observe_prompt_delivery_v1(
        &delivery,
        id("delivery-observation:1"),
        Some(payload_digest),
        true,
        ContextDeliveryDispositionV2::Delivered,
        102,
    );
    assert_eq!(
        observation,
        Err(PromptPipelineErrorV1::ProviderEvidenceRequired)
    );
}

#[test]
fn final_payload_framing_counts_against_the_real_budget() {
    let (_temp, registry, portfolio, exercise) = fixture();
    let mut request = compile_request(exercise.clone());
    request.token_budget = b"payload:a".len() as u64;
    let prepared =
        compile_exercised_prompt_context_v1(&registry, &portfolio, request, &ByteTokenizer)
            .expect("candidate fits");
    let error = prepare_prompt_delivery_v1(
        &registry,
        &portfolio,
        &prepared,
        PromptDeliveryPrepareRequestV1 {
            exercise,
            serialization_id: id("serialization:over-budget"),
            serialized_payload: b"provider-prefix|payload:a|provider-suffix".to_vec(),
            attachment_id: id("attachment:over-budget"),
        },
        &ByteTokenizer,
    )
    .expect_err("framing must exceed budget");
    assert_eq!(
        error,
        PromptPipelineErrorV1::ContextCompiler(format!(
            "{:?}",
            ContextCompilerV2Error::SerializedTokenBudgetExceeded {
                serialized_tokens: 41,
                token_budget: 9
            }
        ))
    );
}

struct DriftedTokenizer {
    identity: Digest32,
}

impl ExactTokenizerV2 for DriftedTokenizer {
    fn tokenizer_digest(&self) -> Digest32 {
        self.identity
    }
    fn count_tokens(&self, bytes: &[u8]) -> Result<u64, ContextCompilerV2Error> {
        Ok(bytes.len() as u64 + 1)
    }
}

#[test]
fn tokenizer_identity_and_registry_cost_drift_fail_closed() {
    let (_temp, registry, portfolio, exercise) = fixture();
    for (identity, expected) in [
        (
            digest("tokenizer"),
            PromptPipelineErrorV1::TokenCostMismatch("realization:verify".to_string()),
        ),
        (
            digest("wrong-tokenizer"),
            PromptPipelineErrorV1::ContextCompiler(format!(
                "{:?}",
                ContextCompilerV2Error::TokenizerProfileMismatch
            )),
        ),
    ] {
        assert_eq!(
            compile_exercised_prompt_context_v1(
                &registry,
                &portfolio,
                compile_request(exercise.clone()),
                &DriftedTokenizer { identity }
            ),
            Err(expected)
        );
    }
}

#[test]
fn attachment_refresh_rejects_time_rollback_after_compilation() {
    let (_temp, registry, portfolio, exercise) = fixture();
    let prepared = compile_exercised_prompt_context_v1(
        &registry,
        &portfolio,
        compile_request(exercise.clone()),
        &ByteTokenizer,
    )
    .expect("compile");
    let mut earlier = exercise;
    earlier.now_unix_ms -= 1;
    let error = prepare_prompt_delivery_v1(
        &registry,
        &portfolio,
        &prepared,
        PromptDeliveryPrepareRequestV1 {
            exercise: earlier,
            serialization_id: id("serialization:rollback"),
            serialized_payload: b"payload:a".to_vec(),
            attachment_id: id("attachment:rollback"),
        },
        &ByteTokenizer,
    )
    .expect_err("rollback");
    assert_eq!(
        error,
        PromptPipelineErrorV1::ContextCompiler(format!(
            "{:?}",
            ContextCompilerV2Error::StaleAdmissionSnapshot
        ))
    );
}

#[test]
fn materialization_drift_after_compilation_blocks_attachment_preparation() {
    let (_temp, registry, portfolio, exercise) = fixture();
    let mut prepared = compile_exercised_prompt_context_v1(
        &registry,
        &portfolio,
        compile_request(exercise.clone()),
        &ByteTokenizer,
    )
    .expect("compile");
    prepared.materialization.payloads[0].payload = b"tampered".to_vec();
    let error = prepare_prompt_delivery_v1(
        &registry,
        &portfolio,
        &prepared,
        PromptDeliveryPrepareRequestV1 {
            exercise,
            serialization_id: id("serialization:drift"),
            serialized_payload: b"payload:a".to_vec(),
            attachment_id: id("attachment:drift"),
        },
        &ByteTokenizer,
    )
    .expect_err("materialization drift");
    assert_eq!(error, PromptPipelineErrorV1::PayloadMaterializationDrift);
}

#[test]
fn serialization_without_selected_prompt_bytes_fails_closed() {
    let (_temp, registry, portfolio, exercise) = fixture();
    let prepared = compile_exercised_prompt_context_v1(
        &registry,
        &portfolio,
        compile_request(exercise.clone()),
        &ByteTokenizer,
    )
    .expect("compile exercised portfolio");

    let error = prepare_prompt_delivery_v1(
        &registry,
        &portfolio,
        &prepared,
        PromptDeliveryPrepareRequestV1 {
            exercise,
            serialization_id: id("serialization:missing-prompt"),
            serialized_payload: b"provider-request-without-selected-realization".to_vec(),
            attachment_id: id("attachment:missing-prompt"),
        },
        &ByteTokenizer,
    )
    .expect_err("missing selected prompt bytes must fail");
    assert_eq!(
        error,
        PromptPipelineErrorV1::SerializedPayloadMissing("realization:verify".to_string())
    );
}

#[test]
fn revocation_after_compilation_blocks_attachment_preparation() {
    let temp = tempfile::tempdir().expect("tempdir");
    let (mut registry, tuple, authority, signing_key, now) =
        admitted_registry(&temp.path().join("registry"), b"payload:a");
    let selected = canonical_selection(&registry, &tuple, 100);
    let prepared = compile_exercised_prompt_context_v1(
        &registry,
        &selected.portfolio,
        compile_request(selected.exercise_request.clone()),
        &ByteTokenizer,
    )
    .expect("compile");
    revoke_registry(&mut registry, &authority, &signing_key, now);
    let error = prepare_prompt_delivery_v1(
        &registry,
        &selected.portfolio,
        &prepared,
        PromptDeliveryPrepareRequestV1 {
            exercise: selected.exercise_request,
            serialization_id: id("serialization:revoked"),
            serialized_payload: b"payload:a".to_vec(),
            attachment_id: id("attachment:revoked"),
        },
        &ByteTokenizer,
    )
    .expect_err("revocation must block attachment");
    assert_eq!(
        error,
        PromptPipelineErrorV1::ExerciseRejected(
            codex_hepta_prompt_optimizer::canonical::PromptExerciseActionV1::RejectStale
        )
    );
}

fn retained_delivery_fixture() -> (PreparedPromptContextV1, PreparedPromptDeliveryV1) {
    let (_temp, registry, portfolio, exercise) = fixture();
    let prepared = compile_exercised_prompt_context_v1(
        &registry,
        &portfolio,
        compile_request(exercise.clone()),
        &ByteTokenizer,
    )
    .expect("original owner-prepared context");
    let mut refreshed = exercise;
    refreshed.decision_boundary =
        codex_hepta_prompt_optimizer::canonical::PromptDecisionBoundaryV1::BeforeVerification;
    let delivery = prepare_prompt_delivery_v1(
        &registry,
        &portfolio,
        &prepared,
        PromptDeliveryPrepareRequestV1 {
            exercise: refreshed,
            serialization_id: id("serialization:retained"),
            serialized_payload: b"prefix|payload:a|suffix".to_vec(),
            attachment_id: id("attachment:retained"),
        },
        &ByteTokenizer,
    )
    .expect("original owner-prepared delivery");
    (prepared, delivery)
}

#[test]
fn retained_delivery_checks_full_payload_receipts_and_materialization() {
    let (prepared, delivery) = retained_delivery_fixture();
    assert_ne!(
        prepared.exercise.decision_boundary,
        delivery.exercise.decision_boundary
    );
    delivery
        .validate_for(&prepared)
        .expect("valid refreshed advisory receipt");
    let mut changed = delivery.clone();
    changed.serialized_payload[0] ^= 1;
    assert!(changed.validate_for(&prepared).is_err());
    let mut changed = delivery.clone();
    changed.materialization.payloads[0].payload[0] ^= 1;
    assert!(changed.validate_for(&prepared).is_err());
    let mut changed = delivery.clone();
    changed.serialization_proof.occurrences[0].end_offset += 1;
    assert!(changed.validate_for(&prepared).is_err());
    let mut changed = delivery.clone();
    changed.exercise.receipt_digest = digest("substituted-exercise-receipt");
    assert!(changed.validate_for(&prepared).is_err());
    let mut changed_context = prepared.clone();
    changed_context.exercise.wait_value_q32 = codex_hepta_types::FixedQ32::from_raw(
        prepared
            .exercise
            .wait_value_q32
            .raw()
            .checked_add(/*rhs*/ 1)
            .expect("fixture wait bound"),
    );
    assert!(delivery.validate_for(&changed_context).is_err());
    let mut changed = delivery;
    changed.exercise.decision =
        codex_hepta_prompt_optimizer::canonical::PromptExerciseActionV1::Wait;
    assert!(changed.validate_for(&prepared).is_err());
}

#[test]
fn retained_delivery_rejects_another_compilation_and_model_profile() {
    let (prepared, delivery) = retained_delivery_fixture();
    let (_temp, registry, portfolio, exercise) = fixture();
    let mut request = compile_request(exercise);
    request.compilation_id = id("compilation:another");
    let another =
        compile_exercised_prompt_context_v1(&registry, &portfolio, request, &ByteTokenizer)
            .expect("second real compilation");
    assert!(delivery.validate_for(&another).is_err());
    let mut changed = prepared.clone();
    changed.model_profile.serializer_digest = digest("another-serializer");
    assert!(delivery.validate_for(&changed).is_err());
    let mut changed = prepared;
    changed.model_profile.maximum_context_tokens = 1;
    assert!(delivery.validate_for(&changed).is_err());
}

#[test]
fn prompt_pipeline_diagnostics_do_not_render_opaque_source_details() {
    let detail = "an opaque registry diagnostic supplied by a component";
    for (error, category) in [
        (
            PromptPipelineErrorV1::Registry(detail.to_owned()),
            "Registry",
        ),
        (
            PromptPipelineErrorV1::Optimizer(detail.to_owned()),
            "Optimizer",
        ),
        (
            PromptPipelineErrorV1::ContextCompiler(detail.to_owned()),
            "ContextCompiler",
        ),
        (
            PromptPipelineErrorV1::DuplicateContextItem(detail.to_owned()),
            "DuplicateContextItem",
        ),
        (
            PromptPipelineErrorV1::SelectedRealizationMissing(detail.to_owned()),
            "SelectedRealizationMissing",
        ),
        (
            PromptPipelineErrorV1::SerializedPayloadMissing(detail.to_owned()),
            "SerializedPayloadMissing",
        ),
        (
            PromptPipelineErrorV1::TokenCostMismatch(detail.to_owned()),
            "TokenCostMismatch",
        ),
    ] {
        assert_eq!(format!("{error}"), category);
        assert_eq!(format!("{error:?}"), category);
        assert_eq!(format!("{error:#?}"), category);
    }
}

// Controlled count fixtures only; these do not install a provider tokenizer.

struct SuppliedTokenizer {
    identity: Digest32,
    selected_count: u64,
    serialized_payload: Vec<u8>,
    serialized_count: u64,
}

impl ExactTokenizerV2 for SuppliedTokenizer {
    fn tokenizer_digest(&self) -> Digest32 {
        self.identity
    }

    fn count_tokens(&self, bytes: &[u8]) -> Result<u64, ContextCompilerV2Error> {
        if bytes == b"payload:a" {
            return Ok(self.selected_count);
        }
        if bytes == self.serialized_payload {
            return Ok(self.serialized_count);
        }
        Err(ContextCompilerV2Error::InvalidSerializedTokenCount)
    }
}

fn tokenizer_fixture(
    prepared: &PreparedPromptContextV1,
    payload: &[u8],
    serialized_count: u64,
) -> SuppliedTokenizer {
    SuppliedTokenizer {
        identity: prepared.model_profile.tokenizer_digest,
        selected_count: u64::from(prepared.materialization.payloads[0].binding.token_cost),
        serialized_payload: payload.to_vec(),
        serialized_count,
    }
}

fn tokenizer_request(
    exercise: PromptExerciseRequestV1,
    payload: &[u8],
) -> PromptDeliveryPrepareRequestV1 {
    PromptDeliveryPrepareRequestV1 {
        exercise,
        serialization_id: id("serialization:profile-tokenizer"),
        serialized_payload: payload.to_vec(),
        attachment_id: id("attachment:profile-tokenizer"),
    }
}

#[test]
fn supplied_tokenizer_counts_the_complete_serialization_and_preserves_compatibility() {
    let (_temp, registry, portfolio, exercise) = fixture();
    let prepared = compile_exercised_prompt_context_v1(
        &registry,
        &portfolio,
        compile_request(exercise.clone()),
        &ByteTokenizer,
    )
    .expect("compile");
    let payload = b"provider-prefix|payload:a|provider-suffix";
    let tokenizer = tokenizer_fixture(&prepared, payload, 41);
    let request = tokenizer_request(exercise, payload);
    let compatibility = prepare_prompt_delivery_v1(
        &registry,
        &portfolio,
        &prepared,
        request.clone(),
        &tokenizer,
    )
    .expect("compatibility delivery");
    let exact = crate::prepare_prompt_delivery_with_tokenizer_v1(
        &registry, &portfolio, &prepared, request, &tokenizer,
    )
    .expect("profile tokenizer delivery");
    assert_eq!(
        compatibility.serialization.serialized_token_count(),
        tokenizer.serialized_count
    );
    assert_eq!(exact.serialization.serialized_token_count(), 41);
    assert_eq!(exact.serialized_payload, payload);
    assert_eq!(exact.serialization_proof, compatibility.serialization_proof);
    assert_eq!(exact.materialization, compatibility.materialization);
    assert_eq!(exact.serialization, compatibility.serialization);
    assert!(!exact.attachment.authority().grants_any());
}

#[test]
fn supplied_tokenizer_rejects_framing_overflow_even_when_registered_fragments_fit() {
    let (_temp, registry, portfolio, exercise) = fixture();
    let mut compilation = compile_request(exercise.clone());
    compilation.token_budget = 16;
    let prepared =
        compile_exercised_prompt_context_v1(&registry, &portfolio, compilation, &ByteTokenizer)
            .expect("selected fragments fit");
    let payload = b"provider-prefix|payload:a|provider-suffix";
    let tokenizer = tokenizer_fixture(&prepared, payload, 17);
    let request = tokenizer_request(exercise, payload);
    assert!(matches!(
        prepare_prompt_delivery_v1(&registry, &portfolio, &prepared, request.clone(), &tokenizer),
        Err(PromptPipelineErrorV1::ContextCompiler(error))
            if error.contains("SerializedTokenBudgetExceeded")
    ));
    let result = crate::prepare_prompt_delivery_with_tokenizer_v1(
        &registry, &portfolio, &prepared, request, &tokenizer,
    );
    assert!(
        matches!(result, Err(PromptPipelineErrorV1::ContextCompiler(error))
        if error.contains("SerializedTokenBudgetExceeded"))
    );
}

#[test]
fn supplied_tokenizer_rejects_registered_item_count_drift_and_profile_drift() {
    let (_temp, registry, portfolio, exercise) = fixture();
    let prepared = compile_exercised_prompt_context_v1(
        &registry,
        &portfolio,
        compile_request(exercise.clone()),
        &ByteTokenizer,
    )
    .expect("compile");
    let payload = b"provider-prefix|payload:a|provider-suffix";
    let mut tokenizer = tokenizer_fixture(&prepared, payload, 41);
    let registered = tokenizer.selected_count;
    tokenizer.selected_count += 1;
    let request = tokenizer_request(exercise, payload);
    let result = crate::prepare_prompt_delivery_with_tokenizer_v1(
        &registry,
        &portfolio,
        &prepared,
        request.clone(),
        &tokenizer,
    );
    assert_eq!(
        result,
        Err(PromptPipelineErrorV1::SelectedTokenCountMismatch {
            realization_id: "realization:verify".to_string(),
            registered,
            observed: registered + 1,
        })
    );
    tokenizer.selected_count = registered;
    tokenizer.identity = digest("different-tokenizer");
    let result = crate::prepare_prompt_delivery_with_tokenizer_v1(
        &registry, &portfolio, &prepared, request, &tokenizer,
    );
    assert!(
        matches!(result, Err(PromptPipelineErrorV1::ContextCompiler(error))
        if error.contains("TokenizerProfileMismatch"))
    );
}

#[test]
fn supplied_tokenizer_keeps_registry_revocation_and_selected_byte_checks() {
    let temp = tempfile::tempdir().expect("tempdir");
    let (mut registry, tuple, authority, signing_key, now) =
        admitted_registry(&temp.path().join("registry"), b"payload:a");
    let selected = canonical_selection(&registry, &tuple, 100);
    let prepared = compile_exercised_prompt_context_v1(
        &registry,
        &selected.portfolio,
        compile_request(selected.exercise_request.clone()),
        &ByteTokenizer,
    )
    .expect("compile");
    let payload = b"provider-prefix|payload:a|provider-suffix";
    let tokenizer = tokenizer_fixture(&prepared, payload, 41);
    let absent = crate::prepare_prompt_delivery_with_tokenizer_v1(
        &registry,
        &selected.portfolio,
        &prepared,
        tokenizer_request(
            selected.exercise_request.clone(),
            b"no-selected-realization",
        ),
        &tokenizer,
    );
    assert_eq!(
        absent,
        Err(PromptPipelineErrorV1::SerializedPayloadMissing(
            "realization:verify".to_string(),
        ))
    );
    revoke_registry(&mut registry, &authority, &signing_key, now);
    let revoked = crate::prepare_prompt_delivery_with_tokenizer_v1(
        &registry,
        &selected.portfolio,
        &prepared,
        tokenizer_request(selected.exercise_request, payload),
        &tokenizer,
    );
    assert_eq!(
        revoked,
        Err(PromptPipelineErrorV1::ExerciseRejected(
            codex_hepta_prompt_optimizer::canonical::PromptExerciseActionV1::RejectStale,
        ))
    );
}
