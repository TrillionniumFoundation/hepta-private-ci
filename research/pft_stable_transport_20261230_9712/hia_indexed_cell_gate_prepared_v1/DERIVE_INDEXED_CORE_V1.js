function deriveIndexedCoreV1(original) {
  const x = JSON.parse(JSON.stringify(original));
  if (x.schema !== "hepta.hia.program.v9" || x.module !== "pft971240_q16_distance_gate12x128_v1" || x.functions.length !== 4) throw Error("PARENT_CORE_SHAPE");
  const f = x.functions[3];
  if (f.name !== "q16_distance_gate12x128") throw Error("PARENT_ENTRY");
  const at = id => { const z=f.blocks.filter(b=>b.id===id); if(z.length!==1)throw Error("BLOCK_ID"); return z[0]; };
  const h=at("hit"), d=at("distance_header");
  if (JSON.stringify(d.term.else)!==JSON.stringify({args:["distance_header_owner"],target:"hit"})) throw Error("HIT_EDGE");
  if(h.params.length!==1 || h.ops.length!==2 || h.ops[1].attrs.value!==1)throw Error("HIT_SHAPE");
  d.term.else.args.push("distance_header_center");
  h.params.push({name:"hit_center",type:"usize"});
  h.ops=[
    {args:["hit_owner"],attrs:{},op:"owner.drop",out:[]},
    {args:["hit_center"],attrs:{mode:"checked"},op:"int.cast",out:[{name:"hit_index",type:"u32"}]},
    {args:[],attrs:{value:1},op:"const",out:[{name:"hit_one",type:"u32"}]},
    {args:["hit_index","hit_one"],attrs:{},op:"int.add.wrap",out:[{name:"hit_result",type:"u32"}]}
  ];
  for(const [id,from,to] of [["invalid_query_owned",2,13],["invalid_query_empty",2,13],["invalid_body",3,14],["allocation_failed",4,15]]) {
    const z=at(id).ops.filter(o=>o.op==="const");
    if(z.length!==1 || z[0].attrs.value!==from)throw Error("STATUS_SHAPE");
    z[0].attrs.value=to;
  }
  f.name="q16_cell_index12x128";
  x.module="pft971240_q16_cell_index12x128_v1";
  return x;
}
