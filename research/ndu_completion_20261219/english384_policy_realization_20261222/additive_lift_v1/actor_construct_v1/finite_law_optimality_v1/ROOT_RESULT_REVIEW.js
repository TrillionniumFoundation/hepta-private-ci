// Root review of original finite-law result joins and strict dominance.
return function verify(result, dominance, graph, teacher, policy, lifecycle, ndu) {
 let checks=0;const need=(ok,label)=>{checks++;if(!ok)throw Error(label);};
 const canonical=x=>Array.isArray(x)?x.map(canonical):x&&typeof x==="object"?Object.fromEntries(Object.keys(x).sort().map(k=>[k,canonical(x[k])])):x;
 const same=(a,b)=>JSON.stringify(canonical(a))===JSON.stringify(canonical(b));
 const pair=x=>{need(Array.isArray(x)&&x.length===2&&x.every(s=>typeof s==="string"),"fraction shape");const n=BigInt(x[0]),d=BigInt(x[1]);need(d>0n,"positive denominator");return[n,d];};
 const cmp=(x,y)=>{const[a,b]=pair(x),[c,d]=pair(y),v=a*d-c*b;return v<0n?-1:v>0n?1:0;};
 const difference=(x,y,z)=>{const[a,b]=pair(x),[c,d]=pair(y),[e,f]=pair(z);return (a*d-c*b)*f===e*b*d;};
 need(result.complete&&result.first_error===null&&result.no_H_execution&&result.no_parameter_updates&&result.no_encoder_or_Reader_execution,"audit completion");
 need(Object.keys(result.scalar_nodes).length===3368&&Object.keys(graph.nodes).length===3368&&Object.keys(teacher.nodes).length===3368,"entire original graph");
 const counts={service:0,choice:0,terminal:0};let edges=0;
 for(const [id,n] of Object.entries(graph.nodes)){
  need(n.id===id&&n.complete&&Object.hasOwn(counts,n.kind),"original node");counts[n.kind]++;
  const computed=result.scalar_nodes[id],saved=teacher.nodes[id];
  for(const field of ["value","risk","mean_terminal_utility"])need(same(computed[field],saved[field]),"all scalar outputs "+id);
  if(n.kind==="service"){
   edges+=n.edges.length;const flat=[];
   for(const [child,mass]of n.edges){need(graph.nodes[child].support.length===mass,"physical child mass");flat.push(...graph.nodes[child].support);}
   need(new Set(flat).size===flat.length&&same(flat.slice().sort(),n.support.slice().sort()),"exact physical partition");
  }else if(n.kind==="choice"){
   edges+=Object.keys(n.actions).length;
   for(const child of Object.values(n.actions))need(same(graph.nodes[child].support,n.support),"action preserves conditional law");
  }
 }
 need(same(counts,{service:2144,choice:240,terminal:984})&&edges===3016,"independent structure counts");
 need(result.choice_intervals.length===240&&policy.rows.length===240,"all action bindings");
 const seen=new Set();let active=0,min=null;
 for(const row of result.choice_intervals){
  const n=graph.nodes[row.gid],q=teacher.nodes[row.gid].q_interval,a=row.selected;
  need(n.kind==="choice"&&!seen.has(n.id)&&n.legal[a]&&policy.by_gid[n.id]===a,"choice binding");seen.add(n.id);
  need(same(row.selected_lower,q[a][0]),"selected lower");
  let other=null;for(let b=0;b<4;b++)if(b!==a&&n.legal[b])if(other===null||cmp(q[b][1],other)>0)other=q[b][1];
  need(other!==null&&same(other,row.other_upper),"all other legal upper bounds");
  need(cmp(row.selected_lower,other)>0&&row.strict&&difference(row.selected_lower,other,row.strict_dominance_margin),"strict true-action dominance");
  if(min===null||cmp(row.strict_dominance_margin,min.strict_dominance_margin)<0)min=row;
  if(lifecycle.nodes[n.id]){active++;need(lifecycle.nodes[n.id].selected===a,"actual owner chose proved optimum");}
 }
 need(active===72&&same(min,dominance.minimum_strict_margin),"dominance minimum");
 need(Object.keys(lifecycle.nodes).length===400&&Object.keys(ndu.nodes).length===400&&Object.keys(result.baseline_nodes).length===400,"actual closure coverage");
 for(const [id,n]of Object.entries(lifecycle.nodes)){
  const original=graph.nodes[id];need(n.kind===original.kind&&same(n.state,original.state)&&same(n.events,original.events)&&same(n.support,original.support),"actual state and information");
  for(const field of ["value","risk","mean_terminal_utility"])need(same(result.baseline_nodes[id][field],ndu.nodes[id][field]),"original actual backward value");
  if(n.kind==="service")need(same(n.transitions,Object.fromEntries(original.edges))&&same(n.held_p,original.held_p)&&n.duration===original.duration,"same law/P/duration");
  if(n.kind==="choice")need(same(n.transitions,{[original.actions[String(n.selected)]]:n.support.length}),"actual committed child");
  if(n.kind==="terminal")need(Object.keys(n.transitions).length===0,"actual terminal");
 }
 need(lifecycle.worlds.length===64&&new Set(lifecycle.worlds.map(x=>x.world)).size===64&&lifecycle.worlds.every(x=>same(x.risk,[0,0])),"actual zero error mass");
 const c=result.conclusion,episode=ndu.episode.value;
 need(same(c.scalar_oracle_value,teacher.episode.queried.value)&&same(c.actual_incumbent_value,episode)&&same(result.baseline.episode.value,episode),"original root values");
 need(difference(episode[1],episode[0],["43",String(1n<<98n)])&&same(c.optimality_gap_upper,["43",String(1n<<98n)]),"value enclosure width");
 need(c.unresolved_choices.length===0&&c.reached_unresolved_choices.length===0,"no unresolved true-action comparison");
 for(const row of c.precommitted_fixed_program_comparisons){
  const upper=teacher.episode[row.program].value[1];
  need(row.strict&&cmp(episode[0],upper)>0&&difference(episode[0],upper,row.incumbent_lower_minus_program_upper),"all registered fixed alternatives");
 }
 need(c.precommitted_fixed_program_comparisons.length===10,"ten fixed alternatives");
 need(dominance.exact_finite_law_policy_optimality.true_incumbent_value_equals_nodewise_optimal_value&&same(dominance.exact_finite_law_policy_optimality.true_policy_regret,["0","1"]),"precise theorem interpretation");
 return {schema:"hepta.FIT64.finite-law-root-review.v1",accepted:true,checks,
  original_scalar_nodes:3368,original_actual_nodes:400,strict_action_comparisons:240,actual_choices:72,actual_worlds:64,
  true_regret:["0","1"],numerical_value_enclosure_width:["43",String(1n<<98n)],minimum_strict_action_margin:min.strict_dominance_margin,
  original_verifier_work:result.work,root_full_flow_reexecution:0,root_new_H:0,root_new_Reader:0,root_new_parameters:0,
  proof_review:"Positive conditional masses, same terminal assessment and monotone service maps give a valid nodewise bound. Strict action interval dominance plus actual closure backward induction attains that bound. Equal intervals alone are not used as proof of equality.",
  scope:"Original FIT64 law, observations, registered actions/programs, task/P inputs, fees and common clock.",
  full_multimodal_or_generalization_claim:false};
};
