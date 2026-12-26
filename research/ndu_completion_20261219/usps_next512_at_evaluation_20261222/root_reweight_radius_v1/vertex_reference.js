(function createRadiusVertexReference() {
"use strict";
// Independent qualification reference: explicit vertices and half-space intersection.
const work={rational_operations:0,gcd_steps:0,dot_products:0};
function insist(ok,msg) { if(!ok) throw new Error("vertex_reference:"+msg); }
function count(key,max) { insist(work[key]<max,"work_cap");work[key]++; }
function rat(a,b=1n) {
  count("rational_operations",100000);
  insist(typeof a==="bigint"&&typeof b==="bigint"&&b!==0n,"ratio");
  if(b<0n) {a=-a;b=-b;}
  insist(a.toString(2).length<=2049&&b.toString(2).length<=2048,"temporary_bits");
  let u=a<0n?-a:a,v=b;
  while(v!==0n) {count("gcd_steps",1000000);const t=u%v;u=v;v=t;}
  a/=u;b/=u;
  insist((a<0n?-a:a).toString(2).length<=512&&b.toString(2).length<=512,"ratio_bits");
  return {a,b};
}
function read(s) {
  insist(Array.isArray(s)&&s.length===2&&s.every(t=>typeof t==="string"&&
    t.length<=156&&/^(0|-?[1-9][0-9]*)$/.test(t)),"text");
  insist(BigInt(s[1])>0n,"denominator");return rat(BigInt(s[0]),BigInt(s[1]));
}
function write(r) { return [r.a.toString(),r.b.toString()]; }
function plus(p,q) { return rat(p.a*q.b+q.a*p.b,p.b*q.b); }
function minus(p,q) { return rat(p.a*q.b-q.a*p.b,p.b*q.b); }
function times(p,q) { return rat(p.a*q.a,p.b*q.b); }
function over(p,q) { insist(q.a!==0n,"division");return rat(p.a*q.b,p.b*q.a); }
function order(p,q) { const d=p.a*q.b-q.a*p.b;return d<0n?-1:d>0n?1:0; }
const ZERO=rat(0n),ONE=rat(1n);
function inputs(rows,strict,margin) {
  insist(Array.isArray(rows)&&rows.length>0&&rows.length<=16,"qualification_rows");
  insist(typeof strict==="boolean","strict");
  const m=read(margin);insist(order(m,ZERO)>=0,"margin");
  const lower=[],upper=[];
  for(const r of rows) {const l=read(r.lo),u=read(r.hi);insist(order(l,u)<=0,"endpoints");lower.push(l);upper.push(u);}
  return {lower,upper,m};
}
function vertex(v,e,j) {
  count("dot_products",20000);
  const common=over(minus(ONE,e),rat(BigInt(v.length)));
  let total=ZERO;
  for(let i=0;i<v.length;i++) total=plus(total,times(plus(common,i===j?e:ZERO),v[i]));
  return total;
}
function noInterval() { return {empty:true,supremum:null,attained:false}; }
function halfspaces(v,strict,m) {
  let left=ZERO,right=ONE,leftClosed=true,rightClosed=true;
  for(let j=0;j<v.length;j++) {
    const at0=vertex(v,ZERO,j), at1=vertex(v,ONE,j);
    const a=plus(at0,m),slope=minus(at1,at0),sign=order(slope,ZERO);
    if(sign===0) {
      if(strict?order(a,ZERO)>=0:order(a,ZERO)>0) return noInterval();
      continue;
    }
    const cut=over(minus(ZERO,a),slope);
    if(sign>0) {
      const c=order(cut,right);
      if(c<0) {right=cut;rightClosed=!strict;}
      else if(c===0) rightClosed=rightClosed&&!strict;
    } else {
      const c=order(cut,left);
      if(c>0) {left=cut;leftClosed=!strict;}
      else if(c===0) leftClosed=leftClosed&&!strict;
    }
    const c=order(left,right);
    if(c>0||(c===0&&!(leftClosed&&rightClosed))) return noInterval();
  }
  insist(order(left,ZERO)===0&&leftClosed,"common_uniform_prefix");
  return {empty:false,supremum:write(right),attained:rightClosed};
}
function maxVertex(v,e) {
  let best=null;
  for(let j=0;j<v.length;j++) {const r=vertex(v,e,j);if(best===null||order(r,best)>0)best=r;}
  return best;
}
function gate(rows,strict=false,margin=["0","1"]) {
  const a=inputs(rows,strict,margin);
  return {certified:halfspaces(a.upper,strict,a.m),not_ruled_out:halfspaces(a.lower,strict,a.m)};
}
function evaluate(rows,epsilon,strict=false,margin=["0","1"]) {
  const a=inputs(rows,strict,margin),e=read(epsilon);
  insist(order(e,ZERO)>=0&&order(e,ONE)<=0,"epsilon");
  const lo=maxVertex(a.lower,e),hi=maxVertex(a.upper,e);
  const l=order(plus(lo,a.m),ZERO),h=order(plus(hi,a.m),ZERO);
  return {support_lower:write(lo),support_upper:write(hi),
    status:(strict?h<0:h<=0)?"certified_pass":(strict?l>=0:l>0)?"certified_failure":"unresolved"};
}
return Object.freeze({gate,evaluate,work:()=>({...work}),maximum_qualification_rows:16});
})
