use std::collections::BTreeMap;

use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use super::*;
use crate::ContextAdmissionBindingV2;
use crate::ContextAdmissionRecordV2;
use crate::ContextCandidateV2;
use crate::ContextCompilationRequestV2;
use crate::TokenizationReceiptV2;
use crate::build_attachment;
use crate::compile_v2;
use crate::verify_admission_snapshot_v2;
use crate::verify_admission_v2;

#[path = "provider_request_text_tests.rs"]
mod text;

fn id(value: &str) -> StableId {
    StableId::new(value).unwrap_or_else(|error| panic!("valid id {value}: {error}"))
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

#[derive(Clone, Copy, Debug)]
struct ByteTokenizer;

impl ExactTokenizerV2 for ByteTokenizer {
    fn tokenizer_digest(&self) -> Digest32 {
        digest("context-tokenizer")
    }

    fn count_tokens(&self, bytes: &[u8]) -> Result<u64, ContextCompilerV2Error> {
        Ok(u64::try_from(bytes.len()).unwrap_or(u64::MAX))
    }
}

#[derive(Clone, Debug)]
struct FinalByteTokenizer {
    provider: String,
    model: String,
}

impl ExactProviderRequestTokenizerV2 for FinalByteTokenizer {
    fn identity(&self) -> Result<ExactTokenizerIdentityV2, ProviderRequestProofErrorV2> {
        ExactTokenizerIdentityV2::new(
            self.provider.clone(),
            self.model.clone(),
            "test-tokenizer-1.0.0",
            digest("tokenizer-binary"),
            digest("tokenizer-vocabulary"),
            digest("normalization-none"),
        )
    }

    fn count_final_request_tokens(
        &self,
        final_request: &[u8],
    ) -> Result<u64, ProviderRequestProofErrorV2> {
        Ok(u64::try_from(final_request.len()).unwrap_or(u64::MAX))
    }
}

#[derive(Clone, Copy, Debug)]
struct AdmissionVerifier;

impl ContextAdmissionVerifierV2 for AdmissionVerifier {
    fn verifier_digest(&self) -> Digest32 {
        digest("admission-verifier")
    }

    fn verify_record(&self, record: &ContextAdmissionRecordV2) -> bool {
        record.validate_shape().is_ok()
    }

    fn verify_snapshot(&self, snapshot: &ContextAdmissionSnapshotV2) -> bool {
        snapshot.validate_shape().is_ok()
    }
}

fn profile() -> ContextModelProfileV2 {
    ContextModelProfileV2 {
        model_digest: digest("model-profile"),
        provider_id_digest: digest("provider-a"),
        provider_model_digest: digest("model-a"),
        tokenizer_digest: digest("context-tokenizer"),
        serializer_digest: digest("canonical-serializer"),
        template_digest: digest("template"),
        tool_schema_digest: digest("tool-schema"),
        maximum_context_tokens: 16_384,
    }
}

fn snapshot(
    snapshot_id: &str,
    observed_unix_ms: u64,
    revocation_epoch: u64,
    predecessor: Option<Digest32>,
    revoked: Vec<StableId>,
) -> ContextAdmissionSnapshotV2 {
    ContextAdmissionSnapshotV2::new(
        id(snapshot_id),
        digest("scope"),
        digest("authority-domain"),
        observed_unix_ms,
        revocation_epoch,
        revoked,
        /*revocation_set_complete*/ true,
        predecessor,
    )
    .unwrap_or_else(|error| panic!("valid snapshot: {error}"))
}

fn verified_snapshot() -> VerifiedAdmissionSnapshotV2 {
    verify_admission_snapshot_v2(
        snapshot(
            "snapshot:1",
            /*observed_unix_ms*/ 10,
            /*revocation_epoch*/ 1,
            /*predecessor*/ None,
            Vec::new(),
        ),
        &AdmissionVerifier,
    )
    .unwrap_or_else(|error| panic!("verified snapshot: {error}"))
}

fn candidate(
    item_id: &str,
    role: ContextRoleV2,
    content: &[u8],
    snapshot: &VerifiedAdmissionSnapshotV2,
) -> (ContextCandidateV2, ContextRealizedItemV2) {
    let item_id = id(item_id);
    let tokenization =
        TokenizationReceiptV2::from_exact_bytes(item_id.clone(), content, &ByteTokenizer)
            .unwrap_or_else(|error| panic!("tokenization: {error}"));
    let admission = ContextAdmissionRecordV2::new(
        id(&format!("admission:{}", item_id.as_str())),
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
        /*issued_unix_ms*/ 1,
        /*expires_unix_ms*/ 10_000,
    )
    .unwrap_or_else(|error| panic!("admission record: {error}"));
    let admission = verify_admission_v2(admission, snapshot, &AdmissionVerifier)
        .unwrap_or_else(|_| panic!("verified admission"));
    (
        ContextCandidateV2 {
            item_id: item_id.clone(),
            role,
            content_digest: Digest32::of_bytes(content),
            source_digest: digest(&format!("source:{}", item_id.as_str())),
            generation_vector_digest: digest("generation-vector"),
            tokenization,
            expected_value: FixedQ32::ONE,
            admission,
        },
        ContextRealizedItemV2 {
            item_id,
            role,
            content: content.to_vec(),
        },
    )
}

struct Fixture {
    compiled: CompiledContextV2,
    canonical: CanonicalSerializedContextV2,
    attachment: ContextAttachmentV2,
    predecessor: VerifiedAdmissionSnapshotV2,
    successor: VerifiedAdmissionSnapshotSuccessorV2,
    selected: BTreeMap<StableId, Digest32>,
}

fn fixture() -> Fixture {
    let predecessor = verified_snapshot();
    let (candidate, realization) = candidate(
        "item:developer",
        ContextRoleV2::TrustedInstruction,
        b"alpha",
        &predecessor,
    );
    let compiled = compile_v2(ContextCompilationRequestV2 {
        compilation_id: id("compilation:provider-bound"),
        objective_digest: digest("objective"),
        prompt_portfolio_digest: digest("portfolio"),
        generation_vector_digest: digest("generation-vector"),
        scope_digest: digest("scope"),
        authority_domain_digest: digest("authority-domain"),
        admission_verifier_digest: digest("admission-verifier"),
        model_profile: profile(),
        token_budget: 16_384,
        truncation_policy_digest: digest("truncation-policy"),
        candidates: vec![candidate],
        mandatory_groups: Vec::new(),
    })
    .unwrap_or_else(|_| panic!("compile"));
    let canonical = record_canonical_serialization_v2(
        &compiled,
        &profile(),
        id("serialization:canonical"),
        vec![realization],
        &ByteTokenizer,
    )
    .unwrap_or_else(|error| panic!("canonical serialization: {error}"));
    let attachment = build_attachment(
        &compiled,
        canonical.serialized_context(),
        &profile(),
        &predecessor,
        id("attachment:canonical"),
    )
    .unwrap_or_else(|error| panic!("attachment: {error}"));
    let successor_raw = snapshot(
        "snapshot:2",
        /*observed_unix_ms*/ 20,
        /*revocation_epoch*/ 2,
        Some(predecessor.snapshot_digest()),
        Vec::new(),
    );
    let successor = verify_typed_admission_snapshot_successor_v2(
        successor_raw,
        &predecessor,
        &AdmissionVerifier,
    )
    .unwrap_or_else(|error| panic!("successor: {error}"));
    let selected = BTreeMap::from([(id("item:developer"), digest("alpha"))]);
    Fixture {
        compiled,
        canonical,
        attachment,
        predecessor,
        successor,
        selected,
    }
}

fn segment(
    final_request: &[u8],
    offset: usize,
    length: usize,
    kind: ProviderRequestSegmentKindV2,
) -> ProviderRequestSegmentV2 {
    ProviderRequestSegmentV2 {
        offset: u64::try_from(offset).unwrap_or(u64::MAX),
        length: u64::try_from(length).unwrap_or(u64::MAX),
        encoded_digest: Digest32::of_bytes(&final_request[offset..offset + length]),
        kind,
    }
}

fn exact_request_proof(fixture: &Fixture) -> ProviderFinalRequestProofV2 {
    let final_request = b"prefix-alpha-suffix";
    let selected_start = b"prefix-".len();
    let selected_len = b"alpha".len();
    let suffix_start = selected_start + selected_len;
    let segments = vec![
        segment(
            final_request,
            /*offset*/ 0,
            selected_start,
            ProviderRequestSegmentKindV2::TypedFraming {
                framing_type: id("responses-json-prefix"),
                framing_policy_digest: digest("responses-json-v1"),
            },
        ),
        segment(
            final_request,
            selected_start,
            selected_len,
            ProviderRequestSegmentKindV2::SelectedContextItem {
                item_id: id("item:developer"),
                source_content_digest: digest("alpha"),
            },
        ),
        segment(
            final_request,
            suffix_start,
            final_request.len() - suffix_start,
            ProviderRequestSegmentKindV2::HostCanonicalMaterial {
                material_type: id("responses-json-suffix"),
                semantic_digest: digest("host-request-semantics"),
            },
        ),
    ];
    ProviderFinalRequestProofV2::from_exact_request(
        id("proof:provider-request"),
        fixture.attachment.attachment_digest(),
        fixture
            .canonical
            .serialized_context()
            .receipt()
            .payload_digest(),
        fixture.canonical.coverage_digest(),
        digest("wire-semantic-request"),
        final_request,
        segments,
        &fixture.selected,
        &FinalByteTokenizer {
            provider: "provider-a".to_owned(),
            model: "model-a".to_owned(),
        },
        /*prepared_at_unix_ms*/ 30,
    )
    .unwrap_or_else(|error| panic!("provider request proof: {error}"))
}

#[test]
fn compiler_owned_canonical_serializer_is_order_independent_and_fully_covered() {
    let predecessor = verified_snapshot();
    let (candidate_a, realization_a) = candidate(
        "item:a",
        ContextRoleV2::TrustedInstruction,
        b"alpha",
        &predecessor,
    );
    let (candidate_b, realization_b) =
        candidate("item:b", ContextRoleV2::Schema, b"beta", &predecessor);
    let compiled = compile_v2(ContextCompilationRequestV2 {
        compilation_id: id("compilation:canonical"),
        objective_digest: digest("objective"),
        prompt_portfolio_digest: digest("portfolio"),
        generation_vector_digest: digest("generation-vector"),
        scope_digest: digest("scope"),
        authority_domain_digest: digest("authority-domain"),
        admission_verifier_digest: digest("admission-verifier"),
        model_profile: profile(),
        token_budget: 16_384,
        truncation_policy_digest: digest("truncation-policy"),
        candidates: vec![candidate_b, candidate_a],
        mandatory_groups: Vec::new(),
    })
    .expect("compile");
    let left = record_canonical_serialization_v2(
        &compiled,
        &profile(),
        id("serialization:canonical"),
        vec![realization_a.clone(), realization_b.clone()],
        &ByteTokenizer,
    )
    .expect("left canonical serialization");
    let right = record_canonical_serialization_v2(
        &compiled,
        &profile(),
        id("serialization:canonical"),
        vec![realization_b, realization_a],
        &ByteTokenizer,
    )
    .expect("right canonical serialization");

    assert_eq!(left, right);
    assert_eq!(
        left.segments()
            .iter()
            .map(CanonicalContextSegmentV2::length)
            .sum::<u64>(),
        u64::try_from(left.serialized_context().payload().len()).unwrap_or(u64::MAX)
    );
    assert_eq!(
        left.segments()
            .iter()
            .filter(|segment| matches!(
                segment.kind(),
                CanonicalContextSegmentKindV2::SelectedItem { .. }
            ))
            .count(),
        2
    );
}

#[test]
fn final_request_segment_map_rejects_gaps_duplicates_and_digest_tampering() {
    let fixture = fixture();
    let final_request = b"prefix-alpha-suffix";
    let selected_start = b"prefix-".len();
    let selected_len = b"alpha".len();
    let suffix_start = selected_start + selected_len;
    let framing = ProviderRequestSegmentKindV2::TypedFraming {
        framing_type: id("framing"),
        framing_policy_digest: digest("framing-policy"),
    };
    let selected = ProviderRequestSegmentKindV2::SelectedContextItem {
        item_id: id("item:developer"),
        source_content_digest: digest("alpha"),
    };
    let host = ProviderRequestSegmentKindV2::HostCanonicalMaterial {
        material_type: id("host-material"),
        semantic_digest: digest("host-semantics"),
    };

    let gap = vec![
        segment(
            final_request,
            /*offset*/ 0,
            selected_start - 1,
            framing.clone(),
        ),
        segment(
            final_request,
            selected_start,
            selected_len,
            selected.clone(),
        ),
        segment(
            final_request,
            suffix_start,
            final_request.len() - suffix_start,
            host.clone(),
        ),
    ];
    assert_eq!(
        ProviderRequestSegmentMapV2::verify(final_request, gap, &fixture.selected),
        Err(ProviderRequestProofErrorV2::IncompleteSegmentCoverage)
    );

    let duplicate = vec![
        segment(final_request, /*offset*/ 0, selected_start, framing),
        segment(
            final_request,
            selected_start,
            /*length*/ 2,
            selected.clone(),
        ),
        segment(
            final_request,
            selected_start + 2,
            /*length*/ 3,
            selected,
        ),
        segment(
            final_request,
            suffix_start,
            final_request.len() - suffix_start,
            host,
        ),
    ];
    assert_eq!(
        ProviderRequestSegmentMapV2::verify(final_request, duplicate, &fixture.selected),
        Err(ProviderRequestProofErrorV2::SelectedSetMismatch)
    );

    let mut proof = exact_request_proof(&fixture);
    proof.tokenization.final_request_digest = digest("tampered-final-request");
    assert_eq!(
        proof.validate_for(final_request),
        Err(ProviderRequestProofErrorV2::FinalRequestMismatch)
    );
}

#[test]
fn typed_snapshot_successor_rejects_reset_and_revocation_resurrection() {
    let predecessor = verified_snapshot();
    let reset = snapshot(
        "snapshot:reset",
        /*observed_unix_ms*/ 20,
        /*revocation_epoch*/ 2,
        /*predecessor*/ None,
        Vec::new(),
    );
    assert!(
        verify_typed_admission_snapshot_successor_v2(reset, &predecessor, &AdmissionVerifier)
            .is_err()
    );

    let revoked = verify_admission_snapshot_v2(
        snapshot(
            "snapshot:revoked",
            /*observed_unix_ms*/ 20,
            /*revocation_epoch*/ 2,
            /*predecessor*/ None,
            vec![id("admission:item:developer")],
        ),
        &AdmissionVerifier,
    )
    .expect("verified revoked predecessor");
    let resurrection = snapshot(
        "snapshot:resurrection",
        /*observed_unix_ms*/ 30,
        /*revocation_epoch*/ 3,
        Some(revoked.snapshot_digest()),
        Vec::new(),
    );
    assert!(
        verify_typed_admission_snapshot_successor_v2(resurrection, &revoked, &AdmissionVerifier,)
            .is_err()
    );
}

#[test]
fn exact_final_request_identity_is_durable_and_receipt_bound() {
    let fixture = fixture();
    fixture
        .successor
        .validate_for(&fixture.predecessor)
        .expect("typed successor witness");
    let proof = exact_request_proof(&fixture);
    let preparation = prepare_provider_bound_delivery_v2(
        &fixture.compiled,
        fixture.canonical.serialized_context(),
        &fixture.attachment,
        &profile(),
        &fixture.successor,
        proof,
        id("preparation:provider-bound"),
    )
    .expect("provider-bound preparation");
    let record = preparation.to_record();
    record.validate().expect("durable preparation record");
    assert_eq!(record.provider_id, "provider-a");
    assert_eq!(record.model, "model-a");
    assert_eq!(record.tokenizer_version, "test-tokenizer-1.0.0");
    assert_eq!(record.final_request_digest, digest("prefix-alpha-suffix"));
    assert_eq!(record.wire_semantic_digest, digest("wire-semantic-request"));
    assert_ne!(record.final_request_digest, record.wire_semantic_digest);

    let receipt = ProviderBoundDeliveryReceiptV2::observe_record(
        &record,
        id("attempt:1"),
        id("request-binding:1"),
        ProviderBoundTerminalV2::Completed {
            terminal_evidence_digest: digest("terminal-evidence"),
        },
        /*observed_at_unix_ms*/ 40,
    )
    .expect("terminal receipt");
    receipt
        .validate_for_record(&record)
        .expect("receipt remains preparation-bound");

    let mut tampered = record;
    tampered.token_count = tampered.token_count.saturating_add(1);
    assert!(tampered.validate().is_err());
    assert!(receipt.validate_for_record(&tampered).is_err());
}

#[test]
fn unicode_control_and_large_exact_requests_are_counted_over_the_actual_bytes() {
    let tokenizer = FinalByteTokenizer {
        provider: "provider-unicode".to_owned(),
        model: "model-unicode".to_owned(),
    };
    let unicode = "{\"input\":\"東京\\n🦀\\u0000\"}".as_bytes();
    let receipt = ProviderFinalRequestTokenizationV2::from_exact_bytes(unicode, &tokenizer)
        .expect("encoded unicode/control request");
    assert_eq!(
        receipt.final_request_bytes(),
        u64::try_from(unicode.len()).unwrap_or(u64::MAX)
    );
    assert_eq!(
        receipt.token_count(),
        u64::try_from(unicode.len()).unwrap_or(u64::MAX)
    );

    let large = vec![b'x'; 2 * 1024 * 1024];
    let large_receipt = ProviderFinalRequestTokenizationV2::from_exact_bytes(&large, &tokenizer)
        .expect("bounded large request");
    assert_eq!(large_receipt.final_request_bytes(), 2 * 1024 * 1024);
}

#[test]
fn final_request_receipt_changes_after_a_single_byte_mutation() {
    let tokenizer = FinalByteTokenizer {
        provider: "provider-mutation-test".to_owned(),
        model: "model-mutation-test".to_owned(),
    };
    for length in 1..4096 {
        let mut body: Vec<_> = (0..=u8::MAX).cycle().skip(length).take(length).collect();
        let before = ProviderFinalRequestTokenizationV2::from_exact_bytes(&body, &tokenizer)
            .expect("original receipt");
        let index = body.len() / 2;
        let change = u8::try_from(1 + length % usize::from(u8::MAX)).expect("nonzero byte");
        body[index] = body[index].wrapping_add(change);
        let after = ProviderFinalRequestTokenizationV2::from_exact_bytes(&body, &tokenizer)
            .expect("mutated receipt");
        assert_ne!(
            before.final_request_digest(),
            after.final_request_digest(),
            "length {length}"
        );
        assert_ne!(
            before.receipt_digest(),
            after.receipt_digest(),
            "length {length}"
        );
    }
}

fn proof_with_tokenizer(
    fixture: &Fixture,
    tokenizer: &impl ExactProviderRequestTokenizerV2,
) -> ProviderFinalRequestProofV2 {
    let final_request = b"prefix-alpha-suffix";
    let selected_start = b"prefix-".len();
    let selected_len = b"alpha".len();
    let suffix_start = selected_start + selected_len;
    let segments = vec![
        segment(
            final_request,
            /*offset*/ 0,
            selected_start,
            ProviderRequestSegmentKindV2::TypedFraming {
                framing_type: id("responses-json-prefix"),
                framing_policy_digest: digest("responses-json-v1"),
            },
        ),
        segment(
            final_request,
            selected_start,
            selected_len,
            ProviderRequestSegmentKindV2::SelectedContextItem {
                item_id: id("item:developer"),
                source_content_digest: digest("alpha"),
            },
        ),
        segment(
            final_request,
            suffix_start,
            final_request.len() - suffix_start,
            ProviderRequestSegmentKindV2::HostCanonicalMaterial {
                material_type: id("responses-json-suffix"),
                semantic_digest: digest("host-request-semantics"),
            },
        ),
    ];
    ProviderFinalRequestProofV2::from_exact_request(
        id("proof:provider-request"),
        fixture.attachment.attachment_digest(),
        fixture
            .canonical
            .serialized_context()
            .receipt()
            .payload_digest(),
        fixture.canonical.coverage_digest(),
        digest("wire-semantic-request"),
        final_request,
        segments,
        &fixture.selected,
        tokenizer,
        /*prepared_at_unix_ms*/ 30,
    )
    .unwrap_or_else(|error| panic!("provider request proof: {error}"))
}

fn preparation_with(
    fixture: &Fixture,
    proof: ProviderFinalRequestProofV2,
) -> Result<ProviderBoundDeliveryPreparationV2, ProviderRequestProofErrorV2> {
    prepare_provider_bound_delivery_v2(
        &fixture.compiled,
        fixture.canonical.serialized_context(),
        &fixture.attachment,
        &profile(),
        &fixture.successor,
        proof,
        id("preparation:checked"),
    )
}

#[test]
fn canonical_serialization_rejects_duplicate_realizations() {
    let fixture = fixture();
    let (_, realization) = candidate(
        "item:developer",
        ContextRoleV2::TrustedInstruction,
        b"alpha",
        &fixture.predecessor,
    );
    assert!(
        record_canonical_serialization_v2(
            &fixture.compiled,
            &profile(),
            id("serialization:duplicate"),
            vec![realization.clone(), realization],
            &ByteTokenizer,
        )
        .is_err()
    );
}

struct OversizedTokenCount;

impl ExactProviderRequestTokenizerV2 for OversizedTokenCount {
    fn identity(&self) -> Result<ExactTokenizerIdentityV2, ProviderRequestProofErrorV2> {
        FinalByteTokenizer {
            provider: "provider-a".to_owned(),
            model: "model-a".to_owned(),
        }
        .identity()
    }
    fn count_final_request_tokens(
        &self,
        _bytes: &[u8],
    ) -> Result<u64, ProviderRequestProofErrorV2> {
        Ok(profile().maximum_context_tokens + 1)
    }
}

#[test]
fn provider_preparation_checks_model_identity_and_final_token_budget() {
    let fixture = fixture();
    for (provider, model) in [("other-provider", "model-a"), ("provider-a", "other-model")] {
        let proof = proof_with_tokenizer(
            &fixture,
            &FinalByteTokenizer {
                provider: provider.to_owned(),
                model: model.to_owned(),
            },
        );
        assert_eq!(
            preparation_with(&fixture, proof),
            Err(ProviderRequestProofErrorV2::Context(
                ContextCompilerV2Error::ProviderModelProfileMismatch
            )),
        );
    }
    let proof = proof_with_tokenizer(&fixture, &OversizedTokenCount);
    assert_eq!(
        preparation_with(&fixture, proof),
        Err(
            ProviderRequestProofErrorV2::FinalRequestTokenBudgetExceeded {
                token_count: profile().maximum_context_tokens + 1,
                token_budget: profile().maximum_context_tokens,
            }
        ),
    );
}

#[test]
fn provider_preparation_requires_the_attachment_snapshot_successor() {
    let fixture = fixture();
    let other = verify_admission_snapshot_v2(
        snapshot(
            "snapshot:other",
            /*observed_unix_ms*/ 11,
            /*revocation_epoch*/ 1,
            /*predecessor*/ None,
            Vec::new(),
        ),
        &AdmissionVerifier,
    )
    .expect("separate verified predecessor");
    let successor = verify_typed_admission_snapshot_successor_v2(
        snapshot(
            "snapshot:other-successor",
            /*observed_unix_ms*/ 21,
            /*revocation_epoch*/ 2,
            Some(other.snapshot_digest()),
            Vec::new(),
        ),
        &other,
        &AdmissionVerifier,
    )
    .expect("separate verified successor");
    assert_eq!(
        prepare_provider_bound_delivery_v2(
            &fixture.compiled,
            fixture.canonical.serialized_context(),
            &fixture.attachment,
            &profile(),
            &successor,
            exact_request_proof(&fixture),
            id("preparation:wrong-predecessor"),
        ),
        Err(ProviderRequestProofErrorV2::SnapshotPredecessorMismatch),
    );
}

#[test]
fn canonical_serialization_reports_equal_count_duplicate_realizations() {
    let predecessor = verified_snapshot();
    let (candidate_a, realization_a) = candidate(
        "item:a",
        ContextRoleV2::TrustedInstruction,
        b"alpha",
        &predecessor,
    );
    let (candidate_b, _) = candidate("item:b", ContextRoleV2::Schema, b"beta", &predecessor);
    let compiled = compile_v2(ContextCompilationRequestV2 {
        compilation_id: id("compilation:equal-count-duplicate"),
        objective_digest: digest("objective"),
        prompt_portfolio_digest: digest("portfolio"),
        generation_vector_digest: digest("generation-vector"),
        scope_digest: digest("scope"),
        authority_domain_digest: digest("authority-domain"),
        admission_verifier_digest: digest("admission-verifier"),
        model_profile: profile(),
        token_budget: profile().maximum_context_tokens,
        truncation_policy_digest: digest("truncation-policy"),
        candidates: vec![candidate_a, candidate_b],
        mandatory_groups: Vec::new(),
    })
    .expect("compile two selected items");
    let duplicate_realizations = vec![realization_a.clone(), realization_a];
    assert_eq!(
        compiled.receipt().selected_item_ids().len(),
        duplicate_realizations.len(),
    );
    assert_eq!(
        record_canonical_serialization_v2(
            &compiled,
            &profile(),
            id("serialization:equal-count-duplicate"),
            duplicate_realizations,
            &ByteTokenizer,
        ),
        Err(ProviderRequestProofErrorV2::Context(
            ContextCompilerV2Error::DuplicateRealization("item:a".to_owned())
        )),
    );
}

struct ExactBudgetTokenCount;

impl ExactProviderRequestTokenizerV2 for ExactBudgetTokenCount {
    fn identity(&self) -> Result<ExactTokenizerIdentityV2, ProviderRequestProofErrorV2> {
        FinalByteTokenizer {
            provider: "provider-a".to_owned(),
            model: "model-a".to_owned(),
        }
        .identity()
    }

    fn count_final_request_tokens(
        &self,
        _bytes: &[u8],
    ) -> Result<u64, ProviderRequestProofErrorV2> {
        Ok(profile().maximum_context_tokens)
    }
}

#[test]
fn provider_preparation_accepts_exact_final_token_budget() {
    let fixture = fixture();
    let proof = proof_with_tokenizer(&fixture, &ExactBudgetTokenCount);
    let preparation = preparation_with(&fixture, proof.clone())
        .expect("final request exactly at the model token budget");
    assert_eq!(preparation.final_request_proof(), &proof);
    assert_eq!(
        preparation
            .final_request_proof()
            .tokenization()
            .token_count(),
        profile().maximum_context_tokens,
    );
}

struct VerifiedDeliveryFixture {
    reject: bool,
    recorded_at_unix_ms: u64,
}

impl crate::ContextProviderDeliveryVerifierV2 for VerifiedDeliveryFixture {
    fn verifier_digest(&self) -> Digest32 {
        digest("delivery-verifier")
    }

    fn verify_delivery(
        &self,
        receipt: &codex_hepta_contracts::ProviderInvocationReceipt,
        preparation: &crate::ContextDeliveryPreparationV2,
    ) -> Result<crate::ContextProviderDeliveryDecisionV2, String> {
        if self.reject {
            return Err("fixture verifier rejected the receipt".to_owned());
        }
        let expected = codex_hepta_contracts::Sha256Digest::for_bytes(
            preparation.preparation_digest().as_array(),
        );
        if receipt
            .intent
            .binding
            .ephemeral_input_witness_sha256
            .as_ref()
            != Some(&expected)
        {
            return Err("fixture preparation witness mismatch".to_owned());
        }
        Ok(crate::ContextProviderDeliveryDecisionV2 {
            evidence_digest: digest("verified-delivery-evidence"),
            recorded_at_unix_ms: self.recorded_at_unix_ms,
        })
    }
}

fn provider_evidence(
    fixture: &Fixture,
    preparation: &ProviderBoundDeliveryPreparationV2,
    wire: codex_hepta_contracts::Sha256Digest,
) -> codex_hepta_contracts::ProviderInvocationReceipt {
    use codex_hepta_contracts::PROVIDER_EVIDENCE_SCHEMA_VERSION;
    use codex_hepta_contracts::ProviderInvocationIntent;
    use codex_hepta_contracts::ProviderInvocationReceipt;
    use codex_hepta_contracts::ProviderRequestBinding;
    use codex_hepta_contracts::ProviderRequestKind;
    use codex_hepta_contracts::ProviderTerminal;
    use codex_hepta_contracts::ProviderTransport;
    use codex_hepta_contracts::Sha256Digest;
    let binding = ProviderRequestBinding {
        schema_version: PROVIDER_EVIDENCE_SCHEMA_VERSION,
        thread_id: "thread-1".to_owned(),
        turn_id: "turn-1".to_owned(),
        host_request_binding_id_sha256: Sha256Digest::for_bytes(b"host-request"),
        request_kind: ProviderRequestKind::Turn,
        provider_id: "provider-a".to_owned(),
        provider_config_sha256: Sha256Digest::for_bytes(b"provider-config"),
        model: "model-a".to_owned(),
        transport: ProviderTransport::Http,
        endpoint_sha256: Sha256Digest::for_bytes(b"/responses"),
        logical_request_sha256: Sha256Digest::for_bytes(b"logical-request"),
        wire_semantic_sha256: wire,
        ephemeral_input_sha256: Some(Sha256Digest::for_bytes(
            fixture.canonical.serialized_context().payload(),
        )),
        ephemeral_input_witness_sha256: Some(Sha256Digest::for_bytes(
            preparation
                .context_preparation()
                .preparation_digest()
                .as_array(),
        )),
        previous_response_id_sha256: None,
        generate: true,
    };
    ProviderInvocationReceipt::new(
        ProviderInvocationIntent::for_host_attempt_id("host-attempt-1", binding),
        ProviderTerminal::Completed {
            response_id_sha256: Sha256Digest::for_bytes(b"response"),
            response_items_sha256: Sha256Digest::for_bytes(b"items"),
            token_usage_sha256: Sha256Digest::for_bytes(b"usage"),
            end_turn: Some(true),
        },
    )
}

#[test]
fn verified_provider_delivery_binds_owner_evidence_to_the_final_request_proof() {
    use crate::observe_provider_bound_delivery_v2;
    use codex_hepta_contracts::Sha256Digest;
    let fixture = fixture();
    let preparation =
        preparation_with(&fixture, exact_request_proof(&fixture)).expect("preparation");
    let evidence = provider_evidence(
        &fixture,
        &preparation,
        Sha256Digest::for_bytes(b"wire-semantic-request"),
    );
    let receipt = observe_provider_bound_delivery_v2(
        &preparation,
        &fixture.compiled,
        &fixture.canonical,
        &fixture.attachment,
        &profile(),
        id("delivery:verified"),
        &evidence,
        &VerifiedDeliveryFixture {
            reject: false,
            recorded_at_unix_ms: 31,
        },
        /*observed_unix_ms*/ 32,
    )
    .expect("verified provider-bound delivery");
    receipt
        .validate_for(
            &preparation,
            &fixture.compiled,
            &fixture.canonical,
            &fixture.attachment,
            &profile(),
        )
        .expect("bound receipt");
    assert_eq!(
        receipt.preparation_digest(),
        preparation.preparation_digest()
    );
    assert!(!receipt.authority().grants_any());
    assert!(!receipt.receipt_digest().is_zero());

    let wrong_wire = provider_evidence(
        &fixture,
        &preparation,
        Sha256Digest::for_bytes(b"other-wire"),
    );
    assert_eq!(
        observe_provider_bound_delivery_v2(
            &preparation,
            &fixture.compiled,
            &fixture.canonical,
            &fixture.attachment,
            &profile(),
            id("delivery:wrong-wire"),
            &wrong_wire,
            &VerifiedDeliveryFixture {
                reject: false,
                recorded_at_unix_ms: 31
            },
            /*observed_unix_ms*/ 32,
        ),
        Err(ProviderRequestProofErrorV2::FinalRequestMismatch),
    );
    assert!(
        observe_provider_bound_delivery_v2(
            &preparation,
            &fixture.compiled,
            &fixture.canonical,
            &fixture.attachment,
            &profile(),
            id("delivery:rejected-evidence"),
            &evidence,
            &VerifiedDeliveryFixture {
                reject: true,
                recorded_at_unix_ms: 31
            },
            /*observed_unix_ms*/ 32,
        )
        .is_err()
    );
}

#[test]
fn verified_provider_delivery_rejects_owner_evidence_before_final_request_preparation() {
    use codex_hepta_contracts::Sha256Digest;

    let fixture = fixture();
    let preparation = preparation_with(&fixture, exact_request_proof(&fixture))
        .expect("provider-bound preparation");
    assert_eq!(preparation.final_request_proof().prepared_at_unix_ms(), 30);
    let evidence = provider_evidence(
        &fixture,
        &preparation,
        Sha256Digest::for_bytes(b"wire-semantic-request"),
    );
    let verifier = VerifiedDeliveryFixture {
        reject: false,
        recorded_at_unix_ms: 29,
    };
    // This is a valid context-only receipt: its record follows the admission
    // snapshot. The final provider request adds the later preparation boundary.
    crate::observe_delivery(
        preparation.context_preparation(),
        &fixture.attachment,
        fixture.canonical.serialized_context(),
        &profile(),
        id("delivery:context-only-before-request"),
        &evidence,
        &verifier,
        /*observed_unix_ms*/ 32,
    )
    .expect("earlier context-only boundary");
    assert_eq!(
        crate::observe_provider_bound_delivery_v2(
            &preparation,
            &fixture.compiled,
            &fixture.canonical,
            &fixture.attachment,
            &profile(),
            id("delivery:owner-evidence-before-request"),
            &evidence,
            &verifier,
            /*observed_unix_ms*/ 32,
        ),
        Err(ProviderRequestProofErrorV2::InvalidTime),
    );
}

#[test]
fn canonical_context_segment_map_rejects_gap_overlap_length_and_digest_mutations() {
    let fixture = fixture();
    let canonical = &fixture.canonical;
    for index in 0..canonical.segments.len() {
        let mut gap = canonical.clone();
        gap.segments[index].offset += 1;
        assert!(
            gap.validate_for(&fixture.compiled, &profile()).is_err(),
            "gap at segment {index}"
        );

        if let Some(offset) = canonical.segments[index].offset.checked_sub(1) {
            let mut overlap = canonical.clone();
            overlap.segments[index].offset = offset;
            assert!(
                overlap.validate_for(&fixture.compiled, &profile()).is_err(),
                "overlap at segment {index}"
            );
        }

        let mut length = canonical.clone();
        length.segments[index].length += 1;
        assert!(
            length.validate_for(&fixture.compiled, &profile()).is_err(),
            "length at segment {index}"
        );

        let mut digest_mutation = canonical.clone();
        digest_mutation.segments[index].encoded_digest =
            digest(&format!("segment-mutation:{index}"));
        assert!(
            digest_mutation
                .validate_for(&fixture.compiled, &profile())
                .is_err(),
            "digest at segment {index}"
        );
    }
}

struct AppendingContextFixture;

impl ContextSerializerV2 for AppendingContextFixture {
    fn serializer_digest(&self) -> Digest32 {
        profile().serializer_digest
    }
    fn template_digest(&self) -> Digest32 {
        profile().template_digest
    }
    fn tool_schema_digest(&self) -> Digest32 {
        profile().tool_schema_digest
    }

    fn serialize(
        &self,
        items: &[ContextRealizedItemV2],
    ) -> Result<Vec<u8>, ContextCompilerV2Error> {
        let mut payload = items
            .iter()
            .flat_map(|item| item.content.iter().copied())
            .collect::<Vec<_>>();
        payload.extend_from_slice(b"UNDECLARED");
        Ok(payload)
    }
}

#[test]
fn canonical_serialization_uses_only_declared_context_items() {
    let fixture = fixture();
    let (_, realization) = candidate(
        "item:developer",
        ContextRoleV2::TrustedInstruction,
        b"alpha",
        &fixture.predecessor,
    );
    let caller_serialized = record_serialization(
        &fixture.compiled,
        &profile(),
        id("serialization:caller-appended-fixture"),
        vec![realization.clone()],
        &AppendingContextFixture,
        &ByteTokenizer,
    )
    .expect("caller-controlled serializer fixture");
    assert!(caller_serialized.payload().ends_with(b"UNDECLARED"));
    let canonical = record_canonical_serialization_v2(
        &fixture.compiled,
        &profile(),
        id("serialization:compiler-owned-fixture"),
        vec![realization],
        &ByteTokenizer,
    )
    .expect("compiler-owned canonical serializer");
    assert!(
        !canonical
            .serialized_context()
            .payload()
            .windows(b"UNDECLARED".len())
            .any(|window| window == b"UNDECLARED")
    );
    canonical
        .validate_for(&fixture.compiled, &profile())
        .expect("canonical context");
}
