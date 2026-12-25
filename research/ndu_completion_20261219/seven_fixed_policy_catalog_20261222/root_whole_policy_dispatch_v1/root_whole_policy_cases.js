"use strict";
// Sixteen fixed source-only semantic cases. No real ticket source, model or LP solve.
function runRootWholePolicyQualification(){
  const names=["Q01_floor_toward_verified_mean","Q02_upward_rounding_violates_active_pixel",
    "Q03_infeasible_mean_cannot_authorize_rounding","Q04_mean_improves_but_one_C_vertex_fails",
    "Q05_saved_norm_cannot_hide_raw_MAC","Q06_P_gain_is_not_C_ratio_gain",
    "Q07_D_upper_bound_and_threshold_edges","Q08_non_dyadic_D_rejected",
    "Q09_D_above_2pow32_rejected","Q10_invalid_ticket_values_do_not_dispatch",
    "Q11_callback_failure_consumes_ticket","Q12_identity_is_frozen_complete_pair",
    "Q13_forged_or_serialized_capability_rejected","Q14_failure_work_is_retained",
    "Q15_fixed_input_length_rejects_before_decode","Q16_original_ratio_identity"];
  const expected=["return","return","mean_column_not_feasible","mean_column_not_feasible",
    "mean_column_not_feasible","dyadic_root_not_strict_same_mu","return",
    "root_denominator_dyadic","root_denominator_range","return","return","return",
    "return","integer_ops_cap","return","original_root_ratio"];
  const ratio={mean:2n,full:1n,denominator:3n},registry=[],rows=[];
  const fixture={max_contexts:512,constructed_hard_rows:0,selector_instances:0,continuation_calls:0};
  function need(ok,label){if(!ok)throw Error("oracle:"+label);}
  function reject(action,code){let caught=null;try{action();}catch(e){caught=e&&e.code||e&&e.message;}
    need(caught===code,"expected_rejection:"+code);}
  function fraction(value,n,d){need(value[0]===String(n)&&value[1]===String(d),"exact_fraction");}
  function toy(){
    fixture.constructed_hard_rows+=4;
    const A=[[-1n,-2n,0n,0n,0n,0n],Array(6).fill(0n),[-1n,2n,0n,0n,0n,0n],Array(6).fill(0n)];
    for(let j=0;j<6;j++)A.push(Array.from({length:6},(_,k)=>j===k?-1n:0n));
    A.push(Array(6).fill(1n));
    return {scope:"synthetic_exact_matrix",population:1,contexts:1,unit_exponent:0,
      C:[10n,9n,8n,10n,10n,10n,10n],A,b:[...Array(10).fill(0n),1n],
      raw:[Array(6).fill(0n)],moments:[[10n,9n,8n,10n,10n,10n,10n]]};
  }
  function progress(){return {completed:[],mean_column:null,original_ratio:null,counts:null,dyadic_candidate:null};}
  function policies(){
    return {denominator:4,full_count:1,
      mean:{name:"mean600",weight_files:{generator:{sha256:"mean-generator"},actor:{sha256:"mean-actor"}},provenance:{kind:"synthetic"}},
      full:{name:"full_root600",weight_files:{generator:{sha256:"full-generator"},actor:{sha256:"full-actor"}},provenance:{kind:"synthetic"}}};
  }
  function selector(spec=policies()){fixture.selector_instances++;return makeRootTicketSelector(spec);}
  function call(s,ticket){return s.dispatch(ticket,p=>{fixture.continuation_calls++;return p;});}
  const cases=[
    (w,row)=>{row.progress=progress();const c=checkRootPairQuantization(toy(),ratio,4,w,row.progress);
      need(c.D===4n&&c.meanCount===3n&&c.fullCount===1n,"floor_counts");
      fraction(row.progress.original_ratio.group_max[2].value,0,1);
      fraction(row.progress.dyadic_candidate.group_max[2].value,-1,4);
      fraction(row.progress.dyadic_candidate.primary_objective,35,4);
      fraction(row.progress.dyadic_candidate.same_mu_max_moment_ratio.value,7,8);
      fraction(row.progress.dyadic_candidate.same_mu_max_moment_ratio.log_free_CE_gain_bounds.lower,1,40);
      fraction(row.progress.dyadic_candidate.same_mu_max_moment_ratio.log_free_CE_gain_bounds.upper,1,35);
      need(row.progress.dyadic_candidate.optimality==="feasible_only","no_new_optimality_claim");return "all_exact_hand_values";},
    w=>{const v=rootPairCertificate(toy(),4n,2n,2n,w);
      need(!v.primal_verified&&v.first_primal_violation.row===2,"ceil_rejected");
      fraction(v.group_max[2].value,1,2);return v.first_primal_violation;},
    (w,row)=>{const p=toy();p.A[2]=[1n,-2n,0n,0n,0n,0n];row.progress=progress();
      return checkRootPairQuantization(p,ratio,4,w,row.progress);},
    (w,row)=>{const p=toy(),C=512,power=1024n,scale=BigInt(C*C)*power;
      p.contexts=C;p.population=C;p.unit_exponent=10;
      p.C=p.C.map(v=>v*BigInt(C)*power);p.moments=Array.from({length:C},()=>[10n,9n,8n,10n,10n,10n,10n].map(v=>v*scale));
      p.A=Array.from({length:4*C},(_,i)=>i<C?[-scale,-2n*scale,0n,0n,0n,0n]:Array(6).fill(0n));
      for(let k=0;k<C;k++)p.A[2*C+k][0]=511n*(-255n)+512n*(k===0?256n:-1n);
      p.raw=Array.from({length:C},()=>Array(6).fill(0n));
      for(let j=0;j<6;j++)p.A.push(Array.from({length:6},(_,k)=>j===k?-1n:0n));
      p.A.push(Array(6).fill(1n));p.b=[...Array(4*C+6).fill(0n),1n];fixture.constructed_hard_rows+=4*C;
      row.progress=progress();return checkRootPairQuantization(p,ratio,4,w,row.progress);},
    (w,row)=>{const p=toy();p.raw[0]=[1n,1n,0n,0n,0n,0n];row.progress=progress();
      return checkRootPairQuantization(p,ratio,4,w,row.progress);},
    (w,row)=>{const p=toy();p.population=2;p.C=p.C.map(v=>v*2n);p.A[0]=Array(6).fill(0n);
      p.moments=[[5n,5n,5n,5n,5n,5n,5n]];row.progress=progress();
      return checkRootPairQuantization(p,ratio,4,w,row.progress);},
    ()=>{const spec=policies();spec.denominator=4294967296;spec.full_count=1073741824;
      const tickets=[0,1073741823,1073741824,4294967295],expectedNames=["full_root600","full_root600","mean600","mean600"];
      const names=tickets.map(t=>call(selector(spec),t).name);
      need(JSON.stringify(names)===JSON.stringify(expectedNames),"32_bit_boundaries");return {tickets,names};},
    w=>rootDyadicDenominator(3,w),
    w=>rootDyadicDenominator(8589934592,w),
    ()=>{const before=fixture.continuation_calls;
      for(const ticket of [-1,4,0.5,true,9007199254740992,NaN,Infinity]){
        const s=selector();reject(()=>call(s,ticket),"uniform_ticket_range");need(!s.status().attempted,"no_dispatch_for_invalid_ticket");}
      need(fixture.continuation_calls===before,"invalid_ticket_zero_continuations");return "seven_invalid_tickets";},
    ()=>{const s=selector(),failure=Error("original_policy_failure");let original=null;
      try{s.dispatch(0,()=>{fixture.continuation_calls++;throw failure;});}catch(e){original=e;}
      need(original===failure&&s.status().state==="continuation_threw","preserve_original_failure");
      reject(()=>call(s,0),"root_ticket_already_consumed");return s.status();},
    ()=>{const spec=policies(),s=selector(spec);spec.full.weight_files.actor.sha256="mutated_caller";
      const p=call(s,0);need(p.name==="full_root600"&&p.weight_files.actor.sha256==="full-actor"
        &&p.weight_files.generator.sha256==="full-generator","whole_fixed_pair");
      need(Object.isFrozen(p)&&Object.isFrozen(p.weight_files)&&Object.isFrozen(p.weight_files.actor),"deep_frozen");
      let immutable=false;try{p.weight_files.actor.sha256="interpolation";}catch(e){immutable=e instanceof TypeError;}
      need(immutable,"strict_mutation_rejected");return "complete_pair_immutable";},
    ()=>{reject(()=>RootWholePolicy.createRequest({schema:"hepta.root-ticket-capability.v1"}),
      "original_verified_root_capability");return "unregistered_capability_rejected";},
    (w,row)=>{row.progress=progress();return checkRootPairQuantization(toy(),ratio,4,w,row.progress);},
    ()=>{const r=RootWholePolicy.verify("","","");registry.push(r.result.work);
      need(!r.result.passed&&r.result.first_error.code==="fixed_packet_length"&&r.certificate===null
        &&r.result.work.counts.word_decodes===0&&!r.result.physical_mixture_verified,"input_rejection_preserved");return r.result.first_error;},
    (w,row)=>{row.progress=progress();return checkRootPairQuantization(toy(),{mean:1n,full:1n,denominator:3n},4,w,row.progress);}
  ];
  let first_error=null;
  for(let i=0;i<cases.length;i++){
    const w=makeSevenLPWork({integer_ops:i===13?0:250000,integer_checks:500000,gcd_steps:250000,
      integer_bits:4096,coefficient_cells:25000,exact_rows:3000,determinants:0,float_ops:0,
      pivots:0,bases_attempted:0,input_bytes:0,word_fields:0,word_decodes:0,id_fields:0});
    registry.push(w.state);const row={name:names[i],expected:expected[i],observed:null,passed:false,value:null,work:w.state};rows.push(row);
    try{row.value=cases[i](w,row);row.observed="return";row.passed=expected[i]==="return";}
    catch(e){row.observed=e&&e.code||e&&e.message||"Error";row.passed=row.observed===expected[i];row.error={code:row.observed};}
    if(!row.passed){first_error={case:names[i],observed:row.observed};break;}
  }
  for(let i=rows.length;i<names.length;i++)rows.push({name:names[i],expected:expected[i],observed:"not_run",passed:false});
  const totals={};for(const w of registry)for(const [k,v] of Object.entries(w.counts))totals[k]=(totals[k]||0)+v;
  const result={schema:"hepta.whole-policy-root.qualification.v1",passed:first_error===null&&rows.every(r=>r.passed),
    first_error,expected_cases:16,expected_returns:8,expected_designated_rejections:8,cases:rows,
    work_instances:registry.length,work:registry,totals,fixture,
    actual_saved_table_executed:false,physical_dispatcher_tested:false,model_calls:0,LP_solves:0,exp_calls:0,log_calls:0};
  const text=JSON.stringify(result)+"\n";if(utf8(text).length>2097152)throw Error("root_qualification_output_cap");
  return {result,text};
}
