'use strict';
// Generate no files. The input is the 403,296,368-byte neutral mother.
const fs=require('node:fs'),assert=require('node:assert/strict');
const v=require('./meta_rebuild.cjs'),m=require('./meta_physical.json');
const parent=fs.readFileSync(0);
const x=structuredClone(m);
const controls=[
  a=>{delete a.rounds[0].trials.meta.hash},
  a=>{a.rounds[0].final=a.rounds[1].start=a.mother},
  a=>{a.rounds[0].results.jpja.q[9][1]++},
  a=>{a.rounds[0].results.jpja.votes[0][0]++},
  a=>{a.rounds[0].results.airline.choice[0]=3},
  a=>{a.rounds[0].trials.half.hash=a.rounds[0].trials.hold.hash},
  a=>{a.rounds[0].fields=a.inputs},
  a=>{a.rounds[0].writes++}
];
for(const f of controls){
  const k=structuredClone(x);
  f(k);assert.notDeepEqual(x,k);
  assert.throws(()=>v(Buffer.from(parent),k),{name:'AssertionError'});
}
assert.deepEqual(v(parent,x),require('./meta_rebuild.json'));
console.log(JSON.stringify({rejected:controls.length,clean:true}));
