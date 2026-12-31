"use strict";
// Exact arithmetic and query-local finite observation-tree Bellman recursion.
// Factory input has no task observations or evaluation labels.
return (() => {
  const abs = n => n < 0n ? -n : n;
  function gcd(a,b) { a=abs(a); b=abs(b); while(b){const t=a%b;a=b;b=t;} return a; }
  function r(n,d=1n) {
    if(typeof n!=="bigint"||typeof d!=="bigint"||d===0n) throw Error("integer rational required");
    if(d<0n){n=-n;d=-d;} const g=gcd(n,d); return {n:n/g,d:d/g};
  }
  function F(x) {
    if(typeof x!=="string"||! /^-?[0-9]+(?:\/[1-9][0-9]*)?$/.test(x)) throw Error("exact decimal fraction string required");
    const p=x.split("/"); return r(BigInt(p[0]),p.length===2?BigInt(p[1]):1n);
  }
  const add=(a,b)=>r(a.n*b.d+b.n*a.d,a.d*b.d);
  const sub=(a,b)=>r(a.n*b.d-b.n*a.d,a.d*b.d);
  const mul=(a,b)=>r(a.n*b.n,a.d*b.d);
  const div=(a,b)=>r(a.n*b.d,a.d*b.n);
  const cmp=(a,b)=>{const n=a.n*b.d-b.n*a.d;return n<0n?-1:n>0n?1:0;};
  const format=a=>a.d===1n?String(a.n):String(a.n)+"/"+String(a.d);
  const zero=r(0n), one=r(1n), D=65536n;
  function admit(spec) {
    if(!spec || typeof spec!=="object") throw Error("explicit model required");
    const p=F(spec.p),h=F(spec.h),c=F(spec.observationCost),gamma=F(spec.discount);
    if(cmp(p,zero)<0||cmp(p,one)>0||cmp(h,zero)<0||cmp(h,r(1n,2n))>0||
       cmp(c,zero)<0||cmp(c,one)>0||cmp(gamma,zero)<0||cmp(gamma,one)>0) throw Error("probability cost discount domain");
    const pi=mul(p,r(D)),hi=mul(h,r(D));
    if(pi.d!==1n||hi.d!==1n) throw Error("exact Q16 model required");
    if(!Array.isArray(spec.utility)||spec.utility.length!==2||
       !Array.isArray(spec.actionCost)||spec.actionCost.length!==2) throw Error("two terminal actions required");
    const utility=spec.utility.map(row=>{
      if(!Array.isArray(row)||row.length!==2) throw Error("two hidden states required");
      return row.map(x=>{const a=F(x);if(cmp(a,r(-1n))<0||cmp(a,one)>0) throw Error("bounded utility required");return a;});
    });
    const actionCost=spec.actionCost.map(x=>{
      const a=F(x);if(cmp(a,zero)<0||cmp(a,one)>0) throw Error("bounded action cost required");return a;
    });
    const terminal=utility.map((row,a)=>row.map(x=>sub(x,actionCost[a])));
    return {p,h,c,gamma,pi:pi.n,hi:hi.n,utility,actionCost,terminal};
  }
  function mass(value) {
    if(!Array.isArray(value)||value.length!==2||value.some(x=>typeof x!=="bigint"||x<0n)) throw Error("two nonnegative integer masses required");
  }
  function childMass(model,m,first,observation,counters) {
    mass(m);
    if(typeof first!=="boolean"||(observation!==0&&observation!==1)) throw Error("explicit phase and observation required");
    counters.massKernelCalls++;
    let [a,b]=m;
    if(!first){const x=(D-model.hi)*a+model.hi*b;b=model.hi*a+(D-model.hi)*b;a=x;}
    const e0=observation===0?D-model.pi:model.pi;
    return [e0*a,(D-e0)*b];
  }
  function rows(depth) {let n=2n;for(let h=1;h<=depth;h++)n=2n+n*n;return n;}
  function upperBounds(model,depth) {
    let b=model.terminal.flat().reduce((a,x)=>cmp(x,a)>0?x:a,model.terminal[0][0]);
    const out=[b];
    for(let h=1;h<=depth;h++){
      const observe=add(r(-model.c.n,model.c.d),mul(model.gamma,b));
      if(cmp(observe,b)>0)b=observe;
      // The global stop bound is fixed; b is nondecreasing for nonnegative costs and gamma<=1.
      out.push(b);
    }
    return out;
  }
  function solve(model,m,first,depth,prune=false) {
    mass(m);
    if(typeof first!=="boolean"||!Number.isInteger(depth)||depth<0||depth>3||typeof prune!=="boolean") throw Error("finite depth 0..3 required");
    const counters={nodes:0,massKernelCalls:0,zeroMassReturns:0,zeroDiscountShortcuts:0,upperBoundStops:0};
    const bounds=upperBounds(model,depth);
    function visit(q,gen,h) {
      counters.nodes++;
      const M=q[0]+q[1];
      if(M===0n){counters.zeroMassReturns++;return {value:zero,rank:0n,action:0,children:null};}
      const score=model.terminal.map(row=>add(mul(row[0],r(q[0])),mul(row[1],r(q[1]))));
      const a=cmp(score[1],score[0])>0?1:0;
      let best={value:score[a],rank:BigInt(a),action:a,children:null};
      if(h===0)return best;
      const cost=mul(model.c,r(M));
      if(prune){
        const upper=mul(add(r(-model.c.n,model.c.d),mul(model.gamma,bounds[h-1])),r(M));
        if(cmp(best.value,upper)>=0){counters.upperBoundStops++;return best;}
      }
      if(model.gamma.n===0n){
        counters.zeroDiscountShortcuts++;
        const value=r(-cost.n,cost.d);
        if(cmp(value,best.value)>0)best={value,rank:2n,action:2,children:[0n,0n]};
        return best;
      }
      const left=visit(childMass(model,q,gen,0,counters),false,h-1);
      const right=visit(childMass(model,q,gen,1,counters),false,h-1);
      const scale=gen?D:D*D;
      const value=sub(mul(div(model.gamma,r(scale)),add(left.value,right.value)),cost);
      if(cmp(value,best.value)>0)best={value,rank:2n+left.rank*rows(h-1)+right.rank,action:2,children:[left.rank,right.rank]};
      return best;
    }
    const answer=visit(m,first,depth);
    return {answer,counters};
  }
  return {r,F,zero,one,add,sub,mul,div,cmp,format,D,admit,childMass,rows,solve};
})();
