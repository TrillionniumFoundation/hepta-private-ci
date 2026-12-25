"use strict";
// Independent 12-dimensional caps; no imports, I/O, float solver or model.
const CONDITIONAL12_LIMITS = Object.freeze({
  integer_bits:65536, coefficient_bits:2120, certificate_bits:25469,
  integer_ops:1000000, integer_checks:1500000, gcd_steps:750000,
  coefficient_cells:100000, determinants:25, bases_attempted:1,
  exact_rows:4096, matrix_cells:26000, checkpoints:10000, work_ms:20000
});
function makeConditional12Work(reduced={}, absoluteDeadline=null) {
  const limits={...CONDITIONAL12_LIMITS};
  for(const [k,v] of Object.entries(reduced)) {
    if(!Object.hasOwn(limits,k)||!Number.isSafeInteger(v)||v<0||v>limits[k])
      throw Error("invalid_reduced_cap");
    limits[k]=v;
  }
  const start=Date.now();
  if(absoluteDeadline===null) absoluteDeadline=start+limits.work_ms;
  if(!Number.isSafeInteger(absoluteDeadline)||absoluteDeadline>start+limits.work_ms)
    throw Error("invalid_absolute_deadline");
  const counts=Object.fromEntries(Object.keys(limits)
    .filter(k=>!k.endsWith("_bits")&&k!=="work_ms").map(k=>[k,0]));
  const state={limits,counts,max_integer_bits:0,first_error:null,
    started_ms:start,deadline_ms:absoluteDeadline,last_clock_ms:start,completed:false};
  function fail(code,details=null) {
    if(state.first_error===null) state.first_error={code,details};
    const e=Error(code); e.code=code; e.work=state; throw e;
  }
  function need(ok,code,details=null) { if(!ok) fail(code,details); }
  function checkpoint() {
    counts.checkpoints++;
    need(counts.checkpoints<=limits.checkpoints,"checkpoints_cap");
    const now=Date.now();
    need(Number.isSafeInteger(now)&&now>=state.last_clock_ms,"clock_not_monotone");
    state.last_clock_ms=now; need(now<=absoluteDeadline,"work_deadline");
  }
  function tick(k,n=1) {
    need(Object.hasOwn(counts,k)&&Number.isSafeInteger(n)&&n>=0,"work_counter");
    counts[k]+=n;
    if(counts[k]>limits[k]) fail(k+"_cap",{attempted:counts[k],limit:limits[k]});
    if(k==="integer_ops"&&counts[k]%1024<n) checkpoint();
  }
  const bits=x=>(x<0n?-x:x).toString(2).length;
  function ck(x,cap=limits.integer_bits) {
    tick("integer_checks"); need(typeof x==="bigint","integer_type");
    const n=bits(x); state.max_integer_bits=Math.max(state.max_integer_bits,n);
    need(n<=Math.min(cap,limits.integer_bits),"integer_bits",{bits:n,cap:Math.min(cap,limits.integer_bits)});
    return x;
  }
  function add(a,b) {
    need(Math.max(bits(a),bits(b))+1<=limits.integer_bits,"add_reservation");
    tick("integer_ops"); return ck(a+b);
  }
  function neg(a) { tick("integer_ops"); return ck(-a); }
  const sub=(a,b)=>add(a,neg(b));
  function mul(a,b) {
    need(bits(a)+bits(b)<=limits.integer_bits,"multiply_reservation");
    tick("integer_ops"); return ck(a*b);
  }
  function divExact(a,b) {
    need(b!==0n,"zero_divisor"); tick("integer_ops",2);
    need(a%b===0n,"nonexact_bareiss_division"); return ck(a/b);
  }
  function cmp(a,b) { tick("integer_ops"); return a<b?-1:a>b?1:0; }
  function dot(a,b) {
    need(a.length===b.length&&a.length<=14,"dot_shape");
    let s=0n; for(let i=0;i<a.length;i++) s=add(s,mul(a[i],b[i])); return s;
  }
  function fraction(n,d) {
    need(d!==0n,"fraction_zero_denominator");
    if(d<0n) { n=neg(n); d=neg(d); }
    let a=n<0n?neg(n):n,b=d;
    while(b!==0n) { tick("gcd_steps"); tick("integer_ops"); const r=a%b; a=b; b=r; }
    return [divExact(n,a).toString(),divExact(d,a).toString()];
  }
  checkpoint();
  return {state,need,fail,tick,checkpoint,bits,ck,add,sub,neg,mul,divExact,cmp,dot,fraction};
}
