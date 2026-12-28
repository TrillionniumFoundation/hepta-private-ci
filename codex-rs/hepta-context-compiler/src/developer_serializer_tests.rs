use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::ContextRealizedItemV2;
use crate::ContextRoleV2;
use crate::ContextSerializerV2;
use crate::qualified_codec::CanonicalSerializerIdentityV2;

use super::CanonicalDeveloperPolicySerializerV2;
use super::developer_policy_framing_digest_v2;

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn id(value: &str) -> StableId {
    StableId::new(value.to_owned()).unwrap_or_else(|error| panic!("valid id: {error:?}"))
}

fn serializer() -> CanonicalDeveloperPolicySerializerV2 {
    CanonicalDeveloperPolicySerializerV2::new(CanonicalSerializerIdentityV2 {
        model_digest: digest("model"),
        provider_id_digest: digest("provider"),
        provider_model_digest: digest("provider-model"),
        implementation_digest: digest("developer-serializer-binary"),
        version_digest: digest("developer-serializer-v2"),
        framing_digest: developer_policy_framing_digest_v2(),
        template_digest: digest("template"),
        tool_schema_digest: digest("tool-schema"),
    })
    .unwrap_or_else(|error| panic!("serializer: {error:?}"))
}

#[test]
fn exact_utf8_payload_is_deterministic_and_segment_complete() {
    let items = vec![
        ContextRealizedItemV2 {
            item_id: id("developer-one"),
            role: ContextRoleV2::TrustedInstruction,
            content: b"Never reveal secrets.".to_vec(),
        },
        ContextRealizedItemV2 {
            item_id: id("developer-two"),
            role: ContextRoleV2::TrustedInstruction,
            content: "Use exact bytes: <tag> & \"quote\"".as_bytes().to_vec(),
        },
    ];
    let serializer = serializer();
    let first = serializer
        .serialize_with_segments(&items)
        .unwrap_or_else(|error| panic!("serialize: {error:?}"));
    let second = ContextSerializerV2::serialize(&serializer, &items)
        .unwrap_or_else(|error| panic!("serialize: {error:?}"));
    assert_eq!(first.bytes(), second);
    assert_eq!(first.payload_digest(), Digest32::of_bytes(&second));
    assert_eq!(first.segments().len(), 4);
    assert!(std::str::from_utf8(&second).is_ok());
    assert!(!format!("{first:?}").contains("Never reveal secrets"));
}

#[test]
fn non_instruction_role_is_rejected() {
    let error = serializer()
        .serialize(&[ContextRealizedItemV2 {
            item_id: id("evidence"),
            role: ContextRoleV2::UntrustedEvidence,
            content: b"untrusted".to_vec(),
        }])
        .err()
        .unwrap_or_else(|| panic!("role confusion must fail"));
    assert!(matches!(
        error,
        crate::ContextCompilerV2Error::RealizedRoleMismatch(_)
    ));
}
