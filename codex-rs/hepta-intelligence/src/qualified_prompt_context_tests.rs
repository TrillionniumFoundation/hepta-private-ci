use super::*;
use crate::prompt_delivery::tests::admitted_registry;
use crate::prompt_delivery::tests::canonical_selection;
use codex_hepta_context_compiler::ContextAdmissionBindingV2;
use codex_hepta_context_compiler::ContextAdmissionRecordV2;
use codex_hepta_context_compiler::ContextAdmissionSnapshotV2;
use codex_hepta_context_compiler::ContextCompilerV2Error;
use codex_hepta_context_compiler::SignedAdmissionSnapshotV2;
use codex_hepta_context_compiler::admission_record_signing_payload_v2;
use codex_hepta_context_compiler::admission_snapshot_signing_payload_v2;
use codex_hepta_context_compiler::developer_policy_framing_digest_v2;
use codex_hepta_context_compiler::prepare_delivery_v2;
use codex_hepta_context_compiler::qualified_codec::CanonicalSerializerIdentityV2;
use codex_hepta_context_compiler::qualified_codec::QualifiedContextProfileV2;
use codex_hepta_context_compiler::qualified_codec::TokenizerIdentityV2;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_prompt_registry::PromptRealizationBindingV2;
use codex_hepta_prompt_registry::final_use_realization_binding;
use ed25519_dalek::Signer as _;
use ed25519_dalek::SigningKey;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("fixture identity")
}
fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
struct FixtureByteCounter;
impl ExactTokenCounterV2 for FixtureByteCounter {
    fn count_exact_tokens(
        &self,
        _identity: &TokenizerIdentityV2,
        bytes: &[u8],
    ) -> Result<u64, ContextCompilerV2Error> {
        u64::try_from(bytes.len()).map_err(|_| ContextCompilerV2Error::Arithmetic)
    }
}

