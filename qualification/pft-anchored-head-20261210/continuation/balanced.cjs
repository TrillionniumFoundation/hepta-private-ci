"use strict";
const {seq,vec,dot,transpose,mv,minus,mat,helmert,ls,plan,linear,select,err}=require("./geometry.cjs");
const {factors}=require("./attention.cjs");
const {sha256,utf8}=require("./arrays.cjs");
function inverseNormSq(M){
 const solve=ls(M);
 let score=0;
 for(let i=0;i<M.length;i++){const e=vec(M.length);e[i]=1;const x=solve(e);score+=dot(x,x);}
 return score;
}
function distribute(A){
 const all=seq(12);
 const pairs=all.flatMap(i=>all.filter(j=>j>i&&i%2===j%2).map(j=>[i,j]));
 const even=pairs.filter(r=>r[0]%2===0),odd=pairs.filter(r=>r[0]%2===1);
 const groups=even.flatMap(x=>odd.map(y=>{
    const drop=x.concat(y).sort((a,b)=>a-b);
    const I=all.filter(i=>!drop.includes(i));
    let cost;try{cost=inverseNormSq(I.map(i=>A[i]))}catch(e){cost=Infinity}
    return {drop,I,cost,mask:drop.reduce((s,i)=>s|(1<<i),0)};
 }));
 const ref=new Map(groups.map(g=>[g.mask,g]));
 let best=Infinity,choice;
 for(const g of groups)if(g.mask&1)for(const h of groups)if(!(g.mask&h.mask)){
    const t=ref.get(4095^g.mask^h.mask);
    const total=t.cost+g.cost+h.cost;
    if(total<best){best=total;choice=[g,h,t];}
 }
 if(!choice)throw Error("no partition");
 return choice;
}
function chooseCommon(A,C,B,ids){
 const {L}=factors(A),scale=C.map(x=>Math.sqrt(dot(x,x)/512+1e-5));
 const ops=ids.map(j=>L.map(r=>r.map((x,i)=>x*dot(C[i],B[j])/scale[i])));
 let state=0x1eca231;
 const rand=()=>{state=(Math.imul(state,1664525)+1013904223)>>>0;return state%511};
 let best=Infinity,take;
 for(let k=0;k<257;k++){
   const q=k===0?[0,1,2]:[rand(),rand(),rand()];
   if(new Set(q).size<3)continue;
   let value;
   try{value=inverseNormSq(q.flatMap(i=>ops[i]));}catch(e){continue;}
   if(value<best){best=value;take=q;}
 }
 return {take,best};
}
function layout(A,C,B,ids,optimized,balanced){
 const all=seq(12),blocks=balanced?distribute(A):[0,1,2].map(k=>({I:all.filter(i=>Math.floor(i/4)!==k)}));
 const common=optimized?chooseCommon(A,C,B,ids).take:[0,1,2];
 let t=0;
 return {common,blocks:blocks.map(r=>r.I),
  pattern:seq(511).map(j=>common.includes(j)?all:blocks[t++%3].I)};
}
function makePacket(layout,owner,start,odds,ids){
 const words=[];
 layout.pattern.forEach((I,j)=>{for(const i of I)if(i%2===owner)words.push(odds[i+start][ids[j]]);});
 if(words.length!==2050)throw Error("load");
 const bytes=new Uint8Array(16+words.length*4),v=new DataView(bytes.buffer);
 [0x31425450,start,owner,1].forEach((x,i)=>v.setUint32(4*i,x,true));
 words.forEach((w,i)=>v.setFloat32(16+i*4,w,true));
 return bytes;
}
function receiver(geometry,start,layout,hashes,inverse){
 const {A,B,C,bias,ids}=geometry;
 const received=new Map();
 return {put(bytes){
   const v=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength);
   const owner=v.getUint32(8,true);
   if(bytes.length!==8216||owner>1||v.getUint32(0,true)!==0x31425450||v.getUint32(4,true)!==start||
      v.getUint32(12,true)!==1||sha256(bytes)!==hashes[owner])throw Error("shard");
   if(received.has(owner))return false;
   received.set(owner,bytes.slice());return true;
 },finish(){
   if(received.size!==2)return null;
   const buffers=[0,1].map(i=>new DataView(received.get(i).buffer)),p=[16,16];
   const obs=select(layout.pattern,(i,j)=>{
     const o=i%2,v=buffers[o].getFloat32(p[o],true);p[o]+=4;
     return [v-bias[ids[j]],dot(C[i],B[ids[j]])];
   });
   if(p.some(x=>x!==8216))throw Error("packet coverage");
   const {W,s,residual,meas}=linear(A,obs);
   const delta=transpose(W).map(inverse);
   const serialized=new Uint8Array(8*511*8),v=new DataView(serialized.buffer);
   delta.forEach((row,j)=>row.forEach((x,k)=>v.setFloat64((j*511+k)*8,x,true)));
   const predicted=A.map((x,i)=>mv(transpose(delta),x).map((z,j)=>z+C[i][j]));
   const sigma=predicted.map(x=>Math.sqrt(dot(x,x)/512+1e-5));
   const d=minus(s,sigma);
   const scaleSelfMismatch=Math.sqrt(dot(d,d)/dot(sigma,sigma));
   return {delta,summary:{n:12,start,meas,residual,positive:s.filter(x=>x>0).length,scaleSelfMismatch,hash:sha256(serialized)}};
 }};
}
function run(pub,truth,ids){
 const api=require("./real.cjs").prepare(pub,ids);
 const {B,bias}=api;
 const solves=[0,1].map(()=>ls(ids.map(i=>B[i]))),out=[];
 for(const start of [0,12,24])for(const balanced of [false,true])for(const optimized of [false,true]){
   const A=api.A.slice(start,start+12),C=api.C.slice(start,start+12),geom={A,B,C,bias,ids};
   const lay=layout(A,C,B,ids,optimized,balanced);
   const packets=[0,1].map(o=>makePacket(lay,o,start,api.odds,ids));
   const hashes=packets.map(sha256);
   const both=[0,1].map(o=>{
     const r=receiver(geom,start,lay,hashes,solves[o]);
     if(!r.put(packets[o])||r.finish()!==null||r.put(packets[o]))throw Error("duplicate");
     const damaged=packets[1-o].slice();damaged[38]^=32;
     let rejected=false;
     try{r.put(damaged);}catch(e){rejected=true}
     if(!rejected||r.finish()!==null||!r.put(packets[1-o]))throw Error("retry");
     return r.finish();
   });
   if(both[0].summary.hash!==both[1].summary.hash)throw Error("peer mismatch");
   const widths=seq(12).map(i=>lay.pattern.filter(a=>a.includes(i)).length);
   out.push({delta:both[0].delta,summary:{...both[0].summary,balanced,optimized,hashes,
      perRow:widths,perPacket:packets.map(x=>x.length),blocks:lay.blocks,common:lay.common,
      equal:true,physicalTransfers:0}});
 }
 return api.evaluate(out,truth);
}
module.exports={run,layout,distribute,chooseCommon};
if(require.main===module){
 const read=p=>Uint8Array.from(require("fs").readFileSync(process.argv[2]+"/"+p+".npz"));
 console.log(JSON.stringify(run(read("public_observations"),read("native_fixture"),require("./native_results.json").indices),null,2));
}
