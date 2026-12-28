"use strict";
function runCountsQuotientReference() {
 const caps={cases:9,source_nodes:62,quotient_nodes:44,source_rows:61,quotient_rows:49,samples:61,rational_operations:100000,gcd_steps:1000000,q_entry_integer_bits:1024};
 const counts={rational_operations:0,gcd_steps:0,peak_q_entry_integer_bits:0,tree_row_evaluations:0,quotient_row_evaluations:0};
 const checks=[],cases=[];let first_error=null,current_case=null;
 const bits=x=>(x<0n?-x:x).toString(2).length;
 function Q(n,d=1n){
  n=BigInt(n);d=BigInt(d);if(++counts.rational_operations>caps.rational_operations)throw Error("rational_budget");
  if(d===0n)throw Error("zero_denominator");if(d<0n){n=-n;d=-d;}
  counts.peak_q_entry_integer_bits=Math.max(counts.peak_q_entry_integer_bits,bits(n),bits(d));
  if(counts.peak_q_entry_integer_bits>caps.q_entry_integer_bits)throw Error("integer_budget");
  let a=n<0n?-n:n,b=d;while(b){if(++counts.gcd_steps>caps.gcd_steps)throw Error("gcd_budget");const t=a%b;a=b;b=t;}
  return {n:n/a,d:d/a};
 }
 const add=(a,b)=>Q(a.n*b.d+b.n*a.d,a.d*b.d),sub=(a,b)=>Q(a.n*b.d-b.n*a.d,a.d*b.d);
 const mul=(a,b)=>Q(a.n*b.n,a.d*b.d),div=(a,b)=>Q(a.n*b.d,a.d*b.n);
 const eq=(a,b)=>a.n===b.n&&a.d===b.d,cmp=(a,b)=>{const t=a.n*b.d-b.n*a.d;return t<0n?-1:t>0n?1:0;};
 const repr=a=>a.n+"/"+a.d;
 const enc=x=>Array.isArray(x)?x.map(enc):x&&typeof x==="object"&&"n" in x&&"d" in x?repr(x):x&&typeof x==="object"?Object.fromEntries(Object.entries(x).map(([k,v])=>[k,enc(v)])):x;
 const ck=(id,pass)=>{checks.push({case:current_case,id,pass:!!pass});if(!pass)throw Error("check:"+id);};
 const need=(pass,code)=>{if(!pass)throw Error(code);};
 const zero=Q(0),one=Q(1),four=Q(4),lower=Q(-4),prefix=Q(1,8),plan=Q(1,32),service=Q(1,64);
 const actions=["emit","text","audio","image","video"];
 const cvec=h=>{const c=[0,0,0,0];for(const m of h)c[m]++;return c;};
 const bound=x=>cmp(x,lower)>=0&&cmp(x,zero)<=0;
 const phi=(E,m)=>{need(bound(m)&&cmp(E,one)>=0,"flow_domain");return div(mul(E,m),sub(one,div(mul(sub(E,one),m),four)));};
 const sameArray=(a,b)=>a.length===b.length&&a.every((x,i)=>x===b[i]);
 function build(orderSensitive=false){
  const g={nodes:[],rows:[],samples:[]};
  function node(kind,h){
   const r=h.length,c=cvec(h),clock=kind==="plan"?2*r:kind==="ready"?2*r+1:2*r+2;
   const cost=add(prefix,add(mul(Q(kind==="plan"?r:r+1),plan),mul(Q(kind==="terminal"?r+1:r),service)));
   const gross=kind!=="terminal"?null:r===0?Q(-2):r===1?(c[2]?Q(-1,2):Q(-3,2)):
      ((orderSensitive?h[0]===2:c[2]>0)?Q(-1):Q(-2));
   const index=g.nodes.length;
   g.nodes.push({index,kind,history:[...h],counts:c,r,clock,cost,gross,P:r===0?"p0":"p1",
    state_id:(kind==="terminal"?"terminal":"event")+":"+h.join(","),
    remaining_generation_macs:347648-8704*r-(kind==="terminal"?330240:0),rows:[],terminal_evidence:kind==="terminal"?["terminal-observation:"+h.join(",")]:[]});
   need(g.nodes.length<=caps.source_nodes,"source_node_cap");return index;
  }
  function edge(from,action,to,fee){
   const s={sample_id:"sample-"+g.samples.length,evidence:"sample-evidence-"+g.samples.length,from,to,outcome:"0"};
   const row={index:g.rows.length,from,action,to,duration:1,fee,samples:[s.sample_id]};
   need(g.nodes[to].clock===g.nodes[from].clock+1,"edge_clock");
   need(eq(g.nodes[to].cost,add(g.nodes[from].cost,fee)),"edge_cost");
   g.samples.push(s);g.rows.push(row);g.nodes[from].rows.push(row.index);
   need(g.rows.length<=caps.source_rows&&g.samples.length<=caps.samples,"source_row_cap");
  }
  const root=node("ready",[]),first=[],second=[];
  edge(root,"emit",node("terminal",[]),service);
  for(let a=0;a<4;a++){const h=[a],p=node("plan",h),r=node("ready",h);edge(p,"plan",r,plan);edge(root,actions[a+1],p,service);first.push({h,r});}
  for(const {h,r} of first){
   edge(r,"emit",node("terminal",h),service);
   for(let a=0;a<4;a++){const hh=[...h,a],p=node("plan",hh),rr=node("ready",hh);edge(p,"plan",rr,plan);edge(r,actions[a+1],p,service);second.push({h:hh,r:rr});}
  }
  for(const {h,r} of second)edge(r,"emit",node("terminal",h),service);
  return g;
 }
 function quotient(g){
  const q={nodes:[],rows:[],samples:[],source_to_node:[],source_to_row:[]},byNode=new Map(),byRow=new Map();
  for(const n of g.nodes){
   const key=n.kind+":"+n.counts.join(",");
   let index=byNode.get(key);
   if(index===undefined){index=q.nodes.length;byNode.set(key,index);q.nodes.push({...n,index,history:undefined,state_id:(n.kind==="terminal"?"terminal":"event")+":"+n.counts.join(","),rows:[],origins:[],terminal_evidence:[]});}
   const target=q.nodes[index];
   need(n.clock===target.clock&&eq(n.cost,target.cost)&&n.P===target.P&&n.remaining_generation_macs===target.remaining_generation_macs,"state_congruence");
   need((n.gross===null)===(target.gross===null),"terminal_kind");
   if(n.gross!==null)need(eq(n.gross,target.gross),"terminal_congruence");
   target.origins.push(n.index);target.terminal_evidence.push(...n.terminal_evidence);q.source_to_node[n.index]=index;
  }
  const sampleMap=new Map(g.samples.map(s=>[s.sample_id,s]));
  for(const row of g.rows){
   const from=q.source_to_node[row.from],to=q.source_to_node[row.to],key=from+":"+row.action;
   let index=byRow.get(key);
   if(index===undefined){index=q.rows.length;byRow.set(key,index);q.rows.push({...row,index,from,to,samples:[],origins:[]});q.nodes[from].rows.push(index);}
   const target=q.rows[index];
   need(to===target.to&&row.duration===target.duration&&eq(row.fee,target.fee),"row_pushforward_congruence");
   target.origins.push(row.index);q.source_to_row[row.index]=index;
   for(const id of row.samples){const s=sampleMap.get(id);need(!!s,"source_sample_missing");target.samples.push(id);
    q.samples.push({...s,from,to,source_from:s.from,source_to:s.to,source_row:row.index});}
  }
  for(const n of g.nodes)need(sameArray(n.rows.map(i=>g.rows[i].action),q.nodes[q.source_to_node[n.index]].rows.map(i=>q.rows[i].action)),"ordered_menu_congruence");
  return q;
 }
 function solve(g,profile,kind){
  const values=Array(g.nodes.length),selected=Array(g.nodes.length).fill(null),rowValues=Array(g.rows.length);
  for(let i=g.nodes.length-1;i>=0;i--){
   const n=g.nodes[i];
   if(n.kind==="terminal"){values[i]=sub(n.gross,n.cost);need(bound(values[i]),"terminal_domain");continue;}
   let best=null,chosen=null;
   for(const j of n.rows){const row=g.rows[j];need(row.to>i&&values[row.to]!==undefined,"topological_successor");
    const total=row.samples.length;let numerator=zero;
    for(let k=0;k<total;k++)numerator=add(numerator,values[row.to]);
    const mean=div(numerator,Q(total)),value=phi(profile[n.P],mean);rowValues[j]=value;
    counts[kind+"_row_evaluations"]++;
    if(best===null||cmp(value,best)>0){best=value;chosen=row.action;}
   }
   need(best!==null,"empty_menu");values[i]=best;selected[i]=chosen;
  }
  return {values,selected,rowValues};
 }
 function datasetSame(g,q){
  const a=[...g.samples].sort((x,y)=>x.sample_id.localeCompare(y.sample_id));
  const b=[...q.samples].sort((x,y)=>x.sample_id.localeCompare(y.sample_id));
  return a.length===b.length&&new Set(b.map(x=>x.sample_id)).size===b.length&&a.every((x,i)=>x.sample_id===b[i].sample_id&&x.evidence===b[i].evidence&&x.from===b[i].source_from&&x.to===b[i].source_to);
 }
 let graph=null,quotientGraph=null;
 try{
  graph=build();quotientGraph=quotient(graph);current_case="structure";
  ck("62_to_44_nodes",graph.nodes.length===62&&quotientGraph.nodes.length===44);
  ck("61_to_49_rows",graph.rows.length===61&&quotientGraph.rows.length===49);
  ck("all_61_samples_preserved",datasetSame(graph,quotientGraph)&&quotientGraph.samples.length===61);
  ck("37_single_and_12_double_rows",quotientGraph.rows.filter(r=>r.samples.length===1).length===37&&quotientGraph.rows.filter(r=>r.samples.length===2).length===12);
  ck("all_terminal_evidence_preserved",sameArray(graph.nodes.flatMap(n=>n.terminal_evidence).sort(),quotientGraph.nodes.flatMap(n=>n.terminal_evidence).sort()));
  for(const n of graph.nodes)if(n.kind==="terminal")ck("terminal_remaining_MAC_"+n.index,n.remaining_generation_macs===[17408,8704,0][n.r]);
  for(const row of graph.rows){const a=graph.nodes[row.from],b=graph.nodes[row.to],spent=row.action==="plan"?0:row.action==="emit"?330240:8704;
   ck("edge_generation_MAC_"+row.index,a.remaining_generation_macs-b.remaining_generation_macs===spent&&b.remaining_generation_macs>=0);}
  for(const n of graph.nodes)ck("rank_preserved_"+n.index,n.clock===quotientGraph.nodes[quotientGraph.source_to_node[n.index]].clock);
  for(const n of quotientGraph.nodes){
   if(n.kind==="ready"){const actual=n.rows.map(i=>quotientGraph.rows[i].action);ck("ready_menu_"+n.index,sameArray(actual,n.r<2?actions:["emit"]));}
   if(n.kind==="plan"){const row=quotientGraph.rows[n.rows[0]],next=quotientGraph.nodes[row.to];ck("Plan_preserves_state_id_"+n.index,n.state_id===next.state_id&&n.clock+1===next.clock&&eq(add(n.cost,plan),next.cost));}
  }
  for(const r of graph.rows){
   const qrow=quotientGraph.rows[quotientGraph.source_to_row[r.index]];
   ck("joint_pushforward_row_"+r.index,qrow.to===quotientGraph.source_to_node[r.to]&&qrow.duration===r.duration&&eq(qrow.fee,r.fee)&&qrow.samples.every(id=>quotientGraph.samples.find(s=>s.sample_id===id).outcome==="0"));
  }
  const profiles=[
   {id:"E_zero_flow",p0:Q(1),p1:Q(1)},
   {id:"E_uniform_5_4",p0:Q(5,4),p1:Q(5,4)},
   {id:"E_changed_P",p0:Q(5,4),p1:Q(3,2)},
   {id:"E_reverse_changed_P",p0:Q(3,2),p1:Q(5,4)},
   {id:"E_uniform_2",p0:Q(2),p1:Q(2)}
  ];
  for(const p of profiles){
   current_case=p.id;const a=solve(graph,p,"tree"),b=solve(quotientGraph,p,"quotient"),start=checks.length;
   for(const n of graph.nodes){const j=quotientGraph.source_to_node[n.index];ck("node_value_"+n.index,eq(a.values[n.index],b.values[j]));ck("ordered_choice_"+n.index,a.selected[n.index]===b.selected[j]);}
   for(const r of graph.rows)ck("action_value_"+r.index,eq(a.rowValues[r.index],b.rowValues[quotientGraph.source_to_row[r.index]]));
   ck("strict_root_image",a.selected[0]==="image"&&graph.nodes[0].rows.filter(j=>graph.rows[j].action!=="image").every(j=>cmp(a.values[0],a.rowValues[j])>0));
   const imageReady=graph.nodes.find(n=>n.kind==="ready"&&sameArray(n.history,[2]));
   ck("strict_image_then_emit",a.selected[imageReady.index]==="emit"&&imageReady.rows.filter(j=>graph.rows[j].action!=="emit").every(j=>cmp(a.values[imageReady.index],a.rowValues[j])>0));
   cases.push({id:p.id,profile:p,root:a.values[0],root_action:a.selected[0],image_ready:a.values[imageReady.index],image_ready_action:a.selected[imageReady.index],checks:checks.length-start,
     tree_values:a.values,tree_choices:a.selected,tree_action_values:a.rowValues,quotient_values:b.values,quotient_choices:b.selected,quotient_action_values:b.rowValues});
  }
  current_case="old_order_dependent_payoff_rejected";
  let rejected=null;try{quotient(build(true));}catch(e){rejected=e.message;}
  ck("exact_old_task_rejection",rejected==="terminal_congruence");
  cases.push({id:current_case,rejected,example:{first:"image,text",gross:"-1/1",second:"text,image",other_gross:"-2/1",same_counts:true}});
  current_case="noncommuting_hidden_state";
  const TA=2*(1+1),AT=2*1+1;
  ck("same_counts_different_state",TA===4&&AT===3&&TA!==AT);
  cases.push({id:current_case,start:1,text:"x+1",audio:"2*x",text_then_audio:TA,audio_then_text:AT,merge_allowed:false});
  current_case="observation_drop_is_not_optimization";
  const double=quotientGraph.rows.find(r=>r.samples.length===2),removed=double.samples[1];
  const damaged={...quotientGraph,samples:quotientGraph.samples.filter(s=>s.sample_id!==removed),
   rows:quotientGraph.rows.map(r=>r.index===double.index?{...r,samples:r.samples.filter(id=>id!==removed)}:r)};
  ck("damaged_row_is_self_consistent",damaged.rows[double.index].samples.length===1&&damaged.rows.every(r=>r.samples.every(id=>damaged.samples.some(s=>s.sample_id===id))));
  ck("other_rows_unchanged",damaged.rows.every((r,i)=>i===double.index||r===quotientGraph.rows[i]));
  ck("sample_drop_detected",!datasetSame(graph,damaged));
  const v=Q(-1);ck("deterministic_mean_does_not_detect_drop",eq(div(add(v,v),Q(2)),v));
  cases.push({id:current_case,removed_sample:removed,original_mass:double.samples.length,damaged_mass:damaged.rows[double.index].samples.length,mean_unchanged:true,source_integrity_preserved:false});
  current_case="fixed_block_overwrite_confluence";
  const grouped=new Map(),observations=[];
  for(let a=0;a<4;a++)for(let b=0;b<4;b++){
   const c=[0,0,0,0],latent=[0,0,0,0];
   for(const m of [a,b]){c[m]++;latent[m]=(m+1)*10+c[m];}
   const key=c.join(","),prior=grouped.get(key);if(prior)ck("block_confluence_"+a+"_"+b,sameArray(prior,latent));else grouped.set(key,latent);
   observations.push({history:[a,b],counts:c,latent});
  }
  ck("sixteen_histories_ten_block_states",observations.length===16&&grouped.size===10);
  cases.push({id:current_case,observations,actual_F32_encoder_executed:false,condition:"Only explicit history-independent per-block overwrite; provenance requires the same condition separately."});
  current_case="final";ck("fixed_case_count",cases.length===caps.cases);
  ck("exact_declared_row_work",counts.tree_row_evaluations===5*61&&counts.quotient_row_evaluations===5*49);
 }catch(e){first_error={case:current_case,message:e.message};}
 return enc({schema:"hepta.ndu.counts-quotient-reference.v1",complete:first_error===null,first_error,caps,counts,checks,cases,
  graph,quotient:quotientGraph,claims:{real_Rust_budget_test:false,H_calls:0,native_calls:0,encoder_calls:0,training:0,performance_claim:false},passed:checks.filter(c=>c.pass).length,failed:checks.filter(c=>!c.pass).length});
}
return runCountsQuotientReference();
