"use strict";
const {seq,dot}=require("./geometry.cjs");
function need(v,s){if(!v)throw Error(s);}
function dist(x,z,max=Infinity){
 let t=0;
 for(let j=0;j<x.length;j++){
   t+=(x[j]-z[j])**2;
   if(t>max)break;
 }
 return t;
}
function construct(H,g,y,split){
 const labels=Array.from(new Set(y)).sort((x,z)=>x-z);
 const target=y.map(z=>labels.indexOf(z)),c=labels.length;
 let L=0,worst=null;
 const n=H.length;
 for(let i=0;i<n;i++){
    for(let j=-1;j<i;j++){
      const d=j<0?Math.sqrt(dot(H[i],H[i])):Math.sqrt(dist(H[i],H[j]));
      const delta=j<0?g[i]:y[i]===y[j]?Math.abs(g[i]-g[j]):Math.max(g[i],g[j]);
      need(d>0,"distinct");
      if(delta>L*d){L=delta/d;worst=[i,j];}
    }
 }
 function evalAt(x){
   const left=seq(c).map(()=>0),right=left.slice(),ref=left.slice();
   for(let i=0;i<n;i++){
      const cap=(g[i]/L)**2;
      const value=Math.max(0,g[i]-L*Math.sqrt(dist(x,H[i],cap*1.001)));
      const k=target[i],local=i<split?left:right;
      local[k]=Math.max(local[k],value);ref[k]=Math.max(ref[k],value);
   }
   const merged=left.map((v,k)=>Math.max(v,right[k]));
   need(merged.every((v,k)=>v===ref[k]),"merge");
   return merged;
 }
 let worstError=0,minMargin=Infinity,worstWeightError=0;
 const radius=[];
 for(let i=0;i<n;i++){
    const f=evalAt(H[i]),v=dot(H[i],H[i]);
    for(let k=0;k<c;k++){
       const err=Math.abs(f[k]-(k===target[i]?g[i]:0));worstError=Math.max(worstError,err);
       const row=H[i].map(t=>f[k]*t/v);
       worstWeightError=Math.max(worstWeightError,Math.abs(dot(row,H[i])-f[k]));
    }
    const gap=f[target[i]]-Math.max(0,...f.filter((_,k)=>k!==target[i]))-g[i]+3;
    minMargin=Math.min(gap,minMargin);radius.push(g[i]/L);
 }
 need(worstError<1e-8&&worstWeightError<1e-8&&minMargin>2.999999,"train");
 function monitor(rows){
    const peaks=rows.map(x=>Math.max(...evalAt(x)));
    return {n:peaks.length,nonzero:peaks.filter(z=>z>0).length,aboveOne:peaks.filter(z=>z>1).length,
      mean:peaks.reduce((s,z)=>s+z,0)/peaks.length,max:Math.max(...peaks)};
 }
 return {summary:{n,c,L,worst,worstError,worstWeightError,minMargin,minRadius:Math.min(...radius),
    maxRadius:Math.max(...radius),fixedParentRadius:3/(2*L),split,physicalTransfers:0},monitor,evalAt,labels};
}
function transfer(a,g,f){
 const H=a.h.slice(0,61),labels=a.lab.slice(0,61);
 const gaps=H.map((_,i)=>Math.max(a.out[i],...a.L[i])-a.L[i][a.Y[i]]+3);
 const model=construct(H,gaps,labels,f.targets.slice(0,8).reduce((s,x)=>s+x.length,0));
 const results=[0,61,122].map(start=>{
    let n=start;
    const groups=f.targets.map(t=>t.map(()=>{
       const i=n++,u=model.evalAt(g.h[i]),z=g.L[i].slice();
       model.labels.forEach((v,j)=>{const k=g.ids.indexOf(v);need(k>=0,"vocab");z[k]+=u[j];});
       const gap=z[g.Y[i]]-Math.max(g.out[i],...z.filter((_,k)=>k!==g.Y[i]));
       return {active:Math.max(...u)>0,match:gap>0,gap};
    }));
    return {start,active:groups.flat().filter(x=>x.active).length,correct:groups.flat().filter(x=>x.match).length,
      firstActive:groups.filter(t=>t[0].active).length,firstCorrect:groups.filter(t=>t[0].match).length,
      full:groups.filter(t=>t.every(x=>x.match)).length,minGap:Math.min(...groups.flat().map(x=>x.gap))};
 });
 return {summary:model.summary,results};
}
function run(src,large,a,g,f,old,panels){
 const small=construct(src.H,src.gap,src.ids,17),big=construct(large.H,large.gap,large.ids,17);
 const neg={guard:a.h.slice(61),repeatedGuard:g.h.slice(183),old,...panels};
 return {small:small.summary,big:big.summary,negative:Object.fromEntries(Object.entries(neg).map(([k,r])=>[k,small.monitor(r)])),transfer:transfer(a,g,f)};
}
module.exports={construct,run,transfer};
if(require.main===module){
 const fs=require("fs"),root=process.argv[2]+"/",read=k=>Uint8Array.from(fs.readFileSync(root+k));
 const src=require("./archive.cjs"),base="sampled_2a50/continued_c1ed/constructive/archive/";
 const files=src.read(JSON.parse(fs.readFileSync(root+base+"manifest.json","utf8")),k=>read(base+k));
 const {a,g,old,ext}=require("./audit/read.cjs").load(root.slice(0,-1));
 const f=JSON.parse(fs.readFileSync(root+"inverse_observations_61a4/endpoint_margin_20261202/data/acquisition.json","utf8"));
 const alice=require("./panel.cjs").matrix(read("positive_weight_paths_918c/direct-certificate/observations.npz"),"held",64,
      "bfbd80c2c246cbe0b6cbed32c8d8717a48a2dc9d94659c94826cba12365b7bab");
 console.log(JSON.stringify(run(src.source(files,"70m"),src.source(files,"1b"),a,g,f,old,
    {alice,library:ext[0],pool:ext[3]}),null,2));
}
