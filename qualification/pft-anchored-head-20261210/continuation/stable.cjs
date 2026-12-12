"use strict";
const {seq,vec,dot,transpose,mv,minus,mat,helmert,ls,plan,linear,select,err}=require("./geometry.cjs");
// No teachers or measured responses used for selecting the row and readout geometries.
function order(A){
 const p=A[0].length,Z=A.map(x=>x.slice()),idx=[];
 for(let i=0;i<p;i++){
   const scores=Z.map((x,j)=>idx.includes(j)?-1:dot(x,x));
   const k=scores.indexOf(Math.max(...scores));idx.push(k);
   const q=Z[k].map(v=>v/Math.sqrt(scores[k]));
   for(const row of Z){const a=dot(row,q);for(let j=0;j<p;j++)row[j]-=a*q[j];}
 }
 const other=seq(A.length).filter(i=>!idx.includes(i));
 if(other.length){
   const inverse=ls(transpose(idx.map(i=>A[i])));
   other.sort((a,b)=>dot(inverse(A[b]),inverse(A[b]))-dot(inverse(A[a]),inverse(A[a])));
 }
 return idx.concat(other);
}
function adapt(api){
 const out=[];
 for(let start of [0,12,24]){
   const basis=order(api.A.slice(start,start+12));
   for(let k of [8,9,10,11,12])for(let h of [3,24]){
      const pattern=seq(511).map(j=>j<h?seq(12):basis.slice(0,k));
      out.push({...api.fit(start,12,h,false,pattern),k,basis});
   }
 }
 return out;
}
module.exports={order,adapt};
function suite(pub,truth,ids){
 const api=require("./real.cjs").prepare(pub,ids);
 const more=adapt(api),old=api.evaluate(more,truth).map((r,i)=>({...r,k:more[i].k,order:more[i].basis}));
 const {A,B,C,bias,odds}=api;
 const nested=ids.concat(seq(1024).filter(x=>!ids.includes(x)));
 const results=[];
 for(const q of [511,528,576,640,768,1024]){
    const J=nested.slice(0,q),solve=ls(J.map(k=>B[k])),fits=[];
    for(const start of [0,12,24]){
      const a=A.slice(start,start+12),priority=order(a);
      for(const [k,h] of [[8,3],[8,24],[9,24],[10,24],[12,q]]){
        const pattern=seq(q).map(j=>j<h?seq(12):priority.slice(0,k));
        const obs=select(pattern,(i,j)=>[odds[i+start][J[j]]-bias[J[j]],dot(C[i+start],B[J[j]])]);
        const {W,s,meas}=linear(a,obs),delta=transpose(W).map(solve);
        fits.push({delta,summary:{start,n:12,q,h,k,meas,positive:s.filter(x=>x>0).length}});
      }
    }
    results.push(...api.evaluate(fits,truth));
 }
 return {old,results};
}
module.exports.suite=suite;
if(require.main===module){
 const read=p=>Uint8Array.from(require("fs").readFileSync(process.argv[2]+"/"+p+".npz"));
 const frozen=require("./native_results.json");
 console.log(JSON.stringify(suite(read("public_observations"),read("native_fixture"),frozen.indices),null,2));
}
