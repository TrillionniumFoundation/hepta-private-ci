use std::cell::RefCell;

use pretty_assertions::assert_eq;

use super::*;

/// A strict UTF-8 scalar-count test oracle, not a qualified model tokenizer.
#[derive(Default)]
struct StrictUtf8Fixture {
    observed: RefCell<Vec<Vec<u8>>>,
}

impl ExactTokenizerV2 for StrictUtf8Fixture {
    fn tokenizer_digest(&self) -> Digest32 {
        digest("context-tokenizer")
    }

    fn count_tokens(&self, bytes: &[u8]) -> Result<u64, ContextCompilerV2Error> {
        let text = std::str::from_utf8(bytes)
            .map_err(|_| ContextCompilerV2Error::Tokenizer("fixture requires UTF-8".to_owned()))?;
        self.observed.borrow_mut().push(bytes.to_vec());
        u64::try_from(text.chars().count()).map_err(|_| ContextCompilerV2Error::Arithmetic)
    }
}

fn text_profile() -> ContextModelProfileV2 {
    let mut value = profile();
    value.serializer_digest = canonical_context_text_serializer_digest_v3();
    value.template_digest = canonical_context_text_template_digest_v3();
    value
}

fn compile_for_text_test(
    model_profile: ContextModelProfileV2,
    items: &[(&str, ContextRoleV2, &[u8])],
    token_budget: u64,
    tokenizer: &StrictUtf8Fixture,
) -> (CompiledContextV2, Vec<ContextRealizedItemV2>) {
    let snapshot = verified_snapshot();
    let mut candidates = Vec::new();
    let mut realizations = Vec::new();
    for &(item_id, role, content) in items {
        let item_id = id(item_id);
        let tokenization =
            TokenizationReceiptV2::from_exact_bytes(item_id.clone(), content, tokenizer)
                .expect("strict fixture item tokenization");
        // Keep the complete item ID while giving its admission an independent,
        // bounded ID; prefixing a maximum-length item ID would exceed the bound.
        let admission = ContextAdmissionRecordV2::new(
            id(&format!("admission:text:{}", digest(item_id.as_str()))),
            ContextAdmissionBindingV2 {
                item_id: item_id.clone(),
                role,
                content_digest: Digest32::of_bytes(content),
                source_digest: digest(&format!("source:{}", item_id.as_str())),
                generation_vector_digest: digest("generation-vector"),
                scope_digest: digest("scope"),
                authority_domain_digest: digest("authority-domain"),
                contains_secret: false,
            },
            1,
            10_000,
        )
        .expect("bounded text fixture admission");
        let admission = verify_admission_v2(admission, &snapshot, &AdmissionVerifier)
            .expect("verified text fixture admission");
        candidates.push(ContextCandidateV2 {
            item_id: item_id.clone(),
            role,
            content_digest: Digest32::of_bytes(content),
            source_digest: digest(&format!("source:{}", item_id.as_str())),
            generation_vector_digest: digest("generation-vector"),
            tokenization,
            expected_value: FixedQ32::ONE,
            admission,
        });
        realizations.push(ContextRealizedItemV2 {
            item_id,
            role,
            content: content.to_vec(),
        });
    }
    let compiled = compile_v2(ContextCompilationRequestV2 {
        compilation_id: id("compilation:text-test"),
        objective_digest: digest("objective"),
        prompt_portfolio_digest: digest("portfolio"),
        generation_vector_digest: digest("generation-vector"),
        scope_digest: digest("scope"),
        authority_domain_digest: digest("authority-domain"),
        admission_verifier_digest: digest("admission-verifier"),
        model_profile,
        token_budget,
        truncation_policy_digest: digest("truncation-policy"),
        candidates,
        mandatory_groups: Vec::new(),
    })
    .expect("compiled selected text fixtures");
    (compiled, realizations)
}

