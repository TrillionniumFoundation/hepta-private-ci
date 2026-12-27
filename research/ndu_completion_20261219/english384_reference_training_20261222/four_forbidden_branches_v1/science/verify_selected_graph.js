module.exports = function(b,g,teacher){
 const J=JSON.stringify,counts={},failures=[];
 const ck=(k,v)=>{counts[k]=(counts[k]||0)+1;if(!v)failures.push(k)},eq=(a,b)=>J(a)===J(b);
 const F=x=>[BigInt(x[0]),BigInt(x[1])],add=(x,y)=>[x[0]*y[1]+y[0]*x[1],x[1]*y[1]],mul=(x,n)=>[x[0]*BigInt(n),x[1]],div=(x,n)=>[x[0],x[1]*BigInt(n)],feq=(x,y)=>x[0]*y[1]===y[0]*x[1],le=(x,y)=>x[0]*y[1]<=y[0]*x[1],zero=[0n,1n];
 const r=b.oracle_result,w=r.selected_policy,byGid=w.by_choice_gid,nodes=g.nodes;
 const adapted=new Map(Object.entries(nodes));
 for(const gid of b.restricted_choice_gids){const n=adapted.get(gid),actions={...n.actions};delete actions[String(b.forbidden_slot)];adapted.set(gid,{...n,actions});}
const saved=teacher.prefix_nodes.queried,Rids=new Map;
 for(let i=0;i<saved.prefix_R.length;i++){const row=saved.prefix_R[i],id="__fit64_risk_prefix_R__"+i,support=row.children.flatMap(([gid])=>nodes[gid].support);adapted.set(id,{kind:"service",support,edges:row.children,duration:1,held_p:[0,0]});Rids.set(J(row.visible),{id,row,support});}
 const prefixRoots=[];for(let i=0;i<saved.prefix_L.length;i++){const row=saved.prefix_L[i],id="__fit64_risk_prefix_L__"+i,rs=[...Rids.values()].filter(v=>eq(v.row.visible.slice(0,1),row.visible)),support=rs.flatMap(v=>v.support);adapted.set(id,{kind:"service",support,edges:rs.map(v=>[v.id,v.row.mass]),duration:1,held_p:[0,0]});prefixRoots.push([id,row.mass]);}
 const originalWorlds=g.roots.queried.flatMap(([id])=>nodes[id].support);adapted.set(r.root_node,{kind:"affine",support:originalWorlds,edges:prefixRoots});
 ck("prefix_original_exact_contract",saved.duration_units===2&&saved.episode_deadline===11&&saved.postprefix_deadline===9&&saved.no_controller_during_common_prefix&&saved.prefix_fees_already_in_terminal_G_not_charged_twice&&eq(saved.P0_held,[0,0])&&Rids.size===32&&prefixRoots.length===32);
 const seen=new Set,stack=[r.root_node],terminalWorlds=[],kindCounts={},actionCounts={};let sumRoot=[zero,zero];
 while(stack.length){const id=stack.pop();if(seen.has(id))continue;seen.add(id);const n=w.nodes[id],orig=adapted.get(id);ck("witness_node_exists_and_kind",!!n&&!!orig&&n.node===id&&n.active&&n.kind===orig.kind);if(!n||!orig)continue;kindCounts[n.kind]=(kindCounts[n.kind]||0)+1;
  ck("witness_mass_and_risk",n.mass===orig.support.length&&n.minimal_error_mass.every((v,j)=>Number.isInteger(v)&&v>=0&&v<=n.mass&&feq(F(n.conditional_risk[j]),[BigInt(v),BigInt(n.mass)])));
  ck("witness_value_order",le(F(n.value[0]),F(n.value[1])));
  if(n.kind==="terminal"){terminalWorlds.push(...orig.support);ck("terminal_exact_original",n.child_capital.length===0&&n.selected_action===null&&eq(n.value,orig.value)&&n.conditional_risk.every((v,j)=>feq(F(v),F(orig.risk[j]))));continue;}
  const edges=n.kind==="choice"?[[orig.actions[n.selected_action],n.mass]]:orig.edges;
  if(n.kind==="choice"){ck("reachable_choice_action",n.selected_action===byGid[id]);actionCounts[n.selected_action]=(actionCounts[n.selected_action]||0)+1;}
  ck("witness_original_edges",n.child_capital.length===edges.length&&n.child_capital.every(v=>edges.some(([gid,m])=>gid===v.child&&m===v.mass)));
  let masses=0,errors=[0,0];for(const child of n.child_capital){const childW=w.nodes[child.child];ck("child_exact_capital",!!childW&&child.active&&child.mass===childW.mass&&eq(child.error_mass,childW.minimal_error_mass)&&feq(F(child.probability),[BigInt(child.mass),BigInt(n.mass)]));masses+=child.mass;errors=errors.map((e,j)=>e+child.error_mass[j]);stack.push(child.child);}
  ck("mass_error_conservation",masses===n.mass&&eq(errors,n.minimal_error_mass));
  if(n.kind==="choice")ck("zero_time_choice_value",eq(n.value,w.nodes[n.child_capital[0].child].value));
 }
 ck("reachable_closure_no_extra",seen.size===Object.keys(w.nodes).length&&kindCounts.affine===1);
 ck("same64_terminal_worlds_exactly_once",terminalWorlds.length===64&&new Set(terminalWorlds).size===64&&eq([...terminalWorlds].sort(),[...originalWorlds].sort()));
 const root=w.nodes[r.root_node];for(const row of root.child_capital){const v=w.nodes[row.child].value;for(let k=0;k<2;k++)sumRoot[k]=add(sumRoot[k],mul(F(v[k]),row.mass));}
 ck("root_affine_value_exact",sumRoot.every((v,j)=>feq(div(v,64),F(root.value[j])))&&eq(root.value,w.value_enclosure));

return{counts,failures,kindCounts,actionCounts,selected_nodes:seen.size,root_error_mass:w.root_error_mass};
};
