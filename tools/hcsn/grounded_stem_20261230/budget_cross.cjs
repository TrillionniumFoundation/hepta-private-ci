'use strict';
// Exploratory diagnostic. The fixed seven-window analysis remains untouched.
const a=require('node:assert/strict'),G=require('./budget_gate.cjs');
const {L,run,propose}=require('./meta_choice.cjs');
const source=require('./budget_counts.json'),frozen=require('./budget_result.json');
const {S,Q}=G;
function proposals(d){
  const history=d.windows.slice(0,6).map(v=>({full:v.all,distinct:v.unique}));
  const z=run(d.initial,d.feedback,history);
  let old=d.initial,f=d.feedback;
  for(const [j,r] of z.rounds.entries()){
    old=propose(old,f,r.prior).next;f=history[j].full;
  }
  return z.rounds.map(r=>r.q).concat([propose(old,f,z.rounds.at(-1).after).q]);
}
const abs=v=>v>=0n?v:-v;
function measure(p,groups){
  return [0,1].map(h=>{
    let n=0n,loss=0,cost=0n,wrong=0n;
    const bins=Array(10).fill(0n);
    for(const [j,x] of groups.entries()){
      const [total,yes]=[BigInt(x[0]),BigInt(x[h+1])];
      const q=BigInt(p[j][h]),u=Number(q)/Number(Q);
      n+=total;
      loss-=Number(yes)*Math.log(u)+Number(total-yes)*Math.log1p(-u);
      cost+=yes*(Q-q)**2n+(total-yes)*q*q;
      bins[Number(10n*q/Q)]+=total*q-yes*Q;
      wrong+=q*2n>=Q?total-yes:yes;
    }
    const add=bins.reduce((t,v)=>t+abs(v),0n);
    return {n:Number(n),nll:loss,brier:Number(cost)/Number(Q*Q),ece:Number(add)/Number(Q),miss:Number(wrong)};
  });
}
function audit(name,mode){
  const d=source[name],all=proposals(d),A=L.table(d.initial);
  const same=mode==='same',pool=mode==='pooled',B=pool?32n:1n,pair=x=>[x,x];
  const ac=Array.from({length:pool?1:32},()=>G.ledger({nll:pair(B*8n*S),brier:pair(B*Q*Q),...(same?{ece:pair(B*Q)}:{})}));
  const qs=[],base=[],seen=[];
  let changes=0;
  const record=[];
  for(const [j,t] of d.windows.entries()){
    const caps=(j?d.windows[j-1].all:d.feedback).map(x=>j?x[0]:x[0]>>1);
    const R=all[j];
    const b=ac.map((c,i)=>pool?c.open(A,R,caps):c.open([A[i]],[R[i]],[caps[i]]));
    let swaps=[0,0],correct=[0,0],binChanges=[0,0],on=0;
    let bills=[];
    for(const [i,v] of t.all.entries()){
        if(!v[0])continue;
        const z=b[pool?0:i].take(pool?i:0,v[0]);
        const n=Number(z.n),first=t.first[i],old=A[i],off=v.map((u,k)=>u-first[k]);
        a.equal(n,first[0]);a.equal(off[0],Number(z.overflow));
        if(n)bills.push(()=>z.settle(first[1],first[2]));
        for(let h=0;h<2;h++){
            const q=z.p[h],o=BigInt(old[h]);
            if(10n*q/Q!==10n*o/Q)binChanges[h]+=n;
            if((q*2n>=Q)!==(o*2n>=Q)){
                swaps[h]+=n;
                correct[h]+=q*2n>=Q?2*first[h+1]-n:n-2*first[h+1];
            }
        }
        if(z.p.some((q,h)=>q!==BigInt(old[h])))on+=n;
        qs.push(z.p,old);seen.push(first,off);base.push(old,old);
    }
    b.forEach(x=>x.close());bills.forEach(x=>x());
    changes+=on;
    const got=measure(qs,seen),ref=measure(base,seen);
    const delta=got.map((y,h)=>Object.fromEntries(['nll','brier','ece','miss'].map(m=>[m,Number((y[m]-ref[h][m]).toFixed(9))])));
    for(const [h,z] of delta.entries()){
      a(z.nll<=256.000001&&z.brier<=32.000001);
      if(same){
        const target=frozen.domains[name].local.history[j];
        a.equal(on,target.changed);
        a.equal(swaps[h]+binChanges[h],0);
        for(const m of ['nll','brier','ece'])a(Math.abs(target.report[h][m]-got[h][m]/got[h].n)<2e-12);
      }
    }
    record.push({swaps,correct,binChanges,on,delta});
  }
  return {changes,record};
}
const out={};
for(const name of Object.keys(source))out[name]=Object.fromEntries(['same','noCalibration','pooled'].map(k=>[k,audit(name,k)]));
console.log(JSON.stringify(out));
