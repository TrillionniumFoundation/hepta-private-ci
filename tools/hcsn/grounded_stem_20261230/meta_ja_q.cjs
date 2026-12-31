'use strict';
const {run,L,propose}=require('./meta_choice.cjs'),assert=require('node:assert/strict');
const counts=require('./meta_ja_counts.json');
const result=require('./meta_ja_check.cjs')(counts);
const by={};
for(const [mode,v] of Object.entries(counts.modes)){
    const [base,f,a,b,c,tail,dev,test]=v;
    const r=run(base.full,f.full,[a,b,c]);
    const feedback=L.merge(c.full,tail.full,2);
    for(const k of ['meta','carry','hold','half','reset']){
        let state=base.full;
        for(let j=0;j<3;j++)state=propose(state,v[j+1].full,r.rounds[j].prior,k).next;
        const input=propose(state,feedback,r.rounds[2].after,k);
        assert.deepEqual(L.measure(input.q,dev.full),result.scored[mode].result.dev.full[k]);
        assert.deepEqual(L.measure(input.q,test.full),result.scored[mode].result.test.full[k]);
        by[mode+'_'+k]=input.q;
    }
}
module.exports=by;
if(require.main===module)console.log(JSON.stringify(by));
