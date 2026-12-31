"use strict";
return function qualify(ops, reference, protocol) {
 const {r,add,mul,cmp,format}=ops, records=[], tables={}, rejections=[], hand=[];
 const counts={compilations:0,rows:0,dots:0,queries:0,ordinaryNodes:0,ordinaryKernels:0,prunedNodes:0,prunedKernels:0,upperStops:0,zeroMass:0,zeroDiscount:0};
 const started=new Date().toISOString(),clock=Date.now(),before=JSON.stringify(protocol.models),index=new Map();
 let stage="setup",current=null;
 const check=(x,m)=>{if(!x)throw Error(m);};
 const answer=x=>({value:format(x.answer.value),rank:String(x.answer.rank),action:x.answer.action,children:x.answer.children?.map(String)??null,counters:x.counters});
 try {
  for(const d of protocol.models){
   stage="admit";current={model:d.name};
   const m={p:d.p,h:d.h,utility:d.utility,actionCost:d.actionCost,observationCost:d.observationCost,discount:d.discount};
   const model=ops.admit(m),ref=reference(m,3,{F:r,add:ops.add,sub:ops.sub,mul:ops.mul,cmp:ops.cmp});counts.compilations++;
   const saved={model:m,rowCounts:ref.rowCounts,tables:{}};
   for(const [key,t] of Object.entries(ref.tables)){saved.tables[key]={alpha:t.alpha.map(x=>x.map(format)),policy:t.policy};counts.rows+=t.alpha.length;}
   tables[d.name]=saved;
   for(const first of [true,false])for(let h=0;h<=3;h++)for(const ms of protocol.masses){
    current={model:d.name,first,depth:h,masses:ms};stage="reference";
    const b=ms.map(BigInt),t=ref.tables[(first?"genesis":"ordinary")+"_"+h];
    const scores=t.alpha.map(a=>add(mul(a[0],r(b[0])),mul(a[1],r(b[1]))));counts.dots+=scores.length;
    let win=0;for(let i=1;i<scores.length;i++)if(cmp(scores[i],scores[win])>0)win=i;
    stage="ordinary";const a=ops.solve(model,b,first,h,false);
    stage="pruned";const p=ops.solve(model,b,first,h,true);counts.queries++;
    counts.ordinaryNodes+=a.counters.nodes;counts.ordinaryKernels+=a.counters.massKernelCalls;
    counts.prunedNodes+=p.counters.nodes;counts.prunedKernels+=p.counters.massKernelCalls;
    counts.upperStops+=p.counters.upperBoundStops;counts.zeroMass+=a.counters.zeroMassReturns;counts.zeroDiscount+=a.counters.zeroDiscountShortcuts;
    const row={...current,abi_probability_domain:d.abi_probability_domain,abi_root_state_domain:b.every(x=>x>0n),
      reference:{value:format(scores[win]),rank:String(win),policy:t.policy[win]},ordinary:answer(a),pruned:answer(p)};
    records.push(row);
    for(const x of [a.answer,p.answer]){
     check(cmp(x.value,scores[win])===0&&x.rank===BigInt(win),"value or first original rank mismatch");
     const policy=t.policy[win];check(x.action===policy[0],"action mismatch");
     check(x.children===null?policy[1]===-1&&policy[2]===-1:x.children[0]===BigInt(policy[1])&&x.children[1]===BigInt(policy[2]),"child mismatch");
    }
    index.set([d.name,first,h,ms.join(",")].join("|"),row);
   }
  }
  stage="hand";
  for(const h of protocol.handChecks){
   const x=index.get([h.model,h.first,h.depth,h.masses.join(",")].join("|"));
   check(x&&x.reference.value===h.value&&x.reference.rank===h.rank,"hand check failed: "+h.name);
   hand.push({...h,passed:true});
  }
  check(tables.static.tables.genesis_1.alpha[4].join(",")==="47/64,47/64","hand sensor row");
  check(tables.static.tables.genesis_1.alpha[2].join(",")==="63/64,-1/64","hand constant branch row");
  stage="rejections";
  const d=protocol.models[0],m={p:d.p,h:d.h,utility:d.utility,actionCost:d.actionCost,observationCost:d.observationCost,discount:d.discount};
  const bad=[
   ["non-Q16",()=>ops.admit({...m,p:"1/3"})],
   ["p-outside",()=>ops.admit({...m,p:"2"})],
   ["hazard-outside",()=>ops.admit({...m,h:"3/4"})],
   ["discount-outside",()=>ops.admit({...m,discount:"2"})],
   ["negative-cost",()=>ops.admit({...m,observationCost:"-1/64"})],
   ["wrong-utility-shape",()=>ops.admit({...m,utility:[["1"],["0"]]})],
   ["noninteger-mass",()=>ops.solve(ops.admit(m),[1,1n],true,1)],
   ["horizon-outside",()=>ops.solve(ops.admit(m),[1n,1n],true,4)]
  ];
  for(const [name,fn] of bad){let error=null;try{fn();}catch(e){error=String(e.message);}check(error!==null,"invalid input accepted: "+name);rejections.push({name,error});}
  stage="binary32";
  const exactA=0.5-2**-26,exactB=0.5,storedA=Math.fround(exactA),storedB=Math.fround(exactB);
  check(exactA<exactB&&storedA===storedB&&storedA===0.5,"F32 tie boundary");
  check(before===JSON.stringify(protocol.models),"input mutation");
  check(counts.compilations===6&&counts.rows===17904&&counts.queries===240&&counts.dots===89520,"panel accounting");
  return {status:"passed",schema:"hepta.mass-bellman-exact-v8-result.v1",started_utc:started,
   finished_utc:new Date().toISOString(),evaluation_wall_ms:Date.now()-clock,sourceBlobs:protocol.sourceBlobs,
   counts,hand,tables,records,rejections,float32Boundary:{exactBest:1,storedTieFirst:0,storedA,storedB,exactGap:"1/67108864"},
   nativeCalls:0,gpuCalls:0,naturalTaskSamples:0,authoredFiniteModels:6,
   scope:"Exact rational pre-F32 finite stopping control; functions.exec V8 CPU execution, not HIA."};
 } catch(e) {
  return {status:"failed",schema:"hepta.mass-bellman-exact-v8-result.v1",started_utc:started,
   finished_utc:new Date().toISOString(),evaluation_wall_ms:Date.now()-clock,stage,current,error:String(e.stack||e),
   counts,hand,tables,records,rejections};
 }
};
