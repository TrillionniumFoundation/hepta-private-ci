'use strict'
// Reuse the measured implementation of the selector and the accounting arithmetic verbatim.
const assert=require("node:assert/strict")
const G=require("./budget_gate.cjs"),D=require("./budget_dual.cjs")
const {L,init,propose,teach}=require("./meta_choice.cjs")
const {Q,S}=D
const pair=f=>[f(0),f(1)],idx=Array.from({length:32},(_,i)=>i)
const lim=k=>({nll:pair(()=>8n*k*S),brier:pair(()=>k*Q*Q),ece:pair(()=>k*Q)})
const round=x=>Number(x.toFixed(9)),sum=v=>v.reduce((a,b)=>a+b,0)
const abs=x=>x<0n?-x:x,sign=q=>2n*q>=Q,bin=q=>Number(q*10n/Q)
const modes=["screen","priority"]
const changed=(a,b)=>a.some((x,h)=>x!==b[h])
const diff=(v,w)=>v.map((x,i)=>x-w[i])
function verifyRow(v){
  assert(v.length===3&&v.every(Number.isSafeInteger)&&v[0]>=v[1]&&v[1]>=v[2]&&v[2]>=0)
}
function grant(accounts,budget){
  const funds=accounts.map(a=>a.snapshot().available)
  return pair(h=>{
    const limits=lim(budget),cost=Object.keys(limits).map((k,i)=>{
      const left=funds.reduce((s,a)=>s+a[k][h],0n)
      return round(Number(limits[k][h]-left)/Number([S,Q*Q,Q][i]))
    })
    return cost
  })
}
function select(mode,A,R,feed,caps,accounts,shadow){
  const P=A.slice(),bills=Array(32).fill(null)
  const stats={attempts:0,accepted:0,screened:0,rejectedSize:0,rejectedOther:0}
  const accepted=[]
  if(mode==="same"){
    for(const i of idx){
      const b=accounts[i].open([A[i]],[R[i]],[caps[i]])
      bills[i]=b;P[i]=b.p[0]
    }
  }else if(mode!=="frozen"){
    const ac=accounts[0]
    function attempt(i,p){
      if(!caps[i]||bills[i]||!changed(A[i],p))return
      stats.attempts++
      const m=BigInt(caps[i])
      if(caps[i]>32&&p.some((v,h)=>bin(v)!==bin(A[i][h]))){
        stats.rejectedSize++;return
      }
      if(ac.maxCount(A[i],p,m)<m){stats.rejectedOther++;return}
      bills[i]=ac.open([A[i]],[p],[m]);P[i]=p
      accepted.push(i);stats.accepted++
    }
    if(mode==="index"){
      for(const i of idx)attempt(i,R[i])
    }else{
      const order=[]
      for(const i of idx){
        const n=feed[i][0],flip=pair(h=>sign(A[i][h])!==sign(R[i][h]))
        if(!n||!caps[i]||!flip.some(Boolean))continue
        const merit=sum(pair(h=>flip[h]?(2*feed[i][1+h]-n)*(sign(R[i][h])?1:-1):0))
        if(mode!=="flips"&&merit<=0){stats.screened++;continue}
        // Prefer stronger past error reduction per position. No new labels.
        const edge=pair(h=>flip[h]?(sign(R[i][h])?Q/2n:Q/2n-1n):A[i][h])
        assert(edge[0]>=edge[1])
        order.push({i,n,merit,edge})
      }
      if(mode!=="flips"&&mode!=="screen")order.sort((a,b)=>b.merit*a.n-a.merit*b.n||a.i-b.i)
      for(const r of order)attempt(r.i,mode==="edge"||mode==="hybrid"?r.edge:R[r.i])
      // Reuse the pre-outcome same-bin forecasts as independent fallback proposals.
      // The hybrid must fully pay for its own simultaneous reservations.
      if(mode==="hybrid")for(const i of idx)attempt(i,shadow[i])
    }
  }
  const bound=grant(accounts,mode==="frozen"?0n:32n)
  return {P,bills,stats,bound,accepted}
}
function blank(){
  return pair(()=>({n:0,nll:0,b:0n,bins:Array(10).fill(0n),miss:0}))
}
function add(state,p,v){
  const [n,x,y]=v
  for(let h=0;h<2;h++){
    const obj=state[h],t=h?y:x,z=p[h],a=Number(z)/Number(Q)
    obj.n+=n;obj.nll-=t*Math.log(a)+(n-t)*Math.log1p(-a)
    obj.b+=BigInt(t)*(Q-z)**2n+BigInt(n-t)*z*z
    obj.bins[bin(z)]+=BigInt(n)*z-BigInt(t)*Q
    obj.miss+=sign(z)?n-t:t
  }
}
function score(state){
  return state.map(v=>[round(v.nll),round(Number(v.b)/Number(Q*Q)),
    round(Number(v.bins.reduce((t,z)=>t+abs(z),0n))/Number(Q)),v.miss])
}

