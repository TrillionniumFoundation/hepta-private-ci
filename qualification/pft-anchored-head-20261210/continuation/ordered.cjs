"use strict";
const {seq}=require("./geometry.cjs");
const {cholesky}=require("./cached.cjs");
const {sha256}=require("./arrays.cjs");
function learn(blocks,I,Y,J,meter){
 const mu=blocks.map(X=>seq(256).map(k=>I.reduce((a,i)=>a+X[i][k],0)/I.length));
 const center=i=>blocks.map((H,t)=>H[i].map((x,k)=>x-mu[t][k]));
 const transmit=x=>{
    const wire=new DataView(new ArrayBuffer(8));
    wire.setFloat64(0,x,true);meter.payload+=8;return wire.getFloat64(0,true);
 };
 function dot(u,v){
   let z=0;
   for(let i=0;i<256;i++)z+=u[0][i]*v[0][i];
   z=transmit(z);
   for(let i=0;i<256;i++)z+=u[1][i]*v[1][i];
   meter.dots++;
   return transmit(z);
 }
 const C=I.map(center);
 const s=J?Math.sqrt(C.reduce((a,x)=>a+dot(x,x),0)/C.length):0;
 const normalize=(v,z)=>v.map(b=>b.map(x=>x/z));
 const Z=C.map(x=>normalize(x,J?s:Math.sqrt(dot(x,x))));
 let P=Z;
 function lower(U,V,reg){
    return U.map((x,i)=>V.map((y,j)=>j>i?0:dot(x,y)+(i===j?reg:0)));
 }
 if(J){
    const V=J.map(center).map(x=>normalize(x,Math.sqrt(dot(x,x))));
    const inverse=cholesky(lower(V,V,1e-6));
    P=Z.map(r=>{
       const beta=inverse(V.map(x=>dot(x,r)));
       return r.map((b,o)=>b.map((x,j)=>x-V.reduce((u,t,i)=>u+t[o][j]*beta[i],0)));
    });
 }
 const solve=cholesky(lower(P,Z,1/256));
 const labels=Array.from(new Set(Y)).sort((a,b)=>a-b);
 // At each owner the same exchanged scalar system gives the same coefficients.
 return blocks.map((_,t)=>labels.map(y=>{
   const beta=solve(Y.map(v=>+(v===y)));
   return seq(256).map(k=>{
      const w=Math.fround(P.reduce((a,h,i)=>a+h[t][k]*beta[i],0))*(2**24);
      return w<0?-Math.floor(.5-w):Math.floor(.5+w);
   });
 }));
}
function run(a,meta,heads){
 const blocks=seq(2).map(k=>a.h.map(x=>x.slice(k*256,k*256+256)));
 let offset=0;
 const first=meta.targets.map(t=>{const k=offset;offset+=t.length;return k});
 const later=seq(85).filter(i=>!first.includes(i));
 const meter={dots:0,payload:0};
 const g=learn(blocks,seq(85),seq(85).map(i=>i<61?1:-1),null,meter);
 const s=learn(blocks,first,first.map(i=>a.lab[i]),seq(24).map(i=>61+i),meter);
 const b=learn(blocks,later,later.map(i=>i<61?a.lab[i]:-1),null,meter);
 const basicBytes=meter.payload;
 const r=learn(blocks,first,first.map(i=>a.lab[i]),later,meter);
 const list=[g,s,b.map(L=>L.slice(0,16)),b.map(L=>L.slice(16)),r];
 let words=0,changed=0;
 const matched=list.map(([left,right],k)=>{
   const z=heads[k],v=new Uint8Array((z.actions+2)*513*8),d=new DataView(v.buffer);
   left.forEach((u,i)=>u.concat(right[i]).forEach((x,j)=>{
      words++;if(x!==z.weights[i*512+j])changed++;
      d.setBigInt64(8*(i*512+j),BigInt(x),false);
   }));
   return sha256(v)===z.sha;
 });
 return {words,changed,matched,basicBytes,...meter,physicalTransfers:0};
}
module.exports=run;
if(require.main===module){
 const fs=require("fs"),root=process.argv[2]+"/",p=["data/","generalization/data/"].map(k=>root+k);
 const [q,a,g,f]=require("./cached.cjs").inputs(...p.map(d=>Uint8Array.from(fs.readFileSync(d+"cache.npz"))),...p.map(d=>fs.readFileSync(d+"acquisition.json","utf8")));
 const fixtures=["gate","start","next0","next1","start_alt"].map(k=>require("./hepta-parity/"+k+".json"));
 console.log(JSON.stringify(run(a,f,fixtures),null,2));
}
