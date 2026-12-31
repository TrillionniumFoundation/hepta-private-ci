'use strict';
const {createHash}=require('node:crypto'), {readFileSync:read}=require('node:fs');
const assert=require('node:assert/strict');
const cards=JSON.parse(read(0,'utf8'));
const {desktop:a,androidLocal:b,androidRemote:c}=require('./district_hosts.json');
const sum=txt=>createHash('sha256').update(txt).digest('hex');
const digest=rows=>sum(rows.map(v=>v.join(',')+'\n').join(''));
const cmp=(x,y)=>Number(x>y)-Number(x<y);
const totals={};
for(const x of cards.rows)totals[x[2]]=(totals[x[2]]||0)+1;
const sorted=digest(cards.rows.slice().sort((a,b)=>cmp(a[2],b[2])||cmp(a[0],b[0])));
assert.deepEqual(a.reply,require('./district_pc.json'));
assert.deepEqual(b,c);
assert.deepEqual(cards.rejected,['Pretoria']);
assert.equal(cards.source,require('./joint_physical.json').full);
assert.equal(a.reply.body,digest(cards.rows));
assert.equal(a.reply.fields,4*cards.rows.length);
for(const r of [a,b,c]){
    assert.equal(r.exit,0);
    assert.equal(r.reply.rows,cards.rows.length);
    assert.equal(r.reply.source,cards.source);
    assert.equal(r.reply.removed,true);
    const txt=JSON.stringify(r.reply).replaceAll('":','": ').replaceAll(',',', ')+'\r\n';
    assert.equal(sum(txt),r.chunk);
}
for(const r of [b.reply,c.reply]){
    assert.deepEqual(r.observed,totals);
    assert.equal(r.app_launches,0);
    assert.equal(r.input_sha256,a.reply.body);
    assert.equal(r.sorted_sha256,sorted);
}
console.log(JSON.stringify({rows:cards.rows.length,sorted,totals,repeat:true}));
