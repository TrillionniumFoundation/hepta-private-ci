"use strict";
// Eight predetermined proposal cases; one proposal/basis per case, not an open search.
function runConditional12CandidateQualification(sharedDeadline=null){
  const start=Date.now(),deadline=sharedDeadline===null?start+20000:sharedDeadline;
  if(!Number.isSafeInteger(deadline)||deadline>start+20000)throw Error("candidate_qualification_deadline");
  const names=["P01_two_blocks","P02_only_baseline","P03_last_hard_vertex",
    "P04_pivot_cap","P05_float_cap","P06_invalid_coefficient","P07_no_iteration_no_optimum","P08_fractional_blocks"];
  const expected=["return","return","return","proposal_pivots_cap","proposal_float_ops_cap",
    "integer_bits","return","return"];
  const rows=[],setup={reserved_cells:0,reserved_operations:0,problem_constructors:0};
  function need(ok,code){if(!ok)throw Error("candidate_oracle:"+code);}
  function problem(kind="plain",K=2,P=K){
    setup.reserved_cells+=1000+80*K;setup.reserved_operations+=1000+100*K;setup.problem_constructors++;
    need(setup.reserved_cells<=100000&&setup.reserved_operations<=100000,"setup_cap");
    need(Date.now()>=start&&Date.now()<=deadline,"setup_deadline");
    const zero=()=>Array(12).fill(0n);
    const C=Array.from({length:2},()=>kind==="half"?[10n,8n,9n,10n,10n,10n,10n]:
      kind==="baseline"?[10n,9n,9n,9n,9n,9n,9n]:[10n,9n,10n,10n,10n,10n,10n]);
    const A=Array.from({length:4*K},zero),b=Array(4*K+14).fill(0n);
    for(let k=0;k<K;k++)for(let j=0;j<12;j++)A[k][j]=C[Math.floor(j/6)][j%6+1]-C[Math.floor(j/6)][0];
    if(kind==="baseline")A[2*K]=Array(12).fill(1n);
    if(kind==="half"){A[2*K][0]=1n;A[2*K][1]=-1n;A[2*K+1][6]=1n;A[2*K+1][7]=-1n;}
    for(let j=0;j<12;j++)A.push(Array.from({length:12},(_,i)=>i===j?-1n:0n));
    for(let r=0;r<2;r++){A.push(Array.from({length:12},(_,j)=>Math.floor(j/6)===r?1n:0n));b[4*K+12+r]=1n;}
    return {scope:"synthetic_conditional_qualification",population:P,contexts:K,unit_exponent:0,C,A,b,
      raw:Array.from({length:K},zero),moments:Array.from({length:K},()=>C.map(r=>r.slice()))};
  }
  function fraction(x,n,d=1){need(x[0]===String(n)&&x[1]===String(d),"rational");}
  const make=[
    ()=>({p:problem(),caps:{}}),
    ()=>({p:problem("baseline"),caps:{}}),
    ()=>{const p=problem("plain",512,1078);p.A[1535][0]=1n;return {p,caps:{}};},
    ()=>({p:problem(),caps:{pivots:0}}),
    ()=>({p:problem(),caps:{float_ops:0}}),
    ()=>{const p=problem();p.C[0][1]=1n<<2120n;return {p,caps:{}};},
    ()=>({p:problem(),caps:{iterations:0}}),
    ()=>({p:problem("half"),caps:{}})
  ];
  const oracle=[
    out=>{need(out.status==="exact_conditional_matrix_optimum","two_blocks_exact");
      fraction(out.verified.primary_objective,9);fraction(out.verified.same_mu_ratio.value,9,10);
      need(out.proposal.counts.pivots===2&&out.proposal.trace.length===3,"fixed_two_pivots");},
    out=>{need(out.status==="exact_conditional_matrix_optimum"&&out.verified.no_uniform_improvement,"baseline_dual");
      fraction(out.verified.primary_objective,10);fraction(out.verified.same_mu_ratio.value,1);},
    out=>{need(out.status==="exact_conditional_matrix_optimum","last_vertex_exact");
      fraction(out.verified.primary_objective,19,1078);fraction(out.verified.same_mu_ratio.value,19,20);
      need(out.verified.checked_rows.constraints===2062&&out.verified.checked_rows.raw===512
        &&out.verified.checked_rows.ratio===512,"all512_rechecked");
      need(out.proposal.trace.some(r=>r.entering_row===1535),"last_row_used_by_proposal");},
    out=>{need(out.phase==="proposal"&&out.exact_certificate_attempts===0&&out.proposal.counts.pivots===1
      &&out.proposal.trace[0].phase==="pivot_proposed","attempted_pivot_retained");},
    out=>{need(out.phase==="proposal"&&out.proposal.validation_complete&&out.proposal.counts.float_ops===2
      &&out.exact_certificate_attempts===0,"float_cap_before_conversion");},
    out=>{need(out.phase==="proposal"&&!out.proposal.validation_complete&&out.proposal.counts.float_ops===0
      &&out.proposal.validation_work.first_error.details.bits===2121,"validation_before_float");},
    out=>{need(out.status==="feasible_only"&&out.proposal.status==="iteration_limit"
      &&out.proposal.trace.length===0&&out.verified.primal_verified&&!out.verified.dual_verified
      &&!out.verified.no_uniform_improvement,"no_iteration_is_not_global_certificate");},
    out=>{need(out.status==="exact_conditional_matrix_optimum","fractional_exact");
      fraction(out.verified.primary_objective,17,2);fraction(out.verified.same_mu_ratio.value,17,20);}
  ];
  let first_error=null;
  for(let i=0;i<8;i++){
    const row={name:names[i],expected:expected[i],observed:null,passed:false,run:null,error:null};rows.push(row);
    try{
      const {p,caps}=make[i]();row.run=solveConditional12SavedProblem(p,caps,deadline);
      row.observed=row.run.first_error?row.run.first_error.code:"return";
      need(row.observed===expected[i],"expected_status");oracle[i](row.run);row.passed=true;
    }catch(e){row.error={message:String(e&&e.message||e),code:e&&e.code||null};}
    if(!row.passed){first_error={case:row.name,expected:row.expected,observed:row.observed,error:row.error};break;}
  }
  for(let i=rows.length;i<8;i++)rows.push({name:names[i],expected:expected[i],observed:"not_run",passed:false});
  const result={schema:"hepta.visibility-conditional12.proposal-qualification.v1",
    passed:first_error===null&&rows.every(r=>r.passed),first_error,cases:rows,
    expected_cases:8,expected_returns:5,expected_rejections:3,
    normal_returns:rows.filter(r=>r.observed==="return").length,
    designated_rejections:rows.filter(r=>r.passed&&r.observed!=="return").length,
    not_run:rows.filter(r=>r.observed==="not_run").length,
    setup_reservations:setup,proposal_limits:CONDITIONAL12_PROPOSAL_LIMITS,
    shared_work_ms:20000,elapsed_ms:Date.now()-start,new_model:0,new_AD:0,real_data_reads:0,
    scope:"fixed synthetic proposal oracles; no guarantee of global convergence or real-table solution"};
  const text=JSON.stringify(result)+"\n";if(text.length>2097152)throw Error("proposal_qualification_output_cap");
  return {result,text};
}
function runConditional12AllQualification(){
  const start=Date.now(),deadline=start+20000;
  const exact=runConditional12Qualification(deadline);
  const proposal=exact.result.passed?runConditional12CandidateQualification(deadline):null;
  const result={schema:"hepta.visibility-conditional12.all-qualification.v1",
    passed:exact.result.passed&&proposal!==null&&proposal.result.passed,
    exact:exact.result,proposal:proposal===null?{status:"not_run"}:proposal.result,
    expected_cases:28,shared_work_ms:20000,elapsed_ms:Date.now()-start,
    actual_seven_column_data:null,actual_visibility_partition:null,new_model:0,new_AD:0,
    old_six_dimensional_qualification_reused:false};
  const text=JSON.stringify(result)+"\n";if(text.length>2097152)throw Error("all_qualification_output_cap");
  return {result,text};
}
