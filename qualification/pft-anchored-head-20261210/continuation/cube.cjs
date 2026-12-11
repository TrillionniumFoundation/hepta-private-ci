"use strict";
// Separate participant states. Every value crossing a logical edge is serialized.
// A shared run identity is assumed. A checksum detects corruption, not dishonesty.
const {seq}=require("./geometry.cjs");
const {sha256,utf8}=require("./arrays.cjs");
const {localGram,encode,train}=require("./training.cjs");
const N=3570,B=9,H=72;
function assert(v,m){if(!v)throw Error(m);}
const unhex=s=>Uint8Array.from(s.match(/../g),x=>parseInt(x,16));
function frame(x,run,phase,d,src,dst,l,r){
 const u=new Uint8Array(H+B*(r-l)),dv=new DataView(u.buffer);
 u.set(unhex(run));u.set([phase,d,src,dst],32);dv.setUint16(36,l);dv.setUint16(38,r);
 for(let i=l,p=40;i<r;i++){
   let t=x[i];assert(typeof t==="bigint"&&BigInt.asIntN(72,t)===t,"range");
   for(let j=0;j<B;j++){u[p++]=Number(t&255n);t>>=8n;}
 }
 u.set(unhex(sha256(u.subarray(0,u.length-32))),u.length-32);
 return u;
}
function unpack(u,run,phase,d,src,dst,l,r){
 assert(u&&u.length===H+B*(r-l),"short");
 const v=new DataView(u.buffer,u.byteOffset,u.byteLength);
 assert(unhex(run).every((x,i)=>u[i]===x),"epoch");
 assert([phase,d,src,dst].every((x,i)=>u[32+i]===x)&&v.getUint16(36)===l&&v.getUint16(38)===r,"route");
 const digest=sha256(u.subarray(0,u.length-32));
 assert(unhex(digest).every((x,i)=>u[u.length-32+i]===x),"corrupt");
 let p=40,values=[];
 for(let i=l;i<r;i++){
   let z=0n;
   for(let j=0;j<B;j++)z|=BigInt(u[p++])<<BigInt(8*j);
   values.push(BigInt.asIntN(72,z));
 }
 return {values,digest};
}
function merge(locals,run,faults){
 const P=locals.length,h=Math.log2(P);
 assert(Number.isInteger(h)&&P<=16,"roster");
 const nodes=locals.map(G=>G.flat());
 const ix=i=>Math.floor(N*i/P);
 const counts={frames:0,data:0,wire:0,rejected:0,duplicates:0,blocked:0,resent:0,extraBytes:0};
 for(const phase of [0,1])for(let round=0;round<h;round++){
   const d=phase?round:h-round-1,mask=1<<d;
   // In reduction each participant sends the half it will discard.
   // In distribution each sends its full currently owned interval.
   function bounds(i){const a=(phase?i:i^mask)&~(mask-1);return [ix(a),ix(a+mask)]}
   const msgs=seq(P).map(i=>{
     const [l,r]=bounds(i);
     const u=frame(nodes[i],run,phase,d,i,i^mask,l,r);
     counts.frames++;counts.wire+=u.length;counts.data+=u.length-H;return u;
   });
   const ready=new Map();
   function receive(i,msg){
     const from=i^mask,[l,r]=bounds(from);
     const z=unpack(msg,run,phase,d,from,i,l,r);
     if(ready.has(i)){
         assert(ready.get(i).digest===z.digest,"inconsistent");
         counts.duplicates++;return;
     }
     ready.set(i,{...z,l,r});
   }
   for(const i of seq(P).reverse()){
     const u=msgs[i^mask];
     if(faults&&i===0){
       for(const pos of [0,34,40]){
         const bad=u.slice();bad[pos]^=1;counts.extraBytes+=bad.length;
         let rejected=false;try{receive(i,bad);}catch(e){rejected=true;}
         assert(rejected&&!ready.has(i),"bad frame accepted");counts.rejected++;
       }
       continue;
     }
     receive(i,u);
     if(faults&&i===1){receive(i,u);counts.extraBytes+=u.length;}
   }
   if(faults){
     assert(ready.size===P-1&&!ready.has(0),"no barrier");counts.blocked++;
     receive(0,msgs[mask]);counts.resent++;counts.extraBytes+=msgs[mask].length;
   }
   assert(ready.size===P,"incomplete");
   for(let i=0;i<P;i++){
      const {values,l,r}=ready.get(i),x=nodes[i];
      for(let k=l;k<r;k++){
        if(phase)assert(x[k]===undefined,"overlap");else assert(typeof x[k]==="bigint","missing partial");
        x[k]=phase?values[k-l]:x[k]+values[k-l];
        assert(BigInt.asIntN(72,x[k])===x[k],"partial range");
      }
      if(!phase){const [a,b]=bounds(i);x.fill(undefined,a,b);}
   }
 }
 assert(counts.data===2*(P-1)*N*B,"traffic");
 assert(nodes.every(z=>z.length===N&&z.every((x,i)=>typeof x==="bigint"&&x===nodes[0][i])),"disagreement");
 return {nodes,counts};
}
function unpackGram(x){
 const K=seq(85).map(()=>seq(85).map(()=>0n));let k=0;
 for(let i=0;i<84;i++)for(let j=0;j<=i;j++)K[i][j]=K[j][i]=x[k++];
 return K;
}
function run(a,f,fixture,canonical){
 let cursor=0;const starts=f.targets.map(t=>{const j=cursor;cursor+=t.length;return j;});
 const oracle=localGram(a.h).G.flat(),ref=canonical[0].digests;
 return [2,4,8,16].map(P=>{
   const w=512/P,blocks=seq(P).map(i=>a.h.map(x=>x.slice(i*w,(i+1)*w)));
   const local=blocks.map(x=>localGram(x).G);
   const run=sha256(utf8(JSON.stringify(["cube-v1",P,B,f.cache_sha256,starts,a.lab,local.map(G=>sha256(encode(G,B)))])));
   const clean=merge(local,run,false),stress=merge(local,run,true);
   for(const trial of [clean,stress])for(const x of trial.nodes)assert(x.every((v,i)=>v===oracle[i]),"reference");
   const heads=blocks.map((b,i)=>train(b,unpackGram(stress.nodes[i]),a.lab,starts));
   const digests=fixture.map((z,j)=>{
      const v=new Uint8Array((z.actions+2)*513*8),d=new DataView(v.buffer);
      for(let i=0;i<z.actions;i++)heads.forEach((h,t)=>h[j][i].forEach((x,k)=>d.setBigInt64(8*(i*512+t*w+k),BigInt(x),false)));
      return sha256(v);
   });
   assert(digests.every((x,i)=>x===ref[i]),"head");
   return {P,run,rounds:2*Math.log2(P),allToAll:P*(P-1)*N*B,clean:clean.counts,stress:stress.counts,
       comparisons:2*P*N,digests,physicalTransfers:0};
 });
}
module.exports={run,merge,unpackGram};
if(require.main===module){
 const fs=require("fs"),root=process.argv[2]+"/",p=["data/","generalization/data/"].map(k=>root+k);
 const [,a,,f]=require("./cached.cjs").inputs(...p.map(d=>Uint8Array.from(fs.readFileSync(d+"cache.npz"))),...p.map(d=>fs.readFileSync(d+"acquisition.json","utf8")));
 const fixture=["gate","start","next0","next1","start_alt"].map(k=>require("./hepta-parity/"+k+".json"));
 console.log(JSON.stringify(run(a,f,fixture,require("./training_results.json").canonical),null,2));
}
