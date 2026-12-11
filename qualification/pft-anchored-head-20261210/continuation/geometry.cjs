"use strict";
const {unzip,sha256}=require("./arrays.cjs");
const seq=n=>Array.from({length:n},(_,j)=>j);
const vec=n=>new Float64Array(n);
const dot=(x,y)=>{let s=0;for(let i=0;i<x.length;i++)s+=x[i]*y[i];return s};
const transpose=M=>seq(M[0].length).map(j=>Float64Array.from(M,r=>r[j]));
const mv=(M,v)=>Float64Array.from(M,r=>dot(r,v));
const minus=(x,y)=>x.map((v,i)=>v-y[i]);
function mat(bytes,id){
 if(sha256(bytes)!==id)throw Error("hash");
 const members=unzip(bytes);
 return (name,n,d)=>{
   const b=members[name+".npy"],v=new DataView(b.buffer,b.byteOffset,b.byteLength),p=10+v.getUint16(8,true);
   const h=String.fromCharCode(...b.slice(0,p)),stride=h.includes("'<f8'")?8:h.includes("'<f4'")?4:0;
   const f=h.includes("'fortran_order': True"),shape=d===0?"("+n+",)":"("+n+", "+d+")";
   if(!h.includes(shape)||!stride||b.length!==p+n*(d||1)*stride)throw Error("shape "+name);
   const at=i=>stride===4?v.getFloat32(p+4*i,true):v.getFloat64(p+8*i,true);
   return d?seq(n).map(i=>Float64Array.from(seq(d),j=>at(f?j*n+i:i*d+j))):Float64Array.from(seq(n),at);
 };
}
function helmert(x){
 const r=vec(511);let t=x[0];
 for(let j=1;j<512;j++){r[j-1]=(t-j*x[j])/Math.sqrt(j*(j+1));t+=x[j];}
 return r;
}
function ls(M){
 const Q=transpose(M),p=Q.length,R=seq(p).map(()=>vec(p));
 if(p>M.length)throw Error("underdetermined");
 for(let i=0;i<p;i++){
   const b=Q[i];
   for(let pass=0;pass<2;pass++)for(let j=0;j<i;j++){
     const q=Q[j],w=dot(q,b);
     R[j][i]+=w;
     for(let k=0;k<b.length;k++)b[k]-=w*q[k];
   }
   const n=Math.sqrt(dot(b,b));
   if(!(n>1e-16))throw Error("singular");
   R[i][i]=n;
   for(let k=0;k<b.length;k++)b[k]/=n;
 }
 return v=>{
   const y=mv(Q,v);
   for(let i=p-1;i>=0;i--){
     let t=y[i];
     for(let j=i+1;j<p;j++)t-=R[i][j]*y[j];
     y[i]=t/R[i][i];
   }
   return y;
 };
}
function gram(M){
 return M.map((v,i)=>Float64Array.from(M,x=>dot(v,x)));
}
function plan(n,d,h){
  const rows=seq(n);
  if(n===40&&h===-1)return seq(d).map(j=>j===0?rows:j===1?rows.slice(0,16):rows.slice(8*(j%5),8*(j%5)+8));
  if(h>=d)return seq(d).map(()=>rows);
  if(n%3)throw Error("group count");
  return seq(d).map(j=>j<h?rows:rows.filter(i=>Math.floor(i*3/n)!==(j-h)%3));
}
// Eliminate the field from each oversampled direction with a floating-point basis for the left null space.
// Only the selected (row, direction) values are copied into this solve.
function linear(A,observations){
 const n=A.length,p=A[0].length,systems=new Map(),T=[],rhs=[];
 function get(I){
   const k=I.join(",");
   if(systems.has(k))return systems.get(k);
   const AI=I.map(i=>A[i]),back=ls(AI),L=[];
   if(I.length>p){
     const invT=ls(transpose(AI.slice(0,p)));
     for(let i=p;i<I.length;i++){
       const row=vec(I.length);
       row.set(invT(AI[i]));row[i]=-1;L.push(row);
     }
   }
   const s={back,L};systems.set(k,s);return s;
 }
 for(const {I,U,C} of observations){
   for(const b of get(I).L){
     const row=vec(n);
     for(let j=0;j<I.length;j++)row[I[j]]=b[j]*U[j];
     T.push(row);rhs.push(dot(b,C));
   }
 }
 const s=ls(T)(rhs);
 const W=observations.map(({I,U,C})=>get(I).back(U.map((u,k)=>s[I[k]]*u-C[k])));
 const resid=minus(mv(T,s),rhs);
 return {s,W,rows:T.length,meas:observations.reduce((z,o)=>z+o.I.length,0),
     residual:Math.sqrt(dot(resid,resid)/dot(rhs,rhs))};
}
function select(pattern,read){
 return pattern.map((I,j)=>{
   const U=vec(I.length),C=vec(I.length);
   I.forEach((i,k)=>{const row=read(i,j);U[k]=row[0];C[k]=row[1]});
   return {I,U,C};
 });
}
function err(estimate,truth){
 let s=0,r=0;
 for(let i=0;i<truth.length;i++){
   const d=minus(estimate[i],truth[i]);s+=dot(d,d);r+=dot(truth[i],truth[i]);
 }
 return Math.sqrt(s/r);
}
module.exports={seq,vec,dot,transpose,mv,minus,mat,helmert,ls,plan,linear,select,err,gram};
