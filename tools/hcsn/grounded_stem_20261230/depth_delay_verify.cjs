'use strict';
const a=require('node:assert/strict'),delay=require('./depth_delay.json'),b=require('./depth_buffer.json');
for(const x of Object.values(delay)){
    for(const [k,n] of [['all12',45276],['stream',43008],['records',644]]){
        const v=x[k];
        a.equal(v.known,n);a.equal(v.wrong+v.cold_errors,0);
        a(v.max_initial<x.threshold&&x.threshold<v.min_aligned);
    }
    a.equal(x.exact_records,23);a.equal(x.twins_changed,28);a.equal(x.reset_refusal,56);
    a.equal(x.ablated.wrong,28);a(x.restored);
}
a.equal(b.gain,320);a.match(b.ablated_gain340,/overflow/);
a.deepEqual(b.positive,[29,29]);a.deepEqual(b.negative,[34,34]);a.equal(b.unique,29);
a.equal(b.knockouts.length,24);
for(const k of b.knockouts)a.deepEqual(k,{refused:29,same:0,unique:1});
for(const v of [b.qa,b.probes,b.stress]){
    a.equal(v.lag_hit,v.informative);a.equal(v.present_hit,0);
    a.equal(v.wrong,0);a.equal(v.cold,v.cold_refused);
    a(v.initial<.002&&v.lag_min>.025);
    a.equal(v.layers.length,23);
    for(const x of v.layers)a(x.wrong===0&&x.invalid===0&&x.max<.02);
}
a.equal(b.stress.distinct,1017);a.equal(b.stress.lag_hit,3051);a(b.undone);
console.log(JSON.stringify({ordinary:b.qa.lag_hit,twins:b.unique,stress:b.stress.lag_hit}));
