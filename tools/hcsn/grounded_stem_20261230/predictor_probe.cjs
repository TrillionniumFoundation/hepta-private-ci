'use strict';
const T=require('./predictor_tile.cjs'),H=require('./predictor_hia.cjs');
const frozen=require('./receipt_physical.json');
const S=T.SUCCESS,check=(ok,msg)=>{if(!ok)throw Error(msg)};
const same=(x,y)=>JSON.stringify(x)===JSON.stringify(y);
const seq=(n,f)=>Array.from({length:n},(_,i)=>f(i));
const flags=c=>[c>>2,(c>>1)&1,c&1];
const zero=()=>seq(32,()=>0);
function packed(counts){
  return S.flatMap((s,i)=>[s,12-s,...T.digits(counts[2*i]),...T.digits(counts[2*i+1])]);
}
function reference(counts,c,closed,future){
  const result=[c],after=counts.slice();
  for(let h=0;h<2;h++){
    const k=8*h+c,s=S[k]+counts[2*k],f=12-S[k]+counts[2*k+1];
    result.push(s,f,s+f,Math.floor(4294967296*s/(s+f)));
    if(closed){
      let pos=2*k+Number(future<(h===0?1:3));
      if(++after[pos]>65536)return null;
    }
  }
  for(let h=0;h<2;h++){
    let k=2*(8*h+c);
    result.push(...T.digits(after[k]),...T.digits(after[k+1]));
  }
  return {result,after};
}
function signals(events){
  let previous=0,out=[];
  for(let i=0;i<events.length;i++){
    const v=events[i];
    check(Number.isInteger(v)&&v>=0&&v<6,'event');
    // 0,1=user without/with closing. 2..5=system, low two bits after subtracting 2.
    if(v<2)previous=v;
    else out.push({at:i,c:4*previous+v-2});
  }
  return out;
}
function labels(events){
  const cs=signals(events);
  let n=0;
  for(let i=events.length-1,j=cs.length-1;i>=0;i--){
    if(events[i]<2)n++;
    else cs[j--].future=n;
  }
  return cs;
}

// Previously supplied aggregate counts only. There are no transcripts or chronology here.
const OBSERVED=Object.freeze([2451,54,3259,4,83,56,0,0,403,102,175,2,264,521,3,0,1347,1158,2685,578,6,133,0,0,66,439,86,91,1,784,0,3]);
const {createHash}=require('node:crypto');
const sha=v=>createHash('sha256').update(v).digest('hex');
const unhex=s=>s.match(/../g).map(x=>parseInt(x,16));
const index=(event,row)=>row*1024+167+event;
const pos=lane=>index(Math.floor(lane/10),2+lane%10);
const u32=n=>[(n>>>24)&255,(n>>>16)&255,(n>>>8)&255,n&255];
function fields(w){
  return seq(192,i=>{
    const x=w[index(Math.floor(i/12),i%12)];
    check(Number.isInteger(x)&&x>=0&&x<=12&&!Object.is(x,-0),'storage');
    return x;
  });
}
function unpack(f){
  return seq(32,k=>{
    const i=12*Math.floor(k/2)+2+5*(k%2);
    return seq(5,j=>f[i+j]*13**j).reduce((a,b)=>a+b,0);
  });
}
const schema=unhex(sha('HCSN-Predictor-V1/'+T.PARENT+'/'+sha(H.canonical())));
const seal=(rev,f)=>unhex(sha(Uint8Array.from([...schema,...u32(rev),...f])));
function changes(before,after){
  let d=[];
  for(let lane=0;lane<160;lane++){
    const i=Math.floor(lane/10)*12+2+lane%10;
    if(before[i]!==after[i])d.push(lane,before[i],after[i]);
  }
  return d;
}
function encode(rev,c,outcome,old,current){
  const edits=changes(old,current);
  check(rev>=0&&rev<4294967295&&edits.length>=6&&edits.length<=30,'header');
  return Uint8Array.from([...u32(rev),c,outcome,edits.length/3,
    ...seal(rev,old),...seal(rev+1,current),...edits]);
}
function receive(w,rev,frame){
  check(frame.length>=77&&frame.length===71+3*frame[6]&&frame[6]<=10&&frame[4]<8&&frame[5]<3,'frame');
  const old=fields(w);
  check(new DataView(frame.buffer,frame.byteOffset).getUint32(0)===rev&&rev<4294967295,'revision');
  check(same(Array.from(frame.slice(7,39)),seal(rev,old)),'preimage');
  const counts=unpack(old);
  check(same(packed(counts),old),'prior');
  for(let k=0;k<16;k+=2)check(counts[k]>=counts[k+16]&&
    counts[k]+counts[k+1]===counts[k+16]+counts[k+17],'nested');
  const rhs=reference(counts,frame[4],1,[0,1,3][frame[5]]);
  check(rhs!==null,'cap');
  const after=packed(rhs.after),expected=changes(old,after);
  check(same(Array.from(frame.slice(71)),expected),'edit');
  check(same(Array.from(frame.slice(39,71)),seal(rev+1,after)),'postimage');
  // Every expected old lane and the complete target were checked before any writes.
  for(let i=0;i<expected.length;i+=3)w[pos(expected[i])]=expected[i+2];
  return rev+1;
}

