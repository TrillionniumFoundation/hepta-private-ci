'use strict';
const assert=require('node:assert/strict');
const base=require('./depth_walk.json'),shift=require('./depth_bias.json');
const stream=require('./depth_stream.json'),trace=require('./depth_trace.json');
for(const [k,v] of Object.entries({base,shift})){
    assert.deepEqual(v.positive,[27,27]);
    assert.deepEqual(v.negative,[36,36]);
    assert.equal(v.nnz,876816);
    assert.equal(v.ablated.length,24);
    for(const a of v.ablated)assert.deepEqual(a,[0,63]);
    assert.equal(v.stress.unique,1017);
    for(const w of [v,v.stress]){
        assert.equal(w.layers.length,24);
        for(const [n,x,e] of w.layers)assert(n<=1017&&x===0&&e>=0&&e<.001);
    }
    assert.equal(v.factual,stream[k].fact.pin);
    assert.equal(v.stress.pin,stream[k].permuted.pin);
}
for(const k of ['balance','shift','base'])for(const t of ['fact','permuted']){
    const v=stream[k][t],x=trace[k][t];
    assert.equal(v.wrong,0);
    assert.equal(v.addresses,4068);
    assert.equal(v.distinct,1017);
    assert.equal(v.layers.length,24);
    assert(v.max<(k==='balance'?.01:.13));
    assert.equal(x.overflow,x.layers.reduce((a,b)=>a+b,0));
    assert.equal(x.overflow,k==='shift'?(t==='fact'?2195:7734):0);
    assert.equal(x.min,Math.min(...x.min_by_layer));
}
console.log(JSON.stringify({perPass:4068*24,overflow:trace.shift.fact.overflow+trace.shift.permuted.overflow,
    balancedMax:Math.max(...['fact','permuted'].map(k=>stream.balance[k].max))}));
