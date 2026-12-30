'use strict';
const M=require('./predictor_revision.cjs'), Slice=require('./predictor_revision_slice.cjs');
const {L,T,eq,need,seq,zero,key,digest,verify,fromSummary,forward,open,resume,publish}=M;
const atoms=[['U','yes'],['U','thank you'],['S','ok'],['S','ok?'],['S','goodbye'],['S','goodbye?']];
const project=x=>L.project(x.map(i=>atoms[i]));
function recount(data){
  const bins=seq(4,()=>L.empty());let total=L.empty();
  for(const sequence of data){
    const records=project(sequence);
    const changes=records.map(r=>[r.c,r.x,r.y]);
    total=L.patch(total,changes);
    for(let j=0;j<4;j++){
      const lo=[0,2,5,8][j],hi=[2,5,8,Infinity][j];
      const selected=changes.filter((_,i)=>records[i].past>=lo&&records[i].past<hi);
      bins[j]=L.patch(bins[j],selected);
    }
  }
  return {total,bins,anchor:digest([key,total,bins])};
}
function compareLabels(){
  let histories=0,labels=0,disagree=[0,0],mismatch=0;
  function test(t){
    const ref=project(t),local=M.closed(t);
    histories++;labels+=ref.length;
    need(eq(ref.map(r=>[r.c,r.past,r.x,r.y]),local.map(r=>[r.c,r.past,+(r.future>=1),+(r.future>=3)])),'semantics');
    let changed=false,j=0;
    for(let i=0;i<t.length;i++)if(t[i]>=2){
      const flat=t.slice(i+1).filter(x=>x<2).length;
      if(+Boolean(flat)!==ref[j].x){disagree[0]++;changed=true}
      if(+(flat>=3)!==ref[j].y){disagree[1]++;changed=true}
      j++;
    }
    mismatch+=+changed;
    if(t.length<5)for(let k=0;k<6;k++)test(t.concat(k));
  }
  test([]);
  return {histories,labels,versusFrozen:0,flatCounting:{disagree,histories:mismatch}};
}
// Construct a reachable transcript for each (progress, context, future class).
function pair(b,c,r){
  const p=[1,2,5,8][b],n=[0,1,3][r];
  const start=seq(p-1,()=>[0,2]).flat().concat(c>>2);
  const end=seq(n,i=>i===n-1?[0]:[0,2]).flat();
  const mark=2+(c&3);
  return [start.concat(mark,end),start.concat(mark,mark,end)];
}
function basis(){
  const train=[],later=[];
  for(let b=0;b<4;b++)for(let c=0;c<8;c++)for(let r=0;r<3;r++){
    const [a,d]=pair(b,c,r);
    const count=t=>recount([t]).bins.flatMap(M.categories);
    const before=count(a);
    const dif=count(d).map((x,i)=>x-before[i]);
    need(dif.every((x,k)=>x===+(k===24*b+3*c+r)),'rank');
    train.push(a);later.push(d);
  }
  return {train,later};
}
function collision(){
  const a=[0,2,0,3,2,0,2,0,2,0,2],b=[0,2,3,0,2,0,2,0,2,0,2];
  const legacy=t=>project(t).map(({c,x,y})=>[c,x,y]);
  const pa=recount([a]),pb=recount([b]);
  need(eq(legacy(a),legacy(b))&&eq(pa.total,pb.total)&&!eq(pa.bins,pb.bins),'non-identification');
  const pred=v=>[L.view(v,1,0),L.view(v,1,1)];
  const fullA=fromSummary(pa.total,pa.bins,pa.anchor);
  const fullB=fromSummary(pb.total,pb.bins,pb.anchor);
  const aa=M.query(fullA,1,1),bb=M.query(fullB,1,1);
  need(eq(aa[0],bb[0])&&!eq(aa[1],bb[1]),'collision test');
  const naive=pa.bins.map(pred).map(p=>p[0]).reduce((r,e)=>[r[0]+e[0],r[1]+e[1]],[0,0]);
  return {a,b,labels:legacy(a),old:pred(pa.total),aFirst:pred(pa.bins[0]),bFirst:pred(pb.bins[0]),
          naiveSummedPrior:naive,onePastQ32:[aa[1][4],bb[1][4]]};
}
function expected(d,c,future=null){
  const out=[c];
  for(let h=0;h<2;h++){
    const [n,q]=L.view(d,c,h);
    out.push(n,q-n,q,Number((BigInt(n)<<32n)/BigInt(q)));
  }
  const upd=future===null?d:L.patch(d,[[c,+(future>=1),+(future>=3)]]);
  for(const i of [2*c,2*c+16])for(const j of [0,1])out.push(...T.digits(upd[i+j]));
  return out;
}
const counts={legacyChecks:0,progressChecks:0,closeChecks:0,servedOld:0,servedStats:0};
function parity(s,ref,rows=ref.bins){
  const t=s.data;
  need(eq(t.old,ref.total)&&eq(verify(t),rows),'incremental totals');
  for(let c=0;c<8;c++)for(let b=0;b<4;b++){
    const [a,d]=M.query(t,c,[0,2,5,8][b]);
    need(eq(a,expected(ref.total,c)),'legacy change');
    need(eq(d,expected(rows[b],c)),'new change');
    counts.legacyChecks++;counts.progressChecks++;
    const route=M.serve(s,pair(b,c,0)[0]);
    if(s.route==='v1'){
      need(eq(route,{c,legacy:a}),'route v1');counts.servedOld++;
    }else{
      const refStats=[0,1].map(h=>{
        const k=16*h+2*c,v=rows[b];
        const local=ref.total.map((x,j)=>x-t.unknown[j]);
        return [local[k],local[k]+local[k+1],v[k],v[k]+v[k+1]];
      });
      need(eq(route,{c,b,stats:refStats}),'v2 stats');counts.servedStats++;
    }
  }
}
const op=(s,o)=>({parent:digest(s),world:key,generation:s.generation,...o});
const swap=(s,route)=>publish(s,op(s,{kind:'switch',route,drained:true,next:s.generation+1}));
const close=(s,id,sequence)=>publish(s,op(s,{kind:'close',id,sequence,closed:true}));
// Canonical sparse F32 changes, with explicit physical addresses. No persistent store.
function tape(start){
  function matrix(v){
    const a=new Float32Array(17*1024);
    const packed=M.input(v.old,0).slice(5);
    packed.forEach((x,i)=>{a[(5+i%12)*1024+167+Math.floor(i/12)]=x});
    v.extra.forEach((x,i)=>T.digits(x).forEach((d,j)=>{a[j*1024+183+i]=d}));
    return a;
  }
  const origin=matrix(start),frames=[];
  let current=origin.slice();
  function patch(old,changes,reverse){
    for(const [row,col,a,b] of changes)
      need(Object.is(old[1024*(row-29)+col],reverse?b:a),'old digit');
    const next=old.slice();
    for(const [row,col,a,b] of changes)next[1024*(row-29)+col]=reverse?a:b;
    return next;
  }
  function push(s){
    const target=matrix(s.data),changes=[];
    for(let i=0;i<target.length;i++)if(!Object.is(current[i],target[i])){
      const r=29+Math.floor(i/1024),c=i%1024;
      need((r<34&&c>=183&&c<183+s.data.extra.length)||
           (r>=36&&r<46&&c>=167&&c<183),'forbidden edit');
      changes.push([r,c,current[i],target[i]]);
    }
    const next=patch(current,changes,false);
    need(target.every((x,i)=>Object.is(x,next[i])),'partial');
    frames.push([s.generation,s.rev,s.history,changes]);
    current=next;
  }
  function finish(final){
    const {classic,cold}=Slice.materialize(final);
    need(current.every((x,i)=>Object.is(x,i<5120?cold[0][i]:classic[0][i-5120])),'matrix');
    let copy=origin.slice();
    for(const [, , ,changes] of frames)copy=patch(copy,changes,false);
    need(current.every((x,i)=>Object.is(x,copy[i])),'replay');
    for(const [, , ,changes] of frames.slice().reverse())copy=patch(copy,changes,true);
    need(origin.every((x,i)=>Object.is(x,copy[i])),'inverse');
    const all=frames.flatMap(x=>x[3]),newDigits=all.filter(x=>x[0]<34).length;
    return {frames:frames.length,trace:digest(frames),oldDigits:all.length-newDigits,
       newDigits,changedValueBytes:4*all.length,checkedF32:origin.length,replayed:true,inverted:true};
  }
  return {push,finish,frames};
}
function transitions(){
  const {train,later}=basis();
  const base=recount(train);
  const initial=fromSummary(base.total,base.bins,base.anchor);
  const parent=open(initial,digest(train));
  const old=digest(parent);
  let s=swap(parent,'v2'),f=swap(open(forward(base.total),digest(train)),'v2');
  const path=[],transactions=[],aTape=tape(s.data),bTape=tape(f.data);
  for(let i=0;i<=later.length;i++){
    if([0,32,64,96].includes(i)){
      if(i===32||i===64){s=swap(s,i===32?'v1':'v2');f=swap(f,s.route)}
      s=resume(JSON.parse(JSON.stringify(s)),digest(s));
      f=resume(JSON.parse(JSON.stringify(f)),digest(f));
      const ref=recount(train.concat(later.slice(0,i)));
      parity(s,ref);parity(f,ref,recount(later.slice(0,i)).bins);
      path.push([s.generation,s.route,s.rev,s.history,digest(s.data),digest(f.data)]);
    }
    if(i===later.length)break;
    const t=later[i],before=digest(s),a=s;
    s=close(s,i,t);f=close(f,i,t);aTape.push(s);bTape.push(f);
    need(digest(a)===before&&eq(s.data.old,f.data.old),'mutation');
    const reader=M.closed(t);
    need(eq(s.data.old,L.patch(a.data.old,project(t).map(r=>[r.c,r.x,r.y]))),'legacy update');
    counts.closeChecks++;
    transactions.push(reader.length);
  }
  need(digest(parent)===old&&eq(parent.data.old,base.total),'parent drift');
  const anchor=recount(train.concat(later));
  need(eq(s.data,fromSummary(anchor.total,anchor.bins,anchor.anchor)),'round trip');
  const changes=[aTape.finish(s.data),bTape.finish(f.data)];
  return {s,f,parent,base,initial,edits:[aTape.frames,bTape.frames],summary:{rank:96,changes,start:train.length,closed:later.length,
    observations:transactions.reduce((a,b)=>a+b,0),path,counts,initialSnapshot:old,permanentOld:digest(s.data.old)}};
}
function negative({s,f,parent,base,initial}){
  const rejected=[];
  function fail(label,reason,fn){
    const old=digest([s,f,parent]);
    try{fn()}catch(e){
      need(e.message===reason,label+' got '+e.message);
      need(old===digest([s,f,parent]),'partial commit');
      rejected.push(label);return;
    }
    throw Error('false admission '+label);
  }
  const a=op(s,{kind:'close',sequence:[0,2],closed:true,id:307});
  fail('no archive','no-history',()=>fromSummary(base.total,null,base.anchor));
  fail('swapped buckets','evidence',()=>fromSummary(base.total,base.bins.slice().reverse(),base.anchor));
  const lost=base.bins.map(b=>b.slice());lost[0]=L.empty();
  fail('missing row','legacy mismatch',()=>fromSummary(base.total,lost,base.anchor));
  fail('world','stale',()=>publish(s,{...a,world:'message-count'}));
  fail('wrong schema','revision',()=>resume({...s,world:'message-count'},digest(s)));
  fail('wrong generation','stale',()=>publish(s,{...a,generation:1}));
  fail('wrong parent','checkpoint',()=>publish(s,{...a,parent:digest(parent)}));
  fail('duplicate id','pending/replay',()=>publish(s,{...a,id:42}));
  fail('unfinished','pending/replay',()=>publish(s,{...a,closed:false}));
  fail('symbol','symbol',()=>publish(s,{...a,sequence:[0,2,6]}));
  fail('future passed as object','symbol',()=>publish(s,{...a,sequence:[0,{future:2}]}));
  fail('partial cutover','cutover',()=>publish(s,op(s,{kind:'switch',route:'v1',next:5,drained:false})));
  fail('generation gap','cutover',()=>publish(s,op(s,{kind:'switch',route:'v1',next:6,drained:true})));
  fail('snapshot replay','checkpoint',()=>resume(parent,digest(s)));
  fail('age reset','checkpoint',()=>resume({...s,data:f.data},digest(s)));
  fail('wrong mode','length',()=>verify({...f.data,mode:'complete'}));
  fail('negative remainder','category',()=>verify({...initial,extra:[M.categories(initial.old)[0]+1,...initial.extra.slice(1)]}));
  fail('forward leaked history','accounting',()=>verify({...f.data,unknown:zero(32)}));
  fail('outside cap','counts',()=>forward([65537,...zero(31)]));
  fail('wrong nesting','nested',()=>forward([...zero(16),1,...zero(15)]));
  fail('negative zero','counts',()=>forward([-0,...zero(31)]));
  fail('no past supplied','past',()=>M.query(s.data,0,null));
  fail('not a system event','not system',()=>M.serve(s,[2,0]));
  const capped=zero(32);capped[1]=capped[17]=65536;
  const edge=open(forward(capped),digest(capped)),hash=digest(edge);
  fail('second event overflows legacy','bounds',()=>close(edge,78,[3,2]));
  need(digest(edge)===hash,'partial overflow');
  fail('new history missing','length',()=>verify({...initial,extra:[]}));
  const frag=Slice.materialize(initial).cold;
  frag[1][184]=1;
  fail('other layer','occupied',()=>Slice.guards(frag,72));
  frag[1][184]=0;frag[0][183+72]=1;
  fail('address alias','occupied',()=>Slice.guards(frag,72));
  frag[0][183+72]=0;frag[0][183]=-0;
  fail('signed zero digit','digit',()=>Slice.guards(frag,72));
  // Valid summary, wrong assignment. Only the trusted history anchor can distinguish it.
  const swapped=base.bins.slice().reverse(),forged=digest([key,base.total,swapped]);
  need(!eq(verify(fromSummary(base.total,swapped,forged)),base.bins),'anchor limitation');
  need(eq(resume(parent,digest(parent)),parent),'paired rollback');
  return {rejected,untrustedAnchorCanMislabel:true,pairedRollbackUndetectable:true};
}
function stress(){
  const x=seq(96,i=>[12670,15734,15998,18277][i%4]);
  // Pressure at c0 hits both success and failure caps. Other cells use dense values.
  for(let i=0;i<x.length;i++)x[i]=Math.floor(x[i]/3);
  for(let k=0;k<4;k++)x.splice(24*k,3,k?0:65536,0,k?0:65536);
  const bins=seq(4,b=>M.counters(x.slice(24*b,24*b+24)));
  const d=bins.reduce((a,b)=>b.map((v,i)=>v+a[i]),zero(32));
  return {old:d,extra:x,unknown:zero(32),mode:'forward'};
}
function run(){
  const semantics=compareLabels(),ambiguous=collision(),t=transitions(),controls=negative(t);
  const bank=Slice.probes(),old=T.probes(),physical=[],fixtures=[],oracle=[];
  for(const [name,state] of Object.entries({complete:t.s.data,forward:t.f.data,pressure:stress()})){
    const view=Slice.materialize(state),{obs,digits,report}=Slice.read(view,state,bank,old);
    const rows=verify(obs);
    for(const v of [obs.old,...rows])for(let c=0;c<8;c++){
      const future=name==='pressure'?null:c%4;
      const forecast=M.invoke(v,c,null).out;
      need(eq(forecast,expected(v,c)),'physical forecast');
      if(future!==null)need(eq(M.invoke(v,c,future).out,expected(v,c,future)),'physical update');
    }
    // Build exactly the independent CPython VM transcript via frozen arithmetic.
    function record(v,c,n=null){
      const input=M.input(v,c,n);
      const limit=n!==null&&[0,1].some(h=>v[16*h+2*c+ +(n<(h?3:1))]===65536);
      oracle.push([input,limit?'bounds':expected(v,c,n)]);
    }
    for(let c=0;c<8;c++){
      record(obs.old,c);
      if(name!=='pressure'){
        record(obs.old,c,c%4);
        rows.forEach((v,b)=>record(v,c,(c+b)%4));
      }
    }
    if(name==='pressure'){record(obs.old,0,0);record(obs.old,0,3)}
    fixtures.push([name,...digits]);
    physical.push({name,...report,readout:digest([obs.old,rows])});
  }
  return {fixtures,edits:t.edits,result:{world:key,model:M.world.graph,semantics,ambiguous,transitions:t.summary,
           controls,physical,calls:M.calls,fixtures:digest(fixtures),fullNetwork:false,
           expectedVM:{count:oracle.length,sha256:digest(oracle)},actualVM:false,qualifies:false}};
}
module.exports={run};
if(require.main===module){
  const data=run(),test=process.argv[2]==='--fixtures',edits=process.argv[2]==='--edits';
  process.stdout.write(JSON.stringify(test?data.fixtures:edits?data.edits:data.result,null,(test||edits)?0:2)+'\n');
}