function aggregate(p,step,bank,optical,scan){
  let sent=T.fork(p),receiver=T.fork(p),direct=T.fork(p);
  const packedGoal=packed(OBSERVED);
  for(let c=0;c<8;c++)T.write(direct,c,[0,1].flatMap(h=>{
    const a=12*(8*h+c);return packedGoal.slice(a+2,a+12);
  }));
  let rev=0,bytes=0,edits=0,fuel=0,distribution={},first,ordinal=[];
  for(let c=0;c<8;c++){
    const [s,f]=OBSERVED.slice(2*c),[a,b]=OBSERVED.slice(16+2*c);
    check(s>=a&&s+f===a+b,'input consistency');
    const multiplicity=[f,s-a,a];
    ordinal.push(multiplicity);
    for(let outcome=0;outcome<3;outcome++)for(let j=0;j<multiplicity[outcome];j++){
      const before=fields(sent[0]),hint=[0,1,3][outcome];
      const r=step([...flags(c),1,hint,...before]);fuel+=r.fuel;
      const expected=reference(unpack(before),c,1,hint);
      check(same(expected.result,r.output),'prior and updated digits');
      T.write(sent,c,r.output.slice(9));
      const current=fields(sent[0]);
      const frame=encode(rev,c,outcome,before,current);
      if(!first)first=frame.slice();
      rev=receive(receiver[0],rev,frame);
      const checkBack=fields(receiver[0]);
      check(same(checkBack,current),'receiver mismatch');
      let size=frame[6];
      edits+=size;bytes+=frame.length;distribution[size]=(distribution[size]||0)+1;
    }
  }
  const expectedCarries=seq(5,j=>OBSERVED.reduce((n,a)=>n+Math.floor(a/(13**j)),0));
  check(rev===7377&&expectedCarries.reduce((a,b)=>a+b,0)===edits&&bytes===rev*71+3*edits,'carries');
  check(same(T.tile(receiver),packedGoal)&&same(T.tile(sent),packedGoal),'closed tile');
  for(let i=0;i<direct[0].length;i++)check(Object.is(receiver[0][i],direct[0][i])&&
        Object.is(sent[0][i],direct[0][i]),'bit mismatch');
  const cold=T.observe(receiver,bank,optical);
  const forecasts=seq(8,c=>{
    let r=step([...flags(c),0,0,...cold.emitted]);
    check(same(r.output,reference(OBSERVED,c,0,0).result),'observed read');
    return r.output.slice(0,9);
  });
  const bad=[];
  function reject(label,modify,expected){
    const w=T.fork(p)[0],f=first.slice();
    modify(w,f);
    const snap=w.slice();
    try{receive(w,0,f)}catch(err){
      check(err.message===expected&&w.every((v,i)=>Object.is(v,snap[i])),'non-atomic negative');
      bad.push(label);return;
    }
    throw Error('frame accepted '+label);
  }
  reject('old value',(_,v)=>v[72]++,'edit');
  reject('target',(_,v)=>v[73]++,'edit');
  reject('wrong context',(_,v)=>v[4]++,'edit');
  reject('reordered',(_,v)=>v[3]++,'revision');
  reject('wrong prior',w=>w[167]--,'preimage');
  reject('negative zero',w=>w[pos(0)]=-0,'storage');
  reject('wrong parent',(_,v)=>v[10]^=1,'preimage');
  reject('wrong result',(_,v)=>v[39]^=1,'postimage');
  reject('alias',(_,v)=>v[74]=v[71],'edit');
  const fresh=T.fork(p)[0];
  const v=receive(fresh,0,first),saved=fresh.slice();
  try{receive(fresh,v,first);throw Error('duplicate')}catch(err){
    check(err.message==='revision'&&saved.every((x,i)=>Object.is(x,fresh[i])),'replay');
    bad.push('replay');
  }
  const finalDiff=changes(packed(zero()),packedGoal).length/3;
  return {aggregate:OBSERVED,domain:'1050 supplied conversations, no ordering observed',
    multiplicity:ordinal,logicalSystemTurns:rev,rankedEventFuel:fuel,
    canonicalTraceOnly:{distribution,bytes,averageBytes:bytes/rev},
    digitsByLevel:expectedCarries,totalChanges:edits,f32ValueBytes:4*edits,frameBytes:bytes,
    finalDiff,finalF32Bytes:finalDiff*4,negative:bad,
    directAndIncrementalF32:direct[0].length,forecasts,
    restricted:scan(receiver,OBSERVED),otherLayerReferenceEqual:receiver.slice(1).every((v,i)=>v===p[i+1])};
}

