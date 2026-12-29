// Digest/role conformance only. Nothing here is an enrollment or signed grant.
use super::*;
use codex_hepta_types::{AuthorityPosture,FixedQ32,StableId};
fn hash(v:&str)->Digest32{Digest32::of_bytes(v.as_bytes())}
fn id(v:&str)->StableId{StableId::new(v).unwrap()}

fn example(role:PromptRoleV2)->(PromptCandidate,ContextItem,RealizationDeliveryV2) {
    let binding=PromptRealizationBindingV2 {
        realization_id:id("realization"),factor_id:id("factor"),model_id:id("model"),
        model_version:"v1".to_string(),model_digest:hash("model"),
        tokenizer_digest:hash("tokenizer"),template_digest:hash("template"),
        tool_schema_digest:hash("tools"),context_profile_digest:hash("context"),
        locale_id:id("en"),role,payload_digest:hash("one"),token_cost:5,expires_unix_ms:Some(21),
    };
    let item=ContextItem {
        item_id:binding.realization_id.clone(),role:ContextRole::TrustedInstruction,
        content_digest:binding.payload_digest,source_digest:binding.digest(),token_count:5,contains_secret:false,
    };
    let selected=PromptCandidate{
        candidate_id:id("candidate"),factor_id:binding.factor_id.clone(),
        realization_id:binding.realization_id.clone(),registry_digest:hash("registry"),
        admitted:true,legal:true,expected_gain:FixedQ32::ONE,cost:5,support_digest:binding.digest(),
    };
    let mut delivery=RealizationDeliveryV2 {
        binding,snapshot_digest:hash("snapshot"),payload:b"one".to_vec(),
        delivery_digest:Digest32::ZERO,authority:AuthorityPosture::DENY_ALL,
    };
    delivery.delivery_digest=delivery.compute_digest();
    delivery.validate().unwrap();
    (selected,item,delivery)
}

#[test]
fn role_is_enforced_even_for_internally_consistent_deliveries(){
    for role in [PromptRoleV2::DeveloperInstruction,PromptRoleV2::SystemInstruction,PromptRoleV2::ToolSchemaFragment]{
        let (c,i,d)=example(role);
        assert!(verify_delivery(&c,&i,&d,hash("snapshot"),20).is_err());
    }
    let (c,i,d)=example(PromptRoleV2::UserTemplate);
    assert!(verify_delivery(&c,&i,&d,hash("snapshot"),20).is_ok());
    assert!(verify_delivery(&c,&i,&d,hash("snapshot"),21).is_err());
}

#[test]
fn owner_digest_and_realization_must_both_match(){
    let (c,mut i,mut d)=example(PromptRoleV2::UserTemplate);
    d.payload=b"two".to_vec();
    d.binding.payload_digest=hash("two");
    i.content_digest=hash("two");
    i.source_digest=d.binding.digest();
    d.delivery_digest=d.compute_digest();
    d.validate().unwrap();
    assert!(verify_delivery(&c,&i,&d,hash("snapshot"),20).is_err());
}

#[test]
fn cross_snapshot_or_different_content_fails(){
    for case in 0..12 {
        let (mut c,mut i,mut d)=example(PromptRoleV2::UserTemplate);
        match case {
            0=>c.factor_id=id("other"),
            1=>c.realization_id=id("other"),
            2=>i.token_count+=1,
            3=>i.contains_secret=true,
            4=>i.role=ContextRole::UntrustedEvidence,
            5=>i.source_digest=hash("other"),
            6=>i.content_digest=hash("other"),
            7=>i.item_id=id("other"),
            8=>d.payload[0]=b'x',
            9=>d.delivery_digest=hash("other"),
            10=>{d.snapshot_digest=hash("other");d.delivery_digest=d.compute_digest();},
            _=>{d.binding.model_digest=hash("other");d.delivery_digest=d.compute_digest();},
        }
        assert!(verify_delivery(&c,&i,&d,hash("snapshot"),20).is_err(),"case {case}");
    }
}
