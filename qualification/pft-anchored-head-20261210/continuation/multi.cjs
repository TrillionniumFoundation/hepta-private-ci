"use strict";
const {seq}=require("./geometry.cjs");
const {sha256}=require("./arrays.cjs");
const {localGram,encode,addGrams,train}=require("./training.cjs");
function run(a,meta,fixtures){
 let offset=0;
 const first=meta.targets.map(t=>{const i=offset;offset+=t.length;return i;});
 let reference;
 return [1,2,4,8,16].map(count=>{
    const width=512/count;
    const segments=seq(count).map(k=>a.h.map(t=>t.slice(k*width,k*width+width)));
    const local=segments.map(localGram),b=Math.ceil(Math.max(...local.map(z=>z.maxBits))/8);
    const messages=local.map(z=>encode(z.G,b)),hashes=messages.map(sha256);
    const heads=segments.map((part,k)=>{
      let K=local[k].G;
      const order=seq(count).map(i=>(i+k)%count);
      if(k%2)order.reverse();
      for(const i of order)if(i!==k)K=addGrams(K,messages[i],b,hashes[i]);
      if(count===1)K=K.map((r,i)=>seq(85).map(j=>j===84?0n:j<=i?r[j]:local[0].G[j][i])).concat([seq(85).map(()=>0n)]);
      return train(part,K,a.lab,first);
    });
    const digests=fixtures.map((z,j)=>{
      const v=new Uint8Array((z.actions+2)*513*8),d=new DataView(v.buffer);
      for(let i=0;i<z.actions;i++)heads.forEach((h,t)=>h[j][i].forEach((x,k)=>d.setBigInt64(8*(i*512+t*width+k),BigInt(x),false)));
      return sha256(v);
    });
    if(!reference)reference=digests;
    if(!reference.every((x,i)=>x===digests[i]))throw Error("canonical split");
    return {count,width,bytesPerEntry:b,allToAll:count*(count-1)*3570*b,hashes,digests,sameAsCanonical:true,physicalTransfers:0};
 });
}
module.exports=run;
if(require.main===module){
 const fs=require("fs"),root=process.argv[2]+"/",p=["data/","generalization/data/"].map(k=>root+k);
 const [q,a,g,f]=require("./cached.cjs").inputs(...p.map(d=>Uint8Array.from(fs.readFileSync(d+"cache.npz"))),...p.map(d=>fs.readFileSync(d+"acquisition.json","utf8")));
 const fixtures=["gate","start","next0","next1","start_alt"].map(k=>require("./hepta-parity/"+k+".json"));
 console.log(JSON.stringify(run(a,f,fixtures),null,2));
}
