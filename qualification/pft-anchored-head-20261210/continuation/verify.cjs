"use strict";
const fs=require("fs"),path=require("path");
const {sha256,utf8}=require("./arrays.cjs");
function validate(assets,load){
 const same=(a,b,m)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(m)};
 const insist=(condition,m)=>{if(!condition)throw Error(m)};
 const data=name=>JSON.parse(assets(name));
 const manifest=JSON.parse(assets("manifest.json"));
 for(const [key,record] of Object.entries(manifest.files)){
   const bytes=utf8(assets(key));
   insist(sha256(bytes)===record.sha256&&bytes.length===record.bytes,"file "+key);
   if(key.endsWith(".json"))data(key);
 }
 const b=data("boundary.json");same(load("./boundary.cjs")(),b,"boundary");
 insist(b.scalar.controls===1025&&b.scalar.distinctMidpoints===1025,"nonidentifiability");
 const q=data("training_results.json");
 const blocks=["gate","start","next0","next1","start_alt"].map(k=>data("hepta-parity/"+k+".json"));
 let checked=0;
 for(const [j,u] of blocks.entries()){
   const v=new Uint8Array(8*u.weights.length),view=new DataView(v.buffer);
   u.weights.forEach((x,i)=>view.setBigInt64(8*i,BigInt(x),false));
   insist(sha256(v)===u.sha&&q.ordered.matched[j],"Q24 fixture");
   insist(u.weights.length===(u.actions+2)*(u.cols+1)&&u.weights.slice(u.actions*u.cols).every(x=>x===0),"shape");
   for(const z of u.cases)for(let r=0;r<u.actions;r++){
     const a=z.features.reduce((s,x,i)=>s+BigInt(x)*BigInt(u.weights[r*u.cols+i]),0n);
     insist(Number(a/16777216n)===z.expected[r],"score");checked++;
   }
 }
 insist(checked===260&&q.ordered.words===33280&&q.ordered.changed===0,"weight count");
 insist(q.gram.results.reduce((s,x)=>s+x.changed,0)===1,"known rounding difference");
 for(const r of q.canonical)same(r.digests,q.canonical[0].digests,"partition");
 const j=data("stream.json"),split=data("split_results.json"),compressed=data("compression.json");
 same(split.early.result,j.two,"split decisions");same(split.exact.result,j.two,"raw");
 same(compressed.result,j.two,"compressed decisions");
 insist(split.exact.state.maxError===0&&split.early.state.rounded>0,"truncation");
 const rhs=data("cells.json").projection;
 insist(rhs.measurements.every(r=>r.fullWithEOS===16&&r.bound.slice(1).every(b=>b.positive)),"subset");
 const v=data("voting.json");
 insist(v.triples.reduce((s,x)=>s+x.jointOutsideLocalWinners,0)===1&&v.adaptive.every(t=>BigInt(t.min)>0n),"vote");
 const original=data("native_results.json"),paired=data("balanced.json");
 for(const z of paired){
   insist(z.equal&&z.meas===4100&&z.positive===12,"balance");
   if(!z.balanced&&!z.optimized){
     const before=original.results.find(x=>x.start===z.start&&x.h===3);
     insist(Math.abs(before.relativeField-z.relativeField)<1e-13,"original comparison");
   }
 }
 const tokens=data("token_results.json"),drop=data("erasure.json");
 insist(tokens.pass&&tokens.panels.hard.projectBetterBi===6&&drop.ok===84&&drop.tooFew===126&&drop.restoredCountsEqual,"statistics");
 return {source:manifest.source,files:Object.keys(manifest.files).length,fixtureScores:checked,
      rawSplitScores:split.exact.state.scores,subsets:drop.ok,reranFullModels:false};
}
module.exports=validate;
if(require.main===module){
 const read=name=>fs.readFileSync(path.join(__dirname,name),"utf8");
 console.log(JSON.stringify(validate(read,require),null,2));
}
