"use strict";
// New semantics only: no replay of previous 28/4/8 qualifications or saved-table LP.
function visibility32QualificationProblem(){
  const C=[[10n,8n,6n,12n,12n,12n,12n],[10n,8n,4n,12n,12n,12n,12n]];
  const moments=[
    [C[0].map(v=>3n*v),C[1].slice()],
    [C[0].slice(),C[1].map(v=>3n*v)]
  ];
  const A=Array.from({length:8},()=>Array(12).fill(0n));
  for(let k=0;k<2;k++)for(let r=0;r<2;r++)for(let a=1;a<7;a++)
    A[k][6*r+a-1]=moments[k][r][a]-moments[k][r][0];
  for(let k=0;k<2;k++)for(let r=0;r<2;r++)for(let a=1;a<7;a++){
    const f=BigInt(k===r?3:1),j=6*r+a-1;
    A[2+k][j]=-f;A[6+k][j]=-2n*f;
    A[4+k][j]=f*(a===1?-1n:r===1&&a===2?3n:0n);
  }
  const raw=Array.from({length:2},(_,k)=>Array.from({length:12},(_,j)=>BigInt(k===Math.floor(j/6)?-9:-3)));
  const b=Array(22).fill(0n);
  for(let j=0;j<12;j++)A.push(Array.from({length:12},(_,i)=>i===j?-1n:0n));
  for(let r=0;r<2;r++){A.push(Array.from({length:12},(_,j)=>Math.floor(j/6)===r?1n:0n));b[20+r]=1n;}
  return {scope:"synthetic_conditional_qualification",population:2,contexts:2,unit_exponent:0,C,A,b,raw,moments};
}
function runVisibility32Qualification(){
  const start=Date.now(),deadline=start+20000;
  const result={schema:"hepta.visibility32.semantic-qualification.v1",passed:false,cases:[],
    work:[],selectors:[],weight_results:[],rejected_admission:null,designated_rejections:[],first_error:null,new_model:0,new_AD:0,new_RNG:0,new_LP:0};
  function need(ok,message){if(!ok)throw Error(message);}
  function rejection(fn,message){
    let actual=null;try{fn();}catch(e){actual=String(e&&e.code||e&&e.message||e);}
    need(actual===message,"wrong_expected_rejection:"+message+":"+actual);
    result.designated_rejections.push(message);return actual;
  }
  function work(caps={}){
    need(result.work.length<16,"qualification_work_instance_cap");
    const w=makeConditional12Work(caps,deadline);result.work.push(w.state);return w;
  }
  const bundle=JSON.stringify({policies:[{name:"mean600",generator:"mean_generator",actor:"mean_actor"},
    {name:"full_root600",generator:"full_generator",actor:"full_actor"}]});
  function input(word=0){const a=new Uint8Array(512);new DataView(a.buffer).setUint32(256,word,true);return a;}
  function selector(word=0,bytes=null){
    const r=makeVisibility32Selector(3,bundle,bytes||input(word));
    need(result.selectors.length<16,"qualification_selector_cap");result.selectors.push(r);return r;
  }
  const tests=[
    ["Q01_nonvertex_feasible_without_optimality",()=>{
      const w=work(),v=verifyConditional12Weights(visibility32QualificationProblem(),visibility32Weights(4n,1n,w),w);
      result.weight_results.push(v);
      need(v.all_four_metrics_and_raw_MAC_feasible&&v.primary_objective.join("/")==="15/2","nonvertex_objective");
      need(v.same_mu_ratio.value.join("/")==="31/40"&&v.group_max[2].value.join("/")==="-1/4","nonvertex_observers");
      need(v.optimality==="not_claimed_given_weights"&&v.dual===null&&v.basis===null&&w.state.counts.exact_rows===26,"nonvertex_no_fake_certificate");
    }],
    ["Q02_floor_safe_ceiling_rejected",()=>{
      const w=work(),f=visibility32Floor(1n,3n,w);
      need(f.q===1431655765n&&f.remainder===1n&&f.alphaN===4294967295n&&f.alphaD===4294967296n,"floor_hand_oracle");
      const fw=work(),cw=work();
      const floor=verifyConditional12Weights(visibility32QualificationProblem(),visibility32Weights(f.D,f.q,fw),fw);
      const ceiling=verifyConditional12Weights(visibility32QualificationProblem(),visibility32Weights(f.D,f.q+1n,cw),cw);
      result.weight_results.push(floor,ceiling);
      need(floor.all_four_metrics_and_raw_MAC_feasible&&!ceiling.primal_verified&&ceiling.raw_MAC.passed,"floor_versus_ceiling");
      need(ceiling.first_violation.kind==="hard"&&ceiling.first_violation.row===5,"ceiling_pixel_row");
      const tiny=visibility32Floor(1n,4294967297n,w);
      need(tiny.q===0n&&tiny.alphaN===0n,"zero_round_is_all_mean_only");
    }],
    ["Q03_raw_MAC_is_independent",()=>{
      const p=visibility32QualificationProblem();p.raw[1]=Array(12).fill(0n);p.raw[1][0]=1n;
      const w=work(),v=verifyConditional12Weights(p,visibility32Weights(4n,1n,w),w);
      result.weight_results.push(v);
      need(v.primal_verified&&!v.raw_MAC.passed&&!v.all_four_metrics_and_raw_MAC_feasible,"raw_gate_not_normalized_substitute");
      need(v.first_violation.kind==="raw_MAC"&&v.checked_rows.ratio===2,"raw_failure_keeps_ratios");
    }],
    ["Q04_weight_and_ratio_domains",()=>{
      const w=work();rejection(()=>verifyConditional12Weights(visibility32QualificationProblem(),
        {denominator:4n,numerators:[[0n,5n,0n,0n,0n,0n,0n],[0n,3n,1n,0n,0n,0n,0n]]},w),"weights_block_simplex");
      const w2=work();rejection(()=>visibility32Floor(3n,3n,w2),"visibility32_ratio_domain");
      const w3=work();rejection(()=>visibility32Floor(1n,1n<<128n,w3),"integer_bits");
    }],
    ["Q05_failure_work_and_canonical_certificate",()=>{
      const w=work({exact_rows:0});
      rejection(()=>verifyConditional12Weights(visibility32QualificationProblem(),visibility32Weights(4n,1n,w),w),"exact_rows_cap");
      need(w.state.counts.exact_rows===1&&!w.state.completed,"failed_attempt_retained");
      const w2=work(),parse={};
      rejection(()=>visibility32ParseCertificate({basis:[],D:"01",N:Array(12).fill("0"),M:Array(12).fill("0")},w2,parse),
        "visibility32_canonical_certificate_integer");
      need(parse.fields===0,"noncanonical_reject_before_BigInt");
    }],
    ["D01_state0_has_no_ticket",()=>{
      const r=selector(0x80000000);let calls=0;
      const name=r.dispatch(null,(p,x)=>{calls++;need(x.visibility_bit===0,"signed_zero_public_state");return p.name;});
      need(name==="mean600"&&calls===1&&r.status().external_tickets_consumed===0,"state0_deterministic");
    }],
    ["D02_state0_ticket_rejection_consumes_request",()=>{
      const r=selector();rejection(()=>r.dispatch(0,()=>null),"visibility32_state0_no_ticket");
      rejection(()=>r.dispatch(null,()=>null),"visibility32_request_consumed");
      need(r.status().whole_policy_calls===0&&r.status().external_tickets_consumed===0,"state0_reject_before_policy");
    }],
    ["D03_state1_exact_ticket_boundaries",()=>{
      const tickets=[0,2,3,4294967295],names=["full_root600","full_root600","mean600","mean600"];
      for(let i=0;i<4;i++){
        const r=selector(0x3f800000);
        need(r.dispatch(tickets[i],p=>p.name)===names[i]&&r.status().external_tickets_consumed===1,"state1_partition_boundary");
      }
    }],
    ["D04_only_public_F32_bit_is_admitted",()=>{
      rejection(()=>makeVisibility32Selector(3,bundle,input(0x3f000000)),"visibility32_public_bit");
      rejection(()=>makeVisibility32Selector(3,bundle,input(0x7fc00000)),"visibility32_public_bit");
      rejection(()=>makeVisibility32Selector(3,bundle,new Uint8Array(511)),"visibility32_public_x_bytes");
      rejection(()=>makeVisibility32Selector(3,bundle,Array(512).fill(0)),"visibility32_public_x_bytes");
    }],
    ["D05_input_snapshot_and_complete_bundle",()=>{
      const x=input(0x3f800000),r=selector(0,x);x.fill(0);
      r.dispatch(0,(p,payload)=>{
        need(p.name==="full_root600"&&p.generator==="full_generator"&&p.actor==="full_actor","complete_bundle_not_interpolated");
        need(payload.visibility_bit===1&&payload.x_bytes[258]===128&&payload.x_bytes[259]===63,"public_input_snapshot");
        need(Object.isFrozen(p)&&Object.isFrozen(payload)&&Object.isFrozen(payload.x_bytes),"immutable_continuation_inputs");
      });
      need(r.status().selector_encoder_calls===0&&r.status().internal_RNG_calls===0,"selector_has_no_encoder_RNG");
    }],
    ["D06_continuation_failure_is_single_use",()=>{
      const r=selector(0x3f800000);
      rejection(()=>r.dispatch(0,()=>{throw Error("synthetic_continuation_failure");}),"synthetic_continuation_failure");
      rejection(()=>r.dispatch(0,()=>null),"visibility32_request_consumed");
      need(r.status().state==="continuation_threw"&&r.status().whole_policy_calls===1,"callback_failure_retained");
    }],
    ["D07_bad_ticket_and_forged_admission_rejected",()=>{
      const r=selector(0x3f800000);rejection(()=>r.dispatch(4294967296,()=>null),"visibility32_ticket_range");
      need(r.status().whole_policy_calls===0&&r.status().used,"bad_ticket_is_consumed");
      rejection(()=>RootVisibility32.createRequest({},input()),"visibility32_original_verified_capability");
      const bad=RootVisibility32.verify("","","","bad","","");result.rejected_admission=bad.result;
      need(!bad.result.passed&&bad.certificate===null&&bad.result.first_error.code==="visibility32_fixed_text_shape","bad_binding_has_no_capability");
    }]
  ];
  for(let i=0;i<tests.length;i++){
    const [name,fn]=tests[i];try{
      need(Date.now()<=deadline,"qualification_deadline");fn();result.cases.push({name,status:"passed"});
    }catch(e){
      result.first_error={name,message:String(e&&e.message||e)};result.cases.push({name,status:"failed"});
      for(const [pending]of tests.slice(i+1))result.cases.push({name:pending,status:"not_run"});break;
    }
  }
  result.selectors=result.selectors.map(r=>r.status());result.elapsed_ms=Date.now()-start;
  result.passed=result.first_error===null&&result.cases.length===12;
  result.scope="12 new finite semantic cases; callbacks are synthetic and execute no model";
  const text=JSON.stringify(result)+"\n";if(utf8(text).length>2097152)throw Error("visibility32_qualification_output_cap");
  return {result,text};
}
