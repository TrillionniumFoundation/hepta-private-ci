'use strict';
const a=require('node:assert/strict'),B=require('./budget_gate.cjs');
const {Q,S}=B,{L,run,propose}=require('./meta_choice.cjs');
function stat(){
    return [0,1].map(()=>({n:0,nll:0,brier:0,miss:0,bins:Array(10).fill(0)}));
}
function add(st,p,row){
    for(let h=0;h<2;h++){
        let v=st[h],n=row[0],y=row[1+h],q=Number(p[h])/Number(Q);
        a(q>0&&q<1&&y>=0&&n>=y);
        v.n+=n;
        v.nll-=y*Math.log(q)+(n-y)*Math.log1p(-q);
        v.brier+=y*(1-q)**2+(n-y)*q**2;
        v.miss+=q>=.5?n-y:y;
        v.bins[Math.floor(10*q)]+=q*n-y;
    }
}
const dec=x=>Number(x.toFixed(12));
function score(st){
    return st.map(v=>{
        const m=z=>dec(z/v.n);
        a(v.n>0);
        return {n:v.n,nll:m(v.nll),brier:m(v.brier),miss:v.miss,
           ece:m(v.bins.reduce((t,r)=>t+Math.abs(r),0))};
    });
}
function check(stat,base,limit){
    for(let h=0;h<2;h++){
        a.equal(stat[h].n,base[h].n);
        for(let [s,cap] of [['nll',limit*8],['brier',limit],['ece',limit]]){
            a((stat[h][s]-base[h][s])*base[h].n<=cap+1e-6,s);
        }
    }
}
function evaluate(domain,data,mode){
    const origin=require('./progress_select_counts.json')[domain];
    const prefix=require('./progress_first.json')[domain];
    a.equal(data.blob,require('./dogo_sources.json')[domain].blob);
    a.deepEqual(data.initial,origin.initial);
    a.deepEqual(data.feedback,require('./dogo_scores.json').domains[domain].by);
    const A=L.table(data.initial);
    const windows=data.windows;
    const train=windows.map(x=>({full:x.all,distinct:x.unique}));
    const active=run(data.initial,data.feedback,train.slice(0,6));
    let temp=data.initial,feed=data.feedback;
    for(const [j,r] of active.rounds.entries()){
        const y=propose(temp,feed,r.prior);
        a.deepEqual(y.q,r.q);
        temp=y.next;
        feed=train[j].full;
    }
    // The seventh action is chosen before scoring. The last distinct set may be empty.
    const seventh=propose(temp,feed,active.rounds[5].after).q;
    a.deepEqual(active.rounds.slice(0,6),require('./meta_choice_dev.json')[domain].rounds);
    const grouped=mode==='global';
    const limit=mode==='zero'?0:32;
    const L0=BigInt(grouped?limit:limit/32);
    const pair=v=>[v,v];
    const accounts=Array.from({length:grouped?1:32},()=>B.ledger({
        nll:pair(8n*L0*S),brier:pair(L0*Q*Q),ece:pair(L0*Q)}));
    let previous=data.feedback,cumulative=data.initial;
    const running=stat(),ref=stat();
    const history=[];
    for(const [j,z] of windows.entries()){
        a.equal(z.lo,2048+512*j);
        if(j<6)a.deepEqual(z.all,j<3?prefix.outcomes[j].actual:origin.windows[j-3].full);
        const R=j===6?seventh:active.rounds[j].q;
        const caps=previous.map(row=>j===0?Math.floor(row[0]/2):row[0]);
        a.deepEqual(caps,z.caps);
        cumulative=L.merge(cumulative,previous,2);
        const carry=L.table(cumulative);
        const batches=accounts.map((acc,i)=>grouped?acc.open(A,R,caps):acc.open([A[i]],[R[i]],[caps[i]]));
        const step=batches.map(b=>Number(b.k));
        let authorized=0,changed=0,overflow=0;
        const seen=stat(),novel=stat();
        const bills=[];
        for(let i=0;i<32;i++){
            const row=z.all[i],init=z.first[i],n=row[0],r=A[i];
            a.equal(init[0],Math.min(n,caps[i]));
            if(!n)continue;
            const x=batches[grouped?0:i].take(grouped?i:0,n);
            a.equal(x.n,BigInt(init[0]));
            authorized+=init[0];overflow+=Number(x.overflow);
            if(x.n)bills.push(()=>x.settle(init[1],init[2]));
            if(x.p.some((q,h)=>q!==BigInt(r[h])))changed+=init[0];
            if(!limit)a.deepEqual(x.p,r.map(BigInt));
            function emit(dest,total,eligible){
                add(dest,x.p,eligible);
                add(dest,r,total.map((n,j)=>n-eligible[j]));
            }
            emit(seen,row,init);emit(running,row,init);
            emit(novel,z.unique[i],z.first_unique[i]);
            add(ref,r,row);
        }
        batches.forEach(b=>b.close());
        bills.reverse().forEach(f=>f());
        const report=score(running),frozen=score(ref);
        check(report,frozen,limit);
        const panels={};
        for(const [token,g,t] of [['full',z.all,seen],['distinct',z.unique,novel]]){
            if(!t[0].n){
                a.equal(token,'distinct');a.equal(z.duplicates,z.hi-z.lo);
                panels[token]={events:0,pass:false,reason:'no distinct dialogues'};
                continue;
            }
            const actual=score(t),baseline=L.measure(A,g),full=L.measure(carry,g);
            const win=p=>actual.every((s,h)=>s.brier<p[h].brier&&s.nll<p[h].nll&&s.ece<=p[h].ece);
            panels[token]={actual,baseline,carry:full,raw:L.measure(R,g),pass:win(baseline)&&win(full)};
        }
        history.push({from:z.lo,end:z.hi,duplicates:z.duplicates,step,authorized,overflow,changed,
            report,frozen,panels,pass:panels.full.pass&&panels.distinct.pass});
        previous=z.all;
    }
    return {history,passed:history.length===7&&history[6].end===5632&&history[6].pass};
}
function all(d){
    const out={};
    for(const [k,v] of Object.entries(d))out[k]=Object.fromEntries(
        ['local','global','zero'].map(mode=>[mode,evaluate(k,v,mode)]));
    return {domains:out,passed:Object.keys(out).length===5&&Object.values(out).every(x=>x.local.passed)};
}
module.exports=all;
if(require.main===module)console.log(JSON.stringify(all(require('./budget_counts.json'))));
