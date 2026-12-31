'use strict';
const a=require('node:assert/strict'),data=require('./budget_counts.json'),pass=require('./budget_eval.cjs');
const r=pass(data);
a.deepEqual(r,require('./budget_result.json'));
a.equal(r.passed,false);
a.deepEqual(Object.keys(data).sort(),['airline','fastfood','finance','insurance','media']);
const summary={};
for(const mode of ['local','global','zero']){
    let total=0,changed=0,seventh=0,seventhChanged=0,fresh=0,pass=0,eligible=0;
    for(const [k,d] of Object.entries(r.domains)){
        const z=d[mode].history;
        a.equal(z.length,7);
        for(const [i,t] of z.entries()){
            const p=t.panels.full;
            a.equal(p.actual[0].n,t.authorized+t.overflow);
            a(t.changed<=t.authorized);
            total+=p.actual[0].n;changed+=t.changed;eligible+=t.authorized;
            pass+=Number(t.pass);
            if(i===6){
                seventh+=p.actual[0].n;seventhChanged+=t.changed;
                fresh+=t.panels.distinct.actual?.[0]?.n||0;
                a.equal(t.end,5632);
            }
            for(const y of Object.values(t.panels)){
                if(y.events===0){a.equal(k,'fastfood');a.equal(i,6);a.equal(t.duplicates,512);continue}
                a.deepEqual(y.actual.map(s=>s.miss),y.baseline.map(s=>s.miss));
            }
        }
        if(mode==='local')for(let h=0;h<2;h++){
            const p=z[6].report[h],base=z[6].frozen[h];
            for(const m of ['nll','brier','ece'])a(p[m]<base[m]);
        }
    }
    summary[mode]={total,eligible,changed,seventh,seventhChanged,fresh,pass};
}
console.log(JSON.stringify(summary));
