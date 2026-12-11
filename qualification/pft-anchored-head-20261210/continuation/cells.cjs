"use strict";
// Arithmetic model for CellHeadV1 on selected archived features. No owner-service activation.
const {seq,vec,dot,transpose,mv,minus,ls,err}=require("./geometry.cjs");
const {sha256,encode64,bytes64}=require("./arrays.cjs");
const {cholesky}=require("./cached.cjs");
const need=(v,e)=>{if(!v)throw Error(e)};
const unit=1<<24,limit=unit*8;
function argmax(s){const p=s.indexOf(Math.max(...s));need(s.filter(v=>v===s[p]).length===1,"tie");return p;}
function mean(X){return X[0].map((_,j)=>X.reduce((s,x)=>s+x[j],0)/X.length);}
function l2(r){return Math.sqrt(dot(r,r));}
function normalize(r){const n=l2(r);need(n>0,"unit length");return r.map(v=>v/n);}
const round=x=>x>=0?Math.floor(x+.5):-Math.floor(-x+.5);
function freeze(W){
  const scale=2**Math.max(0,Math.ceil(Math.log2(Math.max(...W.map(l2))/6)));
  const rows=W.map(r=>r.map(x=>round(x*unit/scale)));
  const packed=[];
  for(let k=0;k<rows.length;k+=16){
    const actions=rows.slice(k,k+16),cols=actions[0].length;
    const h=actions.length+2;
    need(cols<=4096&&h*cols<=262144,"size");
    const b=new Uint8Array((h*cols+h)*8),dv=new DataView(b.buffer);
    actions.forEach((w,i)=>w.forEach((x,j)=>{
      need(Math.abs(x)<=limit,"weight bound");
      dv.setBigInt64(8*(i*cols+j),BigInt(x),false);
    }));
    packed.push({cols,actions:h-2,scale,sha:sha256(b),payload:encode64(b)});
  }
  return packed;
}
function reopen(packed){
 const rows=[];
 for(const {payload,actions,cols,sha,scale} of packed){
   const b=bytes64(payload);
   need(scale===packed[0].scale&&sha===sha256(b)&&b.length===8*(actions+2)*(cols+1),"layout");
   const v=new DataView(b.buffer);
   for(let i=0;i<actions;i++)rows.push(seq(cols).map(j=>v.getBigInt64(8*(i*cols+j),false)));
   need(b.slice(8*actions*cols).every(x=>x===0),"auxiliary");
 }
 function logits(x){
   const features=x.map(v=>{const n=round(v*unit);need(Math.abs(n)<=limit,"feature bound");return BigInt(n)});
   return rows.map(row=>{
     const s=row.reduce((z,w,j)=>z+w*features[j],0n);
     need(s>=-(1n<<127n)&&s<(1n<<127n),"accumulator");
     const y=Number(s/BigInt(unit));
     need(Math.abs(y)<=limit,"score bound");
     return y;
   });
 }
 return {rows,logits};
}
function train(X,Y,isFirst,project){
 const mu=mean(X),C=X.map(x=>minus(x,mu)),s=Math.sqrt(C.reduce((a,r)=>a+dot(r,r),0)/C.length);
 const Z=C.map(r=>isFirst?r.map(v=>v/s):normalize(r));
 let P=Z;
 if(project){
   const V=project.map(h=>normalize(minus(h,mu)));
   const remove=cholesky(V.map((x,i)=>V.map((y,j)=>dot(x,y)+(i===j?1e-6:0))));
   P=Z.map(r=>{
     const signs=remove(V.map(x=>dot(x,r)));
     return r.map((v,j)=>v-V.reduce((s,x,k)=>s+x[j]*signs[k],0));
   });
 }
 const G=P.map((x,i)=>Z.map((y,j)=>dot(x,y)+(i===j?1/256:0)));
 const labels=Array.from(new Set(Y)).sort((a,b)=>a-b),solve=cholesky(G);
 const W=labels.map(y=>{
   const beta=solve(Y.map(t=>+(y===t)));
   return seq(Z[0].length).map(k=>Math.fround(P.reduce((a,r,i)=>a+r[k]*beta[i],0)));
 });
 const packed=freeze(W),{rows,logits}=reopen(packed);
 const samples=[];
 const maxNorm=Math.max(...rows.map(w=>l2(w.map(x=>Number(x)/unit))));
 return {mu,s,labels,rows,packed,maxNorm,samples,predict(h){
    const x=isFirst?h:normalize(minus(h,mu));
    const scores=logits(x);
    samples.push({features:x.map(v=>round(v*unit)),scores});
    return labels[argmax(scores)];
 }};
}
function subsetBound(head,H,y){
 const X=H.map(r=>r.map(v=>{need(Number.isSafeInteger(v*2**32),"exact grid");return BigInt(v*2**32)}));
 const abs=x=>x<0n?-x:x;
 const minima=seq(17).map(()=>null);
 for(let i=0;i<16;i++){
   const target=head.labels.indexOf(y[i]);
   for(let k=0;k<16;k++)if(k!==target){
     const d=head.rows[target].map((x,j)=>x-head.rows[k][j]);
     const uncertainty=d.reduce((s,x)=>s+abs(x),0n)+4n*BigInt(unit);
     const ordered=seq(16).filter(j=>j!==i).map(j=>d.reduce((z,v,b)=>z+v*(X[i][b]-X[j][b]),0n)).sort((a,b)=>a<b?-1:a>b?1:0);
     let v=0n;
     for(let m=2;m<=16;m++){
        v+=ordered[m-2];
        // logit difference in Q24 score units times 2*Q*16*m*2^32
        const lower=v*2n*BigInt(unit)-uncertainty*16n*BigInt(m)*(1n<<32n);
        if(minima[m]===null||lower<minima[m].lower)minima[m]={lower,i,k};
     }
   }
 }
 return minima.slice(2).map(({lower,i,k},j)=>({m:j+2,worstLowerNumerator:String(lower),positive:lower>0n,i,k,
   lowerQ24Scores:Number(lower)/(2*unit*16*(j+2)*2**32)}));
}
function run(a,g,meta,distract,projection=false){
 let j=0;
 const tasks=meta.targets.map(t=>t.map(()=>j++)),first=tasks.map(t=>t[0]),later=seq(85).filter(i=>!first.includes(i));
 const gate=train(a.h,seq(85).map(i=>i<61?1:-1),false);
 const start=train(first.map(i=>a.h[i]),first.map(i=>a.lab[i]),true,projection==="both"?later.map(i=>a.h[i]):projection?a.h.slice(61):null);
 const next=train(later.map(i=>a.h[i]),later.map(i=>i<61?a.lab[i]:-1),false);
 const heads=[gate,start,next];
 const dist=(x,y)=>{const r=minus(x,y);return dot(r,r)};
 const d2=Math.max(...first.flatMap(i=>first.map(j=>dist(a.h[i],a.h[j]))));
 const sets=[0,61,122].map(z=>first.map(i=>g.h[z+i]));
 const guards=g.h.slice(183);
 const batch=sets.flat().concat(guards,distract);
 const pass=batch.map(h=>gate.predict(h)>0);
 const near=batch.map((h,i)=>seq(batch.length).filter(j=>pass[i]&&pass[j]&&dist(h,batch[j])>0&&dist(h,batch[j])<=4*d2));
 let extra=0,missing=0;
 for(let i=0;i<batch.length;i++)for(let j=0;j<i;j++){
   const match=near[i].includes(j),truth=i<48&&Math.floor(i/16)===Math.floor(j/16);
   if(match&&!truth)extra++;
   if(truth&&!match)missing++;
 }
 const predictFirst=batch.map((h,i)=>{
    const peers=[i,...near[i]];
    if(peers.length<(projection?3:4)||!pass[i])return -1;
    const mu=mean(peers.map(k=>batch[k]));
    return start.predict(h.map((x,k)=>(x-mu[k])/16));
 });
 let maxBoost=0,minGap=Infinity,changed=0,accepted=0;
 const measurements=sets.map((set,z)=>{
    const trials=tasks.map((t,i)=>t.map((p,k)=>{
       const r=61*z+p;
       const token=k===0?predictFirst[16*z+i]:gate.predict(g.h[r])<0?-1:next.predict(g.h[r]);
       const m=g.ids.indexOf(token);
       const scores=g.L[r].slice();
       if(m>=0){
         const other=Math.max(g.out[r],...scores.filter((_,j)=>j!==m));
         const newValue=Math.max(scores[m],Math.fround(other+1));
         need(newValue-other>=1,"strict margin");
         accepted++;
         if(newValue!==scores[m])changed++;
         maxBoost=Math.max(maxBoost,newValue-scores[m]);scores[m]=newValue;
       }
       const gap=scores[g.Y[r]]-Math.max(g.out[r],...scores.filter((_,j)=>j!==g.Y[r]));
       minGap=Math.min(minGap,gap);
       return {match:token===g.lab[r],gap};
    }));
    return {z,matched:trials.flat().filter(x=>x.match).length,fullWithEOS:trials.filter(t=>t.every(r=>r.match&&r.gap>=1)).length,
       tail:trials.flatMap(t=>t.slice(1)).filter(r=>r.match).length,
       bound:subsetBound(start,set,first.map(i=>a.lab[i]))};
 });
 const stats={projection,extra,missing,accepted,changed,maxBoost,minGap,radius:Math.sqrt(4*d2),
    sizes:heads.map(t=>t.labels.length),weights:heads.map(t=>t.packed.map(b=>b.sha)),maxNorm:heads.map(t=>t.maxNorm),
    gateOnExtra:pass.slice(72).filter(Boolean).length,actionsOnExtra:predictFirst.slice(72).filter(t=>t!==-1).length,
    actionsOnGuards:predictFirst.slice(48,72).filter(t=>t!==-1).length,
    originalGuardGate:a.h.slice(61).filter(h=>gate.predict(h)>0).length,measurements};
 const fixtures=heads.flatMap(t=>t.packed.map((b,k)=>{
    const bytes=bytes64(b.payload),read=new DataView(bytes.buffer);
    const cases=[0,Math.floor(t.samples.length/3),Math.floor(2*t.samples.length/3),t.samples.length-1].map(i=>t.samples[i]);
    return {actions:b.actions,cols:b.cols,scale:b.scale,sha:b.sha,labels:t.labels.slice(k*16,k*16+b.actions),
      weights:seq(bytes.length/8).map(i=>Number(read.getBigInt64(8*i,false))),
      cases:cases.map(({features,scores})=>({features,expected:scores.slice(k*16,k*16+b.actions)}))};
 }));
 return {stats,fixtures,parameters:heads.map(t=>({mu:t.mu,s:t.s,labels:t.labels,packed:t.packed}))};
}
module.exports={run,train,reopen,subsetBound};
if(require.main===module){
 const fs=require("fs"),root=process.argv[2]+"/",p=["data/","generalization/data/"].map(k=>root+k);
 const [q,a,g,f]=require("./cached.cjs").inputs(...p.map(d=>Uint8Array.from(fs.readFileSync(d+"cache.npz"))),...p.map(d=>fs.readFileSync(d+"acquisition.json","utf8")));
 const neg=require("./hidden.cjs").readNeg(Uint8Array.from(fs.readFileSync(process.argv[3])));
 const {stats,parameters,fixtures}=run(a,g,f,neg,process.argv[5]==="both"?"both":process.argv[5]==="project");
 console.log(JSON.stringify(stats,null,2));
 if(process.argv[4])fs.writeFileSync(process.argv[4],JSON.stringify({parameters,fixtures}),{flag:"wx"});
}
