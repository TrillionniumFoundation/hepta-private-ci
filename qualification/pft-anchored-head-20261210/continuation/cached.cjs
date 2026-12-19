"use strict";
const {unzip,sha256,bytes64,encode64,utf8}=require("./arrays.cjs");
const Q=require("../exact_head.cjs");
"use strict";
const range=n=>Array.from({length:n},(_,i)=>i);
const check=(ok,m)=>{if(!ok)throw Error(m);};
const same=(x,y)=>JSON.stringify(x)===JSON.stringify(y);
const temp=new DataView(new ArrayBuffer(4));
function word(v){temp.setFloat32(0,v,true);return temp.getUint32(0,true);}
function value(v){temp.setUint32(0,v,true);return temp.getFloat32(0,true);}
function dot(a,b){let v=0;for(let i=0;i<a.length;i++)v+=a[i]*b[i];return v;}
function readCache(bytes,meta) {
  check(sha256(bytes)===meta.cache_sha256&&bytes.length===meta.cache_bytes,"cache binding");
  const files=unzip(bytes);
  function array(name,rows,cols,format) {
    const b=files[name+".npy"],v=new DataView(b.buffer,b.byteOffset,b.byteLength),start=10+v.getUint16(8,true);
    const head=String.fromCharCode(...b.slice(0,start)),fort=head.includes("'fortran_order': True");
    check(head.includes("'descr': '"+format+"'")&&head.includes("'shape': "+(cols?("("+rows+", "+cols+")"):rows===1?"()":"("+rows+",)")),"npy format "+name);
    const n=rows*(cols||1),stride=format==="<f4"?4:8;
    check(b.length===start+n*stride,"storage "+name);
    const vec=range(n).map(i=>format==="<f4"?v.getFloat32(start+4*i,true):Number(v.getBigInt64(start+8*i,true)));
    check(vec.every(Number.isFinite),"finite "+name);
    return cols?range(rows).map(i=>range(cols).map(j=>vec[fort?j*rows+i:i*cols+j])):vec;
  }
  const n=meta.source_rows,h=array("H",n+24,512,"<f4"),L=array("source_logits_used",n,46,"<f4");
  const out=array("source_outside_max",n,0,"<f4"), Y=array("labels_used_index",n,0,"<i8"),ids=array("used",46,0,"<i8");
  const guards=array("guard_logits_used",24,46,"<f4"), lab=array("source_labels",n,0,"<i8");
  check(array("vocab_size",1,0,"<i8")[0]===50304&&new Set(ids).size===46&&
        Y.every((a,i)=>ids[a]===lab[i])&&ids.every(x=>x>=0&&x<50304),"vocabulary");
  const mat=new Uint8Array(h.length*512*8),v=new DataView(mat.buffer);
  h.forEach((row,i)=>row.forEach((z,j)=>v.setFloat64((i*512+j)*8,z,true)));
  check(sha256(mat)===meta.H_float64_sha256,"hidden binding");
  const head=files["parent_head_sha.npy"];
  const sha=String.fromCharCode(...Array.from(head.slice(-256)).filter((_,i)=>i%4===0));
  check(sha===meta.parent_head_sha256,"head binding");
  return {n,h,L,out,Y,ids,guards,lab,sha};
}
function cholesky(G) {
  const n=G.length,L=range(n).map(()=>Array(n).fill(0));
  for(let i=0;i<n;i++)for(let j=0;j<=i;j++){
      let v=G[i][j];for(let k=0;k<j;k++)v-=L[i][k]*L[j][k];
      if(i===j){check(v>0,"nonpositive");L[i][j]=Math.sqrt(v);}
      else L[i][j]=v/L[j][j];
  }
  return rhs=>{
    const x=rhs.slice();
    for(let i=0;i<n;i++){for(let j=0;j<i;j++)x[i]-=x[j]*L[i][j];x[i]/=L[i][i];}
    for(let i=n-1;i>=0;i--){for(let j=i+1;j<n;j++)x[i]-=x[j]*L[j][i];x[i]/=L[i][i];}
    return x;
  };
}

