"use strict";
const {sha256,bytes64}=require("./arrays.cjs");
const {seq,dot}=require("./geometry.cjs");
const {cholesky}=require("./cached.cjs");
function run(src,q,old,guard,panels,extract=false){
 const {H,gap,ids}=src,n=H.length,d=512,c=q.labels.length,y=ids.map(x=>q.labels.indexOf(x));
 const bytes=bytes64(q.payload),view=new DataView(bytes.buffer);
 if(sha256(bytes)!==q.sha||bytes.length!==4*c*d)throw Error("update");
 const Q=seq(c).map(i=>seq(d).map(j=>view.getInt32((i*d+j)*4,true)/2**22));
 const change=Q.map(row=>H.map(x=>dot(row,x))),strict=q.labels.map(id=>ids.map((u,i)=>u===id?gap[i]:0));
 function interpolate(add,rhs){
    const A=H.concat(add),K=A.map(x=>A.map(z=>dot(x,z))),solve=cholesky(K);
    return rhs.map(v=>{
       const coeff=solve(v.concat(add.map(()=>0)));
       return seq(d).map(j=>coeff.reduce((s,x,i)=>s+x*A[i][j],0));
    });
 }
 const evaluate=(W,X)=>{
    let total=0,absolute=0,worst=0,worstAbs=0,kls=0;
    const sorted=[];
    for(const x of X){
       const u=W.map(w=>dot(w,x)),a=Math.max(0,...u),b=Math.min(0,...u);
       const r=a-b,m=Math.max(a,-b);
       total+=r;worst=Math.max(worst,r);absolute+=m;worstAbs=Math.max(worstAbs,m);
       kls+=Math.min(r,r*r/8);
       sorted.push(r);
    }
    sorted.sort((x,y)=>x-y);
    return {n:X.length,meanRange:total/X.length,p95Range:sorted[Math.ceil(.95*X.length)-1],maxRange:worst,meanMaxAbs:absolute/X.length,
       maxAbs:worstAbs,averageKLBound:kls/X.length};
 };

 function weighted(background,ridge,add=[]){
   const X=H.concat(add),sum=seq(d).map(()=>new Float64Array(d));
   for(const r of background)for(let i=0;i<d;i++)for(let j=0;j<=i;j++)sum[i][j]+=r[i]*r[j];
   const t=sum.reduce((s,x,i)=>s+x[i],0)/d;
   for(let i=0;i<d;i++)sum[i][i]+=ridge*t;
   const white=cholesky(sum),L=X.map(white),project=cholesky(X.map(x=>L.map(y=>dot(x,y))));
   return change.map(v=>{
     const beta=project(v.concat(add.map(()=>0)));
     return seq(d).map(j=>beta.reduce((s,x,i)=>s+x*L[i][j],0));
   });
 }
 const context=panels.library;
 const all=guard.concat(old);
 if(extract)return [weighted(context,.01),weighted(context,.01,all)];
 const variants={};
 for(const mult of [1,0.01,0.0001]){
    const tag=String(mult);
    variants["background-"+tag]=weighted(context,mult);
    variants["plus64-"+tag]=weighted(context,mult,all);
 }
 variants["only64-0.01"]=weighted(all,.01);
 return Object.entries(variants).map(([name,W])=>{
    const score=H.map((x,i)=>{
       const z=W.map(w=>dot(w,x));
       return {margin:z[y[i]]-Math.max(0,...z.filter((_,j)=>y[i]!==j))-gap[i]+3,
            drift:Math.max(...z.map((v,k)=>Math.abs(v-change[k][i])))};
    });
    return {name,norm:Math.sqrt(W.reduce((s,w)=>s+dot(w,w),0)),margin:Math.min(...score.map(r=>r.margin)),
       maxTrainingChangeDifference:Math.max(...score.map(r=>r.drift)),
       results:Object.fromEntries(Object.entries({guard,old,...panels}).map(([k,x])=>[k,evaluate(W,x)]))};
 });
}
module.exports=run;
if(require.main===module){
 const fs=require("fs"),root=process.argv[2]+"/",read=k=>Uint8Array.from(fs.readFileSync(root+k));
 const src=require("./archive.cjs"),base="sampled_2a50/continued_c1ed/constructive/archive/";
 const files=src.read(JSON.parse(fs.readFileSync(root+base+"manifest.json","utf8")),k=>read(base+k));
 const {a,g,old,ext}=require("./audit/read.cjs").load(root.slice(0,-1));
 const alice=require("./panel.cjs").matrix(read("positive_weight_paths_918c/direct-certificate/observations.npz"),"held",64,
      "bfbd80c2c246cbe0b6cbed32c8d8717a48a2dc9d94659c94826cba12365b7bab");
 const panels={repeatGuard:g.h.slice(183),alice,library:ext[0],pool:ext[3],natural:ext[3].slice(0,2048),
    synthetic:ext[3].slice(2048,4352),fresh:ext[3].slice(4352)};
 console.log(JSON.stringify(run(src.source(files,"70m"),require("./q22_70m.json"),old,a.h.slice(61),panels),null,2));
}
