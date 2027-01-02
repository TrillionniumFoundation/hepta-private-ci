"use strict";
const {seq,vec,dot,transpose,mv,minus,mat,helmert,ls,plan,linear,select,err}=require("./geometry.cjs");
function probe(A,C,teacher,h,round=false){
  const n=A.length;
  const s=teacher.map(z=>Math.sqrt(dot(z,z)/512+1e-5));
  const obs=select(plan(n,511,h),(i,j)=>{
    const u=teacher[i][j]/s[i];
    return [round?Math.fround(u):u,C[i][j]];
  });
  const z=linear(A,obs);
  const d=minus(z.s,s);
  return {h,s:z.s,W:transpose(z.W),meas:z.meas,
     scaleError:Math.sqrt(dot(d,d)/dot(s,s)),positive:z.s.filter(x=>x>0).length};
}
function first(bytes){
 const read=mat(bytes,"89617bd55e4ebd63a42aa570ace674a615b42f089d0e1ecc0e1dfd8e38f52304");
 const features=read("train_features",64,8),known=read("known_prenorm",64,512).map(helmert);
 const rows=[];
 for(const mode of ["native_true_preLN","stage64_true_preLN"]){
   const teacher=read(mode,64,512).map(helmert);
   for(let start=0;start<60;start+=12){
     const group=x=>x.slice(start,start+12);
     for(const h of [3,6,12,24,48,96,511]){
       const {W,s,...diag}=probe(group(features),group(known),group(teacher),h);
       const test=seq(64).filter(i=>i<start||i>=start+12);
       const pred=test.map(i=>mv(transpose(W),features[i]));
       const native=test.map(i=>minus(teacher[i],known[i]));
       rows.push({mode,start,...diag,W,held:err(pred,native)});
     }
   }
 }
 const target=transpose(read("unknown_true_W",512,8)).map(helmert);
 return rows.map(({W,...rest})=>({...rest,relativeField:err(W,target)}));
}
function full(delta){
 const A=[[1,0],[0,1],[1,1]],aggregate=[false,true].map(round=>{
    let total=0,bad=0,peak=0,error=0,norm=0,worstScale=0;
    for(let k=0;k<1024;k++){
       const target=[k,1024+k].map(j=>helmert(Float64Array.from(seq(512),i=>delta[i*2048+j])));
       const C=seq(3).map(i=>Float64Array.from(seq(511),j=>j<3?(i===j?1:0):.2*Math.sin(.17*(i+1)*(j+3)+.007*k)));
       const truth=C.map((r,i)=>r.map((v,j)=>v+A[i][0]*target[0][j]+A[i][1]*target[1][j]));
       const {W,positive,meas,scaleError}=probe(A,C,truth,3,round);
       total+=meas;bad+=3-positive;
       peak=Math.max(peak,err(W,target));
       worstScale=Math.max(worstScale,scaleError);
       for(let i=0;i<2;i++){const d=minus(W[i],target[i]);error+=dot(d,d);norm+=dot(target[i],target[i]);}
    }
    return {round,total,bad,peak,worstScale,globalRelativeField:Math.sqrt(error/norm)};
 });
 return aggregate;
}
module.exports={probe,first,full};
if(require.main===module){
 const fs=require("fs"),read=(s,b)=>b?Uint8Array.from(fs.readFileSync(process.argv[3]+"/"+s)):fs.readFileSync(process.argv[3]+"/"+s,"utf8");
 const audited=require("./cold.cjs")(read);
 console.log(JSON.stringify({observed:first(Uint8Array.from(fs.readFileSync(process.argv[2]))),constructed:full(audited.delta)},null,2));
}
