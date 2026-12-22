"use strict";
const {sha256,bytes64}=require("./arrays.cjs");
const {seq,dot}=require("./geometry.cjs");
function run(src,variant,panels){
 const b=bytes64(variant.payload),v=new DataView(b.buffer),G=Math.max(...src.gap);
 if(b.length!==19*512*4||sha256(b)!==variant.sha)throw Error("binding");
 const W=seq(19).map(i=>seq(512).map(j=>v.getFloat32(4*(512*i+j),true)));
 function scores(h){
    const x=W.map(w=>dot(w,h)),peak=Math.max(...x),j=x.indexOf(peak);
    const threshold=Math.max(0,...x.filter((_,k)=>k!==j));
    const r=Math.min(G,Math.max(0,peak-threshold));
    return {winner:variant.labels[j],original:Math.max(0,peak)-Math.min(0,...x),positive:Math.min(G,Math.max(0,peak)),sparse:r,accepted:r>=3?r:0};
 }
 const trace=src.H.map((h,i)=>{
    const z=scores(h);
    if(z.winner!==src.ids[i]||z.accepted<src.gap[i]-1e-8)throw Error("training");
    return {target:src.ids[i],required:src.gap[i],...z};
 });
 function evaluate(X){
   const rows=X.map(scores);
   return Object.fromEntries(["original","positive","sparse","accepted"].map(key=>{
      const values=rows.map(z=>z[key]).sort((x,y)=>x-y);
      const mean=u=>u.reduce((a,b)=>a+b,0)/u.length;
      return [key,{n:values.length,mean:mean(values),p95:values[Math.ceil(.95*values.length)-1],maximum:values.at(-1),
        positive:values.filter(v=>v>0).length,aboveOne:values.filter(v=>v>1).length,
        KLBound:mean(values.map(v=>Math.min(v,v*v/8)))}];
   }));
 }
 return {G,trace,results:Object.fromEntries(Object.entries(panels).map(([k,x])=>[k,evaluate(x)]))};
}
module.exports=run;
if(require.main===module){
 const fs=require("fs"),root=process.argv[2]+"/",read=k=>Uint8Array.from(fs.readFileSync(root+k));
 const src=require("./archive.cjs"),base="sampled_2a50/continued_c1ed/constructive/archive/";
 const files=src.read(JSON.parse(fs.readFileSync(root+base+"manifest.json","utf8")),k=>read(base+k));
 const {a,g,old,ext}=require("./audit/read.cjs").load(root.slice(0,-1));
 const alice=require("./panel.cjs").matrix(read("positive_weight_paths_918c/direct-certificate/observations.npz"),"held",64,
      "bfbd80c2c246cbe0b6cbed32c8d8717a48a2dc9d94659c94826cba12365b7bab");
 const panels={guard:a.h.slice(61),old,repeatGuard:g.h.slice(183),alice,library:ext[0],pool:ext[3]};
 console.log(JSON.stringify(run(src.source(files,"70m"),require("./weighted_f32.json")[1],panels),null,2));
}
