"use strict";
// Replay from unmodified byte arrays. No retained model objects are required.
function replay(first,second,trainMeta,transferMeta,negative){
 const [,a,g,f]=require("./cached.cjs").inputs(first,second,trainMeta,transferMeta);
 const neg=require("./hidden.cjs").readNeg(negative);
 const fixture=["gate","start","next0","next1","start_alt"].map(k=>require("./hepta-parity/"+k+".json"));
 const results=require("./training_results.json"),voting=require("./voting.json");
 const checks=[];
 function check(x,y,name){
   if(JSON.stringify(x)!==JSON.stringify(y))throw Error(name);
   checks.push(name);
 }
 const fit=require("./cells.cjs").run(a,g,f,neg,true);
 const alt=require("./cells.cjs").run(a,g,f,neg,"both");
 check(fit.fixtures.concat(alt.fixtures[1]),fixture,"rebuilt all five fixtures");
 check(fit.stats,require("./cells.json").projection,"mixed batch");
 check(require("./training.cjs").run(a,f,fixture),results.gram,"gram");
 check(require("./ordered.cjs")(a,f,fixture),results.ordered,"ordered");
 check(require("./multi.cjs")(a,f,fixture),results.canonical,"all partitions");
 check(require("./margin.cjs")(fixture[1],g,f),voting.adaptive,"bound");
 check(require("./voting.cjs")(fixture[1],g,f),voting.triples,"voting");
 check(require("./stream.cjs")(fixture,require("./hepta-parity/preprocess.json"),g,f,neg),require("./stream.json").two,"causal");
 return checks;
}
module.exports=replay;
if(require.main===module){
 const fs=require("fs"),root=process.argv[2]+"/",p=["data/","generalization/data/"].map(k=>root+k);
 const load=file=>Uint8Array.from(fs.readFileSync(file));
 console.log(JSON.stringify(replay(...p.map(d=>load(d+"cache.npz")),...p.map(d=>fs.readFileSync(d+"acquisition.json","utf8")),load(process.argv[3])),null,2));
}
