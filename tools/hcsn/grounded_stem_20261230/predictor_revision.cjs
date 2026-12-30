'use strict';
// Two exact readouts on closed synthetic histories. Candidate state only.
const H=require('./predictor_hia.cjs'), T=require('./predictor_tile.cjs');
const L=require('./lifetime_model.cjs')();
const {createHash}=require('node:crypto');
const seq=(n,f)=>Array.from({length:n},(_,i)=>f(i));
const zero=n=>seq(n,()=>0);
const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
function need(x,m){if(!x)throw Error(m)}
const integer=(x,m)=>Number.isSafeInteger(x)&&!Object.is(x,-0)&&x>=0&&x<=m;
const sha=x=>createHash('sha256').update(x).digest('hex');
const digest=x=>sha(JSON.stringify(x));
const model=sha(H.canonical()), run=H.compile();
const world=Object.freeze({
  labels:'user-runs>=1,>=3 @ every S, contiguous U merged, close once',
  context:'4*latest_user_end+2*current_system_end+current_system_question',
  progress:'completed user runs at current S: [0,2),[2,5),[5,8),[8,infinity)',
  vocabulary:'synthetic U0,U1,S00,S01,S10,S11',
  graph:model, prior:L.prior, route:'predictor-revision-v1', layout:[29,34,176,272]
});
const key=digest(world);
function bucket(n){need(integer(n,2147483647),'past');return +(n>=2)+ +(n>=5)+ +(n>=8)}
function events(turns){
  need(Array.isArray(turns)&&turns.length<=4096,'episode');
  const out=[];
  let u=0,n=0,wasU=false;
  for(const x of turns){
    need(integer(x,5),'symbol');
    if(x<2){if(!wasU)n++;wasU=true;u=x}
    else {out.push({past:n,b:bucket(n),c:4*u+x-2});wasU=false}
  }
  return out;
}
function closed(turns){
  const e=events(turns);let after=0;
  for(let i=turns.length-1,k=e.length-1;i>=0;i--){
    if(turns[i]<2){if(turns[i+1]===undefined||turns[i+1]>=2)after++}
    else e[k--].future=after;
  }
  return e;
}
// For each context use (0,1-2,3+) before adding the fixed prior.
function categories(v){
  need(Array.isArray(v)&&v.length===32&&seq(32,i=>integer(v[i],65536)).every(Boolean),'counts');
  return seq(8,c=>{
    const i=2*c,a=v[i+1],b=v[i]-v[i+16],d=v[i+16];
    need(b>=0&&a+b===v[i+17],'nested');
    return [a,b,d];
  }).flat();
}
function counters(a){
  need(Array.isArray(a)&&a.length===24,'width');
  const w=zero(32);
  for(let i=0;i<8;i++){
    const [x,y,z]=a.slice(i*3,i*3+3);
    need([x,y,z].every(n=>integer(n,65536)),'category');
    w[2*i]=y+z;w[2*i+1]=x;w[2*i+16]=z;w[2*i+17]=x+y;
  }
  categories(w);
  return w;
}
const combine=a=>seq(24,k=>a.reduce((s,v)=>s+v[k],0));
function verify(worldState){
  const {old,extra,unknown,mode}=worldState;
  need(mode==='complete'||mode==='forward','mode');
  const end=mode==='complete'?72:96;
  need(Array.isArray(extra)&&extra.length===end,'length');
  const blind=categories(unknown),residual=categories(old).map((x,k)=>x-blind[k]);
  if(mode==='complete')need(unknown.every(x=>x===0),'unknown');
  const bins=seq(end/24,b=>extra.slice(b*24,b*24+24));
  const used=combine(bins);
  if(mode==='complete')bins.push(residual.map((v,i)=>v-used[i]));
  else need(eq(residual,used),'accounting');
  return bins.map(counters);
}
function fromSummary(old,full,expected){
  const oldCopy=old.slice();
  categories(oldCopy);
  need(Array.isArray(full)&&full.length===4,'no-history');
  const rows=seq(4,b=>categories(full[b]));
  need(eq(counters(combine(rows)),oldCopy),'legacy mismatch');
  need(expected===digest([key,oldCopy,full]),'evidence');
  const state={old:oldCopy,extra:rows.slice(0,3).flat(),unknown:zero(32),mode:'complete'};
  need(eq(verify(state),full),'reconstruction');
  return state;
}
function forward(old){
  categories(old);
  return {old:old.slice(),extra:zero(96),unknown:old.slice(),mode:'forward'};
}
function packed(v){
  categories(v);
  return T.SUCCESS.flatMap((s,i)=>[s,12-s,...T.digits(v[i*2]),...T.digits(v[i*2+1])]);
}
function input(v,c,future=null){
  need(integer(c,7)&& (future===null||integer(future,2147483647)),'address');
  return [c>>2,(c>>1)&1,c&1,+(future!==null),future??0,...packed(v)];
}
const calls={query:0,update:0,traps:0};
function invoke(v,c,future=null){
  const a=input(v,c,future);
  calls[future===null?'query':'update']++;
  let r;
  try{r=run(a)}catch(e){calls.traps++;throw e}
  const out=r.output;
  need(r.fuel===1379&&out.length===29&&out[0]===c,'graph');
  const next=v.slice();
  for(let h=0;h<2;h++)for(let j=0;j<2;j++){
    const n=9+10*h+5*j;
    next[16*h+2*c+j]=out.slice(n,n+5).reduceRight((s,x)=>s*13+x,0);
  }
  const expected=future===null?v:L.patch(v,[[c,+(future>=1),+(future>=3)]]);
  need(eq(expected,next),'old ABI');
  return {out,next};
}
function query(state,c,past){
  const v=verify(state)[bucket(past)];
  return [invoke(state.old,c).out,invoke(v,c).out];
}
// Frozen donor numerators and denominators belong to the caller.
// Return only empirical counts without copying any pseudo-observations.
function localStats(state,c,past){
  need(integer(c,7),'address');
  const rows=verify(state),b=bucket(past),v=rows[b];
  return [0,1].map(h=>{
    const k=16*h+2*c;
    const s=rows.reduce((r,t)=>r+t[k],0);
    const n=rows.reduce((r,t)=>r+t[k]+t[k+1],0);
    return [s,n,v[k],v[k]+v[k+1]];
  });
}
function serve(s,prefix){
  check(s);
  const a=events(prefix);
  need(prefix.length>0&&prefix[prefix.length-1]>=2,'not system');
  const {c,past,b}=a[a.length-1];
  return s.route==='v1'?{c,legacy:invoke(s.data.old,c).out}:
         {c,b,stats:localStats(s.data,c,past)};
}
function learn(state,sequence){
  const work=structured(state);
  for(const {c,b,future} of closed(sequence)){
    const bins=verify(work);
    const n=invoke(work.old,c,future).next;
    const m=invoke(bins[b],c,future).next;
    // No write or publish until both independently checked HIA proposals agree.
    if(work.mode==='forward'||b<3){
      const k=24*b+3*c+ +(future>=1)+ +(future>=3);
      work.extra[k]++;
    }
    work.old=n;bins[b]=m;
    need(eq(verify(work),bins),'bin update');
  }
  return work;
}
const structured=x=>JSON.parse(JSON.stringify(x));
// Host controls are in-memory comparisons against external expectations, not authorities.
function check(s){
  need(s.world===key&&['v1','v2'].includes(s.route),'revision');
  need(integer(s.generation,2147483647)&&s.generation>0&&integer(s.rev,2147483647),'generation');
  need(Array.isArray(s.ids)&&s.ids.length===s.rev&&new Set(s.ids).size===s.rev&&
       s.ids.every(x=>integer(x,2147483647))&&typeof s.history==='string'&&/^[a-f0-9]{64}$/.test(s.history),'journal');
  verify(s.data);
}
function open(data,history){
  const a={world:key,route:'v1',generation:1,rev:0,history,ids:[],data};
  check(a);return structured(a);
}
function resume(s,expected){
  check(s);need(digest(s)===expected,'checkpoint');return structured(s);
}
function publish(s,op){
  const t=resume(s,op.parent);
  need(op.world===key&&op.generation===s.generation,'stale');
  if(op.kind==='close'){
    need(op.closed===true&&!s.ids.includes(op.id),'pending/replay');
    t.data=learn(t.data,op.sequence);
    t.rev++;t.ids.push(op.id);
    t.history=digest([s.history,op.id,op.sequence]);
  }else{
    need(op.kind==='switch'&&op.drained===true&&op.next===s.generation+1&&
         op.route!==s.route&&['v1','v2'].includes(op.route),'cutover');
    t.route=op.route;t.generation=op.next;
  }
  check(t);return t;
}
module.exports={L,T,H,seq,zero,eq,integer,digest,need,key,world,bucket,events,closed,categories,
  counters,verify,serve,localStats,fromSummary,forward,input,invoke,query,learn,calls,open,resume,publish};
