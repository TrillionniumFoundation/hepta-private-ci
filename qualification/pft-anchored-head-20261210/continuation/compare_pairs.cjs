"use strict";
const {reopen}=require("./cells.cjs");
const {encode64}=require("./arrays.cjs");
const {minus}=require("./geometry.cjs");
function test(g,meta,models){
 const invoke=models.map(h=>{
   const b=new Uint8Array(h.weights.length*8),v=new DataView(b.buffer);
   h.weights.forEach((x,i)=>v.setBigInt64(8*i,BigInt(x),false));
   const engine=reopen([{...h,payload:encode64(b)}]);
   return x=>{
     const y=engine.logits(x),m=Math.max(...y);
     return y.filter(z=>z===m).length===1?h.labels[y.indexOf(m)]:-1;
   };
 });
 const summary=[];
 let idx=0;
 for(let z=0;z<3;z++){
   const H=meta.targets.map(t=>{const x=g.h[idx];idx+=t.length;return x});
   let correct=0,different=0,wrong=0;const exceptions=[];
   for(let i=0;i<16;i++)for(let j=0;j<16;j++)if(i!==j){
      const x=minus(H[i],H[j]).map(t=>t/32);
      const [a,b]=invoke.map(f=>f(x));
      if(a!==b||a<0){different++;exceptions.push([i,j,"reject"]);}
      else if(a===meta.targets[i][0])correct++;
      else {wrong++;exceptions.push([i,j,"wrong"]);}
   }
   summary.push({z,correct,different,wrong,exceptions});
 }
 return summary;
}
module.exports=test;
if(require.main===module){
 const fs=require("fs"),root=process.argv[2]+"/",p=["data/","generalization/data/"].map(k=>root+k);
 const [q,a,g,f]=require("./cached.cjs").inputs(...p.map(d=>Uint8Array.from(fs.readFileSync(d+"cache.npz"))),...p.map(d=>fs.readFileSync(d+"acquisition.json","utf8")));
 console.log(JSON.stringify(test(g,f,[require("./hepta-parity/start.json"),require("./hepta-parity/start_alt.json")]),null,2));
}
