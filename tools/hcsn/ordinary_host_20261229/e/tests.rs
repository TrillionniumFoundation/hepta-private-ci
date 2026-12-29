// Additional policy choice for hosts pricing V1 exclusively in model tokens.
// No grants, no secret inputs and no evidence about any deployed owner.
#[test]
fn same_support_and_delivery_different_v1_budget_effect(){
    use codex_hepta_prompt_optimizer::{OptimizationRequest,optimize};
    let (c,i,d)=example(PromptRoleV2::UserTemplate);
    let run=|p:PromptCandidate,budget| optimize(OptimizationRequest{
        decision_id:id("choice"),
        objective_digest:hash("objective"),
        registry_snapshot_digest:p.registry_digest,
        budget,maximum_selected:1,candidates:vec![p],
    }).unwrap();
    let mut q=c.clone();
    q.cost=1;
    // Unmodified revision C validates selected item and model delivery,
    // but V1 price units are not linked to the registration token count.
    assert_eq!(q.support_digest,c.support_digest);
    assert!(verify_delivery(&c,&i,&d,hash("snapshot"),20).is_ok());
    assert!(verify_delivery(&q,&i,&d,hash("snapshot"),20).is_ok());
    let expensive=run(c.clone(),1);
    let cheap=run(q.clone(),1);
    assert!(expensive.selected.is_empty());
    assert_eq!(cheap.selected,vec![q.candidate_id.clone()]);
    assert_ne!(expensive.receipt_digest,cheap.receipt_digest);
    assert_eq!(run(c.clone(),5).selected,vec![q.candidate_id.clone()]);
    assert!(verify_token_price(&q,&d.binding).is_err());
    assert!(verify_token_price(&c,&d.binding).is_ok());
}
#[test]
fn token_price_scope_preserves_exact_binding_cost(){
    let (mut c,_,mut d)=example(PromptRoleV2::UserTemplate);
    for n in [1_u32,5,250,1000000,u32::MAX] {
        d.binding.token_cost=n;
        for cost in [0,1,4,5,6,250,1000000,u64::from(u32::MAX),u64::MAX] {
            c.cost=cost;
            assert_eq!(verify_token_price(&c,&d.binding).is_ok(),cost==u64::from(n));
        }
    }
}
