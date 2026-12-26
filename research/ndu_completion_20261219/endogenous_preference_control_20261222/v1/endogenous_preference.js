"use strict";
function endogenousPreferenceProfile(input) {
 const W={integer:0,rational:0,gcd_iterations:0,comparisons:0,guards:0,policies:0,refines:0,preference_steps:0,preference_changes:0,emits_started:0,emits_completed:0,backups:0,nonlinear_backups:0,terminal_worlds:0,risk_terms:0,capital_joins:0,max_bits:0};
 const out={schema:"hepta.endogenous-preference.result.v1",complete:false,first_error:null,phase:"admission",work:W,prefix:[],columns:[],result:null};
 const caps={integer:1000000,rational:100000,gcd_iterations:1000000,comparisons:200000,guards:500000,policies:5,refines:8,preference_steps:8,preference_changes:8,emits_started:8,emits_completed:8,backups:40,nonlinear_backups:20,terminal_worlds:10,risk_terms:40,capital_joins:20};
 function count(k){if(W[k]>=caps[k])throw Error(k+"_cap");W[k]++;}
 function need(ok,s){count("guards");if(!ok)throw Error(s);}
 function bit(n){const b=(n<0n?-n:n).toString(2).length;W.max_bits=Math.max(W.max_bits,b);need(b<=128,"integer_128bit_cap");return n;}
 function op(f,a,b){count("integer");return bit(f(a,b));}
 const im=(a,b)=>op((x,y)=>x*y,a,b),ia=(a,b)=>op((x,y)=>x+y,a,b);
 function R(n,d=1n){count("rational");bit(n);bit(d);need(d>0n,"denominator");let x=n<0n?-n:n,y=d;
  while(y){count("gcd_iterations");const z=op((a,b)=>a%b,x,y);x=y;y=z;}
  return[op((a,b)=>a/b,n,x),op((a,b)=>a/b,d,x)];
 }
 function Q(s){need(typeof s==="string"&&s.length<=78&&/^-?(0|[1-9][0-9]*)(\/[1-9][0-9]*)?$/.test(s),"rational_input");const a=s.split("/");return R(BigInt(a[0]),a.length===1?1n:BigInt(a[1]));}
 const zero=[0n,1n],one=[1n,1n],half=[1n,2n],quarter=[1n,4n];
 const neg=a=>[bit(-a[0]),a[1]],add=(a,b)=>R(ia(im(a[0],b[1]),im(b[0],a[1])),im(a[1],b[1])),sub=(a,b)=>add(a,neg(b)),mul=(a,b)=>R(im(a[0],b[0]),im(a[1],b[1]));
 function cmp(a,b){count("comparisons");const x=im(a[0],b[1]),y=im(b[0],a[1]);return x<y?-1:x>y?1:0;}
 const sum=a=>a.reduce(add,zero),minimum=a=>a.reduce((x,y)=>cmp(x,y)<=0?x:y),text=a=>a[1]===1n?String(a[0]):String(a[0])+"/"+String(a[1]);
 function unit(a){need(cmp(a,zero)>=0&&cmp(a,one)<=0,"utility_box");return a;}
 function phi(p,y){count("nonlinear_backups");need(cmp(p,neg(one))>=0&&cmp(p,one)<=0,"preference_box");unit(y);return unit(add(y,mul(mul(add(one,p),quarter),sub(mul(y,y),y))));}
 function terminal(p,e){return unit(add(mul(mul(add(one,p),half),Q(String(1-e[0]))),mul(mul(sub(one,p),half),Q(String(1-e[1])))));}
 function pair(s,name){need(Array.isArray(s)&&s.length===2,name);return s.map(Q);}
 try{
  need(input&&input.schema==="hepta.endogenous-preference.input.v1","input_schema");
  need(input.subject==="Episode"&&input.objective==="toy_dynamic_P_v1"&&input.selected_theta_immutable===true,"fixed_subject_objective");
  if(input.mode==="alias"){
   const plus=phi(quarter,half),minus=phi(neg(quarter),half),diameter=sub(minus,plus);
   out.result={mode:"alias",same_task_neural_resource_state:true,p_plus:text(quarter),p_minus:text(neg(quarter)),value_plus:text(plus),value_minus:text(minus),diameter:text(diameter),minimum_uniform_value_error:text(mul(half,diameter))};
   out.phase="complete";out.complete=true;return out;
  }
  if(input.mode==="same_mu"){
   const baseline=pair(input.baseline,"baseline_vector"),candidate=pair(input.candidate,"candidate_vector");
   baseline.forEach(unit);candidate.forEach(unit);const gains=candidate.map((x,k)=>sub(x,baseline[k])),worstGain=minimum(gains);
   out.result={mode:"same_mu",baseline:baseline.map(text),candidate:candidate.map(text),gains:gains.map(text),minimum_gain:text(worstGain),difference_of_independent_minima:text(sub(minimum(candidate),minimum(baseline))),strict_same_mu_improvement:cmp(worstGain,zero)>0};
   out.phase="complete";out.complete=true;return out;
  }
  need(input.mode==="profile","mode");
  need(input.preference==="dynamic"||input.preference==="frozen_control","preference_profile");
  need(input.initial_P==="0","initial_preference");
  need(Array.isArray(input.limit)&&input.limit.length===2&&input.limit.every(Number.isSafeInteger),"resource_shape");
  need(input.limit[0]===2,"point_budget_requires_2");need(input.limit[1]===2,"emit_budget_requires_2");
  need(input.deadline==="5/2"||input.deadline==="2","deadline_profile");
  need(input.failure==="none"||input.failure==="left_abort","failure_profile");
  need(input.outcome_revision==="joint_two_worlds_v1"&&input.failure_errors==="both_one","external_outcome_contract");
  need(Array.isArray(input.laws)&&input.laws.length===2,"finite_mu_catalogue");
  const laws=input.laws.map((a,k)=>{need(a.id==="mu"+k,"law_identity");const p=pair(a.weights,"law_weights");need(p.every(x=>cmp(x,zero)>=0)&&cmp(sum(p),one)===0,"normalized_law");return p;});
  const deadline=Q(input.deadline),programs=[["L","L"],["L","R"],["R","L"],["R","R"],["abstain"]],baselineSerial=1;
  out.prefix.push({stage:"admitted",subject:"Episode",root_laws:2,programs:5,worlds:2,baseline_serial:baselineSerial,physical_price:null});
  const columns=[];
  out.phase="program_enumeration";

  for(let serial=0;serial<programs.length;serial++){
   count("policies");
   const program=programs[serial],s={P:zero,H:[0,0],used:[0,0],held:[0,0],remaining:input.limit.slice(),paid:0,done:0,clock:zero},frames=[],pPath=["0"];
   const snap=()=>({P:text(s.P),H:s.H.slice(),used:s.used.slice(),held:s.held.slice(),remaining:s.remaining.slice(),paid:s.paid,done:s.done,clock:text(s.clock)});
   function stateCheck(){for(let j=0;j<2;j++)need(s.used[j]>=0&&s.held[j]>=0&&s.remaining[j]>=0&&s.used[j]+s.held[j]+s.remaining[j]===input.limit[j],"exact_resource_conservation");need((s.done&~s.paid)===0,"completion_requires_paid");}
   function record(stage){out.current_program={serial,stage,state:snap(),frames:frames.slice()};out.prefix.push({stage:"program_event",serial,event:stage,state:snap()});}
   record("start");let kind=serial===4?"abstain":"success";
   if(serial!==4){
    for(const action of program){
     need(s.remaining[0]>=1&&s.remaining[1]>=2,"refine_reserve_and_two_emit_reserve");
     const oldP=s.P,nextClock=add(s.clock,one);need(cmp(nextClock,deadline)<=0,"refine_deadline");
     const nextP=input.preference==="dynamic"?add(s.P,action==="L"?quarter:neg(quarter)):s.P;
     need(cmp(nextP,neg(one))>=0&&cmp(nextP,one)<=0,"preference_state_bound");
     s.remaining[0]--;s.held[0]++;record("refine_reserved");
     count("refines");count("preference_steps");if(input.preference==="dynamic")count("preference_changes");
     s.used[0]++;s.held[0]--;s.H[action==="L"?0:1]++;s.P=nextP;s.clock=nextClock;pPath.push(text(s.P));
     frames.push({kind:"refine",action,preference_before:text(oldP),preference_after:text(nextP),dt:"1"});stateCheck();record("refine_committed");
    }
    for(let side=0;side<2;side++){
     const nextClock=add(s.clock,quarter);
     if(cmp(nextClock,deadline)>0){kind="deadline";record("deadline_before_emit_"+side);break;}
     need(s.remaining[1]>=1&&(s.paid&(1<<side))===0,"emit_reserve_and_once");
     s.remaining[1]--;s.held[1]++;record("emit_reserved_"+side);
     count("emits_started");s.used[1]++;s.held[1]--;s.paid|=1<<side;s.clock=nextClock;
     frames.push({kind:"emit",side,preference_before:text(s.P),preference_after:text(s.P),dt:"1/4"});
     if(side===0&&input.failure==="left_abort"){kind="failure";stateCheck();record("left_emit_failed_after_payment");break;}
     count("emits_completed");s.done|=1<<side;stateCheck();record("emit_completed_"+side);
    }
   }
   stateCheck();if(kind==="success")need(s.paid===3&&s.done===3,"success_requires_complete_paid_pair");
   const errorTable=kind!=="success"?[[1,1],[1,1]]:serial===0?[[0,1],[0,1]]:serial===3?[[1,0],[1,0]]:[[0,0],[1,1]];
   const terminalValues=errorTable.map(e=>{count("terminal_worlds");return terminal(s.P,e);});
   const values=[],risks=[],capital=[];
   for(let k=0;k<laws.length;k++){
    let value=sum(laws[k].map((p,w)=>mul(p,terminalValues[w])));
    for(let f=frames.length-1;f>=0;f--){count("backups");if(frames[f].kind==="refine")value=phi(Q(frames[f].preference_before),value);}
    values.push(value);
    const risk=[0,1].map(j=>sum(laws[k].map((p,w)=>{count("risk_terms");return mul(p,Q(String(errorTable[w][j])));})));
    const tails=errorTable.map((e,w)=>e.map(b=>mul(mul(Q("2"),laws[k][w]),Q(String(b)))));
    for(let j=0;j<2;j++){count("capital_joins");need(cmp(mul(half,sum(tails.map(t=>t[j]))),risk[j])===0,"uniform_reference_capital_tower");}
    risks.push(risk);capital.push({root:risk.map(text),before_terminal:risk.map(text),terminal_by_world:tails.map(t=>t.map(text)),density_by_world:laws[k].map(p=>text(mul(Q("2"),p)))});
   }
   const col={serial,program:program.slice(),kind,P_path:pPath,final_state:snap(),errors_by_world:errorTable,terminal_utilities:terminalValues.map(text),values:values.map(text),risks:risks.map(r=>r.map(text)),capital,frames:frames.slice()};
   columns.push({values,risks,raw:col});out.columns.push(col);record("program_complete");
  }
  out.phase="same_mu_selection";
  const baseline=columns[baselineSerial],feasible=[];
  for(let i=0;i<columns.length;i++){
   const c=columns[i],residuals=c.risks.map((r,k)=>r.map((x,j)=>sub(x,baseline.risks[k][j]))),gains=c.values.map((x,k)=>sub(x,baseline.values[k])),worstGain=minimum(gains);
   c.feasible=residuals.every(r=>r.every(x=>cmp(x,zero)<=0));c.gains=gains;c.min_gain=worstGain;
   c.raw.risk_residuals=residuals.map(r=>r.map(text));c.raw.same_mu_gains=gains.map(text);c.raw.minimum_same_mu_gain=text(worstGain);c.raw.risk_feasible=c.feasible;
   if(c.feasible)feasible.push(i);
  }
  need(columns[baselineSerial].feasible,"baseline_feasible");
  let selected=baselineSerial;
  for(let i=0;i<columns.length;i++)if(columns[i].feasible&&cmp(columns[i].min_gain,columns[selected].min_gain)>0)selected=i;
  const chosen=columns[selected];
  out.result={mode:"profile",preference:input.preference,baseline_serial:baselineSerial,selected_serial:selected,selected_program:chosen.raw.program,
   baseline_values:baseline.values.map(text),selected_values:chosen.values.map(text),same_mu_gains:chosen.gains.map(text),minimum_same_mu_gain:text(chosen.min_gain),
   strict_same_mu_improvement:cmp(chosen.min_gain,zero)>0,feasible_serials:feasible,root_risk_limits:baseline.risks.map(r=>r.map(text)),
   selected_risks:chosen.risks.map(r=>r.map(text)),selected_final_state:chosen.raw.final_state,selected_P_path:chosen.raw.P_path,
   selected_terminal_kind:chosen.raw.kind,selected_all_world_success:chosen.raw.kind==="success",
   infinite_convex_U_solved:false,external_accuracy_improvement_claim:false,physical_price:null,
   optimality_scope:"Five fixed observable programs, declared dynamic/frozen preference law, two listed root laws; strict gains compare each same-law baseline."};
  out.phase="complete";out.complete=true;
 }catch(e){out.complete=false;out.first_error={type:e.name||"Error",message:String(e.message||e),phase:out.phase};}
 return out;
}
