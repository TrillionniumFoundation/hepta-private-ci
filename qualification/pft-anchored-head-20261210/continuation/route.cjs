"use strict";
const {open,distance}=require("./audit/negatives.cjs");
const {seq}=require("./geometry.cjs");
const assert=(v,m)=>{if(!v)throw Error(m);};
function run(data){
 const {g,groups,first,heads}=data;
 const [gate,start,next]=heads.map((h,i)=>open(h,i===1));
 const R2=Math.max(...first.flatMap(i=>first.map(j=>distance(data.a.h[i],data.a.h[j]))));
 const X=[0,61,122].flatMap(o=>first.map(j=>g.h[o+j]));
 const keep=X.map(x=>gate(x).id===1&&Math.sqrt(distance(x,heads[1].mu))<=heads[0].s);
 // The evaluation provides first-step boundaries but hides their answer identities.
 const decisions=X.map((x,i)=>{
   const near=X.filter((y,j)=>keep[j]&&distance(x,y)<=4*R2);
   if(!keep[i]||near.length<3)return -1;
   const center=x.map((_,k)=>near.reduce((s,t)=>s+t[k],0)/near.length);
   return start(x,center).id;
 });
 const log=[];
 const H=1n<<40n,W=1n<<72n;
 function send(z){
   assert(BigInt.asIntN(128,z)===z,"wire");const packet=new Uint8Array(16);
   let x=z;for(let i=0;i<16;i++){packet[i]=Number(x&255n);x>>=8n;}
   let t=0n;for(let i=15;i>=0;i--)t=t*256n+BigInt(packet[i]);return BigInt.asIntN(128,t);
 }
 const add=v=>v.reduce((s,z)=>s+z,0n);
 let actions=0,wrong=0,underruns=0,secured=0,maxWrite=0,least=Infinity,payload=0,wordCount=0;
 for(let part=0;part<3;part++){
   for(const [i,group] of groups.entries()){
      let matched=0;
      for(const [p,j] of group.entries()){
         const index=part*61+j,x=g.h[index],z=g.L[index];
         const token=p===0?decisions[part*16+i]:gate(x).id===1?next(x).id:-1;
         const target=g.ids.indexOf(token);
         assert(target>=0,"unknown predicted id");
         const deficit=Math.max(g.out[index],...z.filter((_,k)=>k!==target))-z[target];
         const delta=Math.max(0,deficit+1);
         if(token!==g.lab[index])wrong++;
         const split=[x.slice(0,256),x.slice(256)].map(u=>u.map(v=>BigInt(v*Number(H))));
         const sums=split.map(u=>add(u.map(v=>v*v)));
         const norm=sums.map((a,t)=>a+send(sums[1-t]));
         assert(norm[0]===norm[1]&&norm[0]>0n,"normalization");
         const original=BigInt(deficit*Number(H))*W;
         function attempt(d){
           const half=split.map((u,t)=>add(u.map(v=>{
              const coeff=Math.fround(d*(Number(v)*Number(H)/Number(norm[t])));
              return BigInt(coeff*Number(W))*v;
           })));
           const scores=half.map((a,t)=>a+send(half[1-t]));
           assert(scores[0]===scores[1],"split");
           return scores[0]-original;
         }
         const direct=attempt(delta);
         if(direct<H*W)underruns++;
         const update=delta/(1-2**-24);
         const score=attempt(update);
         assert(score>=H*W,"margin");
         if(score>=H*W&&token===g.lab[index])matched++;
         if(delta>0){maxWrite=Math.max(maxWrite,update);actions++;payload+=64;wordCount+=512;}
         if(score>=H*W)secured++;
         least=Math.min(least,Number(score)/Number(H*W));
      }
      log.push(matched===group.length);
   }
 }
 return {first:decisions.length,rows:183,wrong,actions,underruns,secured,least,maxWrite,payload,wordCount,
    completeByTemplate:seq(3).map(i=>log.slice(i*16,i*16+16).filter(Boolean).length),physicalTransfers:0};
}
module.exports=run;
if(require.main===module){
 console.log(JSON.stringify(run(require("./audit/read.cjs").load(process.argv[2])),null,2));
}
