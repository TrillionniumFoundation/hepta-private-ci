"use strict";
const {seq,dot}=require("./geometry.cjs");
const {cholesky}=require("./cached.cjs");
const {sha256}=require("./arrays.cjs");
// Integer differences remove the common offset before summarizing either half.
function localGram(block){
 const X=block.slice(0,84).map(x=>x.map((v,j)=>BigInt((v-block[84][j])*2**27)));
 const G=X.map((u,i)=>X.slice(0,i+1).map(t=>u.reduce((s,x,j)=>s+x*t[j],0n)));
 const maxBits=1+Math.max(...G.flat().map(t=>(t<0n?-t:t).toString(2).length));
 return {G,maxBits};
}
function encode(G,width){
 const b=new Uint8Array(3570*width);let p=0;
 for(const row of G)for(const x of row){
    const v=BigInt.asUintN(8*width,x);
    if(BigInt.asIntN(8*width,v)!==x)throw Error("wire range");
    for(let k=0;k<width;k++)b[p++]=Number((v>>BigInt(8*k))&255n);
 }
 if(p!==b.length)throw Error("shape");
 return b;
}
function addGrams(local,b,width,commit){
 if(b.length!==width*3570||sha256(b)!==commit)throw Error("packet");
 const K=seq(85).map(()=>seq(85).map(()=>0n));
 let p=0;
 for(let i=0;i<84;i++)for(let j=0;j<=i;j++){
   let v=0n;
   for(let k=0;k<width;k++)v|=BigInt(b[p++])<<BigInt(k*8);
   K[i][j]=K[j][i]=local[i][j]+BigInt.asIntN(8*width,v);
 }
 return K;
}
function centered(K,I){
 const n=BigInt(I.length),T=K.map(row=>I.reduce((a,j)=>a+row[j],0n)),U=I.reduce((a,j)=>a+T[j],0n);
 return (i,j)=>Number(n*n*K[i][j]-n*(T[i]+T[j])+U)/(Number(n*n)*2**54);
}
function fit(block,K,I,labels,J){
 const c=centered(K,I),r=I.length,idx=I.concat(J||[]),first=!!J;
 const avg=seq(block[0].length).map(j=>I.reduce((s,i)=>s+block[i][j],0)/r);
 const rms=Math.sqrt(I.reduce((a,i)=>a+c(i,i),0)/r);
 const scales=idx.map((i,k)=>k<r&&first?rms:Math.sqrt(c(i,i)));
 const local=idx.map((i,k)=>block[i].map((x,j)=>(x-avg[j])/scales[k]));
 const kernel=idx.map((i,k)=>idx.map((j,l)=>c(i,j)/(scales[k]*scales[l])));
 let projected=local.slice(0,r),G=kernel.slice(0,r).map(row=>row.slice(0,r));
 if(J){
    const ZV=kernel.slice(0,r).map(row=>row.slice(r));
    const V=local.slice(r);
    const solve=cholesky(kernel.slice(r).map((row,i)=>row.slice(r).map((v,j)=>v+(i===j?1e-6:0))));
    const w=ZV.map(solve);
    G=G.map((row,i)=>row.map((v,j)=>v-dot(w[i],ZV[j])));
    projected=projected.map((row,i)=>row.map((v,j)=>v-V.reduce((a,t,k)=>a+t[j]*w[i][k],0)));
 }
 const back=cholesky(G.map((row,i)=>row.map((v,j)=>v+(i===j?1/256:0))));
 return Array.from(new Set(labels)).sort((x,y)=>x-y).map(y=>{
    const beta=back(labels.map(t=>+(t===y)));
    return seq(block[0].length).map(j=>{
      const x=Math.fround(projected.reduce((s,t,k)=>s+t[j]*beta[k],0))*2**24;
      return x<0?-Math.floor(.5-x):Math.floor(.5+x);
    });
 });
}
function train(block,K,y,first){
 const later=seq(85).filter(i=>!first.includes(i)),guard=seq(24).map(i=>i+61),start=first.map(i=>y[i]);
 const b=fit(block,K,later,later.map(i=>i<61?y[i]:-1));
 return [fit(block,K,seq(85),seq(85).map(i=>i<61?1:-1)),fit(block,K,first,start,guard),b.slice(0,16),b.slice(16),fit(block,K,first,start,later)];
}
function run(a,f,fixtures){
 let i=0;const first=f.targets.map(t=>{const row=i;i+=t.length;return row;});
 const blocks=seq(2).map(k=>a.h.map(x=>x.slice(k*256,k*256+256)));
 const grams=blocks.map(localGram);
 const width=Math.ceil(Math.max(...grams.map(t=>t.maxBits))/8);
 const packets=grams.map(t=>encode(t.G,width)),hashes=packets.map(sha256);
 const computed=seq(2).map(k=>train(blocks[k],addGrams(grams[k].G,packets[1-k],width,hashes[1-k]),a.lab,first));
 const results=fixtures.map((head,j)=>{
    const weights=computed[0][j].flatMap((row,t)=>row.concat(computed[1][j][t]));
    if(weights.length!==head.actions*512)throw Error("dimensions");
    let count=0,largest=0;const locations=[];
    weights.forEach((x,k)=>{
        const err=Math.abs(x-head.weights[k]);
        if(err>0){count++;if(locations.length<8)locations.push([k,x,head.weights[k]]);}
        largest=Math.max(largest,err);
    });
    const b=new Uint8Array(8*(head.actions+2)*513),v=new DataView(b.buffer);
    weights.forEach((x,k)=>v.setBigInt64(8*k,BigInt(x),false));
    const digest=sha256(b);
    return {actions:head.actions,entries:weights.length,changed:count,maxDifference:largest,locations,digest,matches:digest===head.sha};
 });
 return {width,hashes,gramBits:grams.map(x=>x.maxBits),payload:packets.map(x=>x.length),results,physicalTransfers:0};
}
module.exports={localGram,encode,addGrams,run,train};
if(require.main===module){
 const fs=require("fs"),root=process.argv[2]+"/",p=["data/","generalization/data/"].map(k=>root+k);
 const [q,a,g,f]=require("./cached.cjs").inputs(...p.map(d=>Uint8Array.from(fs.readFileSync(d+"cache.npz"))),...p.map(d=>fs.readFileSync(d+"acquisition.json","utf8")));
 const fixtures=["gate","start","next0","next1","start_alt"].map(k=>require("./hepta-parity/"+k+".json"));
 console.log(JSON.stringify(run(a,f,fixtures),null,2));
}
