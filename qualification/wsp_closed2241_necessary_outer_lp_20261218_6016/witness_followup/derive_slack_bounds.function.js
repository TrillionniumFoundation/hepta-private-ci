"use strict";
// Exact consequences of the existing verified necessary-outer witness.
// No optimizer, network, model, randomness, or mutation of the supplied witness.
return function derive(input) {
  const C = input.certificate;
  if (C.schema !== "closed2241-exact-necessary-outer-ball-certificate.v1") throw Error("schema");
  if (!Array.isArray(C.positive_weights) || C.positive_weights.length !== 50) throw Error("50 support weights");
  const abs = x => x < 0n ? -x : x;
  const gcd = (a,b) => { a=abs(a); b=abs(b); let steps=0; while(b) { if(++steps>4096) throw Error("gcd bound"); const r=a%b; a=b;b=r; } return a; };
  const rat = (n,d=1n) => {
    if(d===0n) throw Error("zero denominator");
    if(d<0n){n=-n;d=-d;}
    const g=gcd(n,d);
    return [n/g,d/g];
  };
  const parse = x => {
    if(!x || !/^-?[0-9]{1,650}$/.test(x.numerator) || !/^[0-9]{1,650}$/.test(x.denominator)) throw Error("bounded exact integer");
    return rat(BigInt(x.numerator),BigInt(x.denominator));
  };
  const add=(a,b)=>rat(a[0]*b[1]+b[0]*a[1],a[1]*b[1]);
  const sub=(a,b)=>rat(a[0]*b[1]-b[0]*a[1],a[1]*b[1]);
  const mul=(a,b)=>rat(a[0]*b[0],a[1]*b[1]);
  const div=(a,b)=>rat(a[0]*b[1],a[1]*b[0]);
  const cmp=(a,b)=>{const v=a[0]*b[1]-b[0]*a[1];return v<0n?-1:v>0n?1:0;};
  const same=(a,b)=>cmp(a,b)===0;
  const encode=a=>({numerator:a[0].toString(),denominator:a[1].toString()});
  const floor18=a=>{
    if(a[0]<0n)throw Error("positive display");
    const t=a[0]*1000000000000000000n/a[1];
    const s=t.toString().padStart(19,"0");
    return s.slice(0,-18)+"."+s.slice(-18);
  };
  const weights=C.positive_weights.map(parse);
  if(weights.some(w=>w[0]<=0n))throw Error("nonpositive support");
  const total=weights.reduce(add,rat(0n));
  const squared=weights.map(w=>mul(w,w)).reduce(add,rat(0n));
  const maximum=weights.reduce((a,b)=>cmp(a,b)>0?a:b,rat(0n));
  if(!same(maximum,rat(1n)))throw Error("not declared max normalization");
  const required=parse(C.weighted_required_rhs),support=parse(C.ball_support_upper);
  const eta=sub(required,support);
  if(eta[0]<=0n || !same(eta,parse(C.exact_separation_margin)))throw Error("positive exact separation");
  const linf=div(eta,total),l1=div(eta,maximum),l2Squared=div(mul(eta,eta),squared);
  const tolerance=rat(1n,1000000000000n);
  const remaining=sub(eta,mul(total,tolerance));
  if(remaining[0]<=0n)throw Error("claimed tiny tolerance exclusion failed");
  return {
    schema:"hepta-existing-witness-rhs-relaxation-bounds.v1",
    input_certificate_sha256:input.certificate_sha256,
    input_certificate_git_blob_sha:input.certificate_git_blob_sha,
    positive_support_rows:50,
    normalized_multiplier_l1:encode(total),
    normalized_multiplier_l2_squared:encode(squared),
    normalized_multiplier_linf:encode(maximum),
    exact_existing_separation_margin:encode(eta),
    necessary_rhs_slack_linf_lower:encode(linf),
    necessary_rhs_slack_linf_decimal_floor18:floor18(linf),
    necessary_rhs_slack_l1_lower:encode(l1),
    necessary_rhs_slack_l2_squared_lower:encode(l2Squared),
    all_rows_rhs_slack_at_most_one_trillionth_still_infeasible:true,
    exact_remaining_separation_at_one_trillionth:encode(remaining),
    scope:"Only nonnegative RHS relaxation of the SAME necessary linear system and SAME original R ball. Not weight-change norms, value losses, label-edit sufficiency, or a changed-radius result.",
    counts:{new_solver_calls:0,new_Actor:0,new_head_forward:0,new_value_DP:0,new_backward:0,new_native:0,new_checkpoints:0,new_samples:0,new_multiplier_search:0}
  };
};