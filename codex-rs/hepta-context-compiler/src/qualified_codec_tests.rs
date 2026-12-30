use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::ContextRealizedItemV2;
use crate::ContextRoleV2;
use crate::ContextSerializerV2;
use crate::ExactTokenizerV2;

use super::CanonicalContextSerializerV2;
use super::CanonicalSerializerIdentityV2;
use super::ExactTokenCounterV2;
use super::QualifiedContextProfileV2;
use super::QualifiedExactTokenizerV2;
use super::TokenizerIdentityV2;

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn id(value: &str) -> StableId {
    StableId::new(value.to_owned()).unwrap_or_else(|error| panic!("valid id: {error:?}"))
}

fn tokenizer_identity() -> TokenizerIdentityV2 {
    TokenizerIdentityV2 {
        model_digest: digest("model"),
        provider_id_digest: digest("provider"),
        provider_model_digest: digest("provider-model"),
        implementation_digest: digest("tokenizer-binary"),
        version_digest: digest("tokenizer-version"),
        vocabulary_digest: digest("vocabulary"),
        normalization_policy_digest: digest("normalization"),
    }
}

fn serializer_identity() -> CanonicalSerializerIdentityV2 {
    CanonicalSerializerIdentityV2 {
        model_digest: digest("model"),
        provider_id_digest: digest("provider"),
        provider_model_digest: digest("provider-model"),
        implementation_digest: digest("serializer-binary"),
        version_digest: digest("serializer-version"),
        framing_digest: digest("framing-v2"),
        template_digest: digest("template"),
        tool_schema_digest: digest("tool-schema"),
    }
}

#[derive(Clone, Copy)]
struct ByteCounter;

impl ExactTokenCounterV2 for ByteCounter {
    fn count_exact_tokens(
        &self,
        _identity: &TokenizerIdentityV2,
        bytes: &[u8],
    ) -> Result<u64, crate::ContextCompilerV2Error> {
        u64::try_from(bytes.len()).map_err(|_| crate::ContextCompilerV2Error::Arithmetic)
    }
}

#[test]
fn qualified_profile_binds_all_codec_revision_inputs() {
    let tokenizer = tokenizer_identity();
    let serializer = serializer_identity();
    let profile = QualifiedContextProfileV2::new(
        digest("model"),
        digest("provider"),
        digest("provider-model"),
        /*maximum_context_tokens*/ 4096,
        tokenizer.clone(),
        serializer.clone(),
    )
    .unwrap_or_else(|error| panic!("profile: {error:?}"));
    assert_eq!(profile.profile().tokenizer_digest, tokenizer.digest());
    assert_eq!(profile.profile().serializer_digest, serializer.digest());
}

#[test]
fn canonical_serializer_has_no_caller_supplied_payload() {
    let serializer = CanonicalContextSerializerV2::new(serializer_identity())
        .unwrap_or_else(|error| panic!("serializer: {error:?}"));
    let items = vec![
        ContextRealizedItemV2 {
            item_id: id("one"),
            role: ContextRoleV2::TrustedInstruction,
            content: b"alpha".to_vec(),
        },
        ContextRealizedItemV2 {
            item_id: id("two"),
            role: ContextRoleV2::UntrustedEvidence,
            content: b"beta".to_vec(),
        },
    ];
    let first = serializer
        .serialize_with_segments(&items)
        .unwrap_or_else(|error| panic!("serialize: {error:?}"));
    let second = ContextSerializerV2::serialize(&serializer, &items)
        .unwrap_or_else(|error| panic!("serialize: {error:?}"));
    assert_eq!(first.bytes(), second);
    assert_eq!(first.payload_digest(), Digest32::of_bytes(&second));
    assert_eq!(first.segments().len(), 5);
    assert!(!format!("{first:?}").contains("alpha"));
}

#[test]
fn exact_tokenizer_invokes_counter_on_supplied_bytes() {
    let tokenizer = QualifiedExactTokenizerV2::new(tokenizer_identity(), ByteCounter)
        .unwrap_or_else(|error| panic!("tokenizer: {error:?}"));
    assert_eq!(
        ExactTokenizerV2::count_tokens(&tokenizer, b"exact-final-bytes")
            .unwrap_or_else(|error| panic!("count: {error:?}")),
        17
    );
}