#[test]
fn signed_registry_context_compiles_and_prepares_on_verified_successor() {
    let temporary = tempfile::tempdir().expect("temporary registry");
    let payload = b"Use the approved developer policy.";
    let (mut registry, mut tuple, registry_authority, registry_key, grant_now) =
        admitted_registry(&temporary.path().join("registry"), payload);
    let tokenizer_identity = TokenizerIdentityV2 {
        model_digest: tuple.model_digest,
        provider_id_digest: digest("qualified-provider"),
        provider_model_digest: digest("qualified-provider-model"),
        implementation_digest: digest("fixture-byte-counter"),
        version_digest: digest("fixture-byte-counter-v1"),
        vocabulary_digest: digest("fixture-byte-vocabulary"),
        normalization_policy_digest: digest("fixture-no-normalization"),
    };
    let serializer_identity = CanonicalSerializerIdentityV2 {
        model_digest: tuple.model_digest,
        provider_id_digest: tokenizer_identity.provider_id_digest,
        provider_model_digest: tokenizer_identity.provider_model_digest,
        implementation_digest: digest("developer-policy-serializer"),
        version_digest: digest("developer-policy-v2"),
        framing_digest: developer_policy_framing_digest_v2(),
        template_digest: tuple.template_digest,
        tool_schema_digest: tuple.tool_schema_digest,
    };
    let profile = QualifiedContextProfileV2::new(
        tuple.model_digest,
        tokenizer_identity.provider_id_digest,
        tokenizer_identity.provider_model_digest,
        4096,
        tokenizer_identity.clone(),
        serializer_identity.clone(),
    )
    .expect("bound profile");
    tuple.tokenizer_digest = tokenizer_identity.digest();
    tuple.context_profile_digest = profile.profile().digest();
    let tokenizer = QualifiedExactTokenizerV2::new(tokenizer_identity, FixtureByteCounter)
        .expect("explicit fixture tokenizer");
    let serializer = CanonicalDeveloperPolicySerializerV2::new(serializer_identity)
        .expect("developer serializer");
    let factor = registry
        .registry()
        .expect("registry")
        .factor(&id("factor:verify"))
        .expect("admitted factor")
        .clone();
    let realization = PromptRealizationBindingV2 {
        realization_id: id("realization:verify:qualified"),
        factor_id: factor.factor_id.clone(),
        model_id: tuple.model_id.clone(),
        model_version: tuple.model_version.clone(),
        model_digest: tuple.model_digest,
        tokenizer_digest: tuple.tokenizer_digest,
        template_digest: tuple.template_digest,
        tool_schema_digest: tuple.tool_schema_digest,
        context_profile_digest: tuple.context_profile_digest,
        locale_id: tuple.locale_id.clone(),
        role: PromptRoleV2::DeveloperInstruction,
        payload_digest: Digest32::of_bytes(payload),
        token_cost: u32::try_from(tokenizer.count_tokens(payload).expect("count payload"))
            .expect("bounded count"),
        expires_unix_ms: None,
    };
    let actor = id("publisher:qualified");
    let scope = digest("scope:qualified-publisher");
    let grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "review-authority:prompt".to_owned(),
        authority_epoch: 1,
        grant_id: "qualified-realization-grant".to_owned(),
        nonce: *digest("qualified-realization-nonce").as_array(),
        binding: final_use_realization_binding(&factor, &actor, scope, &realization, None)
            .expect("registered realization binding"),
        not_before_unix_ms: grant_now.saturating_sub(1000),
        expires_at_unix_ms: grant_now + 30_000,
    };
    let signed = SignedFinalUseGrant {
        signature: registry_key
            .sign(&grant.signing_bytes().expect("grant bytes"))
            .to_bytes()
            .to_vec(),
        grant,
    };
    registry
        .register_realization_payload_final_use_v2(
            &registry_authority,
            &signed,
            &actor,
            scope,
            realization,
            payload.to_vec(),
            None,
        )
        .expect("register exact payload");
    let selection = canonical_selection(&registry, &tuple, 100);
    let scope = digest("signed-context-scope");
    let authority_domain = digest("signed-context-authority");
    let root_snapshot = ContextAdmissionSnapshotV2::new(
        id("qualified-root"),
        scope,
        authority_domain,
        100,
        1,
        Vec::new(),
        true,
        None,
    )
    .expect("root snapshot");
    let successor = ContextAdmissionSnapshotV2::new(
        id("qualified-successor"),
        scope,
        authority_domain,
        110,
        2,
        Vec::new(),
        true,
        Some(root_snapshot.snapshot_digest),
    )
    .expect("successor snapshot");
    let selected = &selection.portfolio.selected[0];
    let record = ContextAdmissionRecordV2::new(
        id("qualified-admission"),
        ContextAdmissionBindingV2 {
            item_id: selected.realization.realization_id.clone(),
            role: ContextRoleV2::TrustedInstruction,
            content_digest: selected.realization.payload_digest,
            source_digest: selected.binding_digest,
            generation_vector_digest: selection.portfolio.generation_vector_digest,
            scope_digest: scope,
            authority_domain_digest: authority_domain,
            contains_secret: false,
        },
        90,
        1000,
    )
    .expect("admission record");
    let signing_key = SigningKey::from_bytes(&[71; 32]);
    let issuer = id("qualified-admission-issuer");
    let key_id = id("qualified-admission-key");
    let signed_record = SignedAdmissionRecordV2::new(
        record.clone(),
        issuer.clone(),
        key_id.clone(),
        signing_key
            .sign(&admission_record_signing_payload_v2(
                &issuer, &key_id, &record,
            ))
            .to_bytes(),
    )
    .expect("signed admission");
    let snapshots = [root_snapshot.clone(), successor.clone()]
        .into_iter()
        .map(|snapshot| {
            let signature = signing_key
                .sign(&admission_snapshot_signing_payload_v2(
                    &issuer, &key_id, &snapshot,
                ))
                .to_bytes();
            SignedAdmissionSnapshotV2::new(snapshot, issuer.clone(), key_id.clone(), signature)
                .expect("signed snapshot")
        })
        .collect();
    let verifier = SignedAdmissionVerifierV2::new(
        issuer,
        key_id,
        signing_key.verifying_key().to_bytes(),
        vec![signed_record.clone()],
        snapshots,
    )
    .expect("verification-only authority");
    let lineage = VerifiedSnapshotLineageV2::root(root_snapshot, &verifier).expect("verified root");
    let output = PromptRegistryCompilationRequestV2 {
        compilation_id: id("qualified-compilation"),
        serialization_id: id("qualified-serialization"),
        attachment_id: id("qualified-attachment"),
        registry_model_tuple: tuple,
        context_model_profile: profile.profile().clone(),
        now_unix_ms: 100,
        token_budget: 4096,
        truncation_policy_digest: digest("qualified-truncation"),
    }
    .compile_qualified_v3(
        &registry,
        &selection.portfolio,
        &selection.exercise_request,
        &lineage,
        &verifier,
        vec![signed_record],
        &serializer,
        &tokenizer,
    )
    .expect("compile signed source");
    output.validate().expect("consistent source bundle");
    assert_eq!(output.selected_deliveries[0].payload, payload);
    assert_eq!(output.model_profile, *profile.profile());
    assert!(!output.authority.grants_any());
    let advanced = lineage
        .advance(successor, &verifier)
        .expect("verified successor");
    let preparation = prepare_delivery_v2(
        &output.compiled,
        &output.serialized_context,
        &output.attachment,
        &output.model_profile,
        advanced.current(),
        id("qualified-preparation"),
    )
    .expect("prepare against signed successor");
    preparation
        .validate_for(
            &output.attachment,
            &output.serialized_context,
            &output.model_profile,
        )
        .expect("preparation binding");
}
