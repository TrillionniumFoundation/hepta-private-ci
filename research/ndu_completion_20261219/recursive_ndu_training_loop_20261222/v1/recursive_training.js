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
