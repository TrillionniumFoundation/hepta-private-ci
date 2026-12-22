function verifyJ3AdaptiveVertexExtension(extensionText,protocolText,originalResultText,resultText,pinText){
"use strict";
const extension=JSON.parse(extensionText),original=JSON.parse(originalResultText),ep=pinText(extensionText),op=pinText(originalResultText);
const cfg=JSON.parse(protocolText),result=JSON.parse(resultText),pp=pinText(protocolText);
let checked=0,lastActions=0,lastStates=0,rootActions=0,expectedPhysical=0;
const need=(v,k)=>{checked++;if(!v)throw Error(k);};
need(pp.git_blob==="f1cbde9e77db64345419abb6092453781ad4a38d","frozen protocol");
need(ep.git_blob==="05795519c3895d17dd723b910126774c08bf0aa4"&&op.git_blob==="4340c2315642a5358b03836acfe8335a8b65c735","frozen extension and unchanged original result");
need(JSON.stringify(result.input_pins)===JSON.stringify({extension:ep,base_protocol:pp,base_result:op}),"extension complete input identities");
function gcd(a,b){while(b!==0n){[a,b]=[b,a%b];}return a<0n?-a:a;}
function Q(a,b=1n){a=BigInt(a);b=BigInt(b);if(b===0n)throw Error("rational zero denominator");if(b<0n){a=-a;b=-b;}const d=gcd(a,b);return[a/d,b/d];}
const plus=(a,b)=>Q(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),times=(a,b)=>Q(a[0]*b[0],a[1]*b[1]),
 minus=(a,b)=>plus(a,[-b[0],b[1]]),over=(a,b)=>Q(a[0]*b[1],a[1]*b[0]),
 zero=Q(0),one=Q(1),square=a=>times(a,a),total=xs=>xs.reduce(plus,zero),
 sign=(a,b)=>{const v=a[0]*b[1]-b[0]*a[1];return v<0n?-1:v>0n?1:0;},
 equal=(a,b)=>sign(a,b)===0,pair=q=>q.map(String),read=p=>Q(p[0],p[1]),
 same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const H=q=>plus(times(Q(9,8),q),times(Q(1,64),times(square(q),q)));
const xOf=s=>s.x_grid.map(n=>Q(n,s.grid));
const phi=s=>minus(over(total(xOf(s)),Q(4)),Q(s.cost_units,s.cost_denominator));
const key=s=>s.x_grid.join(",")+"|"+s.budget+"|"+s.stages+"|"+s.cost_units;
function allAllocations(){
 const out=[];for(let a=0;a<5;a++)for(let b=0;b<5;b++)for(let c=0;c<5;c++)for(let d=0;d<5;d++)if(a+b+c+d===4)out.push([a,b,c,d]);return out;
}
const allocations=allAllocations(),uniform=[1,1,1,1],single=i=>[0,1,2,3].map(j=>j===i?4:0);
const allowed=m=>{need(m==="adaptive_vertex","only adaptive-vertex mode");return allocations.filter(k=>k.includes(4));};
const worlds={
 independent_bernoulli_half:Array.from({length:16},(_,v)=>[0,1,2,3].map(j=>Number((BigInt(v)>>BigInt(j))&1n))),
 common_bernoulli_half:[[0,0,0,0],[1,1,1,1]],
 balanced_two_of_four:Array.from({length:16},(_,v)=>[0,1,2,3].map(j=>Number((BigInt(v)>>BigInt(j))&1n))).filter(v=>v.filter(Boolean).length===2)
};
need(same(allocations,result.legal_allocations)&&allocations.length===35,"independent exhaustive allocation catalog");
function transitionData(s,k,eta){
 need(s.grid===1152&&s.cost_denominator===1024&&s.budget>=4&&s.stages>0,"exact public state/resource units");
 const e=read(eta.split("/")),off=over(minus(one,e),Q(3)),weights=k.map(n=>Q(n,4));
 const g=[0,1,2,3].map(i=>total(weights.map((w,j)=>times(i===j?e:off,w))));
 need(equal(total(g),one)&&g.every(v=>sign(v,zero)>=0&&sign(v,one)<=0),"independent shared stochastic mixing");
 const xs=xOf(s),increments=xs.map((x,j)=>times(minus(one,x),g[j]));
 const fee=Q(k.reduce((v,n,j)=>v+(j+1)*n,0),1024);
 return{xs,increments,fee};
}
function after(s,k,z,eta){
 const t=transitionData(s,k,eta),coordinates=t.xs.map((x,j)=>plus(x,times(t.increments[j],Q(z[j]))));
 const nums=coordinates.map(x=>{const n=x[0]*1152n;need(n%x[1]===0n,"rational reference transition on exact grid");return Number(n/x[1]);});
 const feeUnits=Number(t.fee[0]*1024n/t.fee[1]);
 const out={x_grid:nums,grid:1152,budget:s.budget-4,stages:s.stages-1,cost_units:s.cost_units+feeUnits,cost_denominator:1024};
 need(nums.every(n=>n>=0&&n<=1152)&&out.budget>=0&&out.stages>=0&&out.cost_units<=32,"four outputs and resource feasibility");
 need(sign(phi(out),zero)>=0&&sign(phi(out),one)<=0,"terminal utility domain");
 return out;
}
function analyticLastRhs(s,k,eta,law){
 const t=transitionData(s,k,eta),a=t.increments.map(x=>over(x,Q(4))),A=total(a),S=total(a.map(square));
 const mean=plus(minus(phi(s),t.fee),times(Q(1,2),A));
 const variance=law==="independent_bernoulli_half"?over(S,Q(4)):
 law==="common_bernoulli_half"?over(square(A),Q(4)):
 minus(over(S,Q(3)),over(square(A),Q(12)));
 need(sign(variance,zero)>=0,"independent full-covariance conditional variance");
 return minus(mean,over(variance,Q(4)));
}
const inverseMemo=new Map();
function atomBox(atom,bits){
 if(inverseMemo.has(atom+"@"+bits))return inverseMemo.get(atom+"@"+bits);
 const q=read(atom.slice(2).split("/"));need(sign(q,zero)>=0&&sign(q,one)<=0,"child atom domain");
 if(atom.startsWith("R:"))return[q,q];
 need(atom.startsWith("H:"),"only declared monotone inverse atom");
 const scale=2n**BigInt(bits);let a=0n,b=scale;
 while(b-a>1n){const mid=(a+b)/2n;if(sign(H(Q(mid,scale)),q)<=0)a=mid;else b=mid;}
 const lo=Q(a,scale),hi=equal(H(lo),q)?lo:Q(a+1n,scale);
 need(sign(H(lo),q)<=0&&sign(H(hi),q)>=0,"independent algebraic isolation");
 const box=[lo,hi];inverseMemo.set(atom+"@"+bits,box);return box;
}
function weightedCE(v,p){
 const mu=total(v.map((x,i)=>times(p[i],x)));
 return plus(total(v.map((x,i)=>times(p[i],minus(x,over(square(x),Q(4)))))),over(square(mu),Q(4)));
}
function polynomial(terms){
 const canonical=vs=>JSON.stringify(vs.sort()),make=()=>new Map();
 function insert(p,k,v){const c=plus(p.get(k)||zero,v);if(c[0])p.set(k,c);else p.delete(k);}
 function scale(p,c){const out=make();for(const[k,v]of p)insert(out,k,times(v,c));return out;}
 function addp(p,q){const out=new Map(p);for(const[k,v]of q)insert(out,k,v);return out;}
 function mult(p,q){const out=make();for(const[a,x]of p)for(const[b,y]of q)insert(out,canonical([...JSON.parse(a),...JSON.parse(b)]),times(x,y));return out;}
 let mean=make(),second=make();
 for(const t of terms){
  const v=make(),r=read(t.atom.slice(2).split("/"));
  if(t.atom.startsWith("R:"))insert(v,"[]",r);else insert(v,canonical([t.atom]),one);
  mean=addp(mean,scale(v,read(t.weight)));second=addp(second,scale(mult(v,v),read(t.weight)));
 }
 const out=addp(addp(mean,scale(second,Q(-1,4))),scale(mult(mean,mean),Q(1,4)));
 return JSON.stringify([...out].sort(([a],[b])=>a<b?-1:a>b?1:0).map(([k,v])=>[k,pair(v)]));
}

const scenarioByName=new Map(result.scenarios.map(s=>[s.name,s]));
need(scenarioByName.size===13&&result.scenarios.length===13,"unique complete 13-case extension");
const expectedScenarios=[];
function rootData(r,budget=r.budget){return{x_grid:r.x.map(p=>Number(BigInt(p[0])*1152n/BigInt(p[1]))),grid:1152,budget,stages:r.stages,cost_units:0,cost_denominator:1024};}
for(const eta of ["1/2","3/4","1/1"])for(const root of cfg.objective.root_contexts)expectedScenarios.push({name:"adaptive/eta/"+eta+"/"+root.name,eta,law:"independent_bernoulli_half",mode:"adaptive_vertex",root:rootData(root)});
for(const law of ["common_bernoulli_half","balanced_two_of_four"])expectedScenarios.push({name:"adaptive/correlation/"+law,eta:"3/4",law,mode:"adaptive_vertex",root:rootData(cfg.objective.root_contexts[0])});
for(const budget of [4,0])expectedScenarios.push({name:"adaptive/budget/"+budget,eta:"3/4",law:"independent_bernoulli_half",mode:"adaptive_vertex",root:rootData(cfg.objective.root_contexts[0],budget)});
need(same(allowed("adaptive_vertex"),extension.new_policy.productive_actions)&&same(result.adaptive_vertex_allocations,extension.new_policy.productive_actions),"all and only four whole-resource vertices");
const scenarios=[];
for(const spec of expectedScenarios){
 const s=scenarioByName.get(spec.name);need(s&&same(s.root,spec.root)&&s.eta===spec.eta&&s.law===spec.law&&s.strategy===spec.mode,"immutable scenario "+spec.name);
 const acts=allowed(spec.mode),world=worlds[spec.law],W=world.length,p=phi(s.root);
 if(s.root.budget<4||s.root.stages===0){
  need(s.chosen==="STOP"&&s.exact_terminal&&s.last_stage_table.length===0&&s.root_candidates.length===0&&same(s.value_interval,[pair(p),pair(p)])&&s.value_expression==="R:"+p[0]+"/"+p[1],"exact resource terminal");
  scenarios.push({name:s.name,root_action:"STOP",last_states:0,reference_actions:0,root_comparisons:0});continue;
 }
 need(!s.exact_terminal&&cfg.certificate.precision_bits.includes(s.certificate_bits),"nonterminal exact algebraic certificate");
 const table=new Map(s.last_stage_table.map(r=>[r.state_key,r]));
 need(table.size===s.last_stage_table.length,"no duplicate saved public state");
 let countedActions=0;
 for(const row of table.values()){
  lastStates++;need(key(row.state)===row.state_key&&row.state.stages<=1&&same(row.phi,pair(phi(row.state))),"true public last state and terminal payoff");
  const candidates=[{id:"STOP",rhs:H(phi(row.state))}];
  if(row.state.budget>=4&&row.state.stages>0)for(const k of acts){candidates.push({id:k.join(","),rhs:analyticLastRhs(row.state,k,s.eta,s.law)});lastActions++;countedActions++;expectedPhysical+=W;}
  let chosen=candidates[0];for(const r of candidates)if(sign(r.rhs,chosen.rhs)>0)chosen=r;
  const ties=candidates.filter(r=>equal(r.rhs,chosen.rhs)).map(r=>r.id),rest=candidates.filter(r=>!equal(r.rhs,chosen.rhs));
  let runner=null;for(const r of rest)if(runner===null||sign(r.rhs,runner)>0)runner=r.rhs;
  const atom=chosen.id==="STOP"?"R:"+row.phi.join("/"):"H:"+pair(chosen.rhs).join("/");
  need(row.chosen===chosen.id&&row.value_atom===atom&&same(row.comparison_rhs,pair(chosen.rhs)),"analytic conditional Bellman argmax "+row.state_key);
  need(row.candidate_count===candidates.length&&same(row.exact_ties,ties)&&same(row.runner_up_rhs,runner===null?null:pair(runner))&&same(row.strict_gap_rhs,runner===null?null:pair(minus(chosen.rhs,runner))),"entire last-stage rational optimality witness");
 }
 need(s.root_candidates.length===acts.length+1&&s.root_candidates[0].id==="STOP","complete root action list");
 const visited=new Set(),polyById=new Map();
 for(let index=0;index<s.root_candidates.length;index++){
  const row=s.root_candidates[index];
  if(index===0){
   need(row.k===null&&row.terms.length===0&&row.physical_child_states.length===0&&same(row.comparison_interval,[pair(H(p)),pair(H(p))]),"exact STOP comparison");
   polyById.set(row.id,JSON.stringify([["[]",pair(H(p))]]));continue;
  }
  const k=acts[index-1];rootActions++;expectedPhysical+=W;
  need(row.id===k.join(",")&&same(row.k,k),"all productive root controls exactly once");
  const next=world.map(z=>after(s.root,k,z,s.eta)),keys=next.map(key),groups=new Map();
  need(same(row.physical_child_states,keys),"every original joint chance world retains its public child");
  for(const id of keys){visited.add(id);const child=table.get(id);need(child,"complete child table");groups.set(child.value_atom,(groups.get(child.value_atom)||0)+1);}
  const terms=[...groups].sort(([a],[b])=>a<b?-1:a>b?1:0).map(([atom,n])=>({atom,weight:pair(Q(n,W))}));
  need(same(terms,row.terms),"all alias chance mass conserved without hidden-innovation action");
  const boxes=terms.map(t=>atomBox(t.atom,s.certificate_bits)),weights=terms.map(t=>read(t.weight));
  const bounds=[weightedCE(boxes.map(b=>b[0]),weights),weightedCE(boxes.map(b=>b[1]),weights)];
  need(sign(bounds[0],bounds[1])<=0&&same(row.comparison_interval,bounds.map(pair)),"independent full recursive CE enclosure");
  polyById.set(row.id,polynomial(terms));
 }
 need(visited.size===table.size&&[...table.keys()].every(k=>visited.has(k)),"exact reachable state table, no omitted or invented states");
 const chosen=s.root_candidates.find(r=>r.id===s.chosen);need(chosen,"selected legal root action");
 const chosenPoly=polyById.get(chosen.id),lo=read(chosen.comparison_interval[0]),hi=read(chosen.comparison_interval[1]);
 const tieIds=[];
 for(const row of s.root_candidates){
  const tied=polyById.get(row.id)===chosenPoly;
  need(tied===row.tied_with_selected,"exact root polynomial tie flag");
  if(tied){tieIds.push(row.id);need(row.strict_selected_gap===null,"exact tie has no invented strict gap");}
  else {const gap=minus(lo,read(row.comparison_interval[1]));need(sign(gap,zero)>0&&same(pair(gap),row.strict_selected_gap),"strict independently certified root optimum");}
 }
 need(same(tieIds,s.exact_root_ties)&&s.chosen===tieIds[0],"frozen exact tie representative");
 const [vl,vu]=s.value_interval.map(read);
 if(s.chosen==="STOP")need(equal(vl,p)&&equal(vu,p)&&s.value_expression==="R:"+pair(p).join("/"),"STOP value has no continuation transform");
 else need(sign(H(vl),lo)<=0&&sign(H(vu),hi)>=0&&sign(vl,zero)>=0&&sign(vu,one)<=0&&s.value_expression==="H("+chosenPoly+")","root algebraic value bracket and exact expression");
 need(s.counts.legal_allocations===acts.length&&s.counts.physical_root_worlds===acts.length*W&&s.counts.distinct_child_states===table.size,"complete enumeration counters");
 scenarios.push({name:s.name,root_action:s.chosen,last_states:table.size,reference_actions:countedActions,root_comparisons:acts.length+1});
}
function verifyGlobal(g,sourceMap=scenarioByName){
 const rows=g.scenario_names.map(name=>{const row=sourceMap.get(name);need(row,"known certified root in global objective");return row;});
 const value=[0,1].map(i=>over(total(rows.map(r=>read(r.value_interval[i]))),Q(rows.length)));
 need(same(g.value_interval,value.map(pair))&&g.exact_expression_multiset===JSON.stringify(rows.map(r=>r.value_expression).sort()),"global root mean and exact identity");
 return value;
}
function relation(a,b){
 if(a.exact_expression_multiset===b.exact_expression_multiset)return{order:0,kind:"exact expression identity",gap:["0","1"]};
 const positive=minus(read(a.value_interval[0]),read(b.value_interval[1]));
 if(sign(positive,zero)>0)return{order:1,kind:"strict rational separation",gap:pair(positive)};
 const negative=minus(read(b.value_interval[0]),read(a.value_interval[1]));
 need(sign(negative,zero)>0,"global separation must be strict or exact");
 return{order:-1,kind:"strict rational separation",gap:pair(negative)};
}
const originalMap=new Map(original.scenarios.map(s=>[s.name,s]));
need(same(result.primary.original_globals,original.primary.global_results),"original baseline records untouched");
for(const g of result.primary.original_globals)verifyGlobal(g,originalMap);
const gs=result.shared_finite_training.candidate_global_results;
need(gs.length===3&&same(gs.map(g=>g.label),["adaptive/eta/1/2","adaptive/eta/3/4","adaptive/eta/1/1"]),"one global fixed eta for each candidate");
for(const g of gs){
 verifyGlobal(g);
 const e=g.label.slice("adaptive/eta/".length);
 need(same(g.scenario_names,cfg.objective.root_contexts.map(r=>"adaptive/eta/"+e+"/"+r.name)),"same three root labels and global weights");
}
const adaptive=gs[1],full=original.primary.global_results.find(g=>g.label==="primary/feedback"),uni=original.primary.global_results.find(g=>g.label==="primary/uniform");
need(result.primary.fixed_eta==="3/4"&&result.primary.law==="independent_bernoulli_half"&&same(result.primary.adaptive_global,adaptive),"frozen primary setting and global");
need(same(result.primary.all35_vs_adaptive,relation(full,adaptive))&&result.primary.all35_vs_adaptive.order>=0,"strong baseline comparison at the same fixed model");
const fixed=original.primary.global_results.filter(g=>/^primary\/single[0-3]$/.test(g.label));
const fixedExpected=fixed.map(g=>({candidate:g.label,...relation(adaptive,g)}));
need(fixedExpected.length===4&&fixedExpected.every(r=>r.order>=0)&&same(result.primary.adaptive_vs_fixed_single,fixedExpected),"state-adaptive vertices versus all four fixed baselines");
need(same(result.primary.adaptive_vs_uniform,relation(adaptive,uni)),"uniform comparison retains whichever certified sign occurs");
let best=gs[0];for(const g of gs)if(relation(g,best).order>0)best=g;
const selected={selected:best.label,value_interval:best.value_interval,witnesses:gs.map(g=>({candidate:g.label,...relation(best,g)}))};
need(same(result.shared_finite_training.selection,selected),"independent three-candidate shared-eta selection");
need(same(result.shared_finite_training.original_all35_selection,original.shared_finite_training.selection),"original all35 selected theta record untouched");
const originalSelected=original.shared_finite_training.candidate_global_results.find(g=>g.label===original.shared_finite_training.selection.selected);
verifyGlobal(originalSelected,originalMap);
need(same(result.shared_finite_training.all35_vs_selected_adaptive,relation(originalSelected,best))&&result.shared_finite_training.all35_vs_selected_adaptive.order>=0,"shared finite family containment comparison");
function singleton(s,label){return{label,scenario_names:[s.name],value_interval:s.value_interval,exact_expression_multiset:JSON.stringify([s.value_expression])};}
need(result.case_comparisons.length===13,"all paired root comparisons retained");
const perCase=[];
for(let i=0;i<expectedScenarios.length;i++){
 const s=scenarioByName.get(expectedScenarios[i].name),old=original.scenarios.filter(o=>o.strategy==="feedback"&&o.eta===s.eta&&o.law===s.law&&same(o.root,s.root));
 need(old.length===1,"unique original fixed-kernel all35 comparison");
 const o=old[0],comparison=relation(singleton(o,"old"),singleton(s,"new"));
 need(comparison.order>=0,"rootwise containment");
 let branches=null;
 if(o.chosen===s.chosen&&s.chosen!=="STOP"&&!s.exact_terminal){
  const oc=o.root_candidates.find(r=>r.id===o.chosen),nc=s.root_candidates.find(r=>r.id===s.chosen);
  need(same(oc.physical_child_states,nc.physical_child_states),"same selected root innovation outcomes");
  const states=[...new Set(oc.physical_child_states)];
  branches=states.map(id=>{
   const count=oc.physical_child_states.filter(k=>k===id).length;
   const a=o.last_stage_table.find(r=>r.state_key===id),b=s.last_stage_table.find(r=>r.state_key===id);
   need(a&&b,"both policies have the exact same public child");
   const gap=minus(read(a.comparison_rhs),read(b.comparison_rhs));need(sign(gap,zero)>=0,"exact conditional action-set containment");
   return{state_key:id,world_count:count,world_probability:pair(Q(count,oc.physical_child_states.length)),
    all35_chosen:a.chosen,adaptive_vertex_chosen:b.chosen,all35_comparison_rhs:a.comparison_rhs,
    adaptive_comparison_rhs:b.comparison_rhs,exact_rhs_gap:pair(gap),strict:sign(gap,zero)>0};
  });
 }
 const expected={scenario:s.name,original_scenario:o.name,eta:s.eta,law:s.law,root:s.root,
  all35_value_interval:o.value_interval,adaptive_vertex_value_interval:s.value_interval,
  all35_root_action:o.chosen,adaptive_vertex_root_action:s.chosen,all35_vs_adaptive:comparison,
  shared_selected_root_branches:branches};
 need(same(result.case_comparisons[i],expected),"entire paired conditional-policy witness");
 perCase.push({name:s.name,order:comparison.order,gap_lower:comparison.gap,full_root:o.chosen,restricted_root:s.chosen,
  strict_shared_root_child_states:branches===null?null:branches.filter(b=>b.strict).length});
}
need(lastActions===result.audit.last_action_scores&&lastStates===result.audit.last_state_solves&&rootActions===result.audit.root_action_scores&&expectedPhysical===result.audit.transitions&&expectedPhysical===result.audit.physical_worlds,"whole independently reconstructed action and world counts");
need(result.original_engine==="eefb115b1d8a0ddd351256c613279c5dbee3620f"&&result.scope.neural_model_calls===0&&result.scope.native_calls===0&&result.scope.H_calls===0&&result.scope.refs_changed===0&&result.scope.original_J1_J2_J3_unchanged===true&&result.scope.new_fixed22e9_semantic_coverage===0,"scope: exact finite extension only");
return{schema:"hepta.j3.adaptive-vertex-extension.certificate-check.v1",passed:true,checks:checked,
 input_pins:{extension:ep,base_protocol:pp,base_result:op,result:pinText(resultText)},
 scenarios,case_relations:perCase,primary_all35_vs_adaptive:result.primary.all35_vs_adaptive,
 selected_shared_eta:result.shared_finite_training.selection.selected,
 all35_vs_selected_adaptive:result.shared_finite_training.all35_vs_selected_adaptive,
 reference:{last_states:lastStates,last_action_scores:lastActions,root_action_scores:rootActions,physical_outcomes_accounted:expectedPhysical,
 last_stage_method:"Independent full-covariance analytic mean/variance formula for the four allowed allocations.",
 recursive_method:"Independent rational transitions, all chance-world alias masses, cubic root isolation and canonical polynomial comparison.",
 global_method:"Same root weights and shared eta; restricted policy may switch vertices at every public state."},
 authorship:"Engine and alternate-formula checker have the same author; independent implementation is not a second-person peer review.",
 scope:"This frozen finite scalar proxy only; no neural, media, native, H, ref or real quality-gate result."};
}