function count(program){
  let nodes=0,depth=0;
  function visit(x,h){
    nodes++;depth=Math.max(h,depth);
    if(x&&typeof x==='object')for(let v of Object.values(x))visit(v,h+1);
  }
  visit(program,0);
  return {bytes:JSON.stringify(program).length,nodes,depth,ops:program.functions[0].blocks.map(b=>b.ops.length)};
}

// Keep an explicit local history. This is a single-owner demonstration, without persistent storage.
function commit(origin,tx,step,bank,optical){
  check(tx.complete===true&&tx.version===origin.version&&!origin.log.some(t=>t.id===tx.id),'transaction');
  check(typeof tx.id==='string'&&tx.id.length>0&&Array.isArray(tx.events)&&tx.events.length<=4096,'request');
  const turns=labels(tx.events);
  check(turns.length>0,'empty');
  const dest=T.fork(origin.field);
  for(let {c,future} of turns){
    const x=T.observe(dest,bank,optical).emitted;
    const reply=step([...flags(c),1,future,...x]);
    T.write(dest,c,reply.output.slice(9));
  }
  const value=T.observe(dest,bank,optical);
  check(same(value.emitted,T.tile(dest)),'decode');
  const saved=Object.freeze({id:tx.id,version:tx.version,complete:true,events:Object.freeze(tx.events.slice())});
  return {version:origin.version+1,field:dest,log:Object.freeze([...origin.log,saved])};
}

