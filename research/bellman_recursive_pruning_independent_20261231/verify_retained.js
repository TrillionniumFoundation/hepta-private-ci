"use strict";
// Read retained fields and sum retained counters. Does not execute a model,
// recompute alpha vectors, score reference dots, or call a native runtime.
return function verifyRetained(protocol,result) {
 const ensure=(condition,message)=>{if(!condition)throw Error(message);};
 ensure(result.status==="passed","retained status");
 ensure(JSON.stringify(result.sourceBlobs)===JSON.stringify(protocol.sourceBlobs),"source blob linkage");
 const expected=new Set();
 for(const m of protocol.models)for(const first of [true,false])for(const depth of protocol.horizons)
  for(const masses of protocol.masses)expected.add(JSON.stringify([m.name,first,depth,masses]));
 const originalRows=[2,6,38,1446];let tableCount=0,rowCount=0;
 for(const spec of protocol.models){
  const saved=result.tables[spec.name];
  ensure(JSON.stringify(saved.rowCounts)===JSON.stringify(originalRows),"row count schedule");
  for(const phase of ["genesis","ordinary"])for(let h=0;h<=3;h++){
   const t=saved.tables[phase+"_"+h];
   ensure(t.alpha.length===originalRows[h]&&t.policy.length===originalRows[h],"table extent");
   for(let index=0;index<t.policy.length;index++){
    const want=index<2?[index,-1,-1]:[2,Math.floor((index-2)/originalRows[h-1]),(index-2)%originalRows[h-1]];
    ensure(JSON.stringify(t.policy[index])===JSON.stringify(want),"original rank descriptor");
    ensure(t.alpha[index].length===2&&t.alpha[index].every(x=>typeof x==="string"&&/^-?[0-9]+(?:\/[1-9][0-9]*)?$/.test(x)),"retained rational layout");
   }
   tableCount++;rowCount+=t.alpha.length;
  }
 }
 const totals={ordinaryNodes:0,ordinaryKernels:0,prunedNodes:0,prunedKernels:0,upperStops:0,zeroMass:0,zeroDiscount:0};
 for(const item of result.records){
  const key=JSON.stringify([item.model,item.first,item.depth,item.masses]);
  ensure(expected.delete(key),"missing/duplicate or extra query");
  const table=result.tables[item.model].tables[(item.first?"genesis":"ordinary")+"_"+item.depth];
  const rank=Number(item.reference.rank);
  ensure(Number.isSafeInteger(rank)&&rank>=0&&rank<table.policy.length,"rank extent");
  const policy=table.policy[rank];
  ensure(JSON.stringify(policy)===JSON.stringify(item.reference.policy),"reference descriptor link");
  for(const kind of ["ordinary","pruned"]){
   const actual=item[kind];
   ensure(actual.value===item.reference.value&&actual.rank===item.reference.rank&&actual.action===policy[0],"retained answer equality");
   ensure(JSON.stringify(actual.children)===JSON.stringify(policy[0]===2?policy.slice(1).map(String):null),"retained child equality");
   ensure(actual.counters.nodes>=1&&actual.counters.nodes<=2**(item.depth+1)-1,"node bound");
   ensure(actual.counters.massKernelCalls===actual.counters.nodes-1,"tree-edge counter");
  }
  ensure(item.pruned.counters.nodes<=item.ordinary.counters.nodes,"pruning nodes");
  totals.ordinaryNodes+=item.ordinary.counters.nodes;totals.ordinaryKernels+=item.ordinary.counters.massKernelCalls;
  totals.prunedNodes+=item.pruned.counters.nodes;totals.prunedKernels+=item.pruned.counters.massKernelCalls;
  totals.upperStops+=item.pruned.counters.upperBoundStops;
  totals.zeroMass+=item.ordinary.counters.zeroMassReturns;totals.zeroDiscount+=item.ordinary.counters.zeroDiscountShortcuts;
 }
 ensure(expected.size===0,"incomplete panel");
 for(const [k,v] of Object.entries(totals))ensure(result.counts[k]===v,"counter mismatch "+k);
 ensure(rowCount===17904&&rowCount===result.counts.rows,"all table rows");
 ensure(result.counts.dots===rowCount*protocol.masses.length,"declared full-reference dots");
 ensure(result.counts.queries===240&&result.hand.length===7&&result.hand.every(x=>x.passed===true)&&result.rejections.length===8,"qualification counts");
 return {status:"passed",complete_query_keys:result.records.length,solver_variants:2,tables:tableCount,rows:rowCount,
  aggregated_record_counters:totals,no_reference_dot_products_reexecuted:true,no_mass_recursion_reexecuted:true,
  new_native_calls:0,new_model_calls:0,new_scientific_samples:0};
};

