"use strict";
const {seq,minus,dot}=require("./geometry.cjs");
const {sha256,encode64,unzip}=require("./arrays.cjs");
const {reopen}=require("./cells.cjs");
const assert=(e,m)=>{if(!e)throw Error(m);};
function matrix(bytes,key,rows,sha){
 assert(sha256(bytes)===sha,"source");
 const z=unzip(bytes)[key+".npy"],d=new DataView(z.buffer,z.byteOffset,z.byteLength);
 const h=String.fromCharCode(...z.slice(0,128));
 assert(h.includes("'<f4'")&&h.includes("("+rows+", 512)")&&h.includes("'fortran_order': False")&&z.length===128+2048*rows,"shape");
 return seq(rows).map(r=>seq(512).map(c=>d.getFloat32(128+r*2048+c*4,true)));
}
function keys(x){
 const v=new Uint8Array(512*4),d=new DataView(v.buffer);assert(x.length===512,"width");
 x.forEach((a,i)=>{assert(Number.isFinite(a)&&Math.fround(a)===a,"binary32");d.setFloat32(i*4,a,true);});
 return sha256(v);
}
function make(head){
 const v=new Uint8Array(head.weights.length*8),d=new DataView(v.buffer);
 head.weights.forEach((x,i)=>d.setBigInt64(i*8,BigInt(x),false));
 const f=reopen([{actions:head.actions,cols:head.cols,sha:head.sha,scale:head.scale,payload:encode64(v)}]);
 return x=>{const z=f.logits(x),best=Math.max(...z);return z.filter(y=>y===best).length===1?head.labels[z.indexOf(best)]:-1;};
}
function test(X,a,g,f,other,params,fixtures){
 const gate=make(fixtures[0]),first=make(fixtures[1]);
 const diff=(x,y)=>{const r=minus(x,y);return dot(r,r);};
 let offset=0;const initial=f.targets.map(t=>{const r=offset;offset+=t.length;return r;});
 const train=initial.map(i=>a.h[i]);
 const radius2=4*Math.max(...train.flatMap(x=>train.map(y=>diff(x,y))));
 const base=[0,61,122].flatMap(z=>initial.map(i=>g.h[z+i])).concat(g.h.slice(183),other);
 assert(base.length===112,"base");
 const stats={input:X.length,old:0,duplicate:0,distinct:0};
 const known=new Set(a.h.concat(g.h,other).map(keys)),seen=new Set();
 const panel=X.filter(x=>{const k=keys(x);if(known.has(k)){stats.old++;return false;}if(seen.has(k)){stats.duplicate++;return false;}seen.add(k);return true;});
 stats.distinct=panel.length;
 const flags=base.concat(panel).map(x=>{
   const h=minus(x,params[0].mu),n=Math.sqrt(dot(h,h));
   const g=gate(h.map(t=>t/n))>0;
   const d=Math.sqrt(diff(x,params[1].mu));
   return {x,g,d,ok:g&&d<=params[0].s};
 });
 const keep=flags.slice(112),d=keep.filter(t=>t.g).map(t=>t.d);
 stats.threshold=params[0].s;stats.gate=d.length;stats.distance=keep.filter(t=>t.ok).length;
 stats.minAfterGate=d.length?Math.min(...d):null;
 for(const mix of [false,true]){
    const batch=mix?flags:keep,b=mix?112:0,idx=seq(batch.length).filter(i=>batch[i].ok);
    const result={positive:0,positiveWrong:0,legacy:0,external:0,externalRows:[],maxExternalPeers:0};
    for(const i of idx){
       const row=batch[i].x,neighbors=idx.filter(j=>i!==j&&diff(row,batch[j].x)<=radius2);
       if(i>=b)result.maxExternalPeers=Math.max(result.maxExternalPeers,neighbors.length);
       if(neighbors.length<2)continue;
       const group=[i,...neighbors];
       const y=first(row.map((v,k)=>(v-group.reduce((s,j)=>s+batch[j].x[k],0)/group.length)/16));
       if(y<0)continue;
       if(i>=b){result.external++;result.externalRows.push(i-b);}
       else if(i<48){result.positive++;if(y!==g.lab[61*Math.floor(i/16)+initial[i%16]])result.positiveWrong++;}
       else result.legacy++;
    }
    stats[mix?"mixed":"isolated"]=result;
 }
 return stats;
}
function run(a,g,f,other,bytes){
 const X=matrix(bytes,"held",64,"bfbd80c2c246cbe0b6cbed32c8d8717a48a2dc9d94659c94826cba12365b7bab");
 const heads=["gate","start"].map(k=>require("./hepta-parity/"+k+".json"));
 return test(X,a,g,f,other,require("./hepta-parity/preprocess.json"),heads);
}
module.exports={test,run,keys,matrix};
if(require.main===module){
 const fs=require("fs"),root=process.argv[2]+"/",p=["data/","generalization/data/"].map(k=>root+k);
 const [,a,g,f]=require("./cached.cjs").inputs(...p.map(d=>Uint8Array.from(fs.readFileSync(d+"cache.npz"))),...p.map(d=>fs.readFileSync(d+"acquisition.json","utf8")));
 const other=require("./hidden.cjs").readNeg(Uint8Array.from(fs.readFileSync(process.argv[3])));
 console.log(JSON.stringify(run(a,g,f,other,Uint8Array.from(fs.readFileSync(process.argv[4]))),null,2));
}
