"use strict";
const a=require("node:assert/strict"),c=require("node:crypto");
const r=require("./timed_cell.json"),s=require("./theta_age_hia.json");
a.equal(r.source,require("./star_isolated.json").manifest.pin);
a.equal(r.output,"3d27fff5a036e58ecdd8817b25c5a637d6c813a1bf1448c8fdc223683d15f57c");
a.equal(r.hia.sha256,s.log.sha256);
a.equal(r.hia.passed,r.queries+6);
a.equal(r.protected,1017*1024);
a.equal(r.removed_readout_blocked,true);
a.deepEqual([r.act.n,r.act.changed,r.act.refused,r.act.wrong],[129,0,0,0]);
a.ok(r.gate.peak < -35.9 && r.gate.low > -88 && r.timer.error<.25);
a.equal(r.gate.checked,2281);
for(const [name,n] of Object.entries({old:1017,old_null:1031,front:72,front_null:33})){
    const p=r.panes[name];
    a.deepEqual([p.rows,p.failed_rows,p.wrong],[n,0,0]);
    a.ok(p.max_error<.25);
}
a.deepEqual(r.short,[[94,1],[89,0]]);
a.equal(r.stream.items,131);
const b=Buffer.alloc(64);
s.W.flat().forEach((x,i)=>b.writeFloatLE(x,i*4));
a.equal(c.createHash("sha256").update(b).digest("hex"),r.timer.weights);
a.equal(s.weights,r.timer.weights);
let queries=0,min=Infinity;
for(const sign of [-1,0,1])for(let age=0;age<(sign?64:1);age++)for(let ttl=0;ttl<64;ttl++){
    const x=[sign*(94-age),ttl,+(ttl===0),1];
    const scores=s.W.map(w=>w.reduce((y,v,i)=>y+v*x[i],0));
    const top=Math.max(...scores);
    a.equal([-1,1,0,9][scores.indexOf(top)],!ttl||age<ttl?sign:0);
    min=Math.min(min,top-scores.sort((x,y)=>y-x)[1]);queries++;
}
a.equal(min,1/256);
a.equal(queries,r.queries);
console.log(JSON.stringify({queries,min,pass:r.hia.passed,protected:r.protected}));
