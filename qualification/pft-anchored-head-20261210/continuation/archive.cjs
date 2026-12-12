"use strict";
const {test}=require("./panel.cjs");
const {sha256,unzip}=require("./arrays.cjs");
const {seq,dot}=require("./geometry.cjs");
const {cholesky}=require("./cached.cjs");
const need=(ok,msg)=>{if(!ok)throw Error(msg);};
function read(meta,reader){
 const b=new Uint8Array(1290799);let offset=0;
 for(const [name,n,digest] of meta.parts){
   const v=reader(name);need(v.length===n&&sha256(v)===digest,"part");
   b.set(v,offset);offset+=n;
 }
 need(offset===b.length&&sha256(b)==="cf68290afbda142c7e95f2316b300e1db083b4068301e423a924173749dd2291","archive");
 return unzip(b);
}
function source(files,scale){
 const H=[],gap=[],ids=[],starts=[],receipts=[];
 const json=k=>JSON.parse(String.fromCharCode(...files[k]));
 for(let peer=0;peer<2;peer++){
   const path="evidence/"+peer+"/"+scale+"/",u=files[path+"local_measurements.bin"];
   const fit=json(path+"fit.json"),cold=json(path+"cold.json"),list=files[path+"row_ids.bin"],weights=files[path+"rows.bin"];
   const both=new Uint8Array(list.length+weights.length);both.set(list);both.set(weights,list.length);
   need(sha256(both)===fit.candidate_digest&&fit.candidate_digest===cold.candidate_digest,"archive head");
   need(sha256(u)===fit.ordered_boundary_sha[peer],"binding");
   const d=new DataView(u.buffer,u.byteOffset,u.byteLength),n=d.getUint32(0),w=d.getUint32(4);
   need(n===(peer?16:17)&&w===(scale==="1b"?2048:512)&&u.length===8+4*n*w+12*n,"shape");
   let k=H.length;
   for(const {target_ids} of fit.local_parent_teacher_forced){
     starts.push(k);
     for(const y of target_ids){
       need(d.getUint32(8+4*n*w+8*n+4*(k-H.length),true)===y,"token");k++;
     }
     need(target_ids.at(-1)===0,"EOS");
   }
   need(k===H.length+n,"row offsets");
   for(let i=0;i<n;i++){
      H.push(seq(w).map(j=>d.getFloat32(8+4*(i*w+j),true)));
      gap.push(d.getFloat64(8+4*n*w+8*i,true));ids.push(d.getUint32(8+4*n*w+8*n+4*i,true));
   }
   receipts.push({peer,rows:n,dim:w,sha256:sha256(u),sourceBytes:u.length,archivedDigest:fit.candidate_digest,
      archivedNorm:fit.min_norm_fro,seen:cold.complete_seen,paraphrase:cold.complete_paraphrase,changed:cold.changed_guard_top1,
      guardKL:cold.guards.map(x=>x.kl)});
 }
 need(receipts[0].archivedDigest===receipts[1].archivedDigest,"agreement");
 return {H,gap,ids,starts,receipts};
}
function run(a,g,f,other,files){
 const {H,starts}=source(files,"70m");
 const heads=["gate","start"].map(k=>require("./hepta-parity/"+k+".json"));
 const go=X=>test(X,a,g,f,other,require("./hepta-parity/preprocess.json"),heads);
 const samples={starts,first:go(starts.map(i=>H[i])),all:go(H)};
 return {samples,models:["70m","1b"].map(scale=>solve(source(files,scale)))};
}
module.exports={run,read,source,solve};
if(require.main===module){
 const fs=require("fs"),root=process.argv[2]+"/",p=["data/","generalization/data/"].map(k=>root+k);
 const bytes=s=>Uint8Array.from(fs.readFileSync(s));
 const [,a,g,f]=require("./cached.cjs").inputs(...p.map(d=>bytes(d+"cache.npz")),...p.map(d=>fs.readFileSync(d+"acquisition.json","utf8")));
 const other=require("./hidden.cjs").readNeg(bytes(process.argv[3])),base=process.argv[4]+"/";
 const files=read(JSON.parse(fs.readFileSync(base+"manifest.json","utf8")),k=>bytes(base+k));
 console.log(JSON.stringify(run(a,g,f,other,files),null,2));
}

