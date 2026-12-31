'use strict';
const a=require('node:assert/strict'),{play,experts}=require('./star_score.cjs');
const data={};
for(const name of ['full','finished']){
    const d=require('./star_'+name+'.json');
    const rows=play(d,true);
    const scores=require('./star_'+name+'_results.json');
    a.deepEqual(rows.map(({pred,running,...r})=>r),scores);
    const z=rows.at(-1),e=experts(z.running),num=t=>t.map(p=>p.map(Number));
    data[name]={adaptive:z.pred,carry:num(e[3]),fixed24:num(e[0]),fixed8:num(e[1]),hold:num(experts(d.initial)[3])};
}
console.log(JSON.stringify(data));
