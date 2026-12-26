(function createReweightRadius() {
"use strict";
const NAMES = ["moment","negative_quality","pixel","normalized_linear_mac","raw_linear_mac"];
const CAPS = Object.freeze({rows:512, gates:64, rational_bits:512,
  intermediate_bits:2048, operations:1000000, gcd_steps:20000000});
const W = {operations:0, gcd_steps:0, gates:0, canonical_comparisons:0};
function fail(code) { throw new Error("radius:" + code); }
function need(ok, code) { if (!ok) fail(code); }
function tick(key, n=1) {
  need(Number.isSafeInteger(n) && n >= 0 && W[key]+n <= CAPS[key], "cap_"+key);
  W[key] += n;
}
function bits(x) { return (x<0n ? -x : x).toString(2).length; }
function bounded(x, limit=CAPS.intermediate_bits) { need(bits(x)<=limit,"integer_bits"); return x; }
function gcd(a,b) {
  a=a<0n?-a:a;
  while (b) { tick("gcd_steps"); const t=a%b; a=b; b=t; }
  return a;
}
function q(n,d=1n) {
  tick("operations"); bounded(n); bounded(d);
  need(d>0n,"positive_denominator");
  const g=gcd(n,d), a=n/g, b=d/g;
  bounded(a,CAPS.rational_bits); bounded(b,CAPS.rational_bits);
  return [a,b];
}
function decimal(s) {
  need(typeof s==="string" && s.length<=156 && /^(0|-?[1-9][0-9]*)$/.test(s),"canonical_decimal");
  return bounded(BigInt(s),CAPS.rational_bits);
}
function parse(a) { need(Array.isArray(a)&&a.length===2,"ratio_shape"); return q(decimal(a[0]),decimal(a[1])); }
function out(a) { return [a[0].toString(),a[1].toString()]; }
function add(a,b) { return q(bounded(a[0]*b[1]+b[0]*a[1]),bounded(a[1]*b[1])); }
function neg(a) { return q(-a[0],a[1]); }
function sub(a,b) { return add(a,neg(b)); }
function mul(a,b) { return q(bounded(a[0]*b[0]),bounded(a[1]*b[1])); }
function div(a,b) {
  need(b[0]!==0n,"division_by_zero");
  const sign=b[0]<0n?-1n:1n;
  return q(bounded(sign*a[0]*b[1]),bounded(sign*a[1]*b[0]));
}
function cmp(a,b) { tick("operations"); const z=bounded(a[0]*b[1]-b[0]*a[1]); return z<0n?-1:z>0n?1:0; }
const Z=[0n,1n], O=[1n,1n], PRIMARY=[1n,512n];
function iv(end, closed) { return {empty:false,supremum:out(end),attained:closed}; }
function empty() { return {empty:true,supremum:null,attained:false}; }
function interval(a,b,strict,margin) {
  const offset=add(a,margin), slope=sub(b,a);
  need(cmp(slope,Z)>=0,"max_below_mean");
  const c=cmp(offset,Z);
  if (cmp(slope,Z)===0) return (strict?c<0:c<=0)?iv(O,true):empty();
  if (c>0 || (strict&&c===0)) return empty();
  const cut=div(neg(offset),slope), end=cmp(cut,O);
  return end>0?iv(O,true):iv(cut,!strict);
}
function extrema(v) {
  let sum=Z, max=v[0];
  for (const x of v) { sum=add(sum,x); if(cmp(x,max)>0) max=x; }
  return {mean:div(sum,q(BigInt(v.length))),max};
}
function support(s,e) { return add(s.mean,mul(e,sub(s.max,s.mean))); }
function status(lo,hi,strict,margin) {
  const l=cmp(add(lo,margin),Z), h=cmp(add(hi,margin),Z);
  return (strict?h<0:h<=0)?"certified_pass":
    (strict?l>=0:l>0)?"certified_failure":"unresolved";
}
function admitted(rows,strict,margin) {
  need(Array.isArray(rows)&&rows.length>=1&&rows.length<=CAPS.rows,"row_count");
  need(typeof strict==="boolean","strict_flag");
  const m=parse(margin); need(cmp(m,Z)>=0,"negative_margin");
  const lo=[],hi=[];
  for (const r of rows) {
    need(r&&typeof r==="object"&&!Array.isArray(r)&&Object.keys(r).sort().join(",")==="hi,lo","row_shape");
    const a=parse(r.lo),b=parse(r.hi); need(cmp(a,b)<=0,"reversed_interval"); lo.push(a);hi.push(b);
  }
  return {lo:extrema(lo),hi:extrema(hi),margin:m};
}
function gate(rows,strict=false,margin=["0","1"]) {
  tick("gates"); const a=admitted(rows,strict,margin);
  const lower=support(a.lo,PRIMARY),upper=support(a.hi,PRIMARY);
  return {n:rows.length,strict,margin:out(a.margin),
    lower:{mean:out(a.lo.mean),maximum:out(a.lo.max),slope:out(sub(a.lo.max,a.lo.mean))},
    upper:{mean:out(a.hi.mean),maximum:out(a.hi.max),slope:out(sub(a.hi.max,a.hi.mean))},
    certified:interval(a.hi.mean,a.hi.max,strict,a.margin),
    not_ruled_out:interval(a.lo.mean,a.lo.max,strict,a.margin),
    primary:{epsilon:out(PRIMARY),support_lower:out(lower),support_upper:out(upper),
      status:status(lower,upper,strict,a.margin)}};
}
function evaluate(rows,epsilon,strict=false,margin=["0","1"]) {
  const e=parse(epsilon); need(cmp(e,Z)>=0&&cmp(e,O)<=0,"epsilon_domain");
  const a=admitted(rows,strict,margin),lo=support(a.lo,e),hi=support(a.hi,e);
  return {support_lower:out(lo),support_upper:out(hi),status:status(lo,hi,strict,a.margin)};
}
function intersect(items) {
  need(Array.isArray(items)&&items.length>=1&&items.length<=5,"intersection_count");
  let end=O,closed=true;
  for (const I of items) {
    need(I&&typeof I.empty==="boolean"&&typeof I.attained==="boolean","interval_shape");
    if(I.empty) { need(I.supremum===null&&!I.attained,"empty_interval_shape"); return empty(); }
    const e=parse(I.supremum); need(cmp(e,Z)>=0&&cmp(e,O)<=0,"interval_domain");
    need(cmp(e,Z)!==0||I.attained,"empty_zero_open");
    const c=cmp(e,end); if(c<0) { end=e;closed=I.attained; } else if(c===0) closed=closed&&I.attained;
  }
  return iv(end,closed);
}
function hexadecimal(s) {
  need(typeof s==="string"&&s.length<=132&&/^-?0x(0|[1-9a-f][0-9a-f]*)$/.test(s)&&s!=="-0x0","canonical_hex");
  return bounded(s[0]==="-"?-BigInt(s.slice(1)):BigInt(s),CAPS.rational_bits);
}
function originalRatio(r) {
  need(r&&r.reduction_required===false,"original_ratio_shape");
  return q(hexadecimal(r.numerator_hex),hexadecimal(r.denominator_hex));
}
function canonicalRows(c,ids) {
  need(c&&c.schema==="hepta.canonical-reward.saved-context-comparison.v1"&&
    c.profile==="hepta.canonical-reward.exact-dyadic-linear-mac-eta5.v1","comparison_profile");
  need(c.n===512&&Array.isArray(ids)&&ids.length===512&&
    ids.every((id,i)=>id===4000512+i),"fixed_USPS_ids");
  need(Array.isArray(c.context_ids)&&JSON.stringify(c.context_ids)===JSON.stringify(ids)&&
    Array.isArray(c.vertices)&&c.vertices.length===512,"complete_original_vertices");
  need(c.epsilon&&c.epsilon.numerator===1&&c.epsilon.denominator===512&&
    JSON.stringify(c.constraint_order)===JSON.stringify(NAMES),"original_primary_unchanged");
  const n=512n,G=1n<<160n,den=512n*n*G;
  need(hexadecimal(c.vertex_denominator_hex)===den,"original_denominator");
  const cols=NAMES.map(()=>({lo:[],hi:[]}));
  for(let i=0;i<512;i++) {
    const v=c.vertices[i]; need(v.identity===ids[i],"vertex_identity");
    for(const [key,side] of [["lower_numerators_hex","lo"],["upper_numerators_hex","hi"]]) {
      need(Array.isArray(v[key])&&v[key].length===5,"vertex_width");
      for(let j=0;j<5;j++) cols[j][side].push(hexadecimal(v[key][j]));
    }
  }
  const result={};
  for(let j=0;j<5;j++) {
    const ends={};
    for(const side of ["lo","hi"]) {
      const V=cols[j][side];let total=0n;
      for(const v of V) { tick("operations");total=bounded(total+v); }
      need(total%(512n*n)===0n,"grid_sum_integrality");
      const sum=total/(512n*n), d=V.map(v=>{
        tick("operations");const a=bounded(v-511n*sum);
        need(a%n===0n,"grid_row_integrality");return a/n;
      });
      let maximum=V[0];for(const v of V)if(v>maximum)maximum=v;
      const got=originalRatio(c.supports[NAMES[j]][side==="lo"?"lower":"upper"]);
      need(cmp(got,q(maximum,den))===0,"original_support_join");
      ends[side]=d;
    }
    result[NAMES[j]]=ends.lo.map((x,i)=>{
      need(x<=ends.hi[i],"recovered_interval_order"); return {lo:out(q(x,G)),hi:out(q(ends.hi[i],G))};
    });
  }
  W.canonical_comparisons++;
  return result;
}
function canonical(c,ids) {
  const rows=canonicalRows(c,ids),gates={};
  for(const name of NAMES) {
    gates[name]=gate(rows[name]);
    const s=gates[name].primary.status, old=s==="certified_pass"?"certified_nonpositive":
      s==="certified_failure"?"certified_positive":"unresolved";
    need(c.supports[name].status===old,"original_status_join");
  }
  const pass=NAMES.slice(0,4).every(k=>gates[k].primary.status==="certified_pass");
  need(c.all_local_four_hard_upper_bounds_nonpositive===pass,"original_four_join");
  return {schema:"hepta.saved-root-reweight-radius.v1",n:512,context_ids:ids.slice(),
    primary_epsilon_unchanged:["1","512"],metrics:gates,
    original_four:{certified:intersect(NAMES.slice(0,4).map(k=>gates[k].certified)),
      not_ruled_out:intersect(NAMES.slice(0,4).map(k=>gates[k].not_ruled_out))},
    all_five:{certified:intersect(NAMES.map(k=>gates[k].certified)),
      not_ruled_out:intersect(NAMES.map(k=>gates[k].not_ruled_out))},
    strict_moment:gate(rows.moment,true),
    scope:"root fixed-sample distribution only; saved interval outer bounds; no generalization or physical-cost claim"};
}
function twoCandidates(original) {
  const ids=Array.from({length:512},(_,i)=>4000512+i);
  need(original&&original.schema==="hepta.usps-next512.final-comparisons.v1"&&
    original.reference==="old_mean"&&original.primary==="omit_at"&&
    original.mechanistic_secondary==="keep_at","original_three_arm_labels");
  need(original.epsilon&&original.epsilon.numerator===1&&original.epsilon.denominator===512&&
    JSON.stringify(original.context_ids)===JSON.stringify(ids),"original_final_population");
  need(Array.isArray(original.comparisons)&&original.comparisons.length===2,"two_original_comparisons");
  for(let i=0;i<2;i++) {
    const row=original.comparisons[i];
    need(row.arm===(i===0?"keep_at":"omit_at")&&row.reference==="old_mean"&&
      row.work&&row.work.completed===true&&row.work.context_pairs_returned===512&&
      row.work.vertices_returned===512,"original_arm_and_completion");
  }
  return {schema:"hepta.usps-frozen-three-arm.radius-supplement.v1",
    reference:"old_mean",primary:"omit_at",mechanistic_secondary:"keep_at",
    candidates:{keep_at:canonical(original.comparisons[0].result,ids),
      omit_at:canonical(original.comparisons[1].result,ids)},
    primary_epsilon_changed:false,samples_changed:false,policy_selection_performed:false};
}
return Object.freeze({names:NAMES.slice(),caps:CAPS,gate,evaluate,intersect,
  canonical,twoCandidates,work:()=>({...W})});
})
