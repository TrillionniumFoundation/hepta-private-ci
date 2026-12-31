'use strict';
const a=require('node:assert/strict');
const d=require('./meta_ja_counts.json'),r=require('./meta_ja_results.json'),p=require('./meta_ja_pairs.json');
a.deepEqual(d.splits,[3646,300,300]);
a.equal(d.sha256,'283dea36f5abeea8f016fea2bd4df4dfba67a40f89c4600e47ed701c57ea2bc2');
a.deepEqual(require('./meta_ja_check.cjs')(d),r);
a.equal(r.passed,false);
for(const rows of Object.values(d.modes)){
    a.deepEqual(rows.map(x=>x.dialogs),[1024,1024,512,512,512,62,300,300]);
    a.deepEqual(rows.map(x=>x.full.reduce((t,y)=>t+y[0],0)),[7284,7149,3589,3468,3672,433,2123,2165]);
    for(const x of rows){a.equal(x.duplicates,0);a.deepEqual(x.distinct,x.full)}
}
for(const [k,v] of Object.entries(p)){
    a.equal(v.dialogs,300);a.equal(v.events,k==='dev'?2123:2165);
    a.equal(Object.keys(v.paired).length,6);
    function values(label){
        const [lang,name]=label.split('_');
        return r.scored[lang].result[k].full[name].flatMap(x=>[x.nll,x.brier,x.miss/x.n]);
    }
    for(const [pair,loss] of Object.entries(v.paired)){
        const [x,y]=pair.split('__').map(values);
        a.equal(loss.length,6);
        for(const [j,[m,s,lo,hi]] of loss.entries()){
            a(s>=0&&Math.abs(m-(x[j]-y[j]))<2e-12);
            a(Math.abs(lo-m+1.96*s)<2e-12&&Math.abs(hi-m-1.96*s)<2e-12);
        }
    }
}
console.log(JSON.stringify({train:25595,dev:p.dev.events,test:p.test.events,strict:r.passed}));
