"use strict";

// Verify a concave static-program maximum directly by rational directional derivatives.
const {check,integer,zero,one,add,sub,mul,div,scale,sum,lt,T,slope,nonnegative,bracket,menu}
  =require("../evaluation/price_support.cjs");

function rational(pair) {
  const [n,d]=pair.map(BigInt);
  check(pair.length===2 && d>0n,"rational");
  return [n,d];
}

function equal(x,y) {
  check(sub(x,y)[0]===0n,"different rational value");
}

function test(v) {
  const raw=v.counts.map(integer);
  const size=raw.reduce((x,y)=>x+y,0n);
  const p=raw.map(x=>[x,size]);
  check(raw.length===4 && raw.every(x=>x>0n),"strata");
  const values=Object.fromEntries(Object.entries(v.utilities).map(([k,r])=>[k,r.map(rational)]));
  const full=menu("heads","static").flatMap((x,k)=>x===null?[]:[k]);
  check(Object.keys(values).length===24 && full.every(k=>values[k].length===4),"menu");
  const J=x=>T(sum(x.map((q,z)=>mul(p[z],T(q)))));
  const ref=J(values[30]);
  equal(ref,rational(v.exact));
  const receipt={};
  for (const [name,ids] of [["any_static",full],["conditional_mix",[18,32]]]) {
    const entry=v.limits[name];
    const w=Object.entries(entry.mixture).map(([k,t])=>[Number(k),rational(t)]);
    check(entry.count===ids.length && w.every(([k,a])=>ids.includes(k) && lt(zero,a)),"allocation");
    equal(sum(w.map(x=>x[1])),one);
    const q=p.map((_,z)=>sum(w.map(([k,t])=>mul(values[k][z],t))));
    const best=J(q);
    equal(best,rational(entry.exact));
    const delta=sub(ref,best);
    equal(delta,rational(entry.difference));
    let comparisons=0;
    for (const k of ids) {
      const derivative=sum(p.map((a,z)=>mul(a,mul(slope(q[z]),sub(values[k][z],q[z])))));
      check(!lt(zero,derivative),"profitable displacement");
      if (w.some(([j])=>j===k)) equal(derivative,zero);
      comparisons++;
    }
    const global=mul(delta,[size,integer(v.total)]);
    receipt[name]={
      support:w.map(x=>x[0]),comparisons,delta:bracket(delta),
      contribution:bracket(global),strict:lt(zero,delta),
    };
  }
  return receipt;
}

function verify(record) {
  const x=record.records;
  check(Object.keys(x).sort().join()==="17HP,71HP","affected seeds");
  return Object.fromEntries(Object.entries(x).map(([k,v])=>[k,test(v)]));
}
if (typeof module!=="undefined") {
  module.exports={verify};
  if (require.main===module) {
    const data=JSON.parse(require("node:fs").readFileSync(__dirname+"/projection_v1.json","utf8"));
    console.log(JSON.stringify(verify(data),null,2));
  }
}
