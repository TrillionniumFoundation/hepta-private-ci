"use strict";
const {seq,vec,dot,transpose,mv,minus,mat,helmert,ls,plan,linear,select,err}=require("./geometry.cjs");
function solve341(A,C,selected,start){
 const n=A.length,p=A[0].length,groups=new Map();
 for(const {I} of selected)if(!groups.has(I.join()))groups.set(I.join(),ls(I.map(i=>A[i])));
 const root=512**.5;
 function affine(s){
    const coeff=selected.map(({I,U,C})=>groups.get(I.join())(U.map((v,k)=>s[I[k]]*v-C[k])));
    const V=A.map((r,i)=>mv(coeff,r).map((x,j)=>x+C[i][j]));
    const h=V.map((v,i)=>v[0]-s[i]*selected[0].U[i]);
    return {coeff,V,h};
 }
 const base=affine(vec(n));
 const diff=seq(n).map(i=>{
    const e=vec(n);e[i]=1;
    const z=affine(e);
    return {E:z.V.map((r,j)=>minus(r,base.V[j])),h:minus(z.h,base.h)};
 });
 function evalAt(s){
    const {coeff,V,h}=affine(s);
    const t=V.map(r=>Math.sqrt(dot(r,r)/512+1e-5));
    const f=h.concat(t.map((v,i)=>root*(v-s[i])));
    const J=transpose(diff.map(({E,h},j)=>h.concat(t.map((v,i)=>dot(E[i],V[i])/(root*v)-(i===j?root:0)))));
    return {f,J,coeff,norm:Math.sqrt(dot(f,f))};
 }
 let s=start||Float64Array.from(C,r=>Math.sqrt(dot(r,r)/512+1e-5)),obj=evalAt(s);
 const losses=[obj.norm];
 for(let k=0;k<25;k++){
   if(obj.norm<1e-12)break;
   const step=ls(obj.J)(obj.f);let improved=false;
   for(let a=1;a>=1/256;a/=2){
     const next=s.map((x,i)=>x-a*step[i]);
     if(!next.every(x=>x>0))continue;
     const trial=evalAt(next);
     if(trial.norm<obj.norm){
        s=next;obj=trial;improved=true;
        losses.push(obj.norm);break;
     }
   }
   if(!improved||losses.at(-2)-obj.norm<1e-13)break;
 }
 return {s,W:transpose(obj.coeff),losses};
}
function experiment(bytes){
 const read=mat(bytes,"89617bd55e4ebd63a42aa570ace674a615b42f089d0e1ecc0e1dfd8e38f52304");
 const features=read("train_features",64,8),known=read("known_prenorm",64,512).map(helmert);
 const fits=[];
 for(const mode of ["native_true_preLN","stage64_true_preLN"]){
   const teacher=read(mode,64,512).map(helmert);
   for(let start=0;start<60;start+=12){
     const group=x=>x.slice(start,start+12),A=group(features),C=group(known),V=group(teacher);
     const scales=V.map(r=>Math.sqrt(dot(r,r)/512+1e-5));
     const input=select(plan(12,511,1),(i,j)=>[V[i][j]/scales[i],C[i][j]]);
     for(const factor of [1,.9,1.1]){
       const init=Float64Array.from(C,r=>factor*Math.sqrt(dot(r,r)/512+1e-5));
       const {W,s,losses}=solve341(A,C,input,init);
       const errScale=minus(s,scales);
       const test=seq(64).filter(i=>i<start||i>=start+12);
       const pred=test.map(i=>mv(transpose(W),features[i]));
       const native=test.map(i=>minus(teacher[i],known[i]));
       fits.push({mode,start,factor,W,measured:input.reduce((s,r)=>s+r.I.length,0),
          scaleError:Math.sqrt(dot(errScale,errScale)/dot(scales,scales)),losses,held:err(pred,native)});
     }
   }
 }
 const target=transpose(read("unknown_true_W",512,8)).map(helmert);
 return fits.map(({W,...rest})=>({...rest,relativeField:err(W,target)}));
}
module.exports={experiment,solve341};
if(require.main===module)console.log(JSON.stringify(experiment(Uint8Array.from(require("fs").readFileSync(process.argv[2]))),null,2));
