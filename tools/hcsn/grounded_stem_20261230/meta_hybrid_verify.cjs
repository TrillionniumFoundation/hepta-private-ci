'use strict';
const a=require('node:assert/strict');
const c=require('./meta_carrier.json'),s=require('./meta_scope.json');
const d=require('./meta_hybrid.json'),r=require('./meta_ready.json');
a.equal(d.parent,require('./meta_rebuild.json').final);
a.equal(d.count,1017*1017);
a.equal(d.forecasts,512);a.equal(d.act.count,129);
a.equal(d.cold_f32_drift+d.old_integer_drift,0);
a.equal(d.draft.events,70);
a.equal(d.ablated.wrong,31);
a.equal(d.unprepared.wrong,0);
for(const [k,n] of Object.entries({pairs:32,cards:138,transitions:2016,stream:1176})){
    const t=d.trials[k];a.equal(t.total,n);a.equal(t.wrong+t.aliases,0);a(t.min>.01);
}
a.equal(r.parent,d.pin);
a.equal(s.parent,r.valid);
a.equal(r.tests.triples.rows,32768);a.equal(r.tests.triples.frames,98304);
for(const g of Object.values(r.tests)){
    a.equal(g.wrong+g.skipped+g.initial_false,0);a.equal(g.unmasked_false,g.rows);
    a(g.first_valid_max<0&&g.later_valid_min>0&&g.signed_min>.01);
}
a.equal(c.precision.f4.baseline,0);
a(c.precision.f8.change>0);a.equal(c.layers.length,3);
a(c.protection.max_change<c.protection.min_spacing/4);
a(c.layers.every(z=>z.n===1146&&z.margin>.24&&z.largest<1e-17));
a(c.wide.gate>.99);
a.equal(s.original.wrong,0);a.equal(s.unscoped.wrong,5);
a.equal(s.protected,999711);a.equal(s.edits,34578);
a.equal(s.rejected,10);a.equal(s.changed,33376);
a(s.restored&&s.f32_delta===0&&r.retracted);
console.log(JSON.stringify({valid:r.valid,triples:r.tests.triples.rows,protected:s.protected,failedWide:s.unscoped.wrong}));
