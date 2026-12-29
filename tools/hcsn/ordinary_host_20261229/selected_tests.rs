// Pure conformance fixtures. No credentials, grants, model, Decision or Outcome.
use super::*;
use codex_hepta_types::FixedQ32;
fn id(s:&str)->StableId { StableId::new(s).unwrap() }
fn hash(s:&str)->Digest32 { Digest32::of_bytes(s.as_bytes()) }

struct Bytes(ContextItem,String);
impl AgentdSelectedTextOwnerV1 for Bytes {
    fn resolve(self:Box<Self>, selected:&PromptCandidate, remaining:u64)
        -> Result<(ContextItem,String), &'static str> {
        assert_eq!(selected.candidate_id, id("b"));
        assert!(remaining > 0);
        Ok((self.0,self.1))
    }
}
fn example()->(SelectedInput,Box<Bytes>){
    let candidates=["a","b"].into_iter().enumerate().map(|(i,k)| PromptCandidate{
        candidate_id:id(k), factor_id:id(&format!("factor-{k}")), realization_id:id(&format!("text-{k}")),
        admitted:true,legal:true,expected_gain:FixedQ32::from_raw(1+i as i64),
        cost:1,registry_digest:hash("registry"),support_digest:hash(k)
    }).collect();
    let prompts=OptimizationRequest{
        decision_id:id("decision"),objective_digest:hash("objective"),registry_snapshot_digest:hash("registry"),
        budget:1, maximum_selected:1,candidates
    };
    let context=CompilationRequest{
        compilation_id:id("compilation"),run_snapshot_digest:hash("snapshot"),objective_digest:hash("objective"),
        token_budget:16,items:vec![]
    };
    let text=String::from("Aβ\n旅行");
    let item=ContextItem{
        item_id:id("text-b"),role:ContextRole::TrustedInstruction,content_digest:hash(&text),
        source_digest:hash("b"),token_count:3,contains_secret:false
    };
    let receipt=optimize(prompts.clone()).unwrap();
    assert_eq!(receipt.selected,[id("b")]);
    let input=SelectedInput{registry:hash("registry"),portfolio:receipt.receipt_digest,prompts,context};
    (input,Box::new(Bytes(item,text)))
}
const BUDGET:u64=1_000_000;

#[test]
fn real_optimizer_and_compiler_return_exact_selected_utf8(){
    let (v,bytes)=example();
    let mut expected=v.context.clone();
    expected.items.push(bytes.0.clone());
    let context=compile(expected).unwrap().context_digest;
    let digest=v.portfolio;
    let material=v.compile(&id("b"),BUDGET,bytes).unwrap();
    assert_eq!(material.context(),context);
    assert_eq!(material.open(&id("b"),hash("objective"),hash("snapshot"),digest,context).unwrap(),"Aβ\n旅行");
}

#[test]
fn request_membership_does_not_prove_selection(){
    let (v,bytes)=example();
    assert!(v.compile(&id("a"),BUDGET,bytes).is_err());
}
#[test]
fn failures_before_dispatch(){
    for case in 0..15 {
        let (mut v,mut b)=example();
        let mut budget=BUDGET;
        match case {
            0=>b.0.item_id=id("text-a"),1=>b.1.push('x'),2=>b.0.source_digest=hash("a"),
            3=>b.0.contains_secret=true,4=>b.0.role=ContextRole::UntrustedEvidence,
            5=>b.0.token_count=0,6=>b.0.token_count=17,7=>v.registry=hash("other"),
            8=>v.portfolio=hash("other"),9=>v.context.objective_digest=hash("other"),
            10=>v.context.items.push(b.0.clone()),11=>budget=0,
            12=>{b.1.clear(); b.0.content_digest=hash(&b.1);},
            13=>{b.1="x".repeat(32*1024+1); b.0.content_digest=hash(&b.1);},
            _=>v.prompts.candidates[1].realization_id=id("text-a"),
        }
        assert!(v.compile(&id("b"),budget,b).is_err(), "case {case}");
    }
}
#[test]
fn each_admission_dimension_must_match(){
    for case in 0..5 {
        let (v,b)=example();
        let mut fields=[hash("objective"),hash("snapshot"),v.portfolio,Digest32::ZERO];
        let text=v.compile(&id("b"),BUDGET,b).unwrap();
        fields[3]=text.context();
        if case<4 {fields[case]=hash("other");}
        assert!(text.open(&id(if case==4{"a"}else{"b"}),fields[0],fields[1],fields[2],fields[3]).is_err());
    }
}
#[test]
fn byte_ceiling_is_inclusive(){
    let (v,mut b)=example();
    b.1="β".repeat(16*1024); b.0.content_digest=hash(&b.1);
    assert!(v.compile(&id("b"),BUDGET,b).is_ok());
}
