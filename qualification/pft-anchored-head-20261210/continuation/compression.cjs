"use strict";
// Return only an action when a deterministic bound proves it. Exact raw fallback otherwise.
const {bytes64,sha256}=require("./arrays.cjs");
const Q=1n<<24n;
function select(v){let j=0;for(let i=1;i<v.length;i++)if(v[i]>v[j])j=i;return j;}
function message(vals,bits){
 const data=new Uint8Array(Math.ceil(vals.length*bits/8)),sign=1<<(bits-1);
 let p=0;
 for(const v of vals){
    if(v< -sign||v>=sign)return null;
    for(let i=0;i<bits;i++,p++)data[p>>3]|=((v>>i)&1)<<(p&7);
 }
 return data;
}
function unpack(bytes,n,bits){
 let p=0;
 return Array.from({length:n},()=>{
    let x=0;
    for(let i=0;i<bits;i++,p++)x|=((bytes[p>>3]>>(p&7))&1)<<i;
    return BigInt((x<<(32-bits))>>(32-bits));
 });
}
function send(L,R,D,bits,counter){
 const n=L.length,round=a=>Number((a<0n?-1n:1n)*(((a<0n?-a:a)+D/2n)/D));
 const packet=message(L.slice(1).map(x=>round(x-L[0])),bits);
 counter.calls++;
 counter.exactPayload+=8*n;
 if(n!==16)counter.normalize+=16;
 if(packet){
   counter.sent+=packet.length;
   const q=[0n,...unpack(packet,n-1,bits)],z=R.map((v,i)=>D*q[i]+v-R[0]);
   const j=select(z);
   if(z.every((v,i)=>i===j||z[j]-v>(i===0?0n:D/2n)+(j===0?0n:D/2n)+2n*Q)){
      counter.decided++;
      return z.map((_,i)=>i===j?1:0);
   }
 }else counter.overflow++;
 counter.fallback++;
 const exact=new DataView(new ArrayBuffer(8*n));
 L.forEach((x,i)=>exact.setBigInt64(8*i,x,true));counter.sent+=8*n;
 return R.map((v,i)=>Number((exact.getBigInt64(8*i,true)+v)/Q));
}
function test(classify,fixtures,pars,g,f,neg){
 const settings=[0,1,2].map(shift=>({shift,heads:{}}));
 function open(packed){
   const rows=[];
   for(const b of packed){
     const x=bytes64(b.payload),v=new DataView(x.buffer);
     if(sha256(x)!==b.sha||b.cols!==512||b.scale!==1)throw Error("binding");
     for(let j=0;j<b.actions;j++)rows.push(Array.from({length:512},(_,k)=>v.getBigInt64(8*(512*j+k),false)));
   }
   const n=rows.length,[e,w]=({2:[42,7],16:[41,6],31:[46,3]})[n];
   return {logits(x){
     const a=x.map(t=>BigInt(t<0?-Math.floor(.5-t*2**24):Math.floor(.5+t*2**24)));
     const totals=[0,256].map(k=>rows.map(r=>{
       let z=0n;for(let j=k;j<k+256;j++)z+=a[j]*r[j];return z;
     }));
     const [L,R]=totals;
     const expected=L.map((v,i)=>Number((v+R[i])/Q));
     const labels=y=>y.flatMap((v,i)=>v===Math.max(...y)?[i]:[]).join(",");
     let main;
     for(const cfg of settings){
       const cnt=cfg.heads[n]??={calls:0,decided:0,overflow:0,fallback:0,sent:0,exactPayload:0,normalize:0};
       const ans=send(L,R,1n<<BigInt(e+cfg.shift),w,cnt);
       if(labels(ans)!==labels(expected))throw Error("wrong action");
       if(!cfg.shift)main=ans;
     }
     return main;
   }};
 }
 const result=classify(fixtures,pars,g,f,neg,open);
 for(const cfg of settings){
    const sum=k=>Object.values(cfg.heads).reduce((s,x)=>s+x[k],0);
    cfg.actions=sum("calls");cfg.exact=sum("exactPayload")+sum("normalize");
    cfg.total=sum("sent")+sum("normalize");cfg.fallback=sum("fallback");
 }
 return {result,settings,physicalTransfers:0};
}
module.exports=test;
if(require.main===module){
 const fs=require("fs"),root=process.argv[2]+"/",p=["data/","generalization/data/"].map(k=>root+k);
 const [q,a,g,f]=require("./cached.cjs").inputs(...p.map(d=>Uint8Array.from(fs.readFileSync(d+"cache.npz"))),...p.map(d=>fs.readFileSync(d+"acquisition.json","utf8")));
 const neg=require("./hidden.cjs").readNeg(Uint8Array.from(fs.readFileSync(process.argv[3])));
 const fixtures=["gate","start","next0","next1","start_alt"].map(k=>require("./hepta-parity/"+k+".json"));
 console.log(JSON.stringify(test(require("./stream.cjs"),fixtures,require("./hepta-parity/preprocess.json"),g,f,neg),null,2));
}
