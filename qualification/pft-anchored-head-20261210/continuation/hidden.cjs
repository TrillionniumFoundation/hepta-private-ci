"use strict";
// Conditional output readout. meta.targets is used for training labels and splitting the
// archived stream into trajectories. Prediction sees h, a first-step bit and its evaluation batch.
const seq=n=>Array.from({length:n},(_,i)=>i);
function distance(x,y){let v=0;for(let j=0;j<x.length;j++)v+=(x[j]-y[j])**2;return v;}
function nearest(X,h){
  let best=Infinity,j=-1;
  for(let i=0;i<X.length;i++){
    const d=distance(h,X[i]);
    if(d<best){j=i;best=d;}
  }
  return j;
}
function norm(X,divide){
  const mu=X[0].map((_,j)=>X.reduce((s,x)=>s+x[j],0)/X.length);
  const sig=mu.map((u,j)=>divide?Math.sqrt(X.reduce((s,x)=>s+(x[j]-u)**2,0)/X.length)||1:1);
  return X.map(x=>x.map((v,j)=>(v-mu[j])/sig[j]));
}
function experiment(a,g,meta,part){
  const take=h=>part<0?h:h.slice(256*part,256*part+256);
  const X=a.h.map(take);
  let idx=0;
  const tasks=meta.targets.map(t=>t.map(()=>idx++));
  if(idx!==61)throw Error("layout");
  const starts=tasks.map(t=>t[0]), first=starts.map(i=>X[i]), labels=a.Y;
  const Z=norm(first,true),C=norm(first,false);
  function make(h){
    const x=take(h),u=nearest(X,x);
    return {x,pass:u<61,raw:u<61?labels[u]:-1};
  }
  function predict(batch,mode){
    if(mode==="raw")return batch.map(p=>p.raw);
    const keep=mode.endsWith("Filtered");
    const z=mode.startsWith("z");
    const take=batch.filter(p=>p.pass||!keep);
    if(!take.length)return batch.map(()=>-1);
    const X=norm(take.map(p=>p.x),z),ref=z?Z:C;
    let count=0;
    return batch.map(row=>{
      if(!row.pass&&keep)return -1;
      const p=X[count++];
      return row.pass?labels[starts[nearest(ref,p)]]:-1;
    });
  }
  const second=g.h.map(make),guards=second.slice(183);
  const prompts=[0,61,122].map(k=>starts.map(i=>second[i+k]));
  const modes=["raw","center","z","zFiltered"];
  const complete=prompts.map((batch,l)=>{
    const result={};
    const perm=seq(16).map(i=>(5*i+3)%16);
    for(const mode of modes){
      const shuffled=perm.map(i=>batch[i]);
      const y=predict(shuffled,mode);
      const hit=tasks.map((t,j)=>t.map((r,s)=>(s?second[61*l+r].raw:y[perm.indexOf(j)])===g.Y[61*l+r]));
      result[mode]={first:hit.filter(t=>t[0]).length,rest:hit.flatMap(t=>t.slice(1)).filter(Boolean).length,
        all:hit.filter(t=>t.every(Boolean)).length,miss:hit.map((t,k)=>t.every(Boolean)?-1:k).filter(k=>k>=0)};
    }
    return result;
  });
  function stress(cases,kind){
    let n=0,correct=0,worst=1;
    for(const {batch,want} of cases){
      const y=predict(batch,kind);
      let right=want.filter((z,i)=>z===y[i]).length;
      correct+=right; n+=want.length;
      worst=Math.min(worst,right/want.length);
    }
    return {correct,n,rate:correct/n,worst};
  }
  let state=0x6ee71;
  function shuffle(){
    const idx=seq(16);
    for(let j=15;j>0;j--){
      state=(Math.imul(1664525,state)+1013904223)>>>0;
      const i=state%(j+1);
      [idx[i],idx[j]]=[idx[j],idx[i]];
    }
    return idx;
  }
  const tests={};
  const want=starts.map(i=>labels[i]);
  for(const b of [1,2,4,8,12,15,16]){
    const collection=[];
    for(const h of [1,2])for(let t=0;t<(b===15||b===1?16:24);t++){
      const ids=b===15?seq(16).filter(i=>i!==t):b===1?[t]:shuffle().slice(0,b);
      collection.push({batch:ids.map(i=>prompts[h][i]),want:ids.map(i=>want[i])});
    }
    tests["subset"+b]=stress(collection,"zFiltered");
  }
  const mixed=seq(32).map(t=>{const ids=shuffle();return {batch:ids.map((i,j)=>prompts[1+(j%2)][i]),want:ids.map(i=>want[i])}});
  tests.mixed=stress(mixed,"zFiltered");
  const combined=[1,2].map(i=>({batch:prompts[i].concat(guards),want}));
  tests.plusProtection=stress(combined,"z");
  tests.plusProtectionFiltered=stress(combined,"zFiltered");
  const replicated=[1,2].map(i=>({batch:prompts[i].concat(Array(16).fill(prompts[i][0])),want}));
  tests.repeated=stress(replicated,"zFiltered");
  const bypassed=[a.h.slice(61).map(make),guards].map(z=>z.filter(r=>!r.pass).length);
  return {part,bypassed,complete,tests};
}
const baseline=(a,g,meta)=>[-1,0,1].map(i=>experiment(a,g,meta,i));
function readNeg(bytes){
 const {unzip,sha256}=require("./arrays.cjs");
 if(sha256(bytes)!=="5032614c6d014544ce6ea047c08d937552d15a973fc6a14b8376a5b110003533")throw Error("negative source");
 const files=unzip(bytes);
 return ["target","guard"].flatMap((k,i)=>{
  const b=files[k+".npy"],d=new DataView(b.buffer,b.byteOffset,b.byteLength),n=i?16:24;
  const h=String.fromCharCode(...b.slice(0,128));
  if(!h.includes("'<f4'")||!h.includes("("+n+", 512)")||!h.includes("'fortran_order': False")||b.length!==128+2048*n)throw Error("shape");
  return seq(n).map(r=>seq(512).map(c=>d.getFloat32(128+r*2048+c*4,true)));
 });
}
function clustered(a,g,meta,negative,part){
 const take=h=>part<0?h:h.slice(256*part,256*part+256),X=a.h.map(take);
 let id=0;
 const tasks=meta.targets.map(t=>t.map(()=>id++)),start=tasks.map(t=>t[0]);
 const proto=start.map(i=>X[i]),normalized=norm(proto,true);
 const radius2=4*Math.max(...proto.flatMap(x=>proto.map(y=>distance(x,y))));
 function prep(h){let x=take(h),i=nearest(X,x);return {x,raw:i<61?a.Y[i]:-1};}
 const sets=[0,61,122].map(k=>start.map(i=>prep(g.h[k+i])));
 const all=sets.slice(1).flat();
 const distract=negative.map(prep),guards=g.h.slice(183).map(prep);
 const expectation=start.map(i=>a.Y[i]);
 const expected=expectation.concat(expectation);
 const hit=(r,truth)=>truth.filter((t,i)=>t===r[i]).length;
 const extra=guards.concat(distract);
 function choose(x,ref){
   const n=ref.length;
   if(n<2)return -1;
   const centered=x.map((v,j)=>{
     const m=ref.reduce((s,y)=>s+y[j],0)/n;
     const sd=Math.sqrt(ref.reduce((s,y)=>s+(y[j]-m)**2,0)/n);
     return (v-m)/(sd||1);
   });
   return expectation[nearest(normalized,centered)];
 }
 const sep2=Math.min(...proto.flatMap(x=>proto.filter(y=>y!==x).map(y=>distance(x,y))))/64;
 function predict(batch,calib=batch,exclude=false,robust=true){
   return batch.map(q=>{
     if(q.raw<0)return -1;
     const near=calib.filter(r=>r.raw>=0&&(!exclude||q!==r)&&distance(r.x,q.x)<=radius2).map(r=>r.x);
     if(!robust)return choose(q.x,near);
     const distinct=[];
     near.sort((a,b)=>{for(let i=0;i<a.length;i++)if(a[i]!==b[i])return a[i]-b[i];return 0});
     for(const v of near)if(distinct.every(u=>distance(u,v)>sep2))distinct.push(v);
     return distinct.length>=4?choose(q.x,distinct):-1;
   });
 }
 const mix=all.concat(extra);
 const use=predict(mix),loo=predict(mix,mix,true);
 const one=predict(all,[]),zeroShot=hit(all.map(r=>r.raw),expected);
 const sample=seq(16).map(i=>sets[1+i%2][i]);
 const fits=seq(16).map(offset=>{
   const batch=seq(16).map(j=>sets[1+((offset+j)%16<8?1:0)][j]);
   return hit(predict(batch.concat(extra)),expectation);
 });
 const transfer=seq(16).map(offset=>{
   const query=sets.slice(1).flatMap(t=>t.filter((_,j)=>(j+offset)%16<8));
   const other=sets.slice(1).flatMap(t=>t.filter(r=>!query.includes(r)));
   const want=expected.filter((_,j)=>(j+offset)%16<8);
   return hit(predict(query,other),want);
 });
 const later=tasks.map(t=>t.slice(1)).flat();
 const laterCorrect=[61,122].map(k=>later.filter(i=>prep(g.h[i+k]).raw===g.Y[i+k]).length);
 const firstError=expected.map((y,i)=>y===use[i]?null:i).filter(i=>i!==null);
 const copies=distract.flatMap(r=>[r,r]);
 const firstDuplicateFalse=predict(copies,copies,false,false).filter(x=>x>=0).length;
 const duplicateFalse=predict(copies).filter(x=>x>=0).length;
 const perturbed=distract.flatMap(r=>seq(8).map(k=>({x:r.x.map((v,i)=>v+.001*Math.sin(10*i+k)),raw:r.raw})));
 const similarFalse=predict(perturbed).filter(x=>x>=0).length;
 return {part,radius:Math.sqrt(radius2),zeroShot,positive:hit(use,expected),loo:hit(loo,expected),inductiveWithoutCalibration:hit(one,expected),
      firstError,laterCorrect,falseGuard:use.slice(32,56).filter(x=>x>=0).length,
      falseOther:use.slice(56).filter(x=>x>=0).length,falseOtherNoFilter:distract.filter(r=>r.raw>=0).length,
      firstDuplicateFalse,duplicateFalseOf80:duplicateFalse,similarFalseOf320:similarFalse,minimumSeparation:Math.sqrt(sep2),alternatingMixed:hit(predict(sample),expectation),fits,transfer};
}
function run(a,g,f,b){
 const negatives=readNeg(b);
 return {control:baseline(a,g,f),posthoc:[-1,0,1].map(i=>clustered(a,g,f,negatives,i))};
}
module.exports=run;
if(require.main===module){
 const fs=require("fs"),base=process.argv[2]+"/",p=["data/","generalization/data/"].map(k=>base+k);
 const [q,a,g,f]=require("./cached.cjs").inputs(...p.map(d=>Uint8Array.from(fs.readFileSync(d+"cache.npz"))),...p.map(d=>fs.readFileSync(d+"acquisition.json","utf8")));
 console.log(JSON.stringify(run(a,g,f,Uint8Array.from(fs.readFileSync(process.argv[3]))),null,2));
}

module.exports.readNeg=readNeg;