// The inactive options of select above are deliberately not evaluated on the archive.
const lift=t=>t.flatMap(v=>[v,v]);
const plus=(a,b)=>a.map((v,i)=>v+b[i]);
function collapse(t){
  assert.equal(t.length,64);t.forEach(verifyRow);
  return L.verify(idx.map(i=>plus(t[2*i],t[2*i+1])));
}
const asBig=t=>t.map(x=>x.map(BigInt));
function experts(state){
  const p=lift(asBig(L.table(collapse(state))));
  return [24n,8n,72n,0n].map(m=>state.map(([n,x,y],i)=>{
    const z=p[i];
    const q=m===0n?z:pair(h=>(m*z[h]+Q*BigInt(h?y:x))/(m+BigInt(n)));
    assert(q[0]<Q&&q[1]>0n&&q[0]>=q[1]);return q;
  }));
}
function tune(tables,w,v){
  return w.map((row,c)=>{
    const ids=Array.from({length:8},(_,j)=>8*c+j);
    const n=sum(ids.map(i=>v[i][0]));
    const scores=tables.map(T=>pair(h=>ids.reduce((r,i)=>{
      const p=T[i][h],m=BigInt(v[i][0]),x=BigInt(v[i][1+h]);
      return r+(m-x)*p*p+x*(Q-p)**2n;
    },0n)));
    const beats=(x,y)=>x[0]<y[0]&&x[1]<y[1];
    return row.map((x,k)=>{
      const votes=n<16?0:sum(scores.map(s=>Number(beats(scores[k],s))-Number(beats(s,scores[k]))));
      const next=(Math.trunc(3*x/4)||0)+2*votes;
      assert(Math.abs(next)<=24);return next;
    });
  });
}
const names=['hold','carry','meta','screen','priority','fixed24','fixed8','fixed72','adaptive'];
function evaluate(q,base,all,first){
  const z=blank();
  for(let j=0;j<64;j++){
    const rest=diff(all[j],first[j]);
    verifyRow(all[j]);verifyRow(first[j]);verifyRow(rest);
    add(z,q[j],first[j]);add(z,base[j],rest);
  }
  return score(z);
}
function panel(forecasts,t,first){
  return Object.fromEntries(names.map(k=>[k,evaluate(forecasts[k],forecasts.hold,t,modes.includes(k)?first:t)]));
}
function better(a,b){
  return a.every(([l,r,e,m],h)=>l<b[h][0]&&r<b[h][1]&&e<=b[h][2]&&m<=b[h][3]);
}
function settle(batch,v){
  const tickets=[];
  for(const i of idx){
    const b=batch.bills[i];
    if(!b)continue;
    const [n,x,y]=v[i];
    if(n){
      const t=b.take(0,n);
      assert.equal(t.n,BigInt(n));assert.deepEqual(t.p,batch.P[i]);
      tickets.push(()=>t.settle(x,y));
    }
    b.close();
  }
  tickets.reverse().forEach(k=>k());
}
function dispersion(w,forecasts){
  assert.equal(w.blocks.length,34);
  const z=w.windows.at(-1);
  for(const [j,k] of ['all','first','unique','first_unique'].entries())
    assert.deepEqual(w.blocks.map(b=>b[j]).reduce((a,b)=>a.map((v,i)=>plus(v,b[i]))),z[k]);
  const out={};
  for(const key of ['hold','carry','fixed24']){
    const blocks=w.blocks.map(b=>panel(forecasts,b[0],b[1]));
    out[key]=pair(h=>[0,1,3].map(i=>{
      const delta=blocks.map(b=>b.adaptive[h][i]-b[key][h][i]);
      const win=delta.filter(d=>d<0).length,loss=delta.filter(d=>d>0).length;
      return {win,loss,tie:34-win-loss,total:round(sum(delta))};
    }));
  }
  return out;
}
const n=t=>sum(t.map(x=>x[0]));
function play(d,expose=false){
  const initial=collapse(d.initial),A=asBig(L.table(initial));
  let running=d.initial,feed=d.feedback,w=init(),before=initial,prior=init();
  const ledgers=Object.fromEntries(modes.map(k=>[k,[D.ledger(lim(32n))]]));
  const rows=[];
  for(let j=0;j<d.windows.length;j++){
    const f=collapse(feed),choice=propose(before,f,prior),R=asBig(choice.q);
    const caps=f.map(v=>j?v[0]:Math.floor(v[0]/2)),plans={};
    for(const mode of modes)plans[mode]=select(mode,A,R,f,caps,ledgers[mode]);
    running=running.map((v,i)=>plus(v,feed[i]));
    const t=experts(running),picks=w.map(v=>v.indexOf(Math.max(...v)));
    const forecasts={hold:lift(A),carry:t[3],meta:lift(R),
      fixed24:t[0],fixed8:t[1],fixed72:t[2],
      adaptive:t[0].map((_,i)=>t[picks[i>>3]][i])};
    for(const mode of modes)forecasts[mode]=lift(plans[mode].P);
    // Only now are current outcomes consumed. All later policies see the same complete feedback.
    const z=d.windows[j],all=collapse(z.all),first=collapse(z.first);
    assert.deepEqual(z.caps,caps);
    assert.equal(z.lo,2048+512*j);assert.equal(z.hi,j===7?6652:z.lo+512);
    for(const i of idx)assert.equal(first[i][0],Math.min(caps[i],all[i][0]));
    const unspent={};
    for(const mode of modes){
      settle(plans[mode],first);
      unspent[mode]={rows:plans[mode].accepted,open:plans[mode].bound,spent:grant(ledgers[mode],32n)};
    }
    const main=panel(forecasts,z.all,z.first),unique=panel(forecasts,z.unique,z.first_unique);
    const pass=k=>n(z.unique)>0&&[main,unique].every(v=>['hold','carry'].every(b=>better(v[k],v[b])));
    const next=j===7?w:tune(t,w,z.all);
    rows.push({lo:z.lo,hi:z.hi,positions:n(z.all),distinct:n(z.unique),dups:z.duplicates,
      main,unique,unspent,picks,prior:w,next,gates:Object.fromEntries(names.map(k=>[k,pass(k)])),
      ...(j===7?{blocks:dispersion(d,forecasts)}:{}),
      ...(expose?{pred:forecasts.adaptive.map(u=>u.map(Number)),running}:{})});
    if(j!==7){
      prior=teach(before,f,prior,all).after;before=choice.next;feed=z.all;w=next;
    }
  }
  return rows;
}
module.exports={play,collapse,experts,tune};
if(require.main===module){
  const d=JSON.parse(require('node:fs').readFileSync(process.argv[2]));
  assert.equal(d.pin,'e7aff0d7569d171fc6916c5ce79a0309077790b92908500ecd01a7fdd502799c');
  assert.equal(d.windows.length,8);
  console.log(JSON.stringify(play(d)));
}
