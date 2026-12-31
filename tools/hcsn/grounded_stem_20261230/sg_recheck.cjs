'use strict';
const fs=require('node:fs'),eq=require('node:assert').strict;
const first=require('./sg_model.cjs'),next=require('./ss_model.cjs');
const {digest,sha}=require('./gsm_edit.cjs');
const seal=require('./sg_seal.json'),after=require('./ss_results.json');
const [selector,motor]=JSON.parse(fs.readFileSync(0,'utf8'));
const q=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
eq.equal(digest(q),seal.meta.input);
const y=q.map(x=>first.infer(x,selector,motor));
const z=q.map(x=>next.infer(x,selector,motor));
const orig=fs.readFileSync(process.argv[3],'utf8');
eq.equal(sha(orig),seal.prediction);
const reference=JSON.parse(orig).items;
const second=next.predict(q);
eq.equal(digest(second),after.prediction);
let changes=0;
for(let i=0;i<q.length;i++){
  eq.deepEqual(y[i],reference[i].out[0]);
  eq.deepEqual(z[i],second.items[i].out[0]);
  if(JSON.stringify(y[i])!==JSON.stringify(z[i])){
    eq.equal(y[i].reason,'size');
    changes++;
  }
}
console.log(JSON.stringify({n:q.length,changes,original:digest(y),revised:digest(z),
  steps:z.reduce((a,v)=>a+v.actions.length,0)}));
