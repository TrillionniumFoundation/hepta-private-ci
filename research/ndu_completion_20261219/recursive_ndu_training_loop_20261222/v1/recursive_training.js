"use strict";
function recursiveTrainingProfile(inputText) {
 const W={guards:0,integer:0,rational:0,gcd_iterations:0,comparisons:0,max_bits:0,
  programs:0,state_events:0,refines:0,emits:0,terminal_atoms:0,risk_terms:0,
  capital_checks:0,phi_calls:0,critic_updates:0,actor_updates:0,bound_rows:0};
 const CAPS={guards:200000,integer:200000,rational:20000,gcd_iterations:200000,
  comparisons:40000,programs:3,state_events:24,refines:2,emits:4,
  terminal_atoms:24,risk_terms:24,capital_checks:24,phi_calls:128,
  critic_updates:3,actor_updates:2,bound_rows:2};
 const out={schema:"hepta.recursive-training.result.v1",complete:false,accepted:false,
  first_error:null,phase:"admission",case_id:null,work:W,prefix:[],
  model:null,programs:[],columns:[],capital:[],critic:null,actor:null,
  counterexample:[],comparison:[],result:null};
 function count(k){if(W[k]>=CAPS[k])throw Error("cap_"+k);W[k]++;}
 function need(ok,msg){count("guards");if(!ok)throw Error(msg);}
 function bit(n){const k=(n<0n?-n:n).toString(2).length;
  W.max_bits=Math.max(W.max_bits,k);need(k<=128,"integer_128bit_before_reduction");return n;}
 function op(f,a,b){count("integer");return bit(f(a,b));}
 const im=(a,b)=>op((x,y)=>x*y,a,b),ia=(a,b)=>op((x,y)=>x+y,a,b);
 function R(n,d=1n){
  count("rational");bit(n);bit(d);need(d>0n,"positive_denominator");
  let a=n<0n?-n:n,b=d;
  while(b!==0n){count("gcd_iterations");const t=op((x,y)=>x%y,a,b);a=b;b=t;}
  return[op((x,y)=>x/y,n,a),op((x,y)=>x/y,d,a)];
 }
 function Q(s){
  need(typeof s==="string"&&s.length<=78&&/^-?(0|[1-9][0-9]*)(\/[1-9][0-9]*)?$/.test(s),"rational_literal");
  const p=s.split("/");return R(BigInt(p[0]),p.length===2?BigInt(p[1]):1n);
 }
 const neg=a=>[bit(-a[0]),a[1]];
 const add=(a,b)=>R(ia(im(a[0],b[1]),im(b[0],a[1])),im(a[1],b[1]));
 const sub=(a,b)=>add(a,neg(b));
 const mul=(a,b)=>R(im(a[0],b[0]),im(a[1],b[1]));
 function cmp(a,b){count("comparisons");const x=im(a[0],b[1]),y=im(b[0],a[1]);return x<y?-1:x>y?1:0;}
 const abs=a=>a[0]<0n?neg(a):a;
 const txt=a=>a[1]===1n?String(a[0]):String(a[0])+"/"+String(a[1]);
 const texts=a=>a.map(txt);
 function event(name,data){need(out.prefix.length<32,"prefix_cap");out.prefix.push({name,data});}
 try{
  need(typeof inputText==="string"&&inputText.length<=4096,"input_string_cap");
  need(/^[\x09\x0a\x0d\x20-\x7e]*$/.test(inputText),"ascii_input");
  const input=JSON.parse(inputText);
  need(input&&typeof input==="object"&&!Array.isArray(input),"input_object");
  const expectedKeys=["actor_step","case_id","critic_step","mode","objective_id","schema","state_profile","utility_scale"];
  const keys=Object.keys(input).sort();
  need(JSON.stringify(keys)===JSON.stringify(expectedKeys),"input_fields");
  need(typeof input.case_id==="string"&&/^[A-Z][0-9]$/.test(input.case_id),"case_identity");
  out.case_id=input.case_id;
  need(input.schema==="hepta.recursive-training.input.v1","input_schema");
  event("input_identified",{case_id:input.case_id,mode:input.mode});
  need(input.state_profile==="full-history-P-budget-paid-completion-v1","state_interface_exact");
  need(input.objective_id==="fixed-correctness-mean-v1"&&input.utility_scale==="1","fixed_external_objective");
  need(input.mode==="evaluation_counterexample"||input.mode==="one_update","mode");
  need(input.mode==="evaluation_counterexample"?
   input.critic_step==="0"&&input.actor_step==="0":
   input.critic_step==="1"&&(input.actor_step==="0"||input.actor_step==="1"),"fixed_update_rule");
  const Z=Q("0"),O=Q("1"),H=Q("1/2"),Q4=Q("1/4"),LIP=Q("3/2"),TWO=Q("2");
  const sum=a=>a.reduce(add,Z);
  function unit(x){need(cmp(x,Z)>=0&&cmp(x,O)<=0,"common_value_box");return x;}
  function phi(p,y){
   count("phi_calls");need(cmp(p,neg(O))>=0&&cmp(p,O)<=0,"preference_box");unit(y);
   return unit(add(y,mul(mul(add(O,p),Q4),sub(mul(y,y),y))));
  }
  function halfLoss(x,y){
   need(x.length===y.length&&x.length<=3,"loss_shape");
   return mul(H,sum(x.map((v,i)=>{const d=sub(v,y[i]);return mul(d,d);})));
  }
  const laws=[{id:"mu0",p:[Q("1/2"),Q("1/2")]},{id:"mu1",p:[Q("3/4"),Q("1/4")]}];
  laws.forEach(k=>need(cmp(sum(k.p),O)===0&&k.p.every(p=>cmp(p,Z)>0),"root_law"));
  const ps=[
   {id:"L",p:Q4,errors:[[1,1],[1,0]]},
   {id:"R",p:neg(Q4),errors:[[0,1],[0,0]]},
   {id:"abstain",p:Z,errors:[[1,1],[1,1]]}
  ];
  out.model={subject:"Episode",objective:input.objective_id,utility_scale:"1",
   training_law:"mu0",evaluation_laws:laws.map(k=>({id:k.id,weights:texts(k.p)})),
   tuple_order:["root","Lchild","Rchild"],baseline:"L",
   visible_before_terminal:"exact progress/P/resources/paid/completion only; no world or labels",
   frozen_parameter_groups:["encoder","forward","decoder","P_coefficients","utility_driver","terminal"],
   outcome_table:ps.map(p=>({program:p.id,errors:p.errors.map(e=>e.slice())})),
   model_defect:"0",model_defect_reason:"This finite mathematical model is defined exactly here; not estimated from data.",
   physical_price:null,real_task_data:false,convex_U_claim:false};
  out.phase="exact_physical_programs";
  for(const p of ps){
   count("programs");
   const s={P:Z,H:[0,0],used:[0,0],held:[0,0],remaining:[1,2],paid:0,done:0,clock:Z};
   const trace=[];
   function snap(name){
    count("state_events");
    for(let j=0;j<2;j++)need(s.used[j]>=0&&s.held[j]>=0&&s.remaining[j]>=0&&
     s.used[j]+s.held[j]+s.remaining[j]===[1,2][j],"exact_resource_conservation");
    need((s.done&~s.paid)===0,"completion_requires_paid");
    trace.push({name,P:txt(s.P),H:s.H.slice(),used:s.used.slice(),held:s.held.slice(),
     remaining:s.remaining.slice(),paid:s.paid,done:s.done,clock:txt(s.clock)});
    out.current_program={program:p.id,trace:trace.slice()};
   }
   snap("start");
   if(p.id!=="abstain"){
    need(s.remaining[0]>=1&&s.remaining[1]>=2,"refine_and_future_emit_reserve");
    s.remaining[0]--;s.held[0]++;snap("refine_reserved");
    count("refines");s.used[0]++;s.held[0]--;s.H[p.id==="L"?0:1]++;s.P=p.p;s.clock=O;snap("refine_complete");
    for(let j=0;j<2;j++){
     need(s.remaining[1]>=1&&(s.paid&(1<<j))===0,"emit_reserve_once");
     s.remaining[1]--;s.held[1]++;snap("emit_"+j+"_reserved");
     count("emits");s.used[1]++;s.held[1]--;s.paid|=1<<j;s.done|=1<<j;s.clock=add(s.clock,Q4);
     snap("emit_"+j+"_complete");
    }
    need(s.paid===3&&s.done===3&&cmp(s.clock,Q("3/2"))===0,"complete_paid_pair");
   }
   snap("terminal");
   out.programs.push({program:p.id,kind:p.id==="abstain"?"abstain":"success",trace,
    final_state:trace[trace.length-1],errors_by_world:p.errors.map(e=>e.slice())});
  }
  event("physical_catalogue_complete",{programs:3,refines:W.refines,emits:W.emits});
  out.phase="joint_kernel_and_risks";
  const cols=[];
  for(const k of laws){
   const row=[];
   for(const p of ps){
    const g=p.errors.map(e=>{count("terminal_atoms");return sub(O,mul(H,Q(String(e[0]+e[1]))));});
    let child=null,value=Z;
    if(p.id!=="abstain"){child=sum(k.p.map((mass,i)=>mul(mass,phi(p.p,g[i]))));value=phi(Z,child);}
    const risk=[0,1].map(j=>sum(k.p.map((mass,i)=>{count("risk_terms");return mul(mass,Q(String(p.errors[i][j])));})));
    row.push({p,child,value,risk});
    out.columns.push({law:k.id,program:p.id,child_value:child===null?null:txt(child),
     root_value:txt(value),risk:texts(risk),terminal_values:texts(g)});
   }
   cols.push(row);
  }
  const feasible=ps.filter((p,j)=>laws.every((k,i)=>cols[i][j].risk.every((r,side)=>cmp(r,cols[i][0].risk[side])<=0))).map(p=>p.id);
  need(JSON.stringify(feasible)===JSON.stringify(["L","R"]),"full_risk_feasible_menu");
  out.model.physical_menu=ps.map(p=>p.id);out.model.exact_risk_feasible_menu=feasible.slice();
  for(let ki=0;ki<laws.length;ki++){
   const k=laws[ki],density=k.p.map(p=>mul(TWO,p)),b=cols[ki][0].risk;
   const tail=density.map((l,w)=>[l,w===0?l:Z]);
   for(let ai=0;ai<2;ai++){
    for(let w=0;w<2;w++)for(let j=0;j<2;j++){
     count("capital_checks");need(cmp(tail[w][j],mul(density[w],Q(String(ps[ai].errors[w][j]))))>=0,"terminal_risk_capital_dominance");
    }
    for(let j=0;j<2;j++){
     count("capital_checks");need(cmp(mul(H,sum(tail.map(x=>x[j]))),b[j])===0,"same_reference_capital_tower");
    }
    out.capital.push({law:k.id,program:ps[ai].id,root:texts(b),before_terminal:texts(b),
     density:texts(density),terminal:tail.map(texts)});
   }
  }
  event("risk_capital_complete",{feasible:feasible.slice(),capital_checks:W.capital_checks});
  if(input.mode==="evaluation_counterexample"){
   out.phase="zero_evaluation_residual_counterexample";
   for(let ki=0;ki<laws.length;ki++){
    const c=cols[ki],u=[c[0].value,c[0].child,c[1].child];
    const qL=phi(Z,u[1]),qR=phi(Z,u[2]);
    const evaluation=[abs(sub(u[0],qL)),abs(sub(u[1],c[0].child)),abs(sub(u[2],c[1].child))];
    const optimal=cmp(qR,qL)>0?qR:qL,gap=sub(optimal,u[0]);
    need(evaluation.every(e=>cmp(e,Z)===0)&&cmp(gap,Z)>0,"evaluation_zero_not_optimal_counterexample");
    out.counterexample.push({law:laws[ki].id,critic:texts(u),evaluated_policy:"L",
     evaluation_residuals:texts(evaluation),optimality_residual:txt(abs(sub(u[0],optimal))),
     actor_selector_gap:txt(sub(optimal,qL)),best_feasible_program:"R",
     same_mu_regret:txt(sub(c[1].value,c[0].value))});
   }
   out.result={mode:input.mode,zero_evaluation_residual:true,optimal_policy:false,
    baseline:"L",actor:"L",accepted:false,claim:"Exact evaluation of one policy does not establish optimality."};
  }else{
   out.phase="frozen_critic_targets";
   const before=[Q("1/4"),Q("1/4"),Q("1/2")];
   const targets=[phi(Z,before[1]),cols[0][0].child,cols[0][1].child];
   const lossBefore=halfLoss(before,targets),gradient=before.map((x,i)=>sub(x,targets[i]));
   event("critic_targets_frozen",{law:"mu0",baseline:"L",before:texts(before),targets:texts(targets)});
   const rate=Q(input.critic_step),u=before.map((x,i)=>{count("critic_updates");return unit(sub(x,mul(rate,gradient[i])));});
   const lossAfter=halfLoss(u,targets);
   const rootBackup=phi(Z,u[1]),rho=abs(sub(u[0],rootBackup));
   out.critic={tuple_order:["root","Lchild","Rchild"],training_law:"mu0",baseline:"L",
    before:texts(before),frozen_targets:texts(targets),gradient:texts(gradient),step:input.critic_step,
    after:texts(u),loss_before:txt(lossBefore),loss_on_frozen_targets_after:txt(lossAfter),
    recomputed_evaluation_residuals:[txt(rho),txt(abs(sub(u[1],cols[0][0].child))),txt(abs(sub(u[2],cols[0][1].child)))],
    fitting_loss_is_current_residual:false};
   event("critic_updated_and_rechecked",{after:texts(u),current_root_residual:txt(rho)});
   out.phase="frozen_actor_targets";
   const qs=[phi(Z,u[1]),phi(Z,u[2])],mean=mul(H,sum(qs));
   const actorTargets=qs.map(q=>sub(q,mean)),scoreBefore=[Z,Z];
   const actorLossBefore=halfLoss(scoreBefore,actorTargets),actorRate=Q(input.actor_step);
   event("actor_targets_frozen",{menu:feasible.slice(),Q:texts(qs),centered_targets:texts(actorTargets)});
   let scores=scoreBefore.slice();
   if(input.actor_step==="1")scores=scoreBefore.map((v,i)=>{count("actor_updates");return sub(v,mul(actorRate,sub(v,actorTargets[i])));});
   const selected=cmp(scores[1],scores[0])>0?1:0;
   const maxQ=cmp(qs[1],qs[0])>0?qs[1]:qs[0];
   const alpha=sub(maxQ,qs[selected]),actorLossAfter=halfLoss(scores,actorTargets);
   out.actor={menu:feasible.slice(),Q:texts(qs),centered_targets:texts(actorTargets),
    score_before:texts(scoreBefore),score_after:texts(scores),step:input.actor_step,
    loss_before:txt(actorLossBefore),loss_after:txt(actorLossAfter),
    selector_before:"L",selector_after:ps[selected].id,
    gap_before:txt(sub(maxQ,qs[0])),gap_after:txt(alpha),tie_order:["L","R"],
    complete_optimality_residual_at_critic_root:txt(abs(sub(u[0],maxQ))),
    surrogate:"Frozen centered-Q half-square distillation; not a general recursive policy-gradient identity."};
   out.phase="same_mu_value_and_risk_gates";
   let accept=true;const lowerBounds=[],trueGains=[];
   for(let ki=0;ki<laws.length;ki++){
    count("bound_rows");
    const c=cols[ki],eA=abs(sub(u[1],c[0].child)),eB=abs(sub(u[2],c[1].child));
    const eBaseline=add(rho,mul(LIP,eA)),eCandidate=mul(LIP,selected===0?eA:eB);
    const candidatePrediction=qs[selected],baselinePrediction=u[0];
    const lower=sub(sub(sub(candidatePrediction,baselinePrediction),eCandidate),eBaseline);
    const truth=sub(c[selected].value,c[0].value);
    const riskDiff=c[selected].risk.map((r,j)=>sub(r,c[0].risk[j]));
    const riskPass=riskDiff.every(x=>cmp(x,Z)<=0),strict=cmp(lower,Z)>0;
    need(cmp(truth,lower)>=0,"gain_lower_bound_valid");
    const physical=out.programs[selected].final_state;
    const resourcePass=physical.paid===3&&physical.done===3&&
     JSON.stringify(physical.used)==="[1,2]"&&JSON.stringify(physical.held)==="[0,0]"&&
     JSON.stringify(physical.remaining)==="[0,0]";
    need(resourcePass,"selected_exact_paid_resource_state");
    accept=accept&&strict&&riskPass&&resourcePass;
    lowerBounds.push(lower);trueGains.push(truth);
    out.comparison.push({law:laws[ki].id,baseline:"L",selected:ps[selected].id,
     terminal_error:"0",model_defect:"0",child_errors:[txt(eA),txt(eB)],root_lipschitz:"3/2",
     baseline_current_residual:txt(rho),baseline_error_bound:txt(eBaseline),candidate_error_bound:txt(eCandidate),
     baseline_prediction:txt(baselinePrediction),candidate_prediction:txt(candidatePrediction),
     lower_same_mu_gain:txt(lower),true_same_mu_gain:txt(truth),bound_valid:true,
     risk_difference:texts(riskDiff),risk_pass:riskPass,resource_pass:resourcePass,strict_gain_gate:strict});
   }
   const min=a=>a.reduce((x,y)=>cmp(x,y)<=0?x:y);
   out.result={mode:input.mode,baseline:"L",selected:ps[selected].id,accepted:accept,
    lower_same_mu_gains:texts(lowerBounds),minimum_lower_same_mu_gain:txt(min(lowerBounds)),
    true_same_mu_gains:texts(trueGains),minimum_true_same_mu_gain:txt(min(trueGains)),
    policy_commit:accept?ps[selected].id:"baseline_L_retained",
    new_model_or_utility_parameters:false,finite_law_catalogue_only:true,physical_price:null,
    training_scope:"One exact tabular critic step and zero/one actor distillation step; fixed synthetic model only."};
   out.accepted=accept;
   event("same_mu_gates_complete",{accepted:accept,policy_commit:out.result.policy_commit});
  }
  need(out.prefix.length<=32&&W.programs===3&&W.refines===2&&W.emits===4,"fixed_structural_work");
  need(W.terminal_atoms===12&&W.risk_terms===24&&W.capital_checks===24,"full_joint_and_risk_work");
  out.structural_work={programs:W.programs,state_events:W.state_events,refines:W.refines,emits:W.emits,
   terminal_atoms:W.terminal_atoms,risk_terms:W.risk_terms,capital_checks:W.capital_checks,phi_calls:W.phi_calls,
   critic_updates:W.critic_updates,actor_updates:W.actor_updates,bound_rows:W.bound_rows};
  out.phase="complete";out.complete=true;
 }catch(e){
  out.complete=false;out.accepted=false;
  if(out.first_error===null)out.first_error={type:e&&e.name?e.name:"Error",message:String(e&&e.message?e.message:e),phase:out.phase};
 }
 return out;
}
