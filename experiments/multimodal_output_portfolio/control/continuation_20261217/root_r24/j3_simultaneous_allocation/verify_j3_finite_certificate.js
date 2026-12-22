function verifyJ3FiniteCertificate(protocolText,resultText,pinText){
"use strict";
const cfg=JSON.parse(protocolText),result=JSON.parse(resultText),pp=pinText(protocolText);
let checked=0,lastActions=0,lastStates=0,rootActions=0,expectedPhysical=105;
const need=(v,k)=>{checked++;if(!v)throw Error(k);};
need(pp.git_blob==="f1cbde9e77db64345419abb6092453781ad4a38d","frozen protocol");
need(JSON.stringify(result.protocol)===JSON.stringify(pp),"result protocol complete identity");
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
const allowed=m=>m==="feedback"?allocations:m==="uniform"?[uniform]:[single(Number(m.slice(6)))];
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
need(scenarioByName.size===result.scenarios.length&&result.scenarios.length===40,"unique complete 40 scenario catalog");
const modes=["feedback","uniform","single0","single1","single2","single3"],expectedScenarios=[];
function rootData(r,budget=r.budget){return{x_grid:r.x.map(p=>Number(BigInt(p[0])*1152n/BigInt(p[1]))),grid:1152,budget,stages:r.stages,cost_units:0,cost_denominator:1024};}
for(const mode of modes)for(const root of cfg.objective.root_contexts)expectedScenarios.push({name:"primary/"+mode+"/"+root.name,eta:"3/4",law:"independent_bernoulli_half",mode,root:rootData(root)});
for(const eta of ["1/2","1/1"])for(const root of cfg.objective.root_contexts)expectedScenarios.push({name:"theta/"+eta+"/"+root.name,eta,law:"independent_bernoulli_half",mode:"feedback",root:rootData(root)});
for(const law of ["common_bernoulli_half","balanced_two_of_four"])for(const mode of modes)expectedScenarios.push({name:"correlation/"+law+"/"+mode,eta:"3/4",law,mode,root:rootData(cfg.objective.root_contexts[0])});
for(const budget of [4,0])for(const mode of ["feedback","uniform"])expectedScenarios.push({name:"budget/"+budget+"/"+mode,eta:"3/4",law:"independent_bernoulli_half",mode,root:rootData(cfg.objective.root_contexts[0],budget)});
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
function verifyGlobal(g){
 const rows=g.scenario_names.map(name=>{const row=scenarioByName.get(name);need(row,"known certified root in global objective");return row;});
 const value=[0,1].map(i=>over(total(rows.map(r=>read(r.value_interval[i]))),Q(rows.length)));
 need(same(g.value_interval,value.map(pair))&&g.exact_expression_multiset===JSON.stringify(rows.map(r=>r.value_expression).sort()),"global root mean and exact identity");
 return value;
}
const globalRows=[...result.primary.global_results,...result.shared_finite_training.candidate_global_results,...result.correlation_experiments.flatMap(x=>x.strategies)];
for(const g of globalRows)verifyGlobal(g);
const globalMap=new Map(globalRows.map(g=>[g.label,g]));
function relation(a,b){
 if(a.exact_expression_multiset===b.exact_expression_multiset)return{order:0,kind:"exact expression identity",gap:["0","1"]};
 const positive=minus(read(a.value_interval[0]),read(b.value_interval[1]));
 if(sign(positive,zero)>0)return{order:1,kind:"strict rational separation",gap:pair(positive)};
 const negative=minus(read(b.value_interval[0]),read(a.value_interval[1]));
 need(sign(negative,zero)>0,"global separation must be strict or exact");
 return{order:-1,kind:"strict rational separation",gap:pair(negative)};
}
const primaryFeedback=globalMap.get("primary/feedback");
for(const witness of result.primary.feedback_vs_baselines)need(same(witness,{candidate:witness.candidate,...relation(primaryFeedback,globalMap.get(witness.candidate))}),"global feedback baseline certificate");
for(const group of result.correlation_experiments)for(const witness of group.feedback_comparisons)need(same(witness,{candidate:witness.candidate,...relation(globalMap.get(group.law+"/feedback"),globalMap.get(witness.candidate))}),"joint-law feedback baseline certificate");
for(const selection of [result.primary.best_fixed_single_modality,result.shared_finite_training.selection]){
 const best=globalMap.get(selection.selected);need(best&&same(selection.value_interval,best.value_interval),"selected global candidate");
 for(const witness of selection.witnesses)need(witness.order>=0&&same(witness,{candidate:witness.candidate,...relation(best,globalMap.get(witness.candidate))}),"finite global selection exact witness");
}

function fullMoments(vectors){
 const n=Q(vectors.length),dim=vectors[0].length,mu=[...Array(dim)].map((_,j)=>over(total(vectors.map(v=>v[j])),n));
 const cov=[...Array(dim)].map((_,i)=>[...Array(dim)].map((_,j)=>minus(over(total(vectors.map(v=>times(v[i],v[j]))),n),times(mu[i],mu[j]))));
 return{mu,cov};
}
const probe=rootData(cfg.objective.root_contexts[0],4),eta="3/4";
for(const row of result.one_step_covariance){
 const ws=worlds[row.law],next=ws.map(z=>after(probe,uniform,z,eta)),xs=next.map(xOf),ms=fullMoments(xs),zs=fullMoments(ws.map(z=>z.map(n=>Q(n))));
 const rewards=next.map(phi),rm=fullMoments(rewards.map(x=>[x])),CE=minus(rm.mu[0],over(rm.cov[0][0],Q(4)));
 need(same(row.allocation,uniform)&&row.physical_worlds===ws.length&&same(row.mean_outputs,ms.mu.map(pair))&&same(row.output_covariance,ms.cov.map(r=>r.map(pair)))&&same(row.joint_innovation_covariance,zs.cov.map(r=>r.map(pair))),"whole actual joint covariance from independent enumeration");
 need(same(row.terminal_mean,pair(rm.mu[0]))&&same(row.terminal_variance,pair(rm.cov[0][0]))&&same(row.terminal_CE,pair(CE))&&same(row.utility_interval,atomBox("H:"+pair(CE).join("/"),80).map(pair)),"full one-step payoff and algebraic utility");
}
need(result.one_step_covariance.length===3&&new Set(result.one_step_covariance.map(r=>r.law)).size===3,"three complete same-marginal covariance experiments");
const ws=worlds.independent_bernoulli_half,port=ws.map(z=>phi(after(probe,uniform,z,eta))),
pot=ws.map(z=>[0,1,2,3].map(m=>phi(after(probe,single(m),z,eta))));
for(let i=0;i<ws.length;i++)need(equal(port[i],over(total(pot[i]),Q(4))),"pointwise simultaneous joint generation identity");
const pm=fullMoments(port.map(x=>[x])),lm=fullMoments(pot.flat().map(x=>[x])),potm=fullMoments(pot);
const pc=minus(pm.mu[0],over(pm.cov[0][0],Q(4))),lc=minus(lm.mu[0],over(lm.cov[0][0],Q(4))),contrast=result.simultaneous_vs_lottery;
need(equal(pm.mu[0],lm.mu[0])&&sign(pm.cov[0][0],lm.cov[0][0])<0,"same mean, different physical chance law");
need(same(contrast.mean,pair(pm.mu[0]))&&same(contrast.simultaneous_variance,pair(pm.cov[0][0]))&&same(contrast.lottery_variance,pair(lm.cov[0][0]))&&same(contrast.simultaneous_CE,pair(pc))&&same(contrast.lottery_CE,pair(lc))&&same(contrast.exact_CE_gap,pair(minus(pc,lc)))&&same(contrast.potential_return_covariance,potm.cov.map(r=>r.map(pair))),"whole independent portfolio/lottery distinction");
const e=result.joint_forward_example,original=rootData(cfg.objective.root_contexts[0]),next=after(original,uniform,[1,1,1,1],eta);
need(same(e.next_state,next)&&same(e.observation,next)&&same(e.four_outputs,xOf(next).map(pair)),"actual complete four-output interface");
const rr=e.resource_receipt;
need(same(rr.allocation_counts,uniform)&&same(rr.allocation_weights,uniform.map(x=>pair(Q(x,4))))&&same(rr.per_modality_work,uniform)&&rr.total_work===4&&rr.remaining_budget_before===8&&rr.remaining_budget_after===4,"actual simultaneous work accounting");
need(same(rr.per_modality_fee,[1,2,3,4].map(n=>pair(Q(n,1024))))&&same(rr.fee_increment,pair(Q(10,1024)))&&same(rr.accumulated_fee_before,["0","1"])&&same(rr.accumulated_fee_after,pair(Q(10,1024))),"all four actual modality fees");
need(lastActions===result.audit.last_action_scores&&lastStates===result.audit.last_state_solves&&rootActions===result.audit.root_action_scores&&expectedPhysical===result.audit.transitions&&expectedPhysical===result.audit.physical_worlds,"independent complete finite evaluation counts");
need(result.invalid_contract_cases_rejected===4&&result.scope.neural_model_calls===0&&result.scope.native_calls===0&&result.scope.H_calls===0&&result.scope.refs_changed===0&&!result.scope.original_J1_J2_registration_or_results_changed,"no native/neural/ref claim");
return{schema:"hepta.j3.independent-finite-certificate-check.v1",passed:true,checks:checked,
 input_pins:{protocol:pp,result:pinText(resultText)},scenarios:scenarios,
 reference:{last_states:lastStates,last_action_scores:lastActions,root_action_scores:rootActions,physical_outcomes_accounted:expectedPhysical,
  last_stage_method:"Independently derived covariance closed form, not the optimizer's explicit world-sum moment arithmetic.",
  recursive_method:"Independent rational matrix transition, full chance-mass reconstruction, rational cubic isolation, CE polynomial and strict argmax witnesses.",
  finite_global_method:"All declared shared-eta candidates and fixed control baselines checked against equal-weight root means."},
 exact_simultaneous_lottery_gap:pair(minus(pc,lc)),
 scope:"Verifies this frozen finite toy result. No neural/native execution, shared-neural optimality, codec realism or real resource calibration is established."};
}
