"use strict";
// Pack the two fixed 0.01 designs as additive F32 rows. Verify their real-valued actions exactly.
const {sha256,encode64,bytes64}=require("./arrays.cjs");
const {seq}=require("./geometry.cjs");
function assess(src,guards,q,W,combined,known=null){
 const unit=2n**64n;
 const input=row=>row.map(x=>BigInt(x*2**40));
 const X=src.H.map(input),G=guards.map(input);
 const Q=bytes64(q.payload),qd=new DataView(Q.buffer);
 const ref=seq(19).map(i=>seq(512).map(j=>BigInt(qd.getInt32(4*(512*i+j),true))*(unit>>22n)));
 const den=unit*(1n<<40n),abs=x=>x<0n?-x:x;
 const exact=(r,x)=>x.reduce((s,t,j)=>s+t*r[j],0n);
 for(let step=0;step<=128;step++){
   if(known&&step!==known.step)continue;
   const bytes=known?bytes64(known.payload):new Uint8Array(19*512*4);
   if(bytes.length!==19*512*4)throw Error("layout");
   const v=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength);
   let error=0,total=0;
   const Z=W.map((row,i)=>{
      let diff2=0;
      const result=row.map((t,j)=>{
         const k=4*(512*i+j);
         if(!known)v.setFloat32(k,t*(1+step/2**22),true);
         const x=v.getFloat32(k,true);
         diff2+=(t-x)**2;total+=x*x;return BigInt(x*Number(unit));
      });
      error=Math.max(error,Math.sqrt(diff2));
      return result;
   });
   let slack=null,change=0n;
   for(const [i,x] of X.entries()){
     const r=Z.map((w,j)=>{
         const a=exact(w,x),b=abs(a-exact(ref[j],x));if(b>change)change=b;
         return a;
     });
     const y=q.labels.indexOf(src.ids[i]);
     for(let j=0;j<r.length;j++){
        const score=r[y]-(j===y?0n:r[j])-BigInt(src.gap[i]*2**40)*unit;
        if(slack===null||score<slack)slack=score;
     }
   }
   if(slack<0n)continue;
   let worst=0n;
   for(const x of G)for(const row of Z){
      const d=abs(exact(row,x));if(d>worst)worst=d;
   }
   if(combined&&worst*100000n>=den)throw Error("guard");
   const report={combined,step,labels:q.labels,shape:[19,512],encoding:"little-endian F32 delta",norm:Math.sqrt(total),
     denominator:String(den),slack:String(slack),margin:3+Number(slack)/Number(den),
     maxDifferenceFromQ22:Number(change)/Number(den),maxRowDifferenceL2:error,
     guardMaxInteger:String(worst),guardMaxAbs:Number(worst)/Number(den),sha:sha256(bytes),payload:encode64(bytes)};
   if(known&&JSON.stringify(known)!==JSON.stringify(report))throw Error("recheck");
   return report;
 }
 throw Error("no feasible grid");
}
function run(src,q,old,guard,library,existing=null){
 const pair=require("./weighted.cjs")(src,q,old,guard,{library},true);
 return pair.map((W,i)=>assess(src,guard.concat(old),q,W,!!i,existing?.[i]));
}
module.exports=run;
if(require.main===module){
 const fs=require("fs"),root=process.argv[2]+"/",read=k=>Uint8Array.from(fs.readFileSync(root+k));
 const src=require("./archive.cjs"),base="sampled_2a50/continued_c1ed/constructive/archive/";
 const files=src.read(JSON.parse(fs.readFileSync(root+base+"manifest.json","utf8")),k=>read(base+k));
 const {a,old,ext}=require("./audit/read.cjs").load(root.slice(0,-1));
 const frozen=process.argv[3]==="check"?require("./weighted_f32.json"):null;
 const results=run(src.source(files,"70m"),require("./q22_70m.json"),old,a.h.slice(61),ext[0],frozen);
 if(frozen)for(const z of results)delete z.payload;
 console.log(JSON.stringify(results,null,2));
}
