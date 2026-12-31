'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs'),crypto=require('node:crypto');
const file=f=>fs.readFileSync(__dirname+'/'+f,'utf8');
const hash=x=>crypto.createHash('sha256').update(x).digest('hex');
const K=require('./knowledge_bank.cjs'),F=file('knowledge_facts.txt');
const p=require('./knowledge_physical.json'),q=require('./knowledge_first.json');
const A=K.compile(F).table;
assert.equal(hash(A),p.source);
assert.equal(p.source,p.read);
assert.equal(p.writes,A.reduce((n,x)=>n+Number(x!==0),0));
assert.equal(p.act.count,129);
assert.equal(p.old_values,1017*940);
assert.equal(p.old_drift+p.edit_drift+p.layout_drift,0);
assert(p.max_error<.25&&p.blank_error<.25&&p.two_hops.error.every(v=>v<.25));
const ids=[];
for(let i=1;i<=K.H;i++){
  const v=K.decode(A,i,1);
  if(v>=1&&v<=K.H)ids.push(v);
}
const hops=ids.map(i=>[2,3,4].map(j=>K.decode(A,i,j)));
assert.equal(p.two_hops.second,ids.length);
assert.equal(hash(JSON.stringify([ids,hops])),p.two_hops.digest);
if(process.argv[2]){
  const score=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
  assert.equal(score.readout,'provided_int8');
  assert.deepEqual(score.output,q.output);
}
console.log(JSON.stringify({observed:p.read,second:ids.length,rescore:!!process.argv[2],pass:q.output.pass}));
