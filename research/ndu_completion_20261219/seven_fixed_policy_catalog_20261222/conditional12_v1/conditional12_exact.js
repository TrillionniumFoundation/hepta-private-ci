"use strict";
// Supplied finite matrix only; real-data provenance is a separate admission.
function checkConditional12Problem(p,w) {
  w.need(p&&typeof p==="object"&&!Array.isArray(p),"problem_object");
  w.need(Object.keys(p).sort().join("|")==="A|C|b|contexts|moments|population|raw|scope|unit_exponent","closed_problem_keys");
  w.need(["synthetic_conditional_qualification","fixed_visibility_saved_F64"].includes(p.scope),"problem_scope");
  w.need(Number.isSafeInteger(p.contexts)&&p.contexts>=1&&p.contexts<=512
    &&Number.isSafeInteger(p.population)&&p.population>=p.contexts&&p.population<=1078,"population_shape");
  w.need(Number.isSafeInteger(p.unit_exponent)&&p.unit_exponent>=0&&p.unit_exponent<=1074,"unit_exponent");
  if(p.scope==="fixed_visibility_saved_F64")
    w.need(p.population===1078&&p.contexts===512&&p.unit_exponent===1074,"actual_fixed_counts");
  const m=4*p.contexts,cb=w.state.limits.coefficient_bits;
  const cell=v=>{w.tick("coefficient_cells");return w.ck(v,cb);};
  function positiveBlock(row) {
    w.need(Array.isArray(row)&&row.length===7,"seven_column_block");
    for(const v of row){cell(v);w.need(v>=0n,"nonnegative_block_moment");}
    w.need(row.every(v=>v===0n)||row.every(v=>v>0n),"complete_positive_or_empty_state");
  }
  w.need(Array.isArray(p.C)&&p.C.length===2,"two_objective_blocks");
  p.C.forEach(positiveBlock);
  const base=w.add(p.C[0][0],p.C[1][0]);
  w.ck(base,cb);w.need(base>0n,"positive_baseline_objective");
  w.need(Array.isArray(p.A)&&p.A.length===m+14&&Array.isArray(p.b)&&p.b.length===m+14,"constraint_shape");
  for(let i=0;i<p.A.length;i++){
    w.need(Array.isArray(p.A[i])&&p.A[i].length===12,"row_shape");
    p.A[i].forEach(cell);cell(p.b[i]);
    if(i<m)w.need(p.b[i]===0n,"hard_rhs_zero");
    else if(i<m+12)w.need(p.b[i]===0n&&p.A[i].every((v,j)=>v===(j===i-m?-1n:0n)),"nonnegative_rows");
    else w.need(p.b[i]===1n&&p.A[i].every((v,j)=>v===(Math.floor(j/6)===i-m-12?1n:0n)),"block_simplex_rows");
  }
  w.need(Array.isArray(p.raw)&&p.raw.length===p.contexts&&Array.isArray(p.moments)&&p.moments.length===p.contexts,"complete_observers");
  for(let k=0;k<p.contexts;k++){
    w.need(Array.isArray(p.raw[k])&&p.raw[k].length===12,"raw_shape");p.raw[k].forEach(cell);
    w.need(Array.isArray(p.moments[k])&&p.moments[k].length===2,"two_vertex_blocks");
    p.moments[k].forEach(positiveBlock);
    w.need(w.add(p.moments[k][0][0],p.moments[k][1][0])>0n,"positive_vertex_baseline");
    for(let r=0;r<2;r++){
      if(p.C[r][0]===0n)w.need(p.moments[k][r].every(v=>v===0n),"C_subset_empty_P_state");
      for(let a=1;a<7;a++)
        w.need(p.A[k][6*r+a-1]===w.sub(p.moments[k][r][a],p.moments[k][r][0]),"moment_row_binding");
    }
  }
  w.checkpoint();
}
function conditional12Bareiss(A,w) {
  w.tick("determinants");w.need(Array.isArray(A)&&A.length===12&&A.every(r=>Array.isArray(r)&&r.length===12),"determinant_size");
  for(const row of A)for(const v of row)w.ck(v,w.state.limits.coefficient_bits);
  w.tick("matrix_cells",144);const M=A.map(r=>r.slice());
  let sign=1n,previous=1n;
  for(let k=0;k<11;k++){
    w.checkpoint();let p=k;while(p<12&&M[p][k]===0n)p++;
    if(p===12)return 0n;
    if(p!==k){w.tick("matrix_cells",2);[M[p],M[k]]=[M[k],M[p]];sign=w.neg(sign);}
    const pivot=M[k][k];
    for(let i=k+1;i<12;i++){
      for(let j=k+1;j<12;j++){
        const value=w.divExact(w.sub(w.mul(pivot,M[i][j]),w.mul(M[i][k],M[k][j])),previous);
        w.tick("matrix_cells");M[i][j]=value;
      }
      w.tick("matrix_cells");M[i][k]=0n;
    }
    previous=pivot;
  }
  return w.ck(w.mul(sign,M[11][11]),w.state.limits.certificate_bits);
}
function conditional12BasisIndices(p,basis,w) {
  w.need(Array.isArray(basis)&&basis.length===12&&new Set(basis).size===12
    &&basis.every(i=>Number.isSafeInteger(i)&&i>=0&&i<p.A.length),"basis_indices");
}
function recoverConditional12Basis(p,basis,w) {
  checkConditional12Problem(p,w);w.tick("bases_attempted");conditional12BasisIndices(p,basis,w);
  w.tick("matrix_cells",288);
  const B=basis.map(i=>p.A[i].slice()),rhs=basis.map(i=>p.b[i]);
  const BT=Array.from({length:12},(_,j)=>B.map(row=>row[j]));
  const d=Array.from({length:12},(_,j)=>w.sub(p.C[Math.floor(j/6)][j%6+1],p.C[Math.floor(j/6)][0]));
  const dualRhs=d.map(w.neg);
  let D=conditional12Bareiss(B,w);w.need(D!==0n,"singular_basis");
  function replace(A,v,j){w.tick("matrix_cells",144);return A.map((row,i)=>row.map((x,k)=>k===j?v[i]:x));}
  const N=Array.from({length:12},(_,j)=>conditional12Bareiss(replace(B,rhs,j),w));
  const M=Array.from({length:12},(_,j)=>conditional12Bareiss(replace(BT,dualRhs,j),w));
  if(D<0n){D=w.neg(D);for(let j=0;j<12;j++){N[j]=w.neg(N[j]);M[j]=w.neg(M[j]);}}
  for(const v of [D,...N,...M])w.ck(v,w.state.limits.certificate_bits);
  return {basis:basis.slice(),D,N,M};
}
function verifyConditional12Certificate(p,cert,w) {
  checkConditional12Problem(p,w);conditional12BasisIndices(p,cert&&cert.basis,w);
  w.need(cert&&Array.isArray(cert.N)&&cert.N.length===12&&Array.isArray(cert.M)&&cert.M.length===12,"certificate_shape");
  const cap=w.state.limits.certificate_bits,D=w.ck(cert.D,cap);
  w.need(D>0n,"positive_denominator");
  const N=cert.N.map(v=>w.ck(v,cap)),M=cert.M.map(v=>w.ck(v,cap));
  const weights=Array.from({length:2},(_,r)=>{
    const part=N.slice(6*r,6*r+6);return [w.sub(D,part.reduce(w.add,0n)),...part];
  });
  let primal=weights.flat().every(v=>v>=0n);
  let firstViolation=primal?null:{kind:"block_simplex",row:null};
  const m=4*p.contexts,groupMax=Array(4).fill(null),groupIndex=Array(4).fill(null);
  const signs=Array.from({length:4},()=>({negative:0,zero:0,positive:0})),residuals=[];
  for(let i=0;i<p.A.length;i++){
    w.tick("exact_rows");const v=w.sub(w.dot(p.A[i],N),w.mul(p.b[i],D));residuals.push(v);
    if(v>0n){primal=false;if(firstViolation===null)firstViolation={kind:i<m?"hard":"bound",row:i,numerator:String(v)};}
    if(i<m){const j=Math.floor(i/p.contexts),k=i%p.contexts;signs[j][v<0n?"negative":v>0n?"positive":"zero"]++;
      if(groupMax[j]===null||w.cmp(v,groupMax[j])>0){groupMax[j]=v;groupIndex[j]=k;}}
  }
  const basisEqualities=cert.basis.every(i=>residuals[i]===0n);
  let rawOK=true,rawMax=null,rawIndex=null;
  for(let k=0;k<p.contexts;k++){
    w.tick("exact_rows");const v=w.dot(p.raw[k],N);
    if(v>0n)rawOK=false;
    if(rawMax===null||w.cmp(v,rawMax)>0){rawMax=v;rawIndex=k;}
  }
  const d=Array.from({length:12},(_,j)=>w.sub(p.C[Math.floor(j/6)][j%6+1],p.C[Math.floor(j/6)][0]));
  let dual=M.every(v=>v>=0n),dualError=dual?null:"negative_dual";
  for(let j=0;j<12;j++){
    const v=w.add(w.mul(d[j],D),w.dot(M,cert.basis.map(i=>p.A[i][j])));
    if(v!==0n){dual=false;if(dualError===null)dualError="stationarity";}
  }
  const base=w.add(p.C[0][0],p.C[1][0]);
  const objective=w.dot(p.C.flat(),weights.flat());
  const lower=w.sub(w.mul(base,D),w.dot(M,cert.basis.map(i=>p.b[i])));
  const gap=w.sub(objective,lower),delta=w.sub(objective,w.mul(base,D));
  const z=[],reduced=[];
  for(let r=0;r<2;r++){
    const at=cert.basis.indexOf(m+12+r),simplexMultiplier=at<0?0n:M[at];
    z.push(w.sub(w.mul(p.C[r][0],D),simplexMultiplier));const row=[];
    for(let a=0;a<7;a++){
      let v=w.sub(w.mul(p.C[r][a],D),z[r]);
      if(a>0)for(let j=0;j<12;j++)if(cert.basis[j]<m)
        v=w.add(v,w.mul(M[j],p.A[cert.basis[j]][6*r+a-1]));
      if(v<0n){dual=false;if(dualError===null)dualError="original_block_column_dual";}row.push(v);
    }
    reduced.push(row);
  }
  w.need(w.add(z[0],z[1])===lower,"block_dual_lower_identity");
  if(primal&&dual)w.need(gap>=0n,"weak_duality_failed");
  const optimum=primal&&dual&&basisEqualities&&gap===0n;
  let ratio=null,ratioIndex=null,gain=null;
  if(primal){
    for(let k=0;k<p.contexts;k++){
      w.tick("exact_rows");
      const numerator=w.dot(p.moments[k].flat(),weights.flat());
      const denominator=w.mul(w.add(p.moments[k][0][0],p.moments[k][1][0]),D);
      w.need(numerator>0n&&denominator>0n,"positive_mixture_moment");
      if(ratio===null||w.cmp(w.mul(numerator,ratio[1]),w.mul(ratio[0],denominator))>0){
        ratio=[numerator,denominator];ratioIndex=k;
      }
    }
    w.need((groupMax[0]<0n)===(ratio[0]<ratio[1]),"moment_support_ratio_identity");
    gain={lower:w.fraction(w.sub(ratio[1],ratio[0]),w.mul(5n,ratio[1])),
      upper:w.fraction(w.sub(ratio[1],ratio[0]),w.mul(5n,ratio[0]))};
  }
  w.tick("integer_ops");const unit=w.ck(1n<<BigInt(p.unit_exponent));
  const objectiveDen=w.mul(D,w.mul(BigInt(p.population),unit));
  const hardDen=w.mul(D,w.mul(w.mul(BigInt(p.contexts),BigInt(p.contexts)),unit));
  const result={
    scope:p.scope,claim:"only the supplied fixed coefficient matrix; no data provenance or deployment claim",
    dimension:12,states:2,columns_per_state:7,
    primal_verified:primal,first_primal_violation:firstViolation,
    basis_equalities_verified:basisEqualities,dual_verified:dual,dual_error:dualError,
    optimality:optimum?"exact_conditional_matrix_optimum":
      primal&&dual?"certified_nonzero_gap_or_nonbasis_witness":primal?"feasible_only":"candidate_rejected",
    weights_numerators:weights.map(r=>r.map(String)),weights_denominator:String(D),
    basis:cert.basis.slice(),dual_numerators:M.map(String),block_dual_z_numerators:z.map(String),
    block_reduced_cost_numerators:reduced.map(r=>r.map(String)),
    primary_objective:w.fraction(objective,objectiveDen),
    primary_delta:w.fraction(delta,objectiveDen),
    lower_bound:dual?w.fraction(lower,objectiveDen):null,
    primal_dual_gap:primal&&dual?w.fraction(gap,objectiveDen):null,
    strict_uniform_gain:primal&&delta<0n,
    no_uniform_improvement:dual&&lower>=w.mul(base,D),
    strict_same_mu_root_gain:primal&&groupMax[0]<0n,
    all_four_metrics_and_raw_MAC_feasible:primal&&rawOK,
    candidate_improves_P_and_passes_saved_gates:primal&&rawOK&&delta<0n,
    metric_order:["moment","negative_quality","pixel","saved_normalized_MAC"],
    group_max:groupMax.map((v,j)=>({index:groupIndex[j],value:w.fraction(v,hardDen),signs:signs[j]})),
    raw_MAC:{passed:rawOK,index:rawIndex,value:w.fraction(rawMax,hardDen),
      scope:"extra original raw-cost acceptance; not substituted into normalized-MAC matrix"},
    same_mu_ratio:ratio===null?null:{index:ratioIndex,value:w.fraction(ratio[0],ratio[1]),CE_gain_bounds:gain},
    dual_scaling:"M/D is for integer rows/objective. Normalized hard-row multipliers multiply by contexts^2/population; bound-row multipliers divide by population*2^unit_exponent.",
    checked_rows:{constraints:p.A.length,raw:p.contexts,ratio:primal?p.contexts:0},
    data_binding_verified:false,physical_dispatcher:null,new_model:0,new_AD:0,new_log:0,new_exp:0
  };
  w.checkpoint();w.state.completed=true;return result;
}
function checkSuppliedConditional12Basis(p,basis,w){
  const certificate=recoverConditional12Basis(p,basis,w);
  const verified=verifyConditional12Certificate(p,certificate,w);
  return {certificate:{basis:certificate.basis,D:String(certificate.D),
    N:certificate.N.map(String),M:certificate.M.map(String)},verified,work:w.state,
    proposal:"caller-supplied12 indices; no basis search or completeness claim"};
}
