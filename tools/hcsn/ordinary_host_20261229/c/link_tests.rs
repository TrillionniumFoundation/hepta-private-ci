fn relations()->(Vec<codex_hepta_intelligence::LegalActionCandidateV1>,Vec<codex_hepta_intuition::CalibratedActionCandidateV1>,Vec<PromptCandidate>){
    let mut v=example().0.prompts.candidates;
    let legal=v.iter().enumerate().map(|(n,p)|codex_hepta_intelligence::LegalActionCandidateV1{
        candidate_id:id(if n==0{"first-action"}else{"second-action"}),
        support_digest:p.support_digest,
    }).collect::<Vec<_>>();
    let policy=legal.iter().map(|a|codex_hepta_intuition::CalibratedActionCandidateV1{
        candidate_id:a.candidate_id.clone(),legal:true,hard_veto:false,
        utility:FixedQ32::ONE,calibrated_confidence:codex_hepta_types::ProbabilityQ32::ONE,
        ood_score:codex_hepta_types::ProbabilityQ32::ZERO,
        assignment_probability:codex_hepta_types::ProbabilityQ32::ZERO,
        support_digest:a.support_digest,
    }).collect();
    v.reverse();
    (legal,policy,v)
}

#[test]
fn different_labels_and_reversed_order_use_the_bound_prompt(){
    let (legal,policy,prompts)=relations();
    let m=bind_actions(&legal,&policy,&prompts).unwrap();
    assert_eq!(m.get(&id("first-action")),Some(&id("a")));
    assert_eq!(m.get(&id("second-action")),Some(&id("b")));
    let (mut v,bytes)=example();
    v.prompts.candidates=prompts;
    v.portfolio=optimize(v.prompts.clone()).unwrap().receipt_digest;
    let (mut worker,mut rx)=work(&v,bytes);
    worker.mapping=m.clone();
    let context=worker.compile(&id("second-action"),v.context,BUDGET).unwrap();
    let selected=rx.try_recv().unwrap();
    let prompt=m.get(&id("second-action")).unwrap();
    assert_eq!(selected.open(prompt,hash("objective"),hash("snapshot"),v.portfolio,context).unwrap(),"Aβ\n旅行");
}

#[test]
fn equal_labels_never_replace_missing_support(){
    let (mut legal,mut policy,mut prompts)=relations();
    for (i,a) in legal.iter_mut().enumerate(){
        let same=id(if i==0{"a"}else{"b"});
        a.candidate_id=same.clone();
        policy[i].candidate_id=same;
    }
    assert!(bind_actions(&legal,&policy,&prompts).is_ok());
    prompts[0].support_digest=hash("changed");
    assert!(bind_actions(&legal,&policy,&prompts).is_err());
}

#[test]
fn reject_non_unique_missing_and_conflicting_support(){
    for n in 0..10 {
        let (mut a,mut q,mut p)=relations();
        match n {
            0=>{a.clear();q.clear();p.clear();},
            1=>{a.pop();},
            2=>{q.pop();},
            3=>p[0].support_digest=Digest32::ZERO,
            4=>p[0].support_digest=p[1].support_digest,
            5=>p[0].candidate_id=p[1].candidate_id.clone(),
            6=>q[0].candidate_id=id("wrong"),
            7=>q[0].support_digest=hash("wrong"),
            8=>{q[0].support_digest=a[1].support_digest;a[0].support_digest=q[0].support_digest;},
            _=>{a[0].candidate_id=a[1].candidate_id.clone();q[0].candidate_id=a[0].candidate_id.clone();},
        }
        assert!(bind_actions(&a,&q,&p).is_err(),"case {n}");
    }
}