#[test]
fn canonical_text_v3_preserves_utf8_segments_and_counts_complete_framing() {
    let tokenizer = StrictUtf8Fixture::default();
    let profile = text_profile();
    let evidence = "猫\nitem 0 schema 0\n".as_bytes();
    let items = [
        ("item:z", ContextRoleV2::UntrustedEvidence, evidence),
        ("item:a", ContextRoleV2::TrustedInstruction, "甲".as_bytes()),
        ("item:s", ContextRoleV2::Schema, b"{}".as_slice()),
    ];
    let (compiled, realizations) = compile_for_text_test(
        profile.clone(),
        &items,
        /*token_budget*/ 16_384,
        &tokenizer,
    );
    tokenizer.observed.borrow_mut().clear();
    let output = record_canonical_text_serialization_v3(
        &compiled,
        &profile,
        id("serialization:text"),
        realizations,
        &tokenizer,
    )
    .expect("text framing");
    let expected = "hepta.context-canonical-text.v3\nitems 3\n\nitem 6 trusted-instruction 3\nitem:a\n甲\nitem 6 schema 2\nitem:s\n{}\nitem 6 untrusted-evidence 20\nitem:z\n猫\nitem 0 schema 0\n";
    assert_eq!(output.serialized_context().payload(), expected.as_bytes());
    assert_eq!(
        *tokenizer.observed.borrow(),
        vec![expected.as_bytes().to_vec()]
    );
    assert_eq!(
        output
            .serialized_context()
            .receipt()
            .serialized_token_count(),
        u64::try_from(expected.chars().count()).expect("fixture scalar count"),
    );
    let selected = output
        .segments()
        .iter()
        .filter_map(|segment| match segment.kind() {
            CanonicalContextSegmentKindV2::Framing { .. } => None,
            CanonicalContextSegmentKindV2::SelectedItem {
                item_id,
                role,
                content_digest,
            } => {
                let start = usize::try_from(segment.offset()).expect("bounded offset");
                let length = usize::try_from(segment.length()).expect("bounded length");
                Some((
                    item_id.clone(),
                    *role,
                    output.serialized_context().payload()[start..start + length].to_vec(),
                    segment.encoded_digest(),
                    *content_digest,
                ))
            }
        })
        .collect::<Vec<_>>();
    assert_eq!(
        selected,
        vec![
            (
                id("item:a"),
                ContextRoleV2::TrustedInstruction,
                "甲".as_bytes().to_vec(),
                digest("甲"),
                digest("甲")
            ),
            (
                id("item:s"),
                ContextRoleV2::Schema,
                b"{}".to_vec(),
                digest("{}"),
                digest("{}")
            ),
            (
                id("item:z"),
                ContextRoleV2::UntrustedEvidence,
                evidence.to_vec(),
                Digest32::of_bytes(evidence),
                Digest32::of_bytes(evidence)
            ),
        ]
    );
    output
        .validate_for(&compiled, &profile)
        .expect("complete coverage");
}

#[test]
fn canonical_text_v3_requires_an_explicit_compiled_profile() {
    let tokenizer = StrictUtf8Fixture::default();
    let profile = text_profile();
    let (compiled, realizations) = compile_for_text_test(
        profile.clone(),
        &[("item:a", ContextRoleV2::UntrustedEvidence, b"alpha")],
        /*token_budget*/ 16_384,
        &tokenizer,
    );
    let mut serializer = profile.clone();
    serializer.serializer_digest = digest("old-serializer");
    let mut template = profile.clone();
    template.template_digest = digest("old-template");
    let mut model = profile;
    model.model_digest = digest("another-model");
    for (changed, expected) in [
        (
            serializer,
            ContextCompilerV2Error::SerializerProfileMismatch,
        ),
        (template, ContextCompilerV2Error::SerializerProfileMismatch),
        (model, ContextCompilerV2Error::ModelProfileMismatch),
    ] {
        tokenizer.observed.borrow_mut().clear();
        assert_eq!(
            record_canonical_text_serialization_v3(
                &compiled,
                &changed,
                id("serialization:mismatch"),
                realizations.clone(),
                &tokenizer,
            ),
            Err(ProviderRequestProofErrorV2::Context(expected)),
        );
        assert!(tokenizer.observed.borrow().is_empty());
    }
}

#[test]
fn canonical_text_v3_rejects_invalid_utf8_and_nonexact_selected_sets() {
    let tokenizer = StrictUtf8Fixture::default();
    let profile = text_profile();
    let (compiled, realizations) = compile_for_text_test(
        profile.clone(),
        &[
            ("item:a", ContextRoleV2::UntrustedEvidence, b"alpha"),
            ("item:b", ContextRoleV2::UntrustedEvidence, b"beta"),
        ],
        /*token_budget*/ 16_384,
        &tokenizer,
    );
    let mut invalid = realizations.clone();
    invalid[0].content = vec![0xff];
    assert_eq!(
        record_canonical_text_serialization_v3(
            &compiled,
            &profile,
            id("serialization:invalid"),
            invalid,
            &tokenizer,
        ),
        Err(ProviderRequestProofErrorV2::InvalidText("context_item")),
    );
    for invalid in [
        vec![realizations[0].clone(), realizations[0].clone()],
        vec![realizations[0].clone()],
        vec![
            realizations[0].clone(),
            realizations[1].clone(),
            realizations[1].clone(),
        ],
    ] {
        assert_eq!(
            record_canonical_text_serialization_v3(
                &compiled,
                &profile,
                id("serialization:nonexact"),
                invalid,
                &tokenizer,
            ),
            Err(ProviderRequestProofErrorV2::SelectedSetMismatch),
        );
    }
    let mut changed = realizations;
    changed[0].content = b"different".to_vec();
    assert_eq!(
        record_canonical_text_serialization_v3(
            &compiled,
            &profile,
            id("serialization:changed"),
            changed,
            &tokenizer,
        ),
        Err(ProviderRequestProofErrorV2::Context(
            ContextCompilerV2Error::RealizedContentMismatch("item:a".to_owned()),
        )),
    );
}

