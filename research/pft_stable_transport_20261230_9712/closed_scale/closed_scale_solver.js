"use strict";
// Exact arithmetic for a finite scalar family. No physical mapping is inferred.
const HeptaClosedScale = (() => {
  const abs = x => x < 0n ? -x : x;
  function gcd(a,b) { a=abs(a); b=abs(b); while(b) { const t=a%b; a=b; b=t; } return a; }
  class Q {
    constructor(n,d=1n) {
      n=BigInt(n); d=BigInt(d);
      if(d===0n) throw new Error("zero denominator");
      if(d<0n) { n=-n; d=-d; }
      const g=gcd(n,d); this.n=n/g; this.d=d/g;
    }
    add(b) { b=q(b); return new Q(this.n*b.d+b.n*this.d,this.d*b.d); }
    sub(b) { b=q(b); return new Q(this.n*b.d-b.n*this.d,this.d*b.d); }
    mul(b) { b=q(b); return new Q(this.n*b.n,this.d*b.d); }
    div(b) { b=q(b); return new Q(this.n*b.d,this.d*b.n); }
    neg() { return new Q(-this.n,this.d); }
    sq() { return this.mul(this); }
    cmp(b) { b=q(b); const v=this.n*b.d-b.n*this.d; return v<0n?-1:v>0n?1:0; }
    text() { return this.d===1n?String(this.n):String(this.n)+"/"+String(this.d); }
  }
  function q(v) {
    if(v instanceof Q) return v;
    if(typeof v==="bigint") return new Q(v);
    if(typeof v==="number" && Number.isSafeInteger(v)) return new Q(BigInt(v));
    if(typeof v==="string" && /^[+-]?\d+(\/[+-]?\d+)?$/.test(v)) {
      const p=v.split("/"); return new Q(BigInt(p[0]),p.length===2?BigInt(p[1]):1n);
    }
    throw new Error("exact integer or rational required");
  }
  const ZERO=q(0), ONE=q(1), TWO=q(2);
  const max=(a,b)=>a.cmp(b)>=0?a:b;
  function prepare(input) {
    if(!input || typeof input!=="object") throw new Error("problem object required");
    const p={q2:q(input.q2),q1:q(input.q1),q0:q(input.q0),c:q(input.c),hinges:[]};
    if(p.q2.cmp(0)<0 || p.q0.cmp(0)<0 ||
       p.q1.sq().cmp(p.q2.mul(p.q0).mul(4))>0) throw new Error("nonnegative quadratic required");
    if(p.c.cmp(0)<=0) throw new Error("positive head penalty required");
    if(!Array.isArray(input.hinges)) throw new Error("hinges array required");
    p.hinges=input.hinges.map(h=>{
      const weight=q(h.weight);
      if(weight.cmp(0)<0 || !Array.isArray(h.lines)) throw new Error("invalid hinge");
      const lines=[{a:ZERO,b:ZERO},...h.lines.map(x=>({a:q(x.intercept),b:q(x.slope)}))];
      return {weight,lines};
    });
    return p;
  }
  function bodyAndSlopes(p,u) {
    u=q(u);
    let value=p.q2.mul(u.sq()).add(p.q1.mul(u)).add(p.q0);
    let left=p.q2.mul(u).mul(2).add(p.q1), right=left;
    for(const h of p.hinges) {
      let top=null, slopes=[];
      for(const line of h.lines) {
        const v=line.a.add(line.b.mul(u));
        const cmp=top===null?1:v.cmp(top);
        if(cmp>0) { top=v; slopes=[line.b]; }
        else if(cmp===0) slopes.push(line.b);
      }
      let lo=slopes[0],hi=slopes[0];
      for(const b of slopes) { if(b.cmp(lo)<0)lo=b; if(b.cmp(hi)>0)hi=b; }
      value=value.add(h.weight.mul(top.sq()));
      left=left.add(h.weight.mul(top).mul(lo).mul(2));
      right=right.add(h.weight.mul(top).mul(hi).mul(2));
    }
    return {value,left,right};
  }
  function evaluate(p,u) {
    u=q(u); if(u.cmp(0)<=0 || u.cmp(1)>0) throw new Error("u outside (0,1]");
    const r=bodyAndSlopes(p,u);
    const reciprocal=ONE.div(u).sub(1);
    const derivative=p.c.mul(u.sub(1)).mul(2).div(u.mul(u).mul(u));
    return {value:r.value.add(p.c.mul(reciprocal.sq())),
      left:r.left.add(derivative),right:r.right.add(derivative)};
  }
  function solve(input,options) {
    const p=prepare(input), minimum=q(options.minimum), iterations=options.iterations;
    if(minimum.cmp(0)<=0 || minimum.cmp(1)>0) throw new Error("minimum outside (0,1]");
    if(!Number.isSafeInteger(iterations) || iterations<1 || iterations>4096)
      throw new Error("fixed integer iteration budget required");
    function exact(u,v,reason,steps) {
      return {status:reason,candidate:u.text(),minimizer_interval:[u.text(),u.text()],
        minimum_value_interval:[v.text(),v.text()],candidate_gap_upper:"0",
        candidate_distance_squared_upper:"0",iterations_used:steps,
        physical_mapping_verified:false,model_forwards:0};
    }
    const lm=evaluate(p,minimum);
    if(minimum.cmp(1)===0) return exact(minimum,lm.value,"singleton",0);
    if(lm.right.cmp(0)>=0) return exact(minimum,lm.value,"left_boundary",0);
    const rm=evaluate(p,ONE);
    if(rm.left.cmp(0)<=0) return exact(ONE,rm.value,"right_boundary",0);
    let a=minimum,b=ONE,fa=lm,fb=rm;
    for(let step=1;step<=iterations;step++) {
      const m=a.add(b).div(2),fm=evaluate(p,m);
      if(fm.right.cmp(0)<0) { a=m; fa=fm; }
      else if(fm.left.cmp(0)>0) { b=m; fb=fm; }
      else return exact(m,fm.value,"zero_subgradient",step);
    }
    const ga=fa.right,gb=fb.left;
    if(ga.cmp(0)>=0 || gb.cmp(0)<=0) throw new Error("invalid bracket signs");
    const crossing=fb.value.sub(fa.value).add(ga.mul(a)).sub(gb.mul(b)).div(ga.sub(gb));
    if(crossing.cmp(a)<0 || crossing.cmp(b)>0) throw new Error("support crossing outside bracket");
    const lower=max(ZERO,fa.value.add(ga.mul(crossing.sub(a))));
    const upper=fb.value,gap=upper.sub(lower);
    if(gap.cmp(0)<0 || gap.cmp(gb.mul(b.sub(a)))>0) throw new Error("invalid enclosure");
    return {status:"fixed_budget_bracket",candidate:b.text(),
      minimizer_interval:[a.text(),b.text()],
      minimum_value_interval:[lower.text(),upper.text()],
      candidate_gap_upper:gap.text(),candidate_distance_squared_upper:gap.div(p.c).text(),
      support_crossing:crossing.text(),support_slopes:[ga.text(),gb.text()],
      iterations_used:iterations,physical_mapping_verified:false,model_forwards:0};
  }
  function probabilityGate(headL1,tailUpper,oscillationBudget) {
    const w=q(headL1),b=q(tailUpper),L=q(oscillationBudget);
    if(w.cmp(0)<=0 || b.cmp(0)<=0 || L.cmp(0)<=0) throw new Error("positive gate inputs required");
    const u=w.mul(b).div(L);
    return {minimum:u.text(),sufficient_interval_nonempty:u.cmp(1)<=0,
      failure_implies_global_infeasibility:false};
  }
  return {Q,q,prepare,bodyAndSlopes,evaluate,solve,probabilityGate};
})();
if(typeof module!=="undefined" && module.exports) module.exports=HeptaClosedScale;
