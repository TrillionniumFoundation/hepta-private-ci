'use strict';
const fs=require('node:fs'),K=require('./knowledge_bank.cjs'),T=require('./knowledge_typed.cjs');
const read=f=>fs.readFileSync(__dirname+'/'+f,'utf8');
const env=T.extend(K,read('knowledge_facts.txt'),read('knowledge_typed.txt'));
const assert=require('node:assert/strict');
const x=new Int8Array(fs.readFileSync(process.argv[2]));
assert.deepEqual(x,env.out);
const graph=env.reader(x);
const ids=[...graph.members('US'),...graph.members('CA')];
assert.equal(ids.length,63);
const node=(i,type)=>{if(i){assert.equal(env.fresh[i].kind,type);return env.fresh[i].aliases}return []};
const records=ids.map(i=>{
    const v=K.decode(x,i,2),c=K.decode(x,i,0);
    assert(!v||node(v,'area').length);
    return {id:i,successor:v,target:c,area:node(i,'area'),seat:node(c,'seat')};
});
console.log(JSON.stringify(records));
