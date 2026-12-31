'use strict';
const K=require('./knowledge_bank.cjs'),T=require('./knowledge_typed.cjs'),
  fs=require('node:fs'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const read=x=>fs.readFileSync(__dirname+'/'+x,'utf8');
const prog=require('./joint_typed.json'),scores=require('./knowledge_typed_first.json');
const a=T.extend(K,read('knowledge_facts.txt'),read('knowledge_typed.txt'));
const v=new Int8Array(fs.readFileSync(process.argv[2]));
assert.equal(crypto.createHash('sha256').update(v).digest('hex'),prog.read);
assert.deepEqual(v,a.out);
const csv=fs.readFileSync(process.argv[3]);
const src=require('./knowledge_typed_source.json');
assert.equal(csv.length,src.bytes);
assert.equal(crypto.createHash('sha1').update('blob '+csv.length+'\0').update(csv).digest('hex'),src.git_blob);
const decoder=a.reader(v);
let n=0,fw=0,rev=0,eligible=0,unmasked=0,old=0;
for(const row of csv.toString('utf8').trim().split(/\r?\n/)){
  const [state,city,...tail]=row.split(',').map(t=>t.trim().replace(/^"|"$/g,''));
  if(K.words(state)==='state'&&K.words(city)==='capital')continue;
  assert.equal(tail.length,0);
  n++;
  fw+=+decoder.ask('Name the capital of the state of '+state+'?').map(K.words).includes(K.words(city));
  rev+=+decoder.ask(city+' is the capital of what state?').map(K.words).includes(K.words(state));
}
assert.deepEqual([n,fw,rev],[scores.n,scores.forward,scores.inverse]);
for(let i=1;i<=K.H;i++)for(let r=0;r<7;r++){
  const p=K.decode(a.table,i,r),q=K.decode(v,i,r);
  if(a.lex[i]?.type===K.DOMAIN[r]){
    assert.equal(p,q);
    eligible++;
  }
  if(p!==q)unmasked++;
  if(p)old++;
}
assert.equal(unmasked,315);
assert.equal(eligible,1192);
assert.equal(old,1182);
assert.equal(prog.opposite,require('./joint_select_summary.json').rollback.final);
assert.equal(prog.source,require('./joint_physical.json').full);
assert.deepEqual(prog.drift,{old:0,knowledge:0,progress:0});
assert.equal(prog.log.steps,2034*309);
console.log(JSON.stringify({n,fw,rev,eligible,old,unmasked,us:decoder.members('US').length,ca:decoder.members('CA').length}));
