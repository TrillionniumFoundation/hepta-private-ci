"use strict";

/*
 * Source-only mathematical admission rules.
 * No I/O, random source, model, policy execution, optimization or old oracle call.
 * Input is one bounded ASCII JSON string. Probabilistic/data premises are external.
 */
function crediblePortfolioRule(inputText) {
  const limits = Object.freeze({
    input_bytes: 2097152, bits: 4096, guards: 8000000,
    rational: 2000000, integer: 16000000, gcd: 16000000,
    comparisons: 2000000, prefix: 128
  });
  const work = {guards:0,rational:0,integer:0,gcd:0,comparisons:0,
    records:0,weighted_cells:0,nodes:0,edges:0,max_bits:0};
  const prefix = [];
  let phase = "admission";
  function need(ok, name) {
    work.guards++;
    if (work.guards > limits.guards) throw new Error("guard_budget");
    if (!ok) throw new Error(name);
  }
  function tick(k) {
    work[k]++;
    need(work[k] <= limits[k], k + "_budget");
  }
  function bits(x) {
    const b = (x < 0n ? -x : x).toString(2).length;
    work.max_bits = Math.max(work.max_bits, b);
    need(b <= limits.bits, "integer_bit_budget");
    return b;
  }
  function addi(a,b) {
    tick("integer");
    need(Math.max(bits(a),bits(b)) + 1 <= limits.bits, "add_bit_budget");
    const c=a+b; bits(c); return c;
  }
  function muli(a,b) {
    tick("integer");
    if (a===0n || b===0n) return 0n;
    need(bits(a)+bits(b) <= limits.bits, "multiply_bit_budget");
    const c=a*b; bits(c); return c;
  }
  function gcd(a,b) {
    a=a<0n?-a:a; b=b<0n?-b:b;
    while (b!==0n) {tick("gcd"); const t=a%b; a=b; b=t;}
    return a;
  }
  function rat(n,d=1n) {
    tick("rational"); bits(n); bits(d); need(d!==0n,"zero_denominator");
    if(d<0n){n=-n;d=-d;}
    const g=gcd(n,d); return {n:n/g,d:d/g};
  }
  const Z=rat(0n), O=rat(1n);
  function parse(s) {
    need(typeof s==="string" && s.length<=160 &&
      /^-?(0|[1-9][0-9]*)(\/[1-9][0-9]*)?$/.test(s),"rational_string");
    const a=s.split("/"), n=BigInt(a[0]), d=a.length===2?BigInt(a[1]):1n;
    need(bits(n)<=256 && bits(d)<=256,"input_rational_bits");
    return rat(n,d);
  }
  function put(a){return a.d===1n?a.n.toString():a.n.toString()+"/"+a.d.toString();}
  function add(a,b){return rat(addi(muli(a.n,b.d),muli(b.n,a.d)),muli(a.d,b.d));}
  function neg(a){return rat(-a.n,a.d);}
  function sub(a,b){return add(a,neg(b));}
  function mul(a,b){return rat(muli(a.n,b.n),muli(a.d,b.d));}
  function div(a,b){need(b.n!==0n,"divide_zero");return rat(muli(a.n,b.d),muli(a.d,b.n));}
  function cmp(a,b){tick("comparisons");const x=muli(a.n,b.d),y=muli(b.n,a.d);return x<y?-1:x>y?1:0;}
  function min(a,b){return cmp(a,b)<=0?a:b;}
  function max(a,b){return cmp(a,b)>=0?a:b;}
  function bounded(a,lo,hi,name){need(cmp(a,lo)>=0&&cmp(a,hi)<=0,name);return a;}
  function nat(x,lo,hi,name){need(Number.isSafeInteger(x)&&x>=lo&&x<=hi,name);return x;}
  function count(s){need(typeof s==="string"&&/^(0|[1-9][0-9]*)$/.test(s)&&s.length<=5,"count_string");const n=Number(s);return nat(n,0,65536,"count_range");}
  function id(s){need(typeof s==="string"&&/^[A-Za-z0-9_.-]{1,48}$/.test(s),"identifier");return s;}
  function ids(a,lo,hi,name){need(Array.isArray(a),"id_array");nat(a.length,lo,hi,name);a.forEach(id);need(new Set(a).size===a.length,"unique_ids");return a;}
  function note(x){need(prefix.length<limits.prefix,"prefix_budget");prefix.push(x);}
  function ceilDiv(a,b){need(a>=0n&&b>0n,"ceil_div_domain");tick("integer");return (a+b-1n)/b;}
  function ceilSqrt(a) {
    need(a>=0n,"sqrt_domain");
    if(a===0n)return 0n;
    let lo=0n,hi=1n<<BigInt(Math.ceil(bits(a)/2));
    while(lo<hi){tick("integer");const mid=(lo+hi)/2n;
      if(muli(mid,mid)>=a)hi=mid;else lo=mid+1n;}
    return lo;
  }
  function gridRadius(num,den,g) {
    const Q=1n<<BigInt(g);
    return rat(ceilSqrt(ceilDiv(muli(num,muli(Q,Q)),den)),Q);
  }
  function parseShape(x,k,p,j,name){
    need(Array.isArray(x)&&x.length===k,name);
    return x.map(row=>{need(Array.isArray(row)&&row.length===p,name);
      return row.map(col=>{need(Array.isArray(col)&&col.length===j,name);
        return col.map(v=>bounded(parse(v),neg(O),O,name));});});
  }

  function risk(x) {
    phase="risk";
    need(x.observation_profile==="independent_complete_iid_vectors","complete_iid_profile_required");
    need(x.family_scope==="frozen_complete_policies","frozen_family_required");
    need(x.law_profile==="fixed_bounded_density_catalogue","fixed_density_profile_required");
    const p=ids(x.policy_ids,1,8,"policy_count").length;
    need(x.policy_ids[0]==="baseline","baseline_column_zero");
    const k=ids(x.law_ids,1,4,"law_count").length;
    const j=nat(x.outputs,1,4,"output_count");
    const q=nat(x.tail_bits,1,64,"tail_bits");
    const g=nat(x.radius_grid_bits,0,24,"radius_grid_bits");
    const delta=bounded(parse(x.delta_budget),Z,O,"delta_range");
    need(cmp(delta,Z)>0&&cmp(delta,O)<0,"delta_open_unit");
    const events=(p-1)*k*j;
    const union=rat(BigInt(events),1n<<BigInt(q));
    need(cmp(union,delta)<=0,"simultaneous_failure_budget");
    need(Array.isArray(x.density_bounds)&&x.density_bounds.length===k,"density_bound_shape");
    const B=x.density_bounds.map(s=>bounded(parse(s),O,rat(16n),"density_bound_range"));
    need(Array.isArray(x.records)&&x.records.length>=1&&x.records.length<=1024,"record_count");
    const sums=Array.from({length:k},()=>Array.from({length:p},()=>Array.from({length:j},()=>Z)));
    let n=0;
    for(const row of x.records) {
      const c=count(row.multiplicity);need(c>=1,"positive_multiplicity");
      n+=c;need(n<=65536,"sample_count_cap");
      need(Array.isArray(row.density)&&row.density.length===k,"density_shape");
      const w=row.density.map((s,a)=>bounded(parse(s),Z,B[a],"density_range"));
      need(Array.isArray(row.errors)&&row.errors.length===p,"complete_policy_outcomes");
      for(const e of row.errors){need(Array.isArray(e)&&e.length===j,"complete_output_outcomes");
        for(const v of e)need(v===0||v===1,"binary_complete_outcome");}
      for(let a=0;a<k;a++)for(let m=1;m<p;m++)for(let b=0;b<j;b++){
        const d=row.errors[m][b]-row.errors[0][b];
        if(d!==0)sums[a][m][b]=add(sums[a][m][b],mul(w[a],rat(BigInt(c*d))));
        work.weighted_cells++;
      }
      work.records++;
    }
    need(n>0,"positive_sample_count");
    const radii=B.map(b=>{
      const r=gridRadius(muli(7n*BigInt(q),muli(b.n,b.n)),
        muli(5n*BigInt(n),muli(b.d,b.d)),g);
      need(cmp(mul(rat(5n*BigInt(n)),mul(r,r)),
        mul(rat(7n*BigInt(q)),mul(b,b)))>=0,"exact_hoeffding_sufficient_inequality");
      return r;
    });
    const means=sums.map(a=>a.map(m=>m.map(v=>div(v,rat(BigInt(n))))));
    const upper=means.map((a,aa)=>a.map((m,mm)=>m.map(v=>
      mm===0?Z:max(neg(O),min(O,add(v,radii[aa]))))));
    note({stage:"complete_vectors",compressed_records:work.records,independent_units_declared:n});
    return {
      n,policy_ids:x.policy_ids,law_ids:x.law_ids,outputs:j,
      mean_by_law_policy_output:means.map(a=>a.map(m=>m.map(put))),
      upper_by_law_policy_output:upper.map(a=>a.map(m=>m.map(put))),
      radius_by_law:radii.map(put),union_failure_bound:put(union),
      baseline_exact_zero:true,normalizes_empirical_density:false,
      confidence_is_conditional_on_external_data_contract:true,
      observed_zero_is_structural_zero:false
    };
  }

  function mixture(x) {
    phase="mixture";
    need(x.seed_profile==="early_public_independent_affine_zero_flow","seed_profile");
    need(x.gain_profile==="same_law_complete_episode_lower_bounds","same_law_gain_profile");
    const p=ids(x.policy_ids,1,8,"policy_count").length;
    need(x.policy_ids[0]==="baseline","baseline_column_zero");
    const k=ids(x.law_ids,1,4,"law_count").length;
    const j=nat(x.outputs,1,4,"output_count");
    need(Array.isArray(x.weights)&&x.weights.length===p&&
      x.weights.every(v=>typeof v==="string"),"one_shared_weight_vector");
    const w=x.weights.map(v=>bounded(parse(v),Z,O,"weight_range"));
    need(cmp(w.reduce(add,Z),O)===0,"simplex_sum");
    const U=parseShape(x.risk_upper,k,p,j,"risk_upper_shape");
    need(Array.isArray(x.gain_lower)&&x.gain_lower.length===k,"gain_shape");
    const G=x.gain_lower.map(a=>{need(Array.isArray(a)&&a.length===p,"gain_shape");
      return a.map(v=>bounded(parse(v),neg(O),O,"unit_value_gain_range"));});
    for(let a=0;a<k;a++){
      need(U[a][0].every(v=>cmp(v,Z)===0)&&cmp(G[a][0],Z)===0,"baseline_structural_zero");
    }
    const R=Array.from({length:k},(_,a)=>Array.from({length:j},(_,b)=>
      w.reduce((s,wm,m)=>add(s,mul(wm,U[a][m][b])),Z)));
    const gain=G.map(row=>w.reduce((s,wm,m)=>add(s,mul(wm,row[m])),Z));
    const riskPass=R.every(a=>a.every(v=>cmp(v,Z)<=0));
    const gainPass=gain.every(v=>cmp(v,Z)>0);
    const forbidden=[];
    for(let a=0;a<k;a++)for(let b=0;b<j;b++){
      if(U[a].every(m=>cmp(m[b],Z)>=0)){
        for(let m=1;m<p;m++)if(cmp(U[a][m][b],Z)>0)
          forbidden.push({law:a,output:b,policy:m});
      }
    }
    note({stage:"one_weight_vector",laws:k,policies:p});
    return {
      risk_upper_by_law_output:R.map(a=>a.map(put)),gain_lower_by_law:gain.map(put),
      risk_pass:riskPass,strict_gain_pass:gainPass,
      certified_quality_conditional:riskPass&&gainPass,
      forced_zero_weight_columns:forbidden,
      optimization_performed:false,physical_admission_checked:false,
      seed_or_policy_executed:false,gain_event_and_data_provenance_checked:false
    };
  }

  function calibratedSelection(x) {
    phase="calibrated_selection";
    need(x.calibration&&typeof x.calibration==="object","calibration_input");
    const s=x.selection;
    need(s&&typeof s==="object"&&!Array.isArray(s),"selection_input");
    const keys=Object.keys(s).sort();
    need(JSON.stringify(keys)===JSON.stringify([
      "gain_failure_bound","gain_lower","gain_profile","seed_profile","weights"
    ]),"selection_fields_no_bound_override");
    const r=risk(x.calibration);
    const gainDelta=bounded(parse(s.gain_failure_bound),Z,O,"gain_failure_bound");
    const m=mixture({seed_profile:s.seed_profile,gain_profile:s.gain_profile,
      weights:s.weights,gain_lower:s.gain_lower,policy_ids:r.policy_ids,
      law_ids:r.law_ids,outputs:r.outputs,risk_upper:r.upper_by_law_policy_output});
    return {calibration:r,selection:m,
      combined_failure_bound:put(min(O,add(parse(r.union_failure_bound),gainDelta))),
      conditional_quality:m.certified_quality_conditional,
      external_gain_certificate_and_data_contract_verified:false};
  }

  function tv(x) {
    phase="kernel_tv";
    need(Array.isArray(x.counts)&&x.counts.length>=1&&x.counts.length<=64,"complete_structural_atom_counts");
    const counts=x.counts.map(count),d=counts.length,n=counts.reduce((a,b)=>a+b,0);
    need(n<=65536,"sample_count_cap");
    const q=nat(x.tail_bits,1,64,"tail_bits"),g=nat(x.radius_grid_bits,0,24,"radius_grid_bits");
    let r;
    if(d===1)r=Z;
    else if(n===0)r=O;
    else r=min(O,gridRadius(7n*BigInt(d+q),20n*BigInt(n),g));
    if(d>1&&n>0&&cmp(r,O)<0)
      need(cmp(mul(rat(20n*BigInt(n)),mul(r,r)),rat(7n*BigInt(d+q)))>=0,"exact_tv_sufficient_inequality");
    return {atoms:d,n,epsilon:put(r),row_failure_bound:put(rat(1n,1n<<BigInt(q))),
      zero_frequency_atoms_retained:true,
      zero_count_uses_full_simplex:d>1&&n===0,
      row_iid_and_joint_support_are_external_premises:true};
  }

  function value(x) {
    phase="value";
    id(x.law_id);
    need(x.operator_profile==="fixed_law_monotone_uniform_box_defect","operator_profile");
    need(Array.isArray(x.nodes)&&x.nodes.length>=1&&x.nodes.length<=64,"node_count");
    const n=x.nodes.length,E=Array(n),ranks=x.nodes.map(v=>nat(v.rank,0,64,"rank"));
    for(let i=n-1;i>=0;i--){
      const v=x.nodes[i];need(Array.isArray(v.children)&&v.children.length<=64,"children");
      need(new Set(v.children).size===v.children.length,"unique_children");
      if(v.children.length===0){
        E[i]=bounded(parse(v.terminal_error),Z,rat(16n),"terminal_error");
      }else{
        let child=Z;
        for(const c of v.children){
          nat(c,i+1,n-1,"topological_child");need(ranks[c]>ranks[i],"strict_rank");
          child=max(child,E[c]);work.edges++;
        }
        const defect=bounded(parse(v.defect),Z,rat(16n),"full_box_defect");
        const residual=bounded(parse(v.residual),Z,rat(16n),"residual");
        const L=bounded(parse(v.lipschitz),Z,rat(16n),"lipschitz");
        E[i]=add(add(defect,residual),mul(L,child));
      }
      work.nodes++;
    }
    const u=bounded(parse(x.estimate_root),Z,O,"unit_value_estimate");
    return {law_id:x.law_id,error_by_node:E.map(put),root_error:put(E[0]),
      root_interval:[put(max(Z,sub(u,E[0]))),put(min(O,add(u,E[0])))],
      nodewise_max_child:true,adjacent_rank_assumed:false,
      joint_defect_and_box_certificates_checked:false,mu_changed_at_nodes:false};
  }

  function capital(x) {
    phase="capital";
    id(x.law_id);
    need(x.reference_profile==="one_reference_law_with_terminal_density","reference_profile");
    const B=bounded(parse(x.density_bound),O,rat(16n),"density_bound_range");
    need(Array.isArray(x.nodes)&&x.nodes.length>=1&&x.nodes.length<=64,"node_count");
    const n=x.nodes.length,C=Array(n),ranks=x.nodes.map(v=>nat(v.rank,0,64,"rank"));
    for(let i=n-1;i>=0;i--){
      const v=x.nodes[i];need(Array.isArray(v.edges)&&v.edges.length<=64,"edges");
      if(v.edges.length===0)C[i]=bounded(parse(v.terminal_upper),Z,B,"terminal_upper");
      else{
        need(new Set(v.edges.map(e=>e.to)).size===v.edges.length,"unique_children");
        let sum=Z,ps=Z,lo=B,hi=Z;
        for(const e of v.edges){
          const c=nat(e.to,i+1,n-1,"topological_child");need(ranks[c]>ranks[i],"strict_rank");
          const p=bounded(parse(e.p),Z,O,"probability");
          ps=add(ps,p);sum=add(sum,mul(p,C[c]));lo=min(lo,C[c]);hi=max(hi,C[c]);
          work.edges++;
        }
        need(cmp(ps,O)===0,"probability_sum");
        const eps=bounded(parse(v.tv_radius),Z,O,"tv_radius");
        C[i]=min(B,add(sum,mul(sub(hi,lo),eps)));
      }
      work.nodes++;
    }
    return {law_id:x.law_id,capital_by_node:C.map(put),root_capital:put(C[0]),
      robust_conditional_envelope:true,root_risk_comparison_not_inferred:true,
      true_kernel_event_and_terminal_domination_are_external_premises:true,
      physical_zero_mass_branches_not_certified_by_statistics:true};
  }

  try {
    need(typeof inputText==="string"&&inputText.length<=limits.input_bytes,"input_size");
    need(!/[^\x00-\x7f]/.test(inputText),"ascii_json");
    const x=JSON.parse(inputText);
    need(x&&typeof x==="object"&&!Array.isArray(x),"input_object");
    need(x.schema==="hepta.credible-policy-rule.input.v1","schema");
    let result;
    if(x.kind==="risk")result=risk(x);
    else if(x.kind==="calibrated_selection")result=calibratedSelection(x);
    else if(x.kind==="mixture")result=mixture(x);
    else if(x.kind==="kernel_tv")result=tv(x);
    else if(x.kind==="value")result=value(x);
    else if(x.kind==="capital")result=capital(x);
    else throw new Error("unknown_kind");
    phase="complete";
    return {schema:"hepta.credible-policy-rule.result.v1",complete:true,first_error:null,phase,work,prefix,result};
  } catch(e) {
    return {schema:"hepta.credible-policy-rule.result.v1",complete:false,
      first_error:{message:String(e&&e.message||e),phase},phase,work,prefix,result:null};
  }
}
