"use strict";
// Twenty predetermined synthetic cases; no real data and no basis search.
function runConditional12Qualification(sharedDeadline=null) {
  const start=Date.now(),deadline=sharedDeadline===null?start+20000:sharedDeadline;
  if(!Number.isSafeInteger(deadline)||deadline>start+20000)throw Error("qualification_deadline_parameter");
  const names=["Q01_two_block_optimum","Q02_two_fractional_blocks","Q03_only_baseline",
    "Q04_bad_primal","Q05_bad_stationarity","Q06_negative_dual","Q07_singular_basis",
    "Q08_duplicate_basis","Q09_wrong_dimension","Q10_zero_denominator",
    "Q11_coefficient_cap","Q12_2120bit_determinant","Q13_old32768_cap_rejects",
    "Q14_raw_MAC_gate_separate","Q15_P_gain_not_C_gain","Q16_last_of512_hard_rows",
    "Q17_moment_row_binding","Q18_operation_cap","Q19_certificate_bit_cap",
    "Q20_empty_observed_state"];
  const expected=["return","return","return","return","return","return","singular_basis",
    "basis_indices","row_shape","positive_denominator","integer_bits","return",
    "multiply_reservation","return","return","return","moment_row_binding",
    "integer_ops_cap","integer_bits","return"];
  const rows=[],states=[],fixture={reserved_integer_cells:0,reserved_setup_operations:0,
    problem_constructors:0,big_matrix_constructors:0};
  function need(v,m){if(!v)throw Error("oracle:"+m);}
  function reserve(c,o){
    fixture.reserved_integer_cells+=c;fixture.reserved_setup_operations+=o;
    need(fixture.reserved_integer_cells<=100000&&fixture.reserved_setup_operations<=100000,"fixture_reservation");
    need(Date.now()>=start&&Date.now()<=deadline,"qualification_deadline");
  }
  const zeros=()=>Array(12).fill(0n);
  function problem(kind="plain",K=2,P=K){
    reserve(1000+80*K,100*K);fixture.problem_constructors++;
    let C=Array.from({length:2},()=>[10n,9n,10n,10n,10n,10n,10n]);
    if(kind==="half")C=Array.from({length:2},()=>[10n,8n,9n,10n,10n,10n,10n]);
    if(kind==="baseline")C=Array.from({length:2},()=>[10n,9n,9n,9n,9n,9n,9n]);
    const A=Array.from({length:4*K},zeros),b=Array(4*K+14).fill(0n);
    const moments=Array.from({length:K},()=>C.map(row=>row.slice()));
    for(let k=0;k<K;k++)for(let j=0;j<12;j++)A[k][j]=C[Math.floor(j/6)][j%6+1]-C[Math.floor(j/6)][0];
    if(kind==="half"){A[2*K][0]=1n;A[2*K][1]=-1n;A[2*K+1][6]=1n;A[2*K+1][7]=-1n;}
    if(kind==="baseline")A[2*K]=Array(12).fill(1n);
    for(let j=0;j<12;j++)A.push(Array.from({length:12},(_,i)=>i===j?-1n:0n));
    for(let r=0;r<2;r++){A.push(Array.from({length:12},(_,j)=>Math.floor(j/6)===r?1n:0n));b[4*K+12+r]=1n;}
    return {scope:"synthetic_conditional_qualification",population:P,contexts:K,unit_exponent:0,C,A,b,
      raw:Array.from({length:K},zeros),moments};
  }
  function corner(p){const m=4*p.contexts;return [m+12,m+13,...Array.from({length:12},(_,j)=>j).filter(j=>j!==0&&j!==6).map(j=>m+j)];}
  function zeroBasis(p){return Array.from({length:12},(_,j)=>4*p.contexts+j);}
  function rational(v,n,d=1){need(v[0]===String(n)&&v[1]===String(d),"exact_rational");}
  function checked(p,b,w){return checkSuppliedConditional12Basis(p,b,w).verified;}
  function diagonal(){
    reserve(144,2);fixture.big_matrix_constructors++;
    const q=1n<<2119n;return Array.from({length:12},(_,i)=>Array.from({length:12},(_,j)=>i===j?q:0n));
  }
  const cases=[
    w=>{const p=problem(),v=checked(p,corner(p),w);
      need(v.optimality==="exact_conditional_matrix_optimum"&&v.strict_uniform_gain&&v.strict_same_mu_root_gain,"two_block_optimal");
      rational(v.primary_objective,9);rational(v.primal_dual_gap,0);rational(v.same_mu_ratio.value,9,10);
      need(v.weights_numerators.every(row=>row[0]==="0"&&row[1]===v.weights_denominator),"two_separate_simplexes");return v;},
    w=>{const p=problem("half"),m=4*p.contexts;
      const b=[2*p.contexts,2*p.contexts+1,m+12,m+13,...Array.from({length:12},(_,j)=>j)
        .filter(j=>![0,1,6,7].includes(j)).map(j=>m+j)];
      const v=checked(p,b,w);need(v.optimality==="exact_conditional_matrix_optimum","fractional_optimal");
      rational(v.primary_objective,17,2);rational(v.same_mu_ratio.value,17,20);
      for(const row of v.weights_numerators)need(2n*BigInt(row[1])===BigInt(v.weights_denominator)
        &&row[1]===row[2]&&row[0]==="0","half_each_state");return v;},
    w=>{const p=problem("baseline"),m=4*p.contexts;
      const v=checked(p,[2*p.contexts,...Array.from({length:11},(_,j)=>m+j+1)],w);
      need(v.optimality==="exact_conditional_matrix_optimum"&&v.no_uniform_improvement,"baseline_only");
      rational(v.primary_objective,10);rational(v.same_mu_ratio.value,1);
      need(v.weights_numerators.every(row=>row[0]===v.weights_denominator&&row.slice(1).every(x=>x==="0")),"zero_all12");
      return {...v,only_baseline_reason:"one hard pixel row is the sum of all12 nonnegative variables"};},
    w=>{const p=problem(),c=recoverConditional12Basis(p,corner(p),w);c.N[0]=w.add(c.N[0],c.D);
      const v=verifyConditional12Certificate(p,c,w);need(!v.primal_verified&&v.first_primal_violation.kind==="block_simplex","bad_primal");return v;},
    w=>{const p=problem(),c=recoverConditional12Basis(p,corner(p),w);c.M[0]=w.add(c.M[0],c.D);
      const v=verifyConditional12Certificate(p,c,w);need(v.primal_verified&&!v.dual_verified&&v.dual_error==="stationarity","bad_stationarity");return v;},
    w=>{const p=problem(),v=checked(p,zeroBasis(p),w);
      need(v.primal_verified&&!v.dual_verified&&v.dual_error==="negative_dual"&&!v.no_uniform_improvement,"negative_not_certificate");return v;},
    w=>{const p=problem();return recoverConditional12Basis(p,Array.from({length:12},(_,j)=>j),w);},
    w=>{const p=problem(),b=zeroBasis(p);b[1]=b[0];return recoverConditional12Basis(p,b,w);},
    w=>{const p=problem();p.A[0].pop();return recoverConditional12Basis(p,zeroBasis(p),w);},
    w=>{const p=problem();return verifyConditional12Certificate(p,{basis:zeroBasis(p),D:0n,N:zeros(),M:zeros()},w);},
    w=>{const p=problem();p.C[0][1]=1n<<2120n;return recoverConditional12Basis(p,zeroBasis(p),w);},
    w=>{const D=conditional12Bareiss(diagonal(),w);
      need(D===(1n<<25428n)&&w.bits(D)===25429&&w.state.max_integer_bits>32768,"large_exact_determinant");
      return {determinant:String(D),bits:25429,old32768_not_sufficient:true};},
    w=>conditional12Bareiss(diagonal(),w),
    w=>{const p=problem();p.raw[0][0]=1n;const v=checked(p,corner(p),w);
      need(v.optimality==="exact_conditional_matrix_optimum"&&v.primal_verified&&!v.raw_MAC.passed
        &&!v.all_four_metrics_and_raw_MAC_feasible&&!v.candidate_improves_P_and_passes_saved_gates,"raw_not_ignored");
      rational(v.raw_MAC.value,1,4);rational(v.group_max[3].value,0);return v;},
    w=>{const p=problem("plain",2,4);
      for(let k=0;k<2;k++){p.moments[k]=Array.from({length:2},()=>Array(7).fill(10n));p.A[k]=zeros();}
      const v=checked(p,corner(p),w);need(v.optimality==="exact_conditional_matrix_optimum"
        &&v.strict_uniform_gain&&!v.strict_same_mu_root_gain,"P_not_C");
      rational(v.primary_objective,9,2);rational(v.same_mu_ratio.value,1);return v;},
    w=>{const p=problem("plain",512,1078);p.A[1535][0]=1n;
      const v=checked(p,corner(p),w);need(!v.primal_verified&&v.first_primal_violation.row===1535
        &&v.checked_rows.constraints===2062&&v.checked_rows.raw===512&&v.checked_rows.ratio===0,"last_vertex_not_sampled");
      need(v.group_max[2].signs.positive===1&&v.group_max[2].signs.zero===511,"complete512_pixel_rows");return v;},
    w=>{const p=problem();p.moments[0][0][1]+=1n;return recoverConditional12Basis(p,corner(p),w);},
    w=>{const p=problem();return recoverConditional12Basis(p,corner(p),w);},
    w=>{const p=problem();return verifyConditional12Certificate(p,{basis:zeroBasis(p),
      D:1n<<25469n,N:zeros(),M:zeros()},w);},
    w=>{const p=problem();p.C[1]=Array(7).fill(0n);
      for(let k=0;k<p.contexts;k++){p.moments[k][1]=Array(7).fill(0n);for(let j=6;j<12;j++)p.A[k][j]=0n;}
      const m=4*p.contexts,v=checked(p,[m+12,...Array.from({length:11},(_,j)=>m+j+1)],w);
      need(v.optimality==="exact_conditional_matrix_optimum"&&v.weights_numerators[1][0]===v.weights_denominator
        &&v.weights_numerators[1].slice(1).every(x=>x==="0"),"empty_state_valid");
      rational(v.primary_objective,9,2);rational(v.same_mu_ratio.value,9,10);return v;}
  ];
  need(cases.length===20&&names.length===20&&expected.length===20,"fixed20_cases");
  let first_error=null;
  for(let i=0;i<20;i++){
    const row={name:names[i],expected:expected[i],observed:null,passed:false,value:null,error:null,work:null};rows.push(row);
    try{
      reserve(512,1000);
      const reduced=i===12?{integer_bits:32768}:i===17?{integer_ops:0}:{};
      const w=makeConditional12Work(reduced,deadline);states.push(w.state);row.work=w.state;
      row.value=cases[i](w);row.observed="return";row.passed=expected[i]==="return";
    }catch(e){
      if(row.work===null&&e&&e.work){row.work=e.work;states.push(e.work);}
      row.observed=e&&e.code||e&&e.message||String(e);
      row.error={code:row.observed,message:String(e&&e.message||e)};
      row.passed=row.observed===expected[i];
    }
    if(!row.passed){first_error={case:row.name,expected:row.expected,observed:row.observed};break;}
  }
  for(let i=rows.length;i<20;i++)rows.push({name:names[i],expected:expected[i],observed:"not_run",passed:false});
  const totals={};for(const s of states)for(const[k,v]of Object.entries(s.counts))totals[k]=(totals[k]||0)+v;
  const result={schema:"hepta.visibility-conditional12.qualification.v1",
    scope:"only fixed synthetic12-dimensional matrices; no seven real columns/partition decoded",
    passed:first_error===null&&rows.every(r=>r.passed),first_error,
    expected_cases:20,expected_returns:11,expected_rejections:9,
    attempted:rows.filter(r=>r.observed!=="not_run").length,
    normal_returns:rows.filter(r=>r.observed==="return").length,
    designated_rejections:rows.filter(r=>r.passed&&r.observed!=="return").length,
    not_run:rows.filter(r=>r.observed==="not_run").length,cases:rows,
    work_instances:states.length,totals,fixture_reservations:fixture,
    limits_per_work:CONDITIONAL12_LIMITS,shared_work_ms:20000,
    elapsed_ms:Date.now()-start,new_model:0,new_AD:0,new_exp:0,new_log:0,
    basis_searches:0,real_data_reads:0,old_qualification_reused_as_pass:false};
  const text=JSON.stringify(result)+"\n";
  if(text.length>2097152)throw Error("qualification_output_cap");
  return {result,text};
}