function trial(){
  const program=H.graph(),step=H.compile(JSON.parse(JSON.stringify(program)));
  const needBad=(run,reason)=>{
    try{run()}catch(e){check(e.message===reason,'wrong refusal '+e.message);return 1}
    throw Error('missing refusal '+reason);
  };
  check(frozen.edited.full===T.PARENT&&same(frozen.shape,[1017,971]),'parent anchor');
  const optical=frozen.edited.read;
  const coords=optical.flatMap((row,i)=>row.flatMap((x,j)=>x?[[46+i,151+j,x]]:[]));
  check(coords.length===140&&same(coords,frozen.coordinates),'old coords');
  const bank=T.probes(),p=T.parent(),manifest=T.manifest();
  const x=T.observe(p,bank,optical);
  check(same(x.emitted,packed(zero()))&&manifest.coords.length===32,'static');
  const anchor=x.previous;
  const scan=(field,expected)=>{
    let r=T.observe(field,bank,optical);
    check(same(r.emitted,packed(expected))&&r.previous.every((v,i)=>Object.is(v,anchor[i])),'optical');
    return {error:r.worst,old_error:r.priorWorst,positions:1017*12,old:anchor.length};
  };
  let invocations=0,fuel=0,refused=0;
  function verify(counts,c,closed,future){
    const v=[...flags(c),closed,future,...packed(counts)],ref=reference(counts,c,closed,future);
    if(!ref){
      refused+=needBad(()=>step(v),'bounds');return null;
    }
    const got=step(v);
    check(same(got.output,ref.result),'counter step');
    check(got.output[4]>=got.output[8]&&got.output[3]===got.output[7],'nested forecasts');
    invocations++;fuel+=got.fuel;
    return ref.after;
  }
  let panels=0;
  for(let n=0;n<=4;n++){
    for(let i=0;i<6**n;i++){
      const events=seq(n,k=>Math.floor(i/(6**k))%6);
      const counts=seq(32,k=>Math.floor((k%16)/2)+1);
      let after=counts.slice(),pre=signals(events);
      const tagged=labels(events);
      for(let j=0;j<pre.length;j++){
        let {c,at}=pre[j];
        let future=events.slice(at+1).filter(e=>e===0||e===1).length;
        check(future===tagged[j].future&&c===tagged[j].c,'visible');
        check(same(verify(counts,c,0,0),counts),'query mutated');
        after=verify(after,c,1,future);
      }
      panels++;
    }
  }
  const edge=[0,1,11,12,13,168,169,2196,2197,28560,28561,65535,65536];
  let boundary=0;
  for(let c=0;c<8;c++)for(let n of edge)for(let hist of [0,1,3])for(let v of [0,1,2,3,2147483647]){
    let a=zero();
    for(let h=0;h<2;h++)a[2*(h*8+c)+Number(hist<(h?3:1))]=n;
    verify(a,c,1,v);boundary++;
  }
  const current=()=>[0,0,0,0,0,...x.emitted];
  let malformed=0;
  const invalid=(index,value,reason='bounds')=>{
    const a=current();a[index]=value;malformed+=needBad(()=>step(a),reason);
  };
  for(let i=0;i<4;i++){invalid(i,2);invalid(i,-1)}
  invalid(4,1);invalid(4,-1);invalid(4,2147483648);invalid(5,0);invalid(6,1);
  invalid(7,-1);invalid(8,13);invalid(7,1);invalid(0,true,'input');
  malformed+=needBad(()=>step(current().slice(1)),'input');
  const impossible=current();
  impossible[5+7]=1;impossible[5+8*12+2]=1;
  malformed+=needBad(()=>step(impossible),'bounds');
  const reversed=current();
  [reversed[5],reversed[6]]=[1,11];
  malformed+=needBad(()=>step(reversed),'bounds');
  const pre={log:[],version:0,field:p};
  const sample={id:'synthetic-a',version:0,complete:true,events:[0,3,0,5,1,2,0,3,1,4,0,2]};
  // Pending utterances do not mutate the predicted counts.
  const observed=signals(sample.events).map(({c})=>step([...flags(c),0,0,...x.emitted]).output.slice(0,9));
  let counts=zero();
  for(let {c,future} of labels(sample.events))counts=reference(counts,c,1,future).after;
  const active=commit(pre,sample,step,bank,optical),a=scan(active.field,counts);
  const child=T.fork(active.field),saved=sample.events.slice();
  sample.events[1]=2;check(same(active.log[0].events,saved),'retained events');
  const replay=commit(pre,active.log[0],step,bank,optical);
  check(same(T.tile(replay.field),T.tile(active.field))&&same(T.tile(p),packed(zero())),'replay');
  const sibling=commit(pre,{...sample,id:'sibling',events:[0,3]},step,bank,optical);
  check(!same(T.tile(sibling.field),T.tile(active.field))&&same(T.tile(child),packed(counts)),'fork');
  let owner=0;
  owner+=needBad(()=>commit(active,{...sample,version:1},step,bank,optical),'transaction');
  owner+=needBad(()=>commit(active,{...sample,id:'stale'},step,bank,optical),'transaction');
  owner+=needBad(()=>commit(pre,{...sample,complete:false},step,bank,optical),'transaction');
  owner+=needBad(()=>commit(pre,{...sample,events:[6]},step,bank,optical),'event');
  owner+=needBad(()=>commit(pre,{...sample,events:[]},step,bank,optical),'empty');
  // The second event is capped. The first proposal exists only in a private scratch layer.
  const capped=T.fork(p),m=zero();
  m[1]=m[17]=65536;
  T.write(capped,0,[...T.digits(0),...T.digits(65536),...T.digits(0),...T.digits(65536)]);
  const full={version:7,field:capped,log:[]};
  let attempts=0;
  owner+=needBad(()=>commit(full,{id:'over',version:7,complete:true,events:[3,2]},v=>{
    attempts++;return step(v);
  },bank,optical),'bounds');
  check(attempts===2&&same(T.tile(full.field),packed(m))&&!full.log.length,'atomic refusal');
  const capStats=scan(capped,m);
  const joined=seq(32,k=>[65536,65536,28561,2197,169,13,12,0][Math.floor((k%16)/2)]);
  const extreme=T.fork(p);
  for(let c=0;c<8;c++){
    const word=packed(joined);
    T.write(extreme,c,[...word.slice(c*12+2,c*12+12),...word.slice((c+8)*12+2,(c+9)*12)]);
  }
  const heavy=scan(extreme,joined);
  for(let c=0;c<8;c++)verify(joined,c,0,0);
  // Valid but altered static counts still influence the scalar graph. The host must reject the edit.
  const mutant=T.fork(p);mutant[0][167]--;mutant[0][1024+167]++;
  owner+=needBad(()=>T.shape(mutant),'prior');
  const altered=current();altered[5]--;altered[6]++;
  const qBefore=step(current()).output[4],qAfter=step(altered).output[4];
  check(qBefore!==qAfter,'constant prediction');
  const spill=T.fork(p);spill[0][166]=1;
  owner+=needBad(()=>T.shape(spill),'unreserved');
  check(same(T.tile(p),packed(zero()))&&same(T.tile(active.field),packed(counts)),'owner changed');
  return {source:'V8 only; projected F32 rows and scalar subset',physical_parent:T.PARENT,
    graph:count(program),canonicalSHA256:sha(H.canonical(program)),closed:aggregate(p,step,bank,optical,scan),fuel_each:step(current()).fuel,preceding_optical_nonzero:coords.length,
    fixed_prior:S.map(x=>[x,12-x]),allocated_f32:24*12*1024,active_rows:12,
    cases:{panels,boundary,accepted_checks:invocations,refused_capacity:refused,fuel,
      malformed,owner,atomic_attempts:attempts},
    cold:{initial:scan(p,zero()),committed:a,capped:capStats,stress:heavy,unit:bank.unit},
    session:{prior:observed,delta:counts,confirmed:active.log[0],retained:true,replay:true,independentSibling:true},
    counterfactual:{qBefore,qAfter,hostRejected:true},vm_native_calls:0,complete_0_1B_runs:0};
}
module.exports={trial};
if(require.main===module)process.stdout.write(JSON.stringify(trial(),null,2)+'\n');
