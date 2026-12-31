"use strict";
// Label-free algebra checks only. No audio, filesystem, network or VM calls.
function need(b) { if (!b) throw Error("openmic diagnostic"); }
function warp(a,b) {
  let p = Array(b.length+1).fill(Infinity); p[0]=0;
  for(const x of a) {
    const z = [Infinity];
    for(let j=0;j<b.length;j++){
      let d=(x-b[j])**2;
      d /= 1+.45*d;
      z.push(Math.min(p[j]+2*d,p[j+1]+d+.035,z[j]+d+.035));
    }
    p=z;
  }
  return p[b.length]/(a.length+b.length);
}
function ratio(a,b) {
  const d=warp(a,b), r=warp(a,[...b].reverse());
  return Math.round(2**20*d*(d+.04)/(r+.04));
}
function rank(values) {
  return values.filter((x,i)=>{
    const rest=values.filter((_,j)=>i!==j).sort((a,b)=>a-b);
    return x<=rest[96];
  }).length;
}
function verify(){
  const numbers=Array.from({length:121},(_,i)=>i);
  const distinct=rank(numbers), ties=rank(numbers.map(i=>Math.trunc(i/10))), equal=rank(numbers.map(()=>1));
  need(distinct===97 && ties===100 && equal===121);
  const ref=[0,1,2], exact=[0,1,2], reverse=[2,1,0];
  const regular=ratio(exact,ref), inverted=ratio(reverse,ref);
  need(regular===0 && inverted>0 && ref.reduce((a,b)=>a+b)===reverse.reduce((a,b)=>a+b));
  const maxD=1/.45; // unit-warp diagonal, no insertion or deletion
  const qBound=Math.ceil(2**20*maxD*(maxD+.04)/.04);
  need(qBound<2**32-1);
  const neg=t=>-65536*Math.floor(t/65536)-t%65536;
  let tests=0, tied=0;
  for(let low=0;low<65536;low++)for(let hi of [0,1,32767,65535]){
    const q=65536*hi+low;
    for(const t of [q-2,q-1,q,q+1,0,65535,65536,2**32-2]){
      if(t<0||t>=2**32-1) continue;
      const a=neg(q), b=neg(t+1), accept=a>b;
      need(a===-q && b===-(t+1) && accept===(q<=t));
      tied+=a===b; tests++;
    }
  }
  // For eight matched, indistinguishable positive/negative gate inputs,
  // every deterministic decision makes one error per pair, even with a perfect digit reader.
  let masks=0, minMistakes=16, safeDelivered=0;
  for(let m=0;m<256;m++) {
    let unsafe=0, correct=0;
    for(let i=0;i<8;i++) if(m>>i&1){unsafe++;correct++;}
    minMistakes=Math.min(minMistakes,8-correct+unsafe);
    if(unsafe===0) safeDelivered=Math.max(safeDelivered,correct);
    masks++;
  }
  need(minMistakes===8 && safeDelivered===0);
  return {schema:"openmic.order.v1",rank:{n:121,distinct,ties,equal},
          toy:{regular,inverted,mean:1},main_q20_upper:qBound,
          integer:{tests,tied},paired:{masks,minMistakes,safeDelivered}};
}
module.exports={verify};
if(require.main===module) console.log(JSON.stringify(verify(),null,2));
