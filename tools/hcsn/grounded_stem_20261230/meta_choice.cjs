'use strict';
// All scores and inputs for the next action must come from CLOSED windows.
const assert=require('node:assert/strict');
const L=require('./progress_update.cjs')(require('./lifetime_model.cjs')(),require('./lifetime_results.json').patch);
const Q=4294967296n;
const names=['carry','hold','half','reset'];
const init=()=>Array.from({length:8},()=>[0,0,0,0]);
function check(w){
    assert(w.length===8&&w.every(r=>r.length===4&&r.every(x=>Number.isInteger(x)&&Math.abs(x)<=24)));
    return w;
}
function pack(w){return check(w).flatMap(v=>v.map(x=>[(x+24)%7,Math.floor((x+24)/7)]))}
function unpack(d){
    assert.equal(d.length,32);
    const v=d.map(([a,b])=>{assert([a,b].every(x=>Number.isInteger(x)&&x>=0&&x<=6));return a+7*b-24});
    return check(Array.from({length:8},(_,c)=>v.slice(c*4,c*4+4)));
}
// Bit-exact numerator of the two Brier losses in one context.
// The common denominator is n*2^64, so comparing numerators is sufficient.
function losses(q,v,c){
    const cost=[0n,0n];
    let n=0;
    for(let i=4*c;i<4*c+4;i++){
        n+=v[i][0];
        for(let h=0;h<2;h++){
            const t=BigInt(v[i][0]),x=BigInt(v[i][h+1]),p=BigInt(q[i][h]);
            cost[h]+=x*(Q-p)**2n+(t-x)*p**2n;
        }
    }
    return {n,cost};
}
function actions(s,f){
    L.verify(s);L.verify(f);
    return [L.merge(s,f,2),s,L.merge(s,f,1),L.merge(s,f,0)];
}
function propose(s,f,w,rule='meta'){
    const a=actions(s,f);
    const pick=check(w).map(v=>rule==='meta'?v.indexOf(Math.max(...v)):names.indexOf(rule));
    assert(pick.every(x=>x>=0&&x<=3));
    const next=L.verify(s.map((r,i)=>a[pick[i>>2]][i]));
    const q=L.table(next),prev=L.vector(s);
    return {next,pick,q,delta:L.vector(next).filter((v,i)=>v!==prev[i]).length};
}
function teach(s,f,w,v){
    const tables=actions(s,f).map(L.table);
    const values=check(w).map((row,c)=>{
        const scores=tables.map(t=>losses(t,v,c));
        if(scores[0].n<16)return [0,0,0,0];
        const win=(u,k)=>u.cost.every((t,h)=>t<k.cost[h]);
        return scores.map(a=>scores.reduce((d,b)=>d+Number(win(a,b))-Number(win(b,a)),0));
    });
    const after=check(w.map((row,c)=>row.map((x,j)=>(Math.trunc(3*x/4)||0)+2*values[c][j])));
    assert.deepEqual(unpack(pack(after)),after);
    return {votes:values,after};
}
function compare(a,b){
    return a.every((v,i)=>v.brier<b[i].brier&&v.nll<b[i].nll&&v.ece<=b[i].ece);
}
function run(initial,first,windows){
    let f=first,w=init();
    const arms=['meta',...names],state=Object.fromEntries(arms.map(k=>[k,initial]));
    const rounds=[],counts=Object.fromEntries(arms.map(k=>[k,{edits:0,n:0,loss:[0,0],brier:[0,0],miss:[0,0]}]));
    let totalMeta=0,passed=0,switched=0;
    for(const window of windows){
        const before=state.meta;
        const proposed=Object.fromEntries(arms.map(k=>[k,propose(state[k],f,w,k)]));
        const all=L.verify(window.full),novel=L.verify(window.distinct);
        const score={},unique={};
        for(const k of arms){
            const a=proposed[k],agg=counts[k];
            score[k]=L.measure(a.q,all);unique[k]=L.measure(a.q,novel);
            state[k]=a.next;
            agg.edits+=a.delta;agg.n+=score[k][0].n;
            score[k].forEach((v,i)=>{agg.loss[i]+=v.n*v.nll;agg.brier[i]+=v.n*v.brier;agg.miss[i]+=v.miss});
        }
        const {votes,after}=teach(before,f,w,all),oldBits=pack(w).flat();
        const delta=pack(after).flat().filter((x,i)=>x!==oldBits[i]).length;
        totalMeta+=delta;
        const pass=[score,unique].every(set=>['hold','carry'].every(k=>compare(set.meta,set[k])));
        passed+=Number(pass);
        switched+=proposed.meta.pick.filter(x=>x!==0).length;
        rounds.push({prior:w,action:proposed.meta.pick,after,votes,metaWrites:delta,
            mainWrites:proposed.meta.delta,q:proposed.meta.q,score,unique,pass});
        f=all;w=after;
    }
    return {rounds,counts,totalMeta,switched,passed};
}
module.exports={L,init,check,pack,unpack,losses,propose,teach,run};
if(require.main===module){
    const input=require('./progress_select_counts.json'),prefix=require('./dogo_scores.json').domains,
          older=require('./progress_first.json');
    const all={};
    for(const k of Object.keys(input).sort()){
        const d=input[k],v=older[k].outcomes.map(o=>({full:o.actual,distinct:o.unique}));
        all[k]=run(d.initial,prefix[k].by,v.concat(d.windows.map(z=>({full:z.full,distinct:z.distinct}))));
    }
    console.log(JSON.stringify(all));
}
