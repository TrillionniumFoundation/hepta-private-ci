"use strict";
const {seq,vec,dot,transpose,mv,minus,mat,helmert,ls,plan,linear,select,err}=require("./geometry.cjs");
function choose(B){
 const Z=B.map(x=>x.slice()),d=511,rank=[];
 const energy=Float64Array.from(Z,t=>dot(t,t));
 for(let k=0;k<d;k++){
  let best=0;
  for(let i=1;i<Z.length;i++)if(energy[i]>energy[best])best=i;
  if(energy[best]<=0)throw Error("rank");
  rank.push(best);
  const v=Z[best],s=Math.sqrt(dot(v,v));energy[best]=-1;
  for(let j=0;j<d;j++)v[j]/=s;
  for(let i=0;i<Z.length;i++)if(energy[i]>=0){
   const u=Z[i],c=dot(u,v);let e=0;
   for(let j=0;j<d;j++){const x=u[j]-c*v[j];u[j]=x;e+=x*x;}
   energy[i]=e;
  }
 }
 return rank;
}
function prepare(bytes,lockedIndices){
 const read=mat(bytes,"e123453fda9d628744f3a27d94f4282d202fb97eed5d3aa70fd2f6d86512ca08");
 const A=read("activations",40,8),C=read("residual",40,512).map(helmert),parent=read("parent_rows",8,512);
 const pairs=read("anchor_map",1024,512),odds=read("odds",40,1024);
 const beta=read("beta",512,0),gamma=read("gamma",512,0);
 const B=pairs.map(t=>helmert(t.map((x,j)=>x*gamma[j]))),bias=mv(pairs,beta);
 const ids=lockedIndices||choose(B);
 let inv,full;
 function fit(start,n,h,extra=false,design=null){
  const local=A.slice(start,start+n),use=extra?seq(1024):ids;
  const pattern=design||plan(n,use.length,h);
  const obs=select(pattern,(i,j)=>{
    const v=use[j];
    return [odds[i+start][v]-bias[v],dot(C[i+start],B[v])];
  });
  const {W,s,residual,meas}=linear(local,obs);
  if(extra&&!full)full=ls(B);
  if(!extra&&!inv)inv=ls(ids.map(j=>B[j]));
  const delta=transpose(W).map(extra?full:inv);
  const per=seq(n).map(i=>pattern.filter(r=>r.includes(i)).length);
  return {delta,summary:{start,n,h,extra,meas,range:[Math.min(...per),Math.max(...per)],positive:Array.from(s).filter(x=>x>0).length,residual}};
 }
 function evaluate(fits,truthBytes){
   const installed=mat(truthBytes,"43f48a4648bf72ae8ff23a5ccabe2fabdfd3139f7a9e905ce53f9246dc70757b")("installed",8,512);
   const truth=installed.map((x,i)=>helmert(minus(x,parent[i])));
   function predict(i,delta){
     const x=C[i].slice();
     if(delta)for(let j=0;j<8;j++)for(let k=0;k<511;k++)x[k]+=A[i][j]*delta[j][k];
     const s=Math.sqrt(dot(x,x)/512+1e-5);
     return mv(B,x).map((v,j)=>v/s+bias[j]);
   }
   const base=seq(40).map(i=>predict(i,null));
   return fits.map(({delta,summary})=>{
     const {n,start}=summary;
     const indices=seq(40).filter(i=>i<start||i>=start+n);
     const diff=indices.map(i=>minus(odds[i],base[i]));
     const pred=indices.map(i=>minus(predict(i,delta),base[i]));
     return {...summary,relativeField:err(delta,truth),evaluationRows:indices.length,
       relativeArchivedChange:indices.length?err(pred,diff):null};
   });
 }
 return {ids,fit,evaluate,A,B,C,bias,odds};
}
function run(pub,truth){
 const api=prepare(pub),fits=[];
 for(let start of [0,12,24])for(let h of [3,6,12,24,48,96,511])fits.push(api.fit(start,12,h));
 fits.push(api.fit(0,40,-1),api.fit(0,40,1024,true));
 return {indices:api.ids,results:api.evaluate(fits,truth),newForwards:0};
}
module.exports={run,prepare};
if(require.main===module){
 const read=p=>Uint8Array.from(require("fs").readFileSync(process.argv[2]+"/"+p+".npz"));
 console.log(JSON.stringify(run(read("public_observations"),read("native_fixture")),null,2));
}
