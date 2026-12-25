"use strict";
/* Fixed algebraic LP fixtures. They are not claims of physical/network realizability. */
function runCanonicalThreePolicyQualification(makeSolver) {
  const G=1n<<160n,H="1".repeat(64),P="2".repeat(64),PROFILE="hepta.canonical-reward.exact-dyadic-linear-mac-eta5.v1";
  const names=["initial_baseline","mean600","full_root600"],ids=[1059,205],records=[];
  function need(ok,s){if(!ok)throw Error(s);}
  function hx(n){return n<0n?"-0x"+(-n).toString(16):"0x"+n.toString(16);}
  function ratio(n,d=1n){return {numerator_hex:hx(n),denominator_hex:hx(d),reduction_required:false};}
  function bigint(s){return s[0]==="-"?-BigInt(s.slice(1)):BigInt(s);}
  function equalRatio(r,n,d=1n){return bigint(r.numerator_hex)*d===n*bigint(r.denominator_hex);}
  function clone(v){return JSON.parse(JSON.stringify(v));}
  function fixture(mode){
    const contexts=ids.map((identity,index)=>({index,identity,label:index,
      canonical_freeze_sha256:"3".repeat(64),input_archive_sha256:"4".repeat(64),
      public_sha256:String(index+5).repeat(64),target_sha256:String(index+7).repeat(64),label_sha256:"9".repeat(64)}));
    const laws=Array.from({length:6},(_,i)=>(i+1).toString(16).padStart(64,"0"));
    const expected={schema:"hepta.canonical-three-policy-plan.v1",scope:"synthetic",
      result_sha256:H,projection_sha256:P,contexts,law_sha256:laws};
    const groups=[];
    for(let a=0;a<3;a++)for(let x=0;x<2;x++){
      let m=G,q=[1n,2n],p=[1n,2n],c=100n;
      if(mode==="mix"&&a===1){m=3n*G/4n;q=[5n,8n];p=[3n,8n];c=90n;}
      if(mode==="mix"&&a===2){m=G/2n;q=[3n,8n];p=[5n,8n];c=80n;}
      if(mode==="only_baseline"&&a>0){m=G/2n;q=[3n,8n];p=[5n,8n];c=80n;}
      if(mode==="same_mu"&&a===1){m=G/2n;p=x===0?[5n,8n]:[3n,8n];c=90n;}
      if(mode==="quality_sign"&&a===1){m=3n*G/4n;q=[1n,3n];c=90n;}
      if(mode==="full_safe"&&a===2){m=G/2n;q=[2n,3n];p=[1n,3n];c=80n;}
      const width=mode==="unresolved"?1n:0n;
      groups.push({schema:"hepta.canonical-reward.context.v1",profile:PROFILE,policy:names[a],
        index:x,identity:ids[x],label:contexts[x].label,eta:5,
        binding:{...contexts[x],law_sha256:laws[2*a+x]},
        fee:{numerator:5902958103587057,denominator:"1180591620717411303424",source_literal:"5e-6",intermediate_rounding:false},
        probability_normalized:true,positive_leaves:2,mass_denominator_hex:"0x1"+"0".repeat(52),
        known_linear_path_budget_pass:true,known_linear_expected_budget_pass:true,
        maximum_observed_path_linear_mac:100,
        total_physical_cost:null,physical_budget_pass:null,decoder_cost:null,
        reward_moment160:{denominator_power:160,lo:String(m-width),hi:String(m+width)},
        expectations:{negative_quality:ratio(-q[0],q[1]),pixel:ratio(...p),
          raw_linear_mac:ratio(c),normalized_linear_mac:ratio(c,18000n)}});
    }
    return {catalog:{schema:"hepta.canonical-three-policy-catalog.v1",scope:"synthetic",
      profile:PROFILE,result_sha256:H,projection_sha256:P,groups},expected};
  }
  const api=makeSolver();
  function solved(name,input,check){
    const result=api.solve(JSON.stringify(input.catalog),JSON.stringify(input.expected));
    need(result.status==="complete",name+":"+result.error);check(result);
    need(result.work.complete&&result.work.vertex_pairs===110&&result.work.dual_pairs===110&&
      result.work.integer_calls<=200000&&result.work.row_checks<=4096,name+":work");
    records.push({name,expected:"return",result});return result;
  }
  const first=fixture("mix");
  const mixed=solved("Q01_exact_feasible_mixture",first,r=>{
    need(equalRatio(r.weights[0],0n)&&equalRatio(r.weights[1],1n,2n)&&equalRatio(r.weights[2],1n,2n),"Q01:weights");
    need(equalRatio(r.lower_objective,-3n,8n)&&equalRatio(r.upper_objective,-3n,8n)&&equalRatio(r.certified_objective_gap,0n),"Q01:objective");
    need(equalRatio(r.uniform_ratio.upper,5n,8n)&&equalRatio(r.uniform_CE_gain_bounds.lower,3n,40n)&&equalRatio(r.uniform_CE_gain_bounds.upper,3n,25n),"Q01:CE");
  });
  solved("Q02_only_baseline",fixture("only_baseline"),r=>{
    need(equalRatio(r.weights[0],1n)&&equalRatio(r.upper_objective,0n)&&r.improvement_status==="no_strict_uniform_improvement_in_catalog","Q02:oracle");
  });
  solved("Q03_same_mu_cannot_use_mean_only",fixture("same_mu"),r=>{
    need(equalRatio(r.weights[0],1n)&&bigint(r.conservative.rows[7].a_hex)===G/4n,"Q03:mu_vertex");
  });
  solved("Q04_correlated_baseline_and_interval_unknown",fixture("unresolved"),r=>{
    need(equalRatio(r.weights[0],1n)&&equalRatio(r.lower_objective,-2n,G)&&equalRatio(r.upper_objective,0n),"Q04:bounds");
    need(equalRatio(r.uniform_ratio.lower,1n)&&equalRatio(r.uniform_ratio.upper,1n)&&r.improvement_status==="unresolved","Q04:baseline_correlation");
  });
  solved("Q05_negative_quality_sign_positive_fraction",fixture("quality_sign"),r=>{
    need(equalRatio(r.weights[0],1n)&&bigint(r.optimistic.rows[5].a_hex)===1024n*(G/6n)&&
      bigint(r.conservative.rows[5].a_hex)===1024n*((G+5n)/6n),"Q05:floor_ceil");
  });
  solved("Q06_full_column_and_negative_floor",fixture("full_safe"),r=>{
    need(equalRatio(r.weights[2],1n)&&equalRatio(r.upper_objective,-1n,2n)&&equalRatio(r.uniform_ratio.upper,1n,2n),"Q06:optimum");
    need(bigint(r.optimistic.rows[5].b_hex)===-1024n*((G+5n)/6n)&&bigint(r.conservative.rows[5].b_hex)===-1024n*(G/6n),"Q06:negative_rounding");
  });
  const certificate={lower:mixed.optimistic.certificate,upper:mixed.conservative.certificate};
  const verified=api.verify(JSON.stringify(first.catalog),JSON.stringify(first.expected),JSON.stringify(certificate));
  need(verified.status==="verified_bound_LP_certificates"&&equalRatio(verified.objectives.upper,-3n,8n),"Q07:verify");
  records.push({name:"Q07_independent_full_certificate",expected:"return",result:verified});
  function rejected(name,input,error,certificateValue=null){
    const result=certificateValue===null?api.solve(JSON.stringify(input.catalog),JSON.stringify(input.expected)):
      api.verify(JSON.stringify(input.catalog),JSON.stringify(input.expected),JSON.stringify(certificateValue));
    need(result.status==="rejected"&&result.error===error&&!result.work.complete,name+":expected_rejection");
    records.push({name,expected:"reject:"+error,result});
  }
  const wrongID=fixture("mix");wrongID.catalog.groups[4].identity=206;
  rejected("Q08_wrong_context_ID",wrongID,"policy_context_order");
  const wrongMAC=fixture("mix");wrongMAC.catalog.groups[2].expectations.normalized_linear_mac=ratio(91n,18000n);
  rejected("Q09_raw_normalized_mismatch",wrongMAC,"raw_normalized_join");
  const zeroUnknown=fixture("mix");zeroUnknown.catalog.groups[0].total_physical_cost=0;
  rejected("Q10_unknown_cost_is_not_zero",zeroUnknown,"physical_unknown_preserved");
  const infeasible=clone(certificate);infeasible.upper.point={numerators_hex:["0x2","0x0"],denominator_hex:"0x1"};
  rejected("Q11_infeasible_primal",first,"primal_rows",infeasible);
  const negativeDual=clone(certificate);negativeDual.upper.dual.numerators_hex[0]="-0x1";
  rejected("Q12_negative_dual",first,"dual_nonnegative",negativeDual);
  need(records.length===12,"case_count");
  const result={schema:"hepta.canonical-three-policy-LP.qualification.v1",scope:"synthetic_algebra_only",
    expected_cases:12,returned:7,expected_rejections:5,all_expected:true,records,
    new_models:0,new_exp:0,new_log:0,actual_saved_catalog_solved:false};
  need(JSON.stringify(result).length<=16*1048576,"qualification_output_cap");
  return result;
}