function trainHead(a,Q,which=-1) {
  const n=85,m=46;
  const ints=r=>r.map(v=>Q.integerOfF32(word(v)));
  const byOwner=[0,1].map(i=>a.h.map(r=>r.slice(256*i,256*i+256)));
  const grams=byOwner.map((block,id)=>{
    if(which!==-1&&which!==id)return null;
    const X=block.map(ints);
    return X.map((row,i)=>X.slice(0,i+1).map(t=>row.reduce((s,x,k)=>s+x*t[k],0n)));
  });
  // Scores are in units of 2^-298. Owners sum before conversion to binary64.
  const maxOther=(r,i)=>Math.max(a.out[i],...r.filter((v,k)=>k!==a.Y[i]));
  const bumps=a.L.map((r,i)=>Math.max(0,2+maxOther(r,i)-r[a.Y[i]]));
  const rhs=range(m+1).map(j=>range(n).map(i=>i>=61?0:j===m?1:a.Y[i]===j?bumps[i]:0));
  const ownerModels=byOwner.map((block,owner)=>{
    if(which!==-1&&which!==owner)return rhs.map(()=>Array(256).fill(0));
    const G=range(n).map(i=>range(n).map(j=>{
      const u=Math.max(i,j),v=Math.min(i,j);
      return Number(grams[owner][u][v]+(which===-1?grams[1-owner][u][v]:0n))/2**298;
    }));
    const solve=cholesky(G);
    return rhs.map(r=>{
      let beta=solve(r);
      for(let s=0;s<2;s++) {
        const d=solve(r.map((x,i)=>x-dot(G[i],beta)));
        beta=beta.map((x,i)=>x+d[i]);
      }
      const w=range(256).map(j=>Math.fround(block.reduce((z,t,i)=>z+t[j]*beta[i],0)));
      check(w.every(Number.isFinite),"F32");
      return w;
    });
  });
  const integers=ownerModels.map(rows=>rows.map(ints));
  function effect(h) {
    const x=ints(h);
    const sums=integers.map((rows,i)=>rows.map(r=>r.reduce((s,n,k)=>s+n*x[k+i*256],0n)));
    return sums[0].map((x,j)=>x+sums[1][j]);
  }
  const measured=a.h.map(effect);
  const residual=Math.max(...measured.flatMap((v,i)=>v.slice(0,m).map((z,j)=>Math.abs(Number(z)/2**298-rhs[j][i]))));
  const gramBytes=grams.map(block=>{if(!block)return 0;const vals=block.flat();return Math.ceil((Math.max(...vals.map(x=>(x<0n?-x:x).toString(2).length))+1)/8)*vals.length;});
  const hashes=ownerModels.map(rows=>{
    const arr=new Uint8Array(rows.length*256*4),dv=new DataView(arr.buffer);
    rows.flat().forEach((x,j)=>dv.setFloat32(j*4,x,true));return sha256(arr);
  });
  const norm=(rows,start,end)=>Math.sqrt(sum2(rows.flatMap(r=>r.slice(start,end).flat()).map(x=>x*x)));
  const proof={gramStorageBytes:gramBytes,sharedGramBytes:which===-1?sum2(gramBytes):0,hashes,updateNorm:norm(ownerModels,0,m),routerNorm:norm(ownerModels,m,m+1),
      maxActionError:residual,minGate:Math.min(...measured.slice(0,61).map(v=>Number(v[m])/2**298)),
      maxGuardGate:Math.max(...measured.slice(61).map(v=>Number(v[m])/2**298))};
  return {effect,ownerModels,proof,bumps};
}
function sum2(xs){return xs.reduce((s,x)=>s+x,0);}

function pack(rows){
  check(rows.length===47&&rows.every(t=>t.length===256),"weight shape");
  const u=new Uint8Array(4*47*256),v=new DataView(u.buffer);
  rows.flat().forEach((x,j)=>v.setFloat32(4*j,x,true));
  return encode64(u);
}
function reopen(parts,manifest,Q){
  check(parts.length===2&&manifest.hashes.length===2,"missing shard");
  const mat=parts.map((encoded,o)=>{
    const b=bytes64(encoded);
    check(b.length===48128&&sha256(b)===manifest.hashes[o],"invalid shard");
    const v=new DataView(b.buffer,b.byteOffset,b.byteLength);
    return range(47).map(j=>range(256).map(k=>Q.integerOfF32(v.getUint32(4*(256*j+k),true))));
  });
  return h=>{
    check(h.length===512,"state width");
    const x=h.map(z=>Q.integerOfF32(word(z)));
    const action=Array(47).fill(0n);
    for(let o=0;o<2;o++)for(let j=0;j<47;j++){
      let s=0n;
      for(let k=0;k<256;k++)s+=mat[o][j][k]*x[o*256+k];
      action[j]+=s;
    }
    return action;
  };
}

