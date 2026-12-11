"use strict";
// Counterexample to restricting the joint winner to the two local winners.
const {seq}=require("./geometry.cjs");
function run(head,g,meta){
 const labels=head.labels,weights=head.weights.map(BigInt);
 const output=[];
 let at=0;
 const best=a=>a.indexOf(a.reduce((x,y)=>x>y?x:y));
 const sensor=y=>BigInt(y<0?-Math.floor(.5-y*2**24):Math.floor(.5+y*2**24));
 function measure(h){
   const x=h.map(sensor);
   const L=seq(16).map(j=>{let v=0n;for(let t=0;t<256;t++)v+=x[t]*weights[j*512+t];return v;});
   const R=seq(16).map(j=>{let v=0n;for(let t=256;t<512;t++)v+=x[t]*weights[j*512+t];return v;});
   const joined=L.map((v,j)=>Number((v+R[j])/16777216n));
   const a=best(L),b=best(R),k=best(joined);
   return {a,b,k,L,R,joined};
 }
 for(let template=0;template<3;template++){
   const H=meta.targets.map(t=>{const x=g.h[at];at+=t.length;return x;});
   const s={template,n:0,disagreements:0,leftWrong:0,rightWrong:0,jointWrong:0,jointOutsideLocalWinners:0,minGap:Infinity,example:null};
   for(let i=0;i<16;i++)for(let j=0;j<16;j++)if(j!==i)for(let k=j+1;k<16;k++)if(k!==i){
      const x=H[i].map((t,c)=>(t-(t+H[j][c]+H[k][c])/3)/16);
      const r=measure(x),y=meta.targets[i][0];s.n++;
      const gap=r.joined[r.k]-Math.max(...r.joined.filter((_,m)=>m!==r.k));
      s.minGap=Math.min(s.minGap,gap);
      if(labels[r.a]!==y)s.leftWrong++;
      if(labels[r.b]!==y)s.rightWrong++;
      if(r.a!==r.b)s.disagreements++;
      if(labels[r.k]!==y||gap<=0)s.jointWrong++;
      if(r.k!==r.a&&r.k!==r.b){
         s.jointOutsideLocalWinners++;
         if(!s.example||i===2&&j===1&&k===6)s.example={i,j,k,choices:[r.a,r.b,r.k].map(m=>({label:labels[m],left:r.L[m].toString(),right:r.R[m].toString(),joint:r.joined[m]}))};
      }
   }
   output.push(s);
 }
 return output;
}
module.exports=run;
if(require.main===module){
 const fs=require("fs"),root=process.argv[2]+"/",p=["data/","generalization/data/"].map(k=>root+k);
 const [q,a,g,f]=require("./cached.cjs").inputs(...p.map(d=>Uint8Array.from(fs.readFileSync(d+"cache.npz"))),...p.map(d=>fs.readFileSync(d+"acquisition.json","utf8")));
 console.log(JSON.stringify(run(require("./hepta-parity/start.json"),g,f),null,2));
}
