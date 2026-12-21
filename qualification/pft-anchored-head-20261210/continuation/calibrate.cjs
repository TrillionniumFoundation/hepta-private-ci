"use strict";
const {seq}=require("./geometry.cjs");
const {sha256}=require("./arrays.cjs");
const {construct}=require("./field.cjs");
const check=(ok,s)=>{if(!ok)throw Error(s);};
const grid=x=>BigInt(x*2**40),abs=x=>x<0n?-x:x;
function rate(delta,r2){
   if(delta===0n)return 0n;
   check(r2>0n,"insufficient resolution");
   const b=(delta<<24n)**2n;
   let hi=1n,lo=0n;
   while(hi*hi*r2<b)hi*=2n;
   while(lo+1n<hi){
     const mid=(hi+lo)>>1n;
     if(mid*mid*r2>=b)hi=mid;else lo=mid;
   }
   return hi;
}
function pair(a,b){return a.y===b.y?abs(a.g-b.g):a.g>b.g?a.g:b.g;}
function local(A){
   let L=0n;
   for(const [i,a] of A.entries())for(let j=-1;j<i;j++){
     const b=A[j],r2=a.x.reduce((s,v,k)=>s+(v-(b?b.x[k]:0n))**2n,0n);
     const t=rate(b?pair(a,b):a.g,r2);if(t>L)L=t;
   }
   return L;
}
function pack(rows){
  const d=rows[0].x.length;
  const b=new Uint8Array(8+d+rows.length*(d+12)),v=new DataView(b.buffer);
  v.setBigUint64(0,local(rows),true);
  const step=seq(d).map(j=>{
     let e=0;while(rows.some(r=>abs(r.x[j])>127n*(1n<<BigInt(e))))e++;
     check(e<128,"exponent");b[8+j]=e;return 1n<<BigInt(e);
  });
  let i=8+d;
  for(const r of rows){
     v.setBigUint64(i,r.g,true);v.setUint32(i+8,r.y,true);i+=12;
     r.x.forEach((x,j)=>{
        const q=((x<0n?-1n:1n)*((abs(x)+step[j]/2n)/step[j]));
        check(abs(q)<=127n&&abs(q*step[j]-x)*2n<=step[j],"quantize");
        v.setInt8(i++,Number(q));
     });
  }
  return b;
}
function merge(A,b){
  const d=A[0].x.length,v=new DataView(b.buffer,b.byteOffset,b.byteLength);
  const low=local(A),high=v.getBigUint64(0,true);
  let t=low>high?low:high;
  const step=seq(d).map(j=>1n<<BigInt(b[j+8]));
  for(let i=8+d;i<b.length;i+=12+d){
     const q={g:v.getBigUint64(i,true),y:v.getUint32(i+8,true)};
     const center=step.map((s,k)=>s*BigInt(v.getInt8(i+12+k)));
     for(const a of A){
       const lower4=a.x.reduce((sum,x,k)=>{
         const delta=2n*abs(x-center[k])-step[k];
         return sum+(delta>0n?delta*delta:0n);
       },0n);
       const upper=rate(2n*pair(a,q),lower4);if(upper>t)t=upper;
     }
  }
  const reply=new Uint8Array(8);new DataView(reply.buffer).setBigUint64(0,t,true);
  return reply;
}
function run(src){
 const {H,gap,ids}=src;
 const all=H.map((x,i)=>({x:x.map(grid),g:grid(gap[i]),y:ids[i]})),A=all.slice(0,17),B=all.slice(17);
 const message=pack(B),reply=merge(A,message),t=new DataView(reply.buffer).getBigUint64(0,true);
 const truth=local(all);check(t>=truth,"insufficient");
 const localL=[A,B].map(Z=>construct(Z.map(r=>r.x.map(x=>Number(x)/2**40)),Z.map(r=>Number(r.g)/2**40),Z.map(r=>r.y),Z.length).summary.L);
 function trial(L){
   let failures=0,drift=0;
   for(let i=0;i<H.length;i++){
      const evalSet=rows=>{
         const f=new Map();
         for(let j of rows){
            const radius=Math.sqrt(H[i].reduce((s,x,k)=>s+(x-H[j][k])**2,0));
            f.set(ids[j],Math.max(f.get(ids[j])||0,gap[j]-L*radius));
         }
         return f;
      };
      const left=evalSet(seq(17)),right=evalSet(seq(16).map(k=>k+17));
      for(let y of new Set(ids)){
         const z=Math.max(left.get(y)||0,right.get(y)||0);
         const error=Math.abs(z-(y===ids[i]?gap[i]:0));
         if(error>1e-9)failures++;drift=Math.max(drift,error);
      }
   }
   return {failures,drift};
 }
 return {dim:H[0].length,localL,naive:trial(Math.max(...localL)),calibrated:trial(Number(t)/2**24),
    exactUp24:Number(truth),safeUp24:Number(t),ratio:Number(t)/Number(truth),
    bytes:message.length+reply.length,rawBoth:src.receipts.reduce((s,r)=>s+r.sourceBytes,0),
    messageSha:sha256(message),replySha:sha256(reply),physicalTransfers:0};
}
module.exports=run;
if(require.main===module){
 const fs=require("fs"),base=process.argv[2]+"/",src=require("./archive.cjs");
 const files=src.read(JSON.parse(fs.readFileSync(base+"manifest.json","utf8")),k=>Uint8Array.from(fs.readFileSync(base+k)));
 console.log(JSON.stringify(["70m","1b"].map(k=>run(src.source(files,k))),null,2));
}