function motifFit(prompts,targets,ids,bumps){
  const n=Math.min(...prompts.map(p=>p.length));
  let l=0,r=0;
  while(l<n&&prompts.every(p=>p[l]===prompts[0][l]))l++;
  while(r<n-l&&prompts.every(p=>p.at(-1-r)===prompts[0].at(-1-r)))r++;
  check(l>=2&&r>=2,"insufficient flanks");
  const cues=prompts.map(p=>p.slice(l-2,p.length-r+2));
  check(new Set(cues.map(c=>c.join())).size===cues.length,"duplicate keys");
  let a=0;
  const fields=targets.map(t=>t.map(y=>({index:ids.indexOf(y),boost:bumps[a++]})));
  function match(p){
    const hit=[];
    for(let i=0;i<cues.length;i++) {
      const f=cues[i];
      if(p.some((_,j)=>f.every((v,k)=>p[k+j]===v)))hit.push(i);
    }
    return hit.length===1?hit[0]:-1;
  }
  function read(p,t){return fields[match(p)]?.[t];}
  return {l,r,cues,fields,read,match};
}

function cacheTrial(Q,a,g,f,s,which=-1,external){
  check(a.sha===g.sha&&a.n===61&&g.n===183&&same(a.ids,g.ids)&&same(a.lab,f.targets.flat())&&same(f.targets,s.targets)
     &&same(g.lab,[...a.lab,...a.lab,...a.lab])
     &&same(a.h.slice(0,61),g.h.slice(0,61))&&same(a.L,g.L.slice(0,61))&&same(a.out,g.out.slice(0,61))
     &&same(f.training_and_held_prompts[0],s.training_prompts[0]),"common observations");
  const head=trainHead(a,Q,which);
  const parts=external||head.ownerModels.map(pack);
  const run=reopen(parts,head.proof,Q);
  let rejected=0;
  for(const bad of [parts.slice(0,1),parts.slice().reverse(),[parts[0].slice(3),parts[1]]]){
    try{reopen(bad,head.proof,Q)}catch(e){rejected++}
  }
  check(rejected===3,"cold negative");
  for(const h of a.h.concat(g.h)) {const runOnce=run(h);check(head.effect(h).every((x,i)=>x===runOnce[i]),"decoded results");}
  head.effect=run;
  const motif=motifFit(f.training_and_held_prompts[0],f.targets,a.ids,head.bumps);
  const modes=["base","linear","routed","keyFixed","keyAdaptive"];
  const reader=(z,fx,field,outside,kind)=>{
    let vals=z.slice();
    if(kind==="linear"||kind==="routed"&&fx[46]>=(1n<<297n)) {
      vals=z.map((v,i)=>fx[i]===0n?v:value(Q.nearestF32(Q.f32AtScale298(word(v))+fx[i])));
    } else if((kind==="keyFixed"||kind==="keyAdaptive")&&field) {
      let k=field.index;check(k>=0&&outside!==undefined,"unknown key on guard");
      if(kind==="keyFixed")vals[k]=Math.fround(vals[k]+field.boost);
      else {
        const high=Math.max(outside,...z.filter((_,j)=>j!==k));
        let t=Math.fround(high+1);
        if(t-high<1)t=value(word(t)+(t>=0?1:-1));
        vals[k]=Math.max(z[k],t);
      }
    }
    return vals;
  };
  const scored=[];
  for(let template=0;template<3;template++){
    let j=61*template;const tasks=[];
    for(let k=0;k<16;k++) {
      const p=s.training_prompts[template][k],rows=[];
      for(let step=0;step<s.targets[k].length;step++,j++){
        const y=g.Y[j],fx=head.effect(g.h[j]),field=motif.read(p,step);
        const items={};
        for(const kind of modes){
          const out=reader(g.L[j],fx,field,g.out[j],kind);
          const gap=out[y]-Math.max(g.out[j],...out.filter((_,i)=>i!==y));
          items[kind]=gap;
        }
        rows.push({gated:fx[46]>=(1n<<297n),score:Number(fx[46])/2**298,items});
      }
      tasks.push(rows);
    }
    const flat=tasks.flat(),metrics={};
    for(const m of modes) {
      const v=flat.map(q=>q.items[m]);
      metrics[m]={strictWins:v.filter(v=>v>0).length,marginOne:v.filter(v=>v>=1).length,minGap:Math.min(...v),
        ties:v.filter(v=>v===0).length,firstToken:tasks.filter(t=>t[0].items[m]>0).length,
        allEOS:tasks.filter(t=>t.every(q=>q.items[m]>0)).length,
        allEOSMarginOne:tasks.filter(t=>t.every(q=>q.items[m]>=1)).length};
    }
    scored.push({template,matched:s.training_prompts[template].filter((p,k)=>motif.match(p)===k).length,
       routed:flat.filter(x=>x.gated).length,metrics,byStep:tasks});
  }
  function auditGuards(c) {
    const scores=c.guards.map((_,i)=>head.effect(c.h[c.n+i]));
    const measures={};
    for(const m of modes) {
      let words=0,changed=0,max=0;
      for(let j=0;j<24;j++){
        const z=c.guards[j],values=reader(z,scores[j],motif.read(s.guard_prompts[j],0),undefined,m);
        const n=values.filter((v,i)=>word(v)!==word(z[i])).length;
        if(n)changed++;
        words+=n;max=Math.max(max,...values.map((v,i)=>Math.abs(v-z[i])));
      }
      measures[m]={changedContexts:changed,changedWords:words,max};
    }
    return {measures,maxGate:Math.max(...scores.map(f=>Number(f[46])/2**298))};
  }
  function drift(x,y){
    const d=x.map((a,j)=>a.map((z,i)=>Math.abs(z-y[j][i])));
    return {rows:d.filter(a=>a.some(z=>z!==0)).length,maximum:Math.max(...d.flat())};
  }
  const negative={ambiguous:motif.match([...motif.cues[0],...motif.cues[1]]),
    empty:motif.match([]),unseen:motif.match(motif.cues[0].map((z,j)=>j===2?50303:z)),
    bareMentions:motif.cues.filter(p=>motif.match(p)>=0).length};
  negative.withGuardInstruction=s.guard_prompts.slice(0,16).filter((p,i)=>motif.match(p.concat(motif.cues[i]))>=0).length;
  negative.typedOutputOnOtherTask=s.guard_prompts.slice(0,16).filter((p,i)=>typed("unrelated",p.concat(motif.cues[i]),0)).length;
  function typed(task,p,t){return task==="archiveLookup"?motif.read(p,t):undefined;}
  return {which,coldChecks:292*47,rejected,proof:head.proof,scored,guardOriginal:auditGuards(a),guardSecond:auditGuards(g),
    hiddenDrift:drift(a.h.slice(61),g.h.slice(183)),scoreDrift:drift(a.guards,g.guards),negative,
    flanks:[motif.l,motif.r],featureCount:motif.cues.length,modelCalls:0,physicalTransfers:0};
}

function inputs(c0,c1,json0,json1){
  check(sha256(utf8(json0))==="536075c47abfbcd30ad06e9848a3111f525d578838bad075c63c30cf6301ef90"&&
    sha256(utf8(json1))==="78af63cc022cfe5d5eda4877dac64ddb6b3179c94661ac9db8966e0619101d7b","acquisition");
  const f=JSON.parse(json0),s=JSON.parse(json1);
  return [Q,readCache(c0,f),readCache(c1,s),f,s];
}
module.exports={cacheTrial,inputs,trainHead,pack,reopen,word,value,cholesky,motifFit};
if(require.main===module){
  const fs=require("fs"),path=require("path"),base=process.argv[2];
  const files=["data/","generalization/data/"].map(k=>path.join(base,k));
  const data=inputs(...files.map(k=>Uint8Array.from(fs.readFileSync(k+"cache.npz"))),...files.map(k=>fs.readFileSync(k+"acquisition.json","utf8")));
  const parts=[0,1].map(k=>fs.readFileSync(path.join(__dirname,"owner"+k+".f32le.b64"),"utf8"));
  console.log(JSON.stringify([-1,0,1].map(t=>cacheTrial(...data,t,t<0?parts:undefined)),null,2));
}