#[test]
fn canonical_text_v3_cannot_spend_unbudgeted_framing_tokens() {
    let tokenizer = StrictUtf8Fixture::default();
    let profile = text_profile();
    let (compiled, realizations) = compile_for_text_test(
        profile.clone(),
        &[("item:a", ContextRoleV2::UntrustedEvidence, "é".as_bytes())],
        /*token_budget*/ 4,
        &tokenizer,
    );
    tokenizer.observed.borrow_mut().clear();
    let error = record_canonical_text_serialization_v3(
        &compiled,
        &profile,
        id("serialization:budget"),
        realizations,
        &tokenizer,
    )
    .expect_err("framing must fit the original full-payload budget");
    assert!(matches!(
        error,
        ProviderRequestProofErrorV2::Context(
            ContextCompilerV2Error::SerializedTokenBudgetExceeded {
                token_budget: 4,
                ..
            }
        )
    ));
    let calls = tokenizer.observed.borrow();
    assert_eq!(calls.len(), 1);
    assert!(calls[0].starts_with(b"hepta.context-canonical-text.v3\n"));
    assert!(calls[0].ends_with("é".as_bytes()));
}

#[test]
fn canonical_text_v3_adds_utf8_compatibility_without_replacing_binary_v2() {
    let tokenizer = StrictUtf8Fixture::default();
    // The original binary length contains 0x82 for these 130 content bytes.
    let content = "é".repeat(/*n*/ 65);
    let items = [(
        "item:a",
        ContextRoleV2::UntrustedEvidence,
        content.as_bytes(),
    )];
    let old_profile = profile();
    let (old_compiled, old_items) = compile_for_text_test(
        old_profile.clone(),
        &items,
        /*token_budget*/ 16_384,
        &tokenizer,
    );
    assert_eq!(
        record_canonical_serialization_v2(
            &old_compiled,
            &old_profile,
            id("serialization:binary"),
            old_items,
            &tokenizer,
        ),
        Err(ProviderRequestProofErrorV2::Context(
            ContextCompilerV2Error::Tokenizer("fixture requires UTF-8".to_owned()),
        )),
    );
    let profile = text_profile();
    let (compiled, realizations) = compile_for_text_test(
        profile.clone(),
        &items,
        /*token_budget*/ 16_384,
        &tokenizer,
    );
    let output = record_canonical_text_serialization_v3(
        &compiled,
        &profile,
        id("serialization:utf8"),
        realizations,
        &tokenizer,
    )
    .expect("the explicit additive text profile accepts UTF-8");
    assert!(std::str::from_utf8(output.serialized_context().payload()).is_ok());
    assert!(
        output
            .serialized_context()
            .payload()
            .ends_with(content.as_bytes())
    );
}

#[test]
fn canonical_text_v3_keeps_maximum_items_beyond_one_native_buffer() {
    let tokenizer = StrictUtf8Fixture::default();
    let mut profile = text_profile();
    profile.maximum_context_tokens = 1_000_000;
    let content = "🦀".repeat(/*n*/ 262_144);
    assert_eq!(content.len(), crate::MAX_CONTEXT_ITEM_BYTES_V2);
    let first_id = "a".repeat(/*n*/ 128);
    let second_id = "b".repeat(/*n*/ 128);
    let items = [
        (
            first_id.as_str(),
            ContextRoleV2::TrustedInstruction,
            content.as_bytes(),
        ),
        (
            second_id.as_str(),
            ContextRoleV2::UntrustedEvidence,
            content.as_bytes(),
        ),
    ];
    let (compiled, realizations) = compile_for_text_test(
        profile.clone(),
        &items,
        /*token_budget*/ 1_000_000,
        &tokenizer,
    );
    tokenizer.observed.borrow_mut().clear();
    let output = record_canonical_text_serialization_v3(
        &compiled,
        &profile,
        id("serialization:large-text"),
        realizations,
        &tokenizer,
    )
    .expect("each bounded item remains valid in a larger complete Context");
    let payload = output.serialized_context().payload();
    assert!(payload.len() > 2 * crate::MAX_CONTEXT_ITEM_BYTES_V2);
    assert_eq!(*tokenizer.observed.borrow(), vec![payload.to_vec()]);
    let selected = output
        .segments()
        .iter()
        .filter_map(|segment| {
            matches!(
                segment.kind(),
                CanonicalContextSegmentKindV2::SelectedItem { .. }
            )
            .then_some(segment)
        })
        .collect::<Vec<_>>();
    assert_eq!(selected.len(), 2);
    for segment in selected {
        let start = usize::try_from(segment.offset()).expect("bounded offset");
        let length = usize::try_from(segment.length()).expect("bounded length");
        assert_eq!(&payload[start..start + length], content.as_bytes());
    }
    output
        .validate_for(&compiled, &profile)
        .expect("complete bounded coverage");
}
