// Structural/operation-count metadata only. Does not verify or execute Core.
// Semantic equivalence still requires the separately bound full source/Core review.
function checkGuard379FuelShape(oldProgram,program) {
"use strict";
const need=(v,c)=>{if(!v)throw Error(c);};
const names=["zero_words","set2432","copy2432","get32","put32","add2432","sub2432","cmp2432","mul2432_u64","load_word32","decode32","decode64","shl2432","field_structure379","accumulate_product2432","protected_row2432","accumulate_cost2432","parent_budget2432","save_comparison2432","guard379_field_u2432_v1"];
const added=["add3_bins2432","add5_bins2432","normalize_bins2432","prepare_coefficients379"];
const replaced=new Set(["protected_row2432","parent_budget2432","guard379_field_u2432_v1"]);
need(oldProgram.schema==="hepta.hia.program.v9"&&oldProgram.module==="protected_original379_u2432_v1"&&oldProgram.functions.length===20,"OLD_STRUCTURE");
need(Object.keys(program).sort().join(",")==="functions,module,schema"&&program.schema===oldProgram.schema&&program.module==="protected_original379_u2432_fuel_v2","NEW_STRUCTURE");
need(program.functions.length===24&&program.functions.every((f,i)=>f.name===names.concat(added)[i]),"24_EXACT_NAMES");
const caps={
 add3_bins2432:{entry:19,write:47,bad:2},
 add5_bins2432:{entry:25,write:65,bad:2},
 normalize_bins2432:{entry:12,begin:3,loop:3,pair:27,done:6,bad:2},
 prepare_coefficients379:{entry:2,loop:3,column:10,save:21,done:2,failure:0},
 protected_row2432:{entry:20,margin:70,columns:3,column:10,validate:25,term:12,product:42,positive:62,negative:9,next:3,finish:11,complete:13,unsupported:2,failure:0},
 parent_budget2432:{entry:5,columns:3,column:26,accumulate:80,next:3,finish:23,complete:13,unsupported:2,failure:0},
 guard379_field_u2432_v1:{entry:8,header:40,initialize:25,structured:10,prepared:2,rows:3,row_header:16,row:4,record:10,next:18,budget:4,budget_record:7,complete:23,format:2,unsupported:2,failure:0}
};
const params={
 add3_bins2432:["mutbuf","usize","u64","u64","u64","u64"],
 add5_bins2432:["mutbuf","usize","u64","u64","u64","u64","u64","u64"],
 normalize_bins2432:["mutbuf","usize","usize"],
 prepare_coefficients379:["readbuf","mutbuf"],
 protected_row2432:["readbuf","mutbuf","usize"],
 parent_budget2432:["readbuf","mutbuf"],
 guard379_field_u2432_v1:["readbuf","mutbuf"]
};
const calls={
 prepare_coefficients379:{column:["load_word32","decode32"]},
 protected_row2432:{entry:["zero_words","decode64"],margin:["add5_bins2432","add5_bins2432"],positive:["add5_bins2432","add5_bins2432"],negative:["add3_bins2432"],finish:["normalize_bins2432","normalize_bins2432"],complete:["cmp2432"]},
 parent_budget2432:{entry:["zero_words"],column:["load_word32","load_word32","decode32","decode32","decode64"],accumulate:["add3_bins2432","add3_bins2432"],finish:["normalize_bins2432","normalize_bins2432","sub2432","zero_words"],complete:["cmp2432"]},
 guard379_field_u2432_v1:{initialize:["zero_words","field_structure379"],structured:["prepare_coefficients379"],row:["protected_row2432"],record:["save_comparison2432"],budget:["parent_budget2432"],budget_record:["save_comparison2432"],complete:["zero_words"]}
};
const edges={
 add3_bins2432:{entry:["write","bad"],write:[],bad:[]},
 add5_bins2432:{entry:["write","bad"],write:[],bad:[]},
 normalize_bins2432:{entry:["begin","bad"],begin:["loop"],loop:["pair","done"],pair:["loop"],done:[],bad:[]},
 prepare_coefficients379:{entry:["loop"],loop:["column","done"],column:["save","failure"],save:["loop"],done:[],failure:[]},
 protected_row2432:{entry:["margin","unsupported"],margin:["columns","failure"],columns:["column","finish"],column:["next","validate"],validate:["term","unsupported"],term:["next","product"],product:["positive","negative"],positive:["next","failure"],negative:["next","failure"],next:["columns"],finish:["complete","failure"],complete:[],unsupported:[],failure:[]},
 parent_budget2432:{entry:["columns"],columns:["column","finish"],column:["accumulate","unsupported"],accumulate:["next","failure"],next:["columns"],finish:["complete","failure"],complete:[],unsupported:[],failure:[]},
 guard379_field_u2432_v1:{entry:["header","format"],header:["initialize","format"],initialize:["structured","failure"],structured:["prepared","failure"],prepared:["rows"],rows:["row_header","budget"],row_header:["row","unsupported"],row:["record","failure"],record:["next","failure"],next:["rows"],budget:["budget_record","failure"],budget_record:["complete","failure"],complete:[],format:[],unsupported:[],failure:[]}
};
const zeroCalls={
 protected_row2432:{entry:[152]},parent_budget2432:{entry:[152],finish:[38]},
 guard379_field_u2432_v1:{initialize:[28912],complete:[496]}
};
const blockRows=[];let preserved=0;
function outgoing(b){if(b.term.op==="ret")return[];if(b.term.op==="jump")return[{target:b.term.target,args:b.term.args}];need(b.term.op==="branch","TERMINATOR");return[b.term.then,b.term.else];}
function defs(b){return new Map(b.ops.flatMap(o=>o.out.map(x=>[x.name,o])));}
function constant(b,name,value){const d=defs(b).get(name);need(d&&d.op==="const"&&d.out.length===1&&d.out[0].type==="usize"&&d.attrs.value===value,"EXACT_USIZE_CONSTANT");}
for(let i=0;i<20;i++)if(!replaced.has(names[i])){
 need(JSON.stringify(oldProgram.functions[i])===JSON.stringify(program.functions[i]),"UNCHANGED_"+names[i]);preserved++;
}
need(preserved===17,"17_UNCHANGED");
for(const f of program.functions.filter(f=>Object.hasOwn(caps,f.name))){
 need(JSON.stringify(f.params.map(p=>p.type))===JSON.stringify(params[f.name])&&JSON.stringify(f.returns)==='["u32"]'&&JSON.stringify(f.effects)==='["read","write","trap"]'&&f.entry==="entry","EXACT_SIGNATURE");
 need(f.blocks.length===Object.keys(caps[f.name]).length&&new Set(f.blocks.map(b=>b.id)).size===f.blocks.length,"EXACT_BLOCK_SET");
 for(const b of f.blocks){
  const cap=caps[f.name][b.id];need(Number.isSafeInteger(cap)&&Array.isArray(b.ops)&&b.ops.length<=cap,"BLOCK_OPERATION_CAP");
  const actual=b.ops.filter(o=>o.op==="call").map(o=>o.attrs.function);
  need(JSON.stringify(actual)===JSON.stringify(calls[f.name]?.[b.id]||[]),"EXACT_CALL_LIST");
  need(JSON.stringify(outgoing(b).map(e=>e.target))===JSON.stringify(edges[f.name][b.id]),"EXACT_CFG_EDGES");
  const zs=b.ops.filter(o=>o.op==="call"&&o.attrs.function==="zero_words");
  const expectedZeros=zeroCalls[f.name]?.[b.id]||[];
  need(zs.length===expectedZeros.length,"EXACT_ZERO_CALL_COUNT");
  zs.forEach((o,j)=>constant(b,o.args[2],expectedZeros[j]));
  blockRows.push({function:f.name,block:b.id,operations:b.ops.length,cap,terminator:b.term.op,calls:actual});
 }
}

const loops=[
 ["normalize_bins2432","loop",3,38,"begin","pair",["loop","pair"]],
 ["prepare_coefficients379","loop",2,48,"entry","save",["loop","column","save"]],
 ["protected_row2432","columns",3,48,"margin","next",["columns","column","validate","term","product","positive","negative","next"]],
 ["parent_budget2432","columns",2,48,"entry","next",["columns","column","accumulate","next"]],
 ["guard379_field_u2432_v1","rows",2,354,"prepared","next",["rows","row_header","row","record","next"]]
];
for(const [name,header,jIndex,bound,initial,back,bodyNames] of loops){
 const f=program.functions.find(x=>x.name===name),bs=new Map(f.blocks.map(b=>[b.id,b]));
 const h=bs.get(header),j=h.params[jIndex].name,condition=defs(h).get(h.term.cond);
 need(h.term.op==="branch"&&condition?.op==="compare.lt"&&condition.args[0]===j,"EXACT_LOOP_COMPARE");
 constant(h,condition.args[1],bound);
 const incoming=f.blocks.flatMap(b=>outgoing(b).filter(e=>e.target===header).map(e=>({b,e})));
 need(incoming.length===2&&incoming.some(x=>x.b.id===initial)&&incoming.some(x=>x.b.id===back),"TWO_BOUND_LOOP_ENTRIES");
 const first=incoming.find(x=>x.b.id===initial);constant(first.b,first.e.args[jIndex],0);
 const again=incoming.find(x=>x.b.id===back),increment=defs(again.b).get(again.e.args[jIndex]);
 need(increment?.op==="int.add.checked"&&increment.out.length===1&&increment.out[0].type==="usize"&&increment.args[0]===again.b.params[jIndex].name,"EXACT_LOOP_INCREMENT");
 constant(again.b,increment.args[1],1);
 for(const id of bodyNames){
  const b=bs.get(id);need(b&&b.params[jIndex]?.type==="usize","EXACT_LOOP_INDEX");
  for(const e of outgoing(b))if(bodyNames.includes(e.target)&&!(id===back&&e.target===header))
   need(e.args[jIndex]===b.params[jIndex].name,"UNCHANGED_INDEX_THROUGH_LOOP");
 }
}
for(const f of program.functions.filter(f=>Object.hasOwn(caps,f.name))){
 const loop=loops.find(x=>x[0]===f.name),done=new Set(),active=new Set();
 const visit=id=>{
  need(!active.has(id),"NO_UNDECLARED_CFG_CYCLE");if(done.has(id))return;
  active.add(id);
  const b=f.blocks.find(x=>x.id===id);
  for(const e of outgoing(b))if(!(loop&&id===loop[5]&&e.target===loop[1]))visit(e.target);
  active.delete(id);done.add(id);
 };
 visit("entry");
 need(done.size===f.blocks.length,"ALL_NEW_BLOCKS_REACHABLE");
}
// Compose the declared operation caps with exact call lists and bounded CFGs.
// This is metadata arithmetic; it never invokes a Core function or interpreter.
// Early exits are conservatively charged as if their longest body path repeated.
const composed={load_word32:16,decode32:41,decode64:62,cmp2432:502,sub2432:811,
 field_structure379:18000,save_comparison2432:1000};
const capComposition=[];
for(const name of ["add3_bins2432","add5_bins2432","normalize_bins2432",
 "prepare_coefficients379","protected_row2432","parent_budget2432","guard379_field_u2432_v1"]){
 const weights={};
 for(const [id,cap] of Object.entries(caps[name])){
  let zeroIndex=0;weights[id]=cap+1; // every block also executes its terminator
  for(const callee of calls[name]?.[id]||[]){
   if(callee==="zero_words"){
    const n=zeroCalls[name]?.[id]?.[zeroIndex++];
    need(Number.isSafeInteger(n)&&n>=0,"ZERO_COST_EXTENT");
    weights[id]+=10*n+7;
   }else{
    need(Number.isSafeInteger(composed[callee]),"BOUND_CALLEE_BEFORE_CALLER");
    weights[id]+=composed[callee];
   }
  }
 }
 const spec=loops.find(x=>x[0]===name);
 const pathCost=(id,stop,loopOverride)=>{
  if(id===stop)return 0;
  if(loopOverride!==null&&spec&&id===spec[1])return loopOverride;
  return weights[id]+Math.max(0,...edges[name][id].map(next=>pathCost(next,stop,loopOverride)));
 };
 let loopCost=null;
 if(spec){
  const header=spec[1],n=spec[3],branch=edges[name][header];
  need(branch.length===2,"BOUND_LOOP_BRANCH");
  loopCost=(n+1)*weights[header]+n*pathCost(branch[0],header,null)+pathCost(branch[1],header,null);
 }
 const total=1+pathCost("entry",null,loopCost); // function invocation tick
 need(Number.isSafeInteger(total)&&total>=0,"COMPOSED_COST_INTEGER");
 composed[name]=total;capComposition.push({function:name,block_weights:weights,loop_upper:loopCost,total_upper:total});
}
need(composed.add3_bins2432===69&&composed.add5_bins2432===93&&
 composed.normalize_bins2432===1245&&composed.prepare_coefficients379===4523&&
 composed.protected_row2432===21690&&composed.parent_budget2432===26406&&
 composed.guard379_field_u2432_v1===8396239,"FIXED_CAP_COMPOSITION");

const parts={protected_rows:354,protection_call_max:24000,comparison_records:355,
 comparison_call_max:1000,outer_per_row_max:64,parent_budget_call_max:27000,
 field_structure_call_max:18000,coefficient_prepare_call_max:4600,
 other_outer_local_max:1000,zero_output_and_final_scratch_max:294094};
const derived=parts.protected_rows*(parts.protection_call_max+parts.outer_per_row_max)+
 parts.comparison_records*parts.comparison_call_max+parts.parent_budget_call_max+
 parts.field_structure_call_max+parts.coefficient_prepare_call_max+
 parts.other_outer_local_max+parts.zero_output_and_final_scratch_max;
need(composed.protected_row2432<=parts.protection_call_max&&
 composed.parent_budget2432<=parts.parent_budget_call_max&&
 composed.prepare_coefficients379<=parts.coefficient_prepare_call_max&&
 composed.guard379_field_u2432_v1<=derived,"CAP_COMPOSITION_WITHIN_DECLARED_COMPONENTS");
need(derived===9218350&&derived<9250000&&9250000<10000000,"STATIC_FUEL_ARITHMETIC");
return {schema:"hepta.original379.fuel-derived-shape.v1",structure_pass:true,
 original_functions_unchanged:preserved,replaced_functions:3,added_functions:4,
 function_count:24,core_exports_absent:true,checked_loops:loops.map(x=>({function:x[0],header:x[1],bound:x[3]})),
 block_operation_counts:blockRows,cap_composition:capComposition,cap_composed_whole_entry_upper:composed.guard379_field_u2432_v1,
 cost_parts:parts,source_bound_upper:derived,
 declared_single_case_fuel_upper:9250000,official_single_case_fuel:10000000,
 original_helper_only_case_upper:100000,semantic_review_still_required:true,
 old_and_new_nonzero_status_buffer_bytes_equal_claimed:false,
 author_or_core_execution_by_this_checker:0,target_verifier_calls:0,
 target_compiler_calls:0,VM_calls:0,native_calls:0,SDK_qualification_admitted:false};
}
