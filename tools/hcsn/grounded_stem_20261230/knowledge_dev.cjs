'use strict';
function test(K,facts,hash){
  const {H,W,DOMAIN,TYPE,AMB,compile,sweep,word,decode,traverse,edit,offset,reader}=K;
  const must=(v,k)=>{if(!v)throw Error(k)};
  const eq=(a,b)=>a.length===b.length&&a.every((x,i)=>x===b[i]);
  const rejects=f=>{try{f();return false}catch{return true}};
  const round=a=>Number(a.toFixed(12));
  const {lex,table}=compile(facts);
  const reverse=[1,0,null,5,6];
  function consistent(t){
    // Recompute inverse cardinality from forward observations. A single AMB word is insufficient.
    const rev=new Map();
    for(let i=1;i<=H;i++)if(lex[i]?.type==='country'){
      for(const r of [0,2,3,4]){
        const v=decode(t,i,r);
        if(v===0)continue;
        must(lex[v]?.type===TYPE[r],'target');
        if(r!==2){
          const idx=v*7+reverse[r];
          rev.set(idx,rev.has(idx)?AMB:i);
        }
      }
    }
    for(let i=1;i<=H;i++)for(let r=0;r<7;r++){
      const v=decode(t,i,r);
      if(v!==0)must(lex[i]?.type===DOMAIN[r]&&(v===AMB||lex[v]?.type===TYPE[r]),'types');
      if([1,5,6].includes(r))must(v===(rev.get(i*7+r)||0),'inverse');
    }
    return true;
  }
  function commit(t,delta){const p=edit(t,delta);consistent(p.out);return p}
  must(consistent(table),'base');
  const hist=[0,0,0,0,0,0,0],amb=hist.slice();
  let flips=0;
  for(let i=1;i<=H;i++)for(let r=0;r<7;r++){
    const v=decode(table,i,r);
    if(v)hist[r]++;
    if(v===AMB)amb[r]++;
  }
  for(const id of [...Array.from({length:H},(_,i)=>i+1),AMB]){
    const f=word(id);
    for(let b=0;b<11;b++){
      f[b]*=-1;must(decode(f,1,0)===-1,'parity');f[b]*=-1;flips++;
    }
  }
  const example=word(1);example[0]*=-1;example[1]*=-1;
  must(decode(example,1,0)===2,'even corruption');
  const countries=lex.map((e,i)=>e?.type==='country'&&decode(table,i,0)?i:0).filter(Boolean);
  const swaps=[];
  for(let j=0;j+1<countries.length;j+=2){
    const i=countries[j],k=countries[j+1],a=decode(table,i,0),b=decode(table,k,0);
    swaps.push([[i,0,a,b],[k,0,b,a],[a,1,i,k],[b,1,k,i]]);
  }
  let active=table,undo=[];
  for(const delta of swaps){
    const u=commit(active,delta);active=u.out;undo.push(u.inverse);
  }
  must(rejects(()=>commit(active,swaps[0])),'stale');
  must(rejects(()=>commit(table,[swaps[0][0]])),'missing inverse');
  must(rejects(()=>commit(table,[...swaps[0],swaps[0][0]])),'double address');
  const base=sweep(table),counter=sweep(active);
  let replay=table;
  for(const d of swaps.slice().reverse())replay=edit(replay,d).out;
  must(eq(replay,active),'commute');
  for(const d of undo)replay=edit(replay,d).out;
  must(eq(replay,table),'inverse');
  const support=new Set(swaps.flat().map(([i,r])=>i*7+r)),trace=[];
  function visit(i,path,n,affected){
    if(n===0)return;
    for(let r=0;r<7;r++){
      const v=traverse(lex,base.observed,i,[r]);
      if(v===0)continue;
      const p=path.concat(r),changed=affected||support.has(i*7+r);
      const y=traverse(lex,counter.observed,start,p);
      const k=trace[path.length]||={legal:0,readsEdit:0,changed:0,protectedErrors:0,lost:0};
      k.legal++;
      if(changed)k.readsEdit++;
      if(v!==y){k.changed++;if(!changed)k.protectedErrors++}
      if(!y)k.lost++;
      visit(v,p,n-1,changed);
    }
  }
  let start;
  for(start=1;start<=H;start++)if(lex[start])visit(start,[],3,false);
  must(trace.every(a=>!a.protectedErrors),'unintended path change');
  const names=reader(lex);
  const answer=s=>{const q=names(s);return q?traverse(lex,base.observed,...q):0};
  const probes=[
    ['Name the seat of government in Japan','Tokyo'],
    ["Brazil's capital city?",'Brasilia'],
    ['The national capital of which country is Ottawa?','Canada'],
    ['On which continent is Quito?', 'South America'],
    ['Tell me a currency code used in Tokyo','Yen'],
    ['Which language is spoken in Madrid?','Spanish'],
    ['Which country names London as its capital?', 'United Kingdom'],
    ['What was the former capital of Germany?',null],
    ['Which is the capital of Peru and Chile?',null],
    ['Does the planet have a capital?',null],
    ['What is the capital of Singapore?',null],
    ['What are the currency and language of Italy?',null],
    ['Is Paris the capital of France?',null]
  ];
  let accepted=0;
  for(const [q,expected] of probes){
    const y=answer(q);
    must((lex[y]?.aliases[0]??null)===expected,'development wording '+q);if(y)accepted++;
  }
  const rejectionCounterexamples=[
    'Is the capital of France beautiful?',
    'Which architect designed the capital of Brazil?',
    'What is the capital of the fictional country of New France?'
  ];
  const loose=reader(lex,false);
  const beforeGuard=rejectionCounterexamples.filter(q=>loose(q)&&traverse(lex,base.observed,...loose(q))).length;
  const invalidAccepted=rejectionCounterexamples.reduce((s,q)=>s+Number(answer(q)!==0),0);
  const counts={};
  for(const e of lex)if(e)counts[e.type]=(counts[e.type]||0)+1;
  return {mother:{dictionary:counts,wordsPerRelation:hist,ambiguous:amb,logicalCells:table.length,
      nonzero:table.reduce((s,x)=>s+Number(x!==0),0),F32logicalBytes:table.length*4,
      fingerprint:hash(Array.from(table,x=>String.fromCharCode(49+x)).join(''))},
    cold:{maxOff:base.maxOff,gramInfinity:round(base.maxRowSum),maxError:round(base.maxError),
      childError:round(counter.maxError),kind:'ideal_projection_binary64'},
    corruption:{oneSignRefused:flips,twoSignsAcceptedAs:decode(example,1,0)},
    edits:{transactions:swaps.length,words:support.size,changedCells:table.reduce((s,x,i)=>s+Number(active[i]!==x),0),
      paths:trace,staleRefused:true,partialRefused:true,duplicateRefused:true,reverseOrder:true,restored:true},
    handcrafted:{positive:accepted,negative:probes.length-accepted,extraHardNegatives:rejectionCounterexamples.length,beforeGuard,invalidAccepted},
    soft:soft(),retrieval:retrieval()};
}
const dot=(x,y)=>x.reduce((s,a,i)=>s+a*y[i],0);
const norm=x=>{const n=Math.sqrt(dot(x,x));return x.map(a=>a/n)};
function soft(){
  const x=[1,2,0],b=[0,2,1],w0=[-1,0,-1],eta=8;
  const R=b.map((u,i)=>b.map((v,j)=>Number(i===j)-eta*u*v/(1+eta*dot(b,b))));
  const u=R.map(row=>dot(row,x)),q=dot(x,u);
  let P=R,w=w0;
  const trajectory=[];
  function val(w){return [x,b].map(v=>Number(dot(v,w).toFixed(10)))}
  for(let t=1;t<=17;t++){
    const label=t<=8?1:-1,a=P.map(r=>dot(r,x)),den=1+dot(a,x);
    w=w.map((z,i)=>z+a[i]*(label-dot(x,w))/den);
    P=P.map((row,i)=>row.map((z,j)=>z-a[i]*a[j]/den));
    const batch=w0.map((z,i)=>z+2*Math.min(t,8)*u[i]/(1+t*q));
    if(batch.some((z,i)=>Math.abs(z-w[i])>1e-10))throw Error('RLS equivalence');
    if([1,8,9,15,16,17].includes(t))trajectory.push([t,...val(w)]);
  }
  const hard=w0.map((z,i)=>z+2*x[i]/dot(x,x));
  return {anchorPenalty:eta,hardOne:val(hard),soft:[...trajectory]};
}
function retrieval(){
  const bank=Array.from({length:256},(_,i)=>norm(Array.from({length:32},(_,j)=>{
    const f=1|(j<<1)|((j&1)?(j>>1)<<6:0);
    let s=i&f,z=1;while(s){z=-z;s&=s-1}return z;
  })));
  const keys=bank.slice(0,128);
  const result=[];
  for(const flips of [0,1,2,4,-1]){
    const count={flips,n:0,raw:[0,0,0],damped:[0,0,0]};
    for(const [i,k] of keys.entries())for(let j=0;j<(flips>0?32:1);j++){
      const x=(flips<0?bank[128+i]:k).slice();for(let a=0;a<flips;a++)x[(j+a)%32]*=-1;
      function judge(v,out){
        const c=keys.map(z=>dot(v,z)),top=Math.max(...c),idx=c.indexOf(top);
        const gap=top-Math.max(...c.filter((_,b)=>b!==idx));
        out[top<.89||gap<.03?2:flips>=0&&idx===i?0:1]++;return c;
      }
      const raw=judge(x,count.raw),scores=raw.map(t=>Math.exp(18*t)),sum=scores.reduce((a,b)=>a+b,0);
      const y=x.map((t,j)=>.6*t+.4*keys.reduce((s,key,u)=>s+key[j]*scores[u],0)/sum);
      judge(norm(y),count.damped);count.n++;
    }
    result.push(count);
  }
  return result;
}
if(typeof module!=='undefined')module.exports=test;
