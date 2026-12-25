"use strict";
// A supplied-weight feasibility interface. The original optimum checker is unchanged.
function verifyConditional12Weights(p,weights,w){
  checkConditional12Problem(p,w);
  w.need(weights&&typeof weights==="object"&&!Array.isArray(weights)
    &&Object.keys(weights).sort().join("|")==="denominator|numerators","weights_closed_keys");
  const D=w.ck(weights.denominator,w.state.limits.certificate_bits);
  w.need(D>0n,"weights_positive_denominator");
  w.need(Array.isArray(weights.numerators)&&weights.numerators.length===2
    &&weights.numerators.every(r=>Array.isArray(r)&&r.length===7),"weights_two_seven_blocks");
  const W=weights.numerators.map(row=>row.map(v=>w.ck(v,w.state.limits.certificate_bits)));
  for(const row of W)w.need(row.every(v=>v>=0n)&&row.reduce(w.add,0n)===D,"weights_block_simplex");
  w.tick("matrix_cells",40);
  const flatW=W.flat(),N=W.flatMap(row=>row.slice(1)),m=4*p.contexts;
  let matrixOK=true,rawOK=true,firstViolation=null,rawMax=null,rawIndex=null;
  const groupMax=Array(4).fill(null),groupIndex=Array(4).fill(null);
  const signs=Array.from({length:4},()=>({negative:0,zero:0,positive:0}));
  for(let i=0;i<p.A.length;i++){
    w.tick("exact_rows");const v=w.sub(w.dot(p.A[i],N),w.mul(p.b[i],D));
    if(v>0n){matrixOK=false;if(firstViolation===null)firstViolation={kind:i<m?"hard":"bound",row:i,numerator:String(v)};}
    if(i<m){
      const j=Math.floor(i/p.contexts),k=i%p.contexts;signs[j][v<0n?"negative":v>0n?"positive":"zero"]++;
      if(groupMax[j]===null||w.cmp(v,groupMax[j])>0){groupMax[j]=v;groupIndex[j]=k;}
    }
  }
  for(let k=0;k<p.contexts;k++){
    w.tick("exact_rows");const v=w.dot(p.raw[k],N);
    if(v>0n){rawOK=false;if(firstViolation===null)firstViolation={kind:"raw_MAC",row:k,numerator:String(v)};}
    if(rawMax===null||w.cmp(v,rawMax)>0){rawMax=v;rawIndex=k;}
  }
  let ratio=null,ratioIndex=null;
  for(let k=0;k<p.contexts;k++){
    w.tick("exact_rows");
    const numerator=w.dot(p.moments[k].flat(),flatW);
    const denominator=w.mul(w.add(p.moments[k][0][0],p.moments[k][1][0]),D);
    w.need(numerator>0n&&denominator>0n,"weights_positive_mixture_moment");
    if(ratio===null||w.cmp(w.mul(numerator,ratio[1]),w.mul(ratio[0],denominator))>0){
      ratio=[numerator,denominator];ratioIndex=k;
    }
  }
  w.need((groupMax[0]<0n)===(ratio[0]<ratio[1]),"weights_moment_support_ratio_identity");
  const base=w.add(p.C[0][0],p.C[1][0]),objective=w.dot(p.C.flat(),flatW);
  const delta=w.sub(objective,w.mul(base,D));
  w.tick("integer_ops");const unit=w.ck(1n<<BigInt(p.unit_exponent));
  const objectiveDen=w.mul(D,w.mul(BigInt(p.population),unit));
  const hardDen=w.mul(D,w.mul(w.mul(BigInt(p.contexts),BigInt(p.contexts)),unit));
  const passed=matrixOK&&rawOK;
  const result={
    schema:"hepta.conditional12.given-weights-feasibility.v1",scope:p.scope,
    primal_verified:matrixOK,all_four_metrics_and_raw_MAC_feasible:passed,first_violation:firstViolation,
    weights_numerators:W.map(r=>r.map(String)),weights_denominator:String(D),
    primary_objective:w.fraction(objective,objectiveDen),primary_delta:w.fraction(delta,objectiveDen),
    strict_uniform_gain:matrixOK&&delta<0n,strict_same_mu_root_gain:matrixOK&&groupMax[0]<0n,
    candidate_improves_P_and_passes_saved_gates:passed&&delta<0n,
    optimality:"not_claimed_given_weights",dual:null,basis:null,
    metric_order:["moment","negative_quality","pixel","saved_normalized_MAC"],
    group_max:groupMax.map((v,j)=>({index:groupIndex[j],value:w.fraction(v,hardDen),signs:signs[j]})),
    raw_MAC:{passed:rawOK,index:rawIndex,value:w.fraction(rawMax,hardDen)},
    same_mu_ratio:{index:ratioIndex,value:w.fraction(ratio[0],ratio[1]),CE_gain_bounds:{
      lower:w.fraction(w.sub(ratio[1],ratio[0]),w.mul(5n,ratio[1])),
      upper:w.fraction(w.sub(ratio[1],ratio[0]),w.mul(5n,ratio[0]))}},
    checked_rows:{constraints:p.A.length,raw:p.contexts,ratio:p.contexts},
    data_binding_verified:false,physical_dispatcher:null,new_model:0,new_AD:0,new_log:0,new_exp:0
  };
  w.checkpoint();w.state.completed=true;return result;
}
function visibility32Floor(full,denominator,w){
  w.ck(full,128);w.ck(denominator,128);
  w.need(denominator>0n&&full>0n&&full<denominator,"visibility32_ratio_domain");
  const D=4294967296n,scaled=w.mul(D,full);w.tick("integer_ops",2);
  const q=w.ck(scaled/denominator),remainder=w.ck(scaled%denominator);
  w.need(q>=0n&&q<D&&remainder>=0n&&remainder<denominator,"visibility32_floor_range");
  w.need(w.add(w.mul(q,denominator),remainder)===scaled,"visibility32_floor_identity");
  const alphaN=w.mul(q,denominator),alphaD=scaled;
  w.need(alphaN<=alphaD,"visibility32_convex_range");
  return {D,q,remainder,alphaN,alphaD};
}
function visibility32Weights(D,q,w){
  w.ck(D,33);w.ck(q,33);w.need(D>0n&&D<=4294967296n&&q>=0n&&q<=D,"visibility32_weight_counts");
  return {denominator:D,numerators:[[0n,D,0n,0n,0n,0n,0n],[0n,w.sub(D,q),q,0n,0n,0n,0n]]};
}
