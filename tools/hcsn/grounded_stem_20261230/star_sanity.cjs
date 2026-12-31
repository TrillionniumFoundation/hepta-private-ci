'use strict';
const a=require('node:assert/strict'),{play,collapse}=require('./star_score.cjs');
const prior=require('./budget_measured.json').windows,data=require('./budget_counts.json');
const split=t=>t.flatMap(r=>[r,[0,0,0]]);
let windows=0,checks=0;
for(const [name,d] of Object.entries(data)){
    const z={initial:split(d.initial),feedback:split(d.feedback),windows:d.windows.map(v=>({
        ...v,...Object.fromEntries(['all','unique','first','first_unique'].map(k=>[k,split(v[k])]))}))};
    a.deepEqual(collapse(z.initial),d.initial);
    const rows=play(z);
    for(const [i,u] of rows.entries()){
        windows++;
        for(const k of ['screen','priority','hold']){
            const ref=prior[name][i].modes[k==='hold'?'frozen':k];
            for(const [out,v] of [[u.main[k],ref.at],[u.unique[k],ref.clean]]){
                if(!v){a.equal(u.distinct,0);continue;}
                for(let h=0;h<2;h++)for(let j=0;j<4;j++){
                    a(Math.abs(out[h][j]-v[h][j])<2e-8);checks++;
                }
            }
            if(k!=='hold'){
                a.deepEqual(u.unspent[k].rows,ref.accepted);
                a.deepEqual(u.unspent[k].open,ref.opened);
                a.deepEqual(u.unspent[k].spent,ref.closed);
            }
        }
    }
    // Hiding the last outcomes must preserve all earlier values, the predictions, and the openings.
    const changed=structuredClone(z),b=changed.windows.at(-1);
    for(const k of ['all','unique','first','first_unique'])for(const x of b[k])x[1]=x[2]=0;
    const p=play(z,true),r=play(changed,true);
    a.deepEqual(p.slice(0,-1),r.slice(0,-1));a.deepEqual(p.at(-1).pred,r.at(-1).pred);
    for(const k of ['screen','priority'])a.deepEqual(p.at(-1).unspent[k].rows,r.at(-1).unspent[k].rows);
}
a.equal(windows,35);
console.log(JSON.stringify({windows,checks}));
