"use strict";
// Exact checker for seven saved columns. No model, file I/O, exp/log or solver imports.
function makeSevenLPWork(reduced={}) {
  const limits={integer_ops:3000000,integer_checks:6000000,gcd_steps:1000000,integer_bits:32768,
    coefficient_bits:2120,word_decodes:40000,coefficient_cells:120000,exact_rows:12000,
    determinants:40,float_ops:16000000,pivots:256,bases_attempted:4,input_bytes:2097152,word_fields:56000,id_fields:16000};
  for(const [k,v] of Object.entries(reduced)){
    if(!Object.prototype.hasOwnProperty.call(limits,k)||!Number.isSafeInteger(v)||v<0||v>limits[k])throw Error("invalid_reduced_cap");
    limits[k]=v;
  }
  const counts=Object.fromEntries(Object.keys(limits).filter(k=>!k.endsWith("_bits")).map(k=>[k,0]));
  const state={limits,counts,max_integer_bits:0,first_error:null};
  function fail(code,details=null){if(state.first_error===null)state.first_error={code,details};const e=Error(code);e.code=code;throw e;}
  function need(ok,code,details=null){if(!ok)fail(code,details);}
  function tick(k,n=1){counts[k]+=n;if(counts[k]>limits[k])fail(k+"_cap",{attempted:counts[k],limit:limits[k]});}
  const bits=x=>(x<0n?-x:x).toString(2).length;
  function ck(x,cap=limits.integer_bits){cap=Math.min(cap,limits.integer_bits);tick("integer_checks");need(typeof x==="bigint","integer_type");const b=bits(x);state.max_integer_bits=Math.max(state.max_integer_bits,b);need(b<=cap,"integer_bits",{bits:b,cap});return x;}
  function add(a,b){need(Math.max(bits(a),bits(b))+1<=limits.integer_bits,"add_reservation");tick("integer_ops");return ck(a+b);}
  function neg(a){tick("integer_ops");return ck(-a);}
  const sub=(a,b)=>add(a,neg(b));
  function mul(a,b){need(bits(a)+bits(b)<=limits.integer_bits,"multiply_reservation");tick("integer_ops");return ck(a*b);}
  function divExact(a,b){need(b!==0n,"zero_divisor");tick("integer_ops",2);need(a%b===0n,"nonexact_bareiss_division");return ck(a/b);}
  function cmp(a,b){tick("integer_ops");return a<b?-1:a>b?1:0;}
  const dot=(a,b)=>{need(a.length===b.length,"dot_shape");let s=0n;for(let i=0;i<a.length;i++)s=add(s,mul(a[i],b[i]));return s;};
  function fraction(n,d){need(d!==0n,"fraction_zero_denominator");if(d<0n){n=neg(n);d=neg(d);}let a=n<0n?neg(n):n,b=d;
    while(b!==0n){tick("gcd_steps");tick("integer_ops");const r=a%b;a=b;b=r;}
    return [divExact(n,a).toString(),divExact(d,a).toString()];
  }
  return {state,fail,need,tick,bits,ck,add,sub,neg,mul,divExact,cmp,dot,fraction};
}
function checkSevenProblem(p,w) {
  w.need(p&&Array.isArray(p.C)&&p.C.length===7&&Number.isSafeInteger(p.contexts)&&p.contexts>=1&&p.contexts<=512,"problem_shape");
  w.need(["synthetic_exact_matrix","saved_float64_catalog"].includes(p.scope),"problem_scope");
  const m=4*p.contexts;
  w.need(Array.isArray(p.A)&&p.A.length===m+7&&Array.isArray(p.b)&&p.b.length===p.A.length,"constraint_shape");
  w.need(Number.isSafeInteger(p.population)&&p.population>=p.contexts&&p.population<=1078,"population_count");
  w.need(Number.isSafeInteger(p.unit_exponent)&&p.unit_exponent>=0&&p.unit_exponent<=1074,"unit_exponent");
  for(const v of p.C){w.ck(v,w.state.limits.coefficient_bits);w.need(v>0n,"positive_column_moment");}
  for(let i=0;i<p.A.length;i++){
    w.need(Array.isArray(p.A[i])&&p.A[i].length===6,"row_shape");
    for(const v of p.A[i]){w.tick("coefficient_cells");w.ck(v,w.state.limits.coefficient_bits);}
    w.ck(p.b[i],2);
    if(i<m)w.need(p.b[i]===0n,"hard_rhs_zero");
    else if(i<m+6){w.need(p.b[i]===0n&&p.A[i].every((v,j)=>v===(j===i-m?-1n:0n)),"nonnegative_rows");}
    else w.need(p.b[i]===1n&&p.A[i].every(v=>v===1n),"simplex_row");
  }
  w.need(Array.isArray(p.raw)&&p.raw.length===p.contexts&&Array.isArray(p.moments)&&p.moments.length===p.contexts,"raw_and_moment_rows");
  for(const row of p.raw){w.need(Array.isArray(row)&&row.length===6,"raw_shape");for(const v of row)w.ck(v,w.state.limits.coefficient_bits);}
  for(const row of p.moments){w.need(Array.isArray(row)&&row.length===7,"moment_vertex_shape");for(const v of row){w.ck(v,w.state.limits.coefficient_bits);w.need(v>0n,"positive_vertex_moment");}}
}
function sevenBareiss(A,w) {
  w.tick("determinants");const n=A.length;w.need(n===6&&A.every(r=>r.length===6),"determinant_size");
  const M=A.map(r=>r.slice());let sign=1n,previous=1n;
  for(let k=0;k<n-1;k++){
    let p=k;while(p<n&&M[p][k]===0n)p++;
    if(p===n)return 0n;
    if(p!==k){[M[p],M[k]]=[M[k],M[p]];sign=w.neg(sign);}
    const pivot=M[k][k];
    for(let i=k+1;i<n;i++){
      for(let j=k+1;j<n;j++)M[i][j]=w.divExact(w.sub(w.mul(pivot,M[i][j]),w.mul(M[i][k],M[k][j])),previous);
      M[i][k]=0n;
    }
    previous=pivot;
  }
  return w.mul(sign,M[n-1][n-1]);
}
function recoverSevenBasis(p,basis,w) {
  checkSevenProblem(p,w);w.tick("bases_attempted");
  w.need(Array.isArray(basis)&&basis.length===6&&new Set(basis).size===6&&basis.every(i=>Number.isSafeInteger(i)&&i>=0&&i<p.A.length),"basis_indices");
  const B=basis.map(i=>p.A[i].slice()),rhs=basis.map(i=>p.b[i]);
  let D=sevenBareiss(B,w);w.need(D!==0n,"singular_basis");
  const N=Array.from({length:6},(_,j)=>sevenBareiss(B.map((r,i)=>r.map((v,k)=>k===j?rhs[i]:v)),w));
  const d=p.C.slice(1).map(v=>w.sub(v,p.C[0])),BT=Array.from({length:6},(_,i)=>B.map(r=>r[i])),dualRhs=d.map(v=>w.neg(v));
  const M=Array.from({length:6},(_,j)=>sevenBareiss(BT.map((r,i)=>r.map((v,k)=>k===j?dualRhs[i]:v)),w));
  if(D<0n){D=w.neg(D);for(let j=0;j<6;j++){N[j]=w.neg(N[j]);M[j]=w.neg(M[j]);}}
  return {basis:basis.slice(),D,N,M};
}
function verifySevenCertificate(p,cert,w) {
  checkSevenProblem(p,w);
  w.need(cert&&Array.isArray(cert.basis)&&cert.basis.length===6&&new Set(cert.basis).size===6&&cert.basis.every(i=>Number.isSafeInteger(i)&&i>=0&&i<p.A.length),"certificate_basis");
  w.need(Array.isArray(cert.N)&&cert.N.length===6&&Array.isArray(cert.M)&&cert.M.length===6,"certificate_shape");
  const D=w.ck(cert.D);w.need(D>0n,"positive_denominator");
  for(const v of [...cert.N,...cert.M])w.ck(v);
  const N=cert.N,M=cert.M,total=N.reduce(w.add,0n),weights=[w.sub(D,total),...N];
  let primal=weights.every(v=>v>=0n),firstViolation=primal?null:{kind:"simplex",weights:weights.map(String)};
  const groupMax=Array(4).fill(null),groupIndex=Array(4).fill(null),signs=Array.from({length:4},()=>({negative:0,zero:0,positive:0}));
  for(let i=0;i<p.A.length;i++){
    w.tick("exact_rows");const residual=w.sub(w.dot(p.A[i],N),w.mul(p.b[i],D));
    if(residual>0n){primal=false;if(firstViolation===null)firstViolation={kind:i<4*p.contexts?"hard":"bound",row:i,residual_numerator:String(residual)};}
    if(i<4*p.contexts){const j=Math.floor(i/p.contexts),k=i%p.contexts;signs[j][residual<0n?"negative":residual>0n?"positive":"zero"]++;
      if(groupMax[j]===null||w.cmp(residual,groupMax[j])>0){groupMax[j]=residual;groupIndex[j]=k;}}
  }
  let rawOK=true,rawMax=null,rawIndex=null;
  for(let k=0;k<p.raw.length;k++){
    w.tick("exact_rows");const r=w.dot(p.raw[k],N);if(r>0n)rawOK=false;
    if(rawMax===null||w.cmp(r,rawMax)>0){rawMax=r;rawIndex=k;}
  }
  let dual=M.every(v=>v>=0n),dualError=dual?null:"negative_dual";
  const d=p.C.slice(1).map(v=>w.sub(v,p.C[0]));
  for(let j=0;j<6;j++){
    const r=w.add(w.mul(d[j],D),w.dot(M,cert.basis.map(i=>p.A[i][j])));
    if(r!==0n){dual=false;if(dualError===null)dualError="stationarity";}
  }
  const objective=w.dot(p.C,weights),lower=w.sub(w.mul(p.C[0],D),w.dot(M,cert.basis.map(i=>p.b[i]))),gap=w.sub(objective,lower);
  const originalReduced=Array.from({length:7},(_,a)=>{
    let v=w.sub(w.mul(p.C[a],D),lower);
    if(a>0)for(let j=0;j<6;j++)if(cert.basis[j]<4*p.contexts)v=w.add(v,w.mul(M[j],p.A[cert.basis[j]][a-1]));
    if(v<0n){dual=false;if(dualError===null)dualError="original_column_dual";}return v;
  });
  if(primal&&dual)w.need(gap>=0n,"weak_duality_failed");
  const optimal=primal&&dual&&gap===0n,delta=w.sub(objective,w.mul(p.C[0],D));
  let ratioMax=null,ratioIndex=null,gain=null;
  if(primal){
    for(let k=0;k<p.moments.length;k++){
      const numerator=w.dot(p.moments[k],weights),denominator=w.mul(p.moments[k][0],D);
      w.need(numerator>0n&&denominator>0n,"positive_mixture_moment");
      if(ratioMax===null||w.cmp(w.mul(numerator,ratioMax[1]),w.mul(ratioMax[0],denominator))>0){ratioMax=[numerator,denominator];ratioIndex=k;}
    }
    gain={lower:w.fraction(w.sub(ratioMax[1],ratioMax[0]),w.mul(5n,ratioMax[1])),upper:w.fraction(w.sub(ratioMax[1],ratioMax[0]),w.mul(5n,ratioMax[0]))};
  }
  const objectiveDen=w.mul(D,w.mul(BigInt(p.population),1n<<BigInt(p.unit_exponent)));
  const hardDen=w.mul(D,w.mul(BigInt(p.contexts*p.contexts),1n<<BigInt(p.unit_exponent)));
  const separating=p.A.slice(0,4*p.contexts).findIndex(r=>r.every(v=>v>0n));
  return {
    scope:p.scope,primal_verified:primal,first_primal_violation:firstViolation,dual_verified:dual,dual_error:dualError,
    optimality:optimal?"exact_saved_catalog_optimum":primal&&dual?"certified_nonzero_gap":primal?"feasible_only":"candidate_rejected",
    weights_numerators:weights.map(String),weights_denominator:String(D),basis:cert.basis.slice(),dual_numerators:M.map(String),original_column_reduced_cost_numerators:originalReduced.map(String),
    primary_objective:w.fraction(objective,objectiveDen),primary_delta:w.fraction(delta,objectiveDen),
    lower_bound:dual?w.fraction(lower,objectiveDen):null,primal_dual_gap:primal&&dual?w.fraction(gap,objectiveDen):null,
    strict_uniform_gain:primal&&delta<0n,nonbaseline_mass_positive:primal&&total>0n,
    saved_four_metrics_and_raw_MAC_feasible:primal&&rawOK,saved_recovery_candidate:primal&&rawOK&&delta<0n,
    no_uniform_improvement:dual&&w.cmp(lower,w.mul(p.C[0],D))>=0,
    nonbaseline_feasibility:primal&&total>0n?"witness":separating>=0?"proved_none_by_one_hard_row":"unresolved",
    only_baseline_feasible_one_row_certificate:separating<0?null:{row:separating,positive_nonbaseline_coefficients:p.A[separating].map(String)},
    constraint_order:["moment","negative_quality","pixel","saved_normalized_MAC"],
    group_max:groupMax.map((v,j)=>({index:groupIndex[j],value:w.fraction(v,hardDen),signs:signs[j]})),
    strict_same_mu_root_gain:primal&&groupMax[0]<0n,
    raw_MAC_check:{passed:rawOK,index:rawIndex,value:w.fraction(rawMax,hardDen),meaning:"additional exact raw-cost gate; not substituted for saved normalized coefficients"},
    same_mu_max_moment_ratio:ratioMax===null?null:{index:ratioIndex,value:w.fraction(ratioMax[0],ratioMax[1]),log_free_CE_gain_bounds:gain},
    dispatcher:null,physical_mixture_verified:false,parameter_interpolation_performed:false
  };
}