// Stronger than sufficient for a known logit table, sufficient uniformly over hidden competitors.
function solve({H,gap,ids,receipts}){
 const n=H.length,d=H[0].length,labels=Array.from(new Set(ids)).sort((x,y)=>x-y);
 const c=labels.length,y=ids.map(k=>labels.indexOf(k)),K=H.map(r=>H.map(t=>dot(r,t)));
 const right=labels.map(k=>ids.map((v,i)=>v===k?gap[i]:0));
 const back=cholesky(K);
 const weights=C=>C.map(coef=>seq(d).map(j=>coef.reduce((s,v,i)=>s+H[i][j]*v,0)));
 const norm2=W=>W.reduce((s,r)=>s+dot(r,r),0);
 const base=weights(right.map(back)),reference=Math.sqrt(norm2(base));
 need(Math.abs(receipts[0].archivedNorm-reference)<1e-9,"minimum norm");
 const trace=[],alpha=seq(n).map(()=>new Float64Array(c)),G=seq(c).map(()=>new Float64Array(n));
 const C=seq(c).map(()=>new Float64Array(n));
 const coefficients=()=>C.map(r=>Array.from(r));
 function inspect(round){
   const W=weights(coefficients());
   let maxRatio=0,minSlack=Infinity,total=0,active=0;
   for(let i=0;i<n;i++){
      const scores=W.map(w=>dot(w,H[i]));
      const delta=scores[y[i]]-Math.max(0,...scores.filter((_,k)=>k!==y[i]));
      minSlack=Math.min(minSlack,delta-gap[i]);maxRatio=Math.max(maxRatio,gap[i]/delta);
      if(delta<=0)maxRatio=Infinity;
      for(const t of alpha[i]){total+=gap[i]*t;if(t>0)active++;}
   }
   const sq=norm2(W),dual=total-.5*sq,scale=Math.max(1,maxRatio)*(1+1e-11),primal=.5*sq*scale*scale;
   const dualityGap=primal-dual;
   return {round,minSlack,scale:Number.isFinite(scale)?scale:null,primal:Number.isFinite(primal)?primal:null,dual,
       dualityGap:Number.isFinite(dualityGap)?dualityGap:null,active};
 }
 for(let round=1;round<=100000;round++){
    for(let i=0;i<n;i++){
       const a=y[i],u=G[a];
       for(let j=0;j<c;j++){
          const other=j!==a;
          const k=G[j],prior=alpha[i][j];
          const next=Math.max(0,prior+(gap[i]-u[i]+(other?k[i]:0))/(K[i][i]*(other?2:1)));
          const h=next-prior;if(!h)continue;
          alpha[i][j]=next;
          C[a][i]+=h;if(other)C[j][i]-=h;
          for(let l=0;l<n;l++){
             const v=h*K[i][l];u[l]+=v;if(other)k[l]-=v;
          }
       }
    }
    if((round&(round-1))===0||round===100000){
       const status=inspect(round);trace.push(status);
       if(status.dualityGap!=null&&status.dualityGap<=1e-8)break;
    }
 }
 const status=trace.at(-1);need(status.scale!==null&&status.dualityGap>=-1e-8,"bounds");
 const output=weights(coefficients()).map(row=>row.map(t=>t*status.scale));
 const norm=Math.sqrt(norm2(output));
 function grade(W){
    let min=Infinity;
    for(let i=0;i<n;i++){
       const x=W.map(w=>dot(w,H[i]));
       min=Math.min(min,x[y[i]]-Math.max(0,...x.filter((_,j)=>j!==y[i]))-gap[i]+3);
    }
    return min;
 }
 const q=2**22;
 const quantize=W=>W.map(row=>row.map(x=>Math.fround(Math.round(x*q)/q)));
 const quant=quantize(output);
 const b=new Uint8Array(c*d*4),view=new DataView(b.buffer);
 quant.flat().forEach((v,i)=>view.setFloat32(4*i,v,true));
 return {d,c,n,receipts,reference,norm,relativeNormSaved:1-norm/reference,
    relativeSquaredSaved:1-(norm/reference)**2,lowerBound:Math.sqrt(Math.max(0,2*status.dual)),trace,
    labels,quantizedDeltaSha:sha256(b),minimumMargin:{reference:grade(base),robust:grade(output),deltaQ22:grade(quant)},
    multipliers:alpha.map(row=>Array.from(row)),coefficients:coefficients().map(t=>t.map(x=>x*status.scale)),newForwards:0};
}
