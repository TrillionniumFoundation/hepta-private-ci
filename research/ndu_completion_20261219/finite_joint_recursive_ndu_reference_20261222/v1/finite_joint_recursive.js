"use strict";
function jointExactReference(input){
 const W={integer:0,rational:0,gcd:0,comparisons:0,guards:0,atoms:0,policy_tables:0,node_backups:0,forward_steps:0,error_nodes:0,max_bits:0};
 const out={schema:"hepta.joint-exact-reference.result.v1",complete:false,first_error:null,prefix:[],work:W,result:null};
 function need(b,s){if(++W.guards>200000)throw Error("guard_cap");if(!b)throw Error(s);}
 function I(x){const k=(x<0n?-x:x).toString(2).length;W.max_bits=Math.max(W.max_bits,k);if(k>128)throw Error("integer_128bit_cap");return x;}
 function op(f,a,b){if(++W.integer>1000000)throw Error("integer_call_cap");return I(f(a,b));}
 const ai=(a,b)=>op((x,y)=>x+y,a,b),mi=(a,b)=>op((x,y)=>x*y,a,b);
 function gcd(a,b){W.gcd++;if(a<0n)a=-a;while(b){const r=op((x,y)=>x%y,a,b);a=b;b=r;}return a;}
 function rat(n,d){if(++W.rational>200000)throw Error("rational_cap");I(n);I(d);need(d>0n,"positive_denominator");const g=gcd(n,d);return[op((x,y)=>x/y,n,g),op((x,y)=>x/y,d,g)];}
 function Q(s){need(typeof s==="string"&&s.length<=82&&/^-?(0|[1-9][0-9]*)(\/[1-9][0-9]*)?$/.test(s),"rational_input");const x=s.split("/");return rat(BigInt(x[0]),x.length===1?1n:BigInt(x[1]));}
 const Z=[0n,1n],O=[1n,1n],H=[1n,2n],EIGHT=[1n,8n];
 const add=(a,b)=>rat(ai(mi(a[0],b[1]),mi(b[0],a[1])),mi(a[1],b[1]));
 const neg=a=>[I(-a[0]),a[1]],sub=(a,b)=>add(a,neg(b)),mul=(a,b)=>rat(mi(a[0],b[0]),mi(a[1],b[1]));
 function div(a,b){need(b[0]!==0n,"division_zero");return b[0]>0n?rat(mi(a[0],b[1]),mi(a[1],b[0])):rat(I(-mi(a[0],b[1])),I(-mi(a[1],b[0])));}
 function cmp(a,b){if(++W.comparisons>300000)throw Error("comparison_cap");const x=mi(a[0],b[1]),y=mi(b[0],a[1]);return x<y?-1:x>y?1:0;}
 const abs=a=>a[0]<0n?neg(a):a,max=(a,b)=>cmp(a,b)>=0?a:b,min=(a,b)=>cmp(a,b)<=0?a:b;
 const sum=xs=>xs.reduce(add,Z),text=a=>a[1]===1n?String(a[0]):String(a[0])+"/"+String(a[1]);
 function int(s){const x=Q(s);need(x[1]===1n&&x[0]>=0n,"nonnegative_integer");return x;}
 function box(x){need(cmp(x,Z)>=0&&cmp(x,O)<=0,"common_value_box");return x;}
 function flow(x,t){return add(x,mul(t,mul(H,sub(mul(x,x),x))));}
 function vec(x){need(Array.isArray(x)&&x.length===3,"resource_shape");return x.map(int);}
 try{
  need(input&&input.schema==="hepta.joint-exact-reference.input.v1","input_schema");
  const m=input.model,N=m.world_count,K=m.laws.length,D=3;
  need(Number.isInteger(N)&&N>=1&&N<=8&&K>=1&&K<=4,"finite_sizes");
  need(Number.isInteger(m.required_paid)&&m.required_paid>=0&&m.required_paid<=3,"required_paid");
  const limit=vec(m.limit),deadline=Q(m.deadline);need(cmp(deadline,Z)>=0,"deadline");
  const laws=m.laws.map((r,k)=>{need(r.id==="mu"+k&&r.weights.length===N,"law_shape");const p=r.weights.map(Q);need(p.every(x=>cmp(x,Z)>=0)&&cmp(sum(p),O)===0,"normalized_law");return p;});
  const nodes=m.nodes;need(Array.isArray(nodes)&&nodes.length>=1&&nodes.length<=64,"node_cap");need(nodes.every((n,i)=>n.id===i),"canonical_node_ids");
  const all=Array.from({length:N},(_,i)=>i),seteq=(a,b)=>JSON.stringify(a.slice().sort((x,y)=>x-y))===JSON.stringify(b.slice().sort((x,y)=>x-y));
  const parents=nodes.map(()=>0),seen=new Set();let atomsTotal=0,actionsTotal=0;
  const ns=nodes.map(n=>{
   need(Number.isInteger(n.rank)&&n.rank>=0&&n.rank<=8,"rank_cap");
   need(Array.isArray(n.worlds)&&n.worlds.length>=1&&n.worlds.length<=N&&n.worlds.every(x=>Number.isInteger(x)&&x>=0&&x<N)&&new Set(n.worlds).size===n.worlds.length,"world_support");
   need(Array.isArray(n.history)&&n.history.length===n.rank&&n.history.every(x=>typeof x==="string"&&x.length<=48),"observable_history");
   const hk=JSON.stringify(n.history);need(!seen.has(hk),"duplicate_observable_history");seen.add(hk);
   const used=vec(n.state.used),held=vec(n.state.held),remaining=vec(n.state.remaining),clock=Q(n.state.clock);
   need(Number.isInteger(n.state.paid)&&n.state.paid>=0&&n.state.paid<=3,"paid_mask");
   need(Number.isInteger(n.state.completed)&&n.state.completed>=0&&n.state.completed<=3&&(n.state.completed&~n.state.paid)===0,"completion_mask");
   need(Array.isArray(n.state.cursors)&&n.state.cursors.length===2&&n.state.cursors.every(x=>Number.isInteger(x)&&x>=0&&x<=8),"exact_cursors");
   for(let j=0;j<D;j++)need(cmp(add(add(used[j],held[j]),remaining[j]),limit[j])===0,"resource_conservation");
   need(cmp(clock,Z)>=0&&cmp(clock,deadline)<=0,"clock_boundary");
   need(Array.isArray(n.capital)&&n.capital.length===K,"risk_laws");
   const cap=n.capital.map(r=>{need(r.length===2,"risk_columns");return r.map(Q);}),terminal=n.terminal!==null;
   need(terminal?Array.isArray(n.actions)&&n.actions.length===0:Array.isArray(n.actions)&&n.actions.length>=1&&n.actions.length<=3,"action_menu");
   if(terminal){need(["assessment","success","failure","deadline"].includes(n.terminal.kind),"terminal_kind");
    need(n.terminal.values.length===N&&n.terminal.errors.length===N&&n.terminal.baseline.length===N,"assessment_shape");
    if(n.terminal.kind==="success")need((n.state.paid&m.required_paid)===m.required_paid&&(n.state.completed&m.required_paid)===m.required_paid,"unpaid_or_incomplete_success");
    n.worlds.forEach(w=>{box(Q(n.terminal.values[w]));need(n.terminal.errors[w].length===2&&n.terminal.baseline[w].length===2,"assessment_columns");[...n.terminal.errors[w],...n.terminal.baseline[w]].forEach(e=>need(e===0||e===1,"binary_assessment"));});
   }
   return{raw:n,used,held,remaining,clock,cap,terminal,actions:[]};
  });
  const baselineByWorld=Array.from({length:N},()=>null);
  for(const n of ns)if(n.terminal)for(const w of n.raw.worlds){
   const b=n.raw.terminal.baseline[w];
   if(baselineByWorld[w]===null)baselineByWorld[w]=b.slice();
   else need(JSON.stringify(baselineByWorld[w])===JSON.stringify(b),"shared_baseline_world");
  }
  need(seteq(nodes[0].worlds,all)&&nodes[0].rank===0,"root_support");ns[0].cap.forEach(r=>r.forEach(c=>need(cmp(c,Z)<=0,"root_capital")));
  function mass(p,ws){return sum(ws.map(i=>p[i]));}
  function probs(n,a,k){const p=laws[k],d=mass(p,n.raw.worlds);return a.atoms.map(x=>cmp(d,Z)>0?div(mass(p,x.worlds),d):rat(BigInt(x.worlds.length),BigInt(n.raw.worlds.length)));}
  function riskT(n,k,j){return div(sum(n.raw.worlds.map(w=>mul(mul(Q(String(N)),laws[k][w]),Q(String(n.raw.terminal.errors[w][j]-n.raw.terminal.baseline[w][j]))))),Q(String(n.raw.worlds.length)));}
  for(let v=nodes.length-1;v>=0;v--){
   const n=ns[v];
   if(n.terminal){for(let k=0;k<K;k++)for(let j=0;j<2;j++)need(cmp(riskT(n,k,j),n.cap[k][j])<=0,"terminal_risk_capital");continue;}
   need(new Set(n.raw.actions.map(a=>a.name)).size===n.raw.actions.length,"distinct_actions");
   for(let at=0;at<n.raw.actions.length;at++){
    const a=n.raw.actions[at];need(a.id===at&&typeof a.name==="string"&&a.name.length<=24,"action_identity");
    need(++actionsTotal<=128&&Array.isArray(a.atoms)&&a.atoms.length>=1&&a.atoms.length<=8,"action_atom_caps");
    need(["observe","refine","flow","emit","head"].includes(a.kind),"action_kind");
    need(a.driver==="zero"||a.driver==="quadratic","y_only_driver");
    need(a.hat_driver==="zero"||a.hat_driver==="quadratic","model_driver");
    if(a.kind==="head")need((a.side===0||a.side===1)&&(n.raw.state.paid&(1<<a.side))!==0,"head_requires_paid");
    const reserve=vec(a.reserve);for(let j=0;j<D;j++)need(cmp(reserve[j],n.remaining[j])<=0,"action_reserve");
    let cover=[];const grouped=new Map(),observed=new Map();
    const atoms=a.atoms.map(x=>{
     W.atoms++;need(++atomsTotal<=256,"atom_cap");need(Number.isInteger(x.child)&&x.child>v&&x.child<nodes.length,"topological_child");
     const c=ns[x.child];need(c.raw.rank===n.raw.rank+1,"adjacent_rank");
     need(typeof x.obs==="string"&&x.obs.length<=24,"visible_observation");
     need(JSON.stringify(c.raw.history)===JSON.stringify(n.raw.history.concat(a.name+":"+x.obs)),"history_transition");
     need(!observed.has(x.obs)||observed.get(x.obs)===x.child,"hidden_atom_policy_leak");observed.set(x.obs,x.child);
     need(Array.isArray(x.worlds)&&x.worlds.length>0&&x.worlds.every(w=>n.raw.worlds.includes(w)),"structural_atom_support");
     cover=cover.concat(x.worlds);grouped.set(x.child,(grouped.get(x.child)||[]).concat(x.worlds));
     const debit=vec(x.debit),release=vec(x.release),dt=Q(x.dt);need(cmp(dt,Z)>=0&&cmp(dt,O)<=0,"duration_profile");
     need(cmp(c.clock,add(n.clock,dt))===0,"same_joint_clock");
     need(Number.isInteger(x.paid_add)&&x.paid_add>=0&&x.paid_add<=3&&(x.paid_add&n.raw.state.paid)===0,"paid_once");
     need(c.raw.state.paid===(n.raw.state.paid|x.paid_add),"paid_transition");
     need(Number.isInteger(x.complete_add)&&x.complete_add>=0&&x.complete_add<=3&&(x.complete_add&n.raw.state.completed)===0,"complete_once");
     need(c.raw.state.completed===(n.raw.state.completed|x.complete_add),"completion_transition");
     need(Array.isArray(x.advance)&&x.advance.length===2&&x.advance.every(q=>Number.isInteger(q)&&q>=0&&q<=8),"cursor_advance");
     for(let j=0;j<2;j++)need(c.raw.state.cursors[j]===n.raw.state.cursors[j]+x.advance[j],"cursor_transition");
     need(cmp(debit[0],Q(String(x.advance[0]+x.advance[1])))===0,"cursor_debit");
     const bits=(x.paid_add&1?1:0)+(x.paid_add&2?1:0);
     need(cmp(debit[1],Q(String(bits)))===0,"paid_debit");
     need(a.kind==="emit"?bits===1:bits===0,"paid_action_kind");
     for(let j=0;j<D;j++){
      need(cmp(add(debit[j],release[j]),reserve[j])<=0,"debit_release_reserve");
      need(cmp(c.used[j],add(n.used[j],debit[j]))===0,"spent_prefix");
      need(cmp(c.held[j],sub(add(n.held[j],reserve[j]),add(debit[j],release[j])))===0,"held_prefix");
     }
     return{...x,dt,tau:a.driver==="quadratic"?dt:Z,hatTau:a.hat_driver==="quadratic"?dt:Z};
    });
    need(seteq(cover,n.raw.worlds)&&new Set(cover).size===cover.length,"complete_joint_partition");
    for(const[c,ws]of grouped){need(seteq(ws,ns[c].raw.worlds),"conditional_child_support");parents[c]++;}
    for(let k=0;k<K;k++)for(let j=0;j<2;j++){
     const expected=sum(atoms.map(x=>mul(rat(BigInt(x.worlds.length),BigInt(n.raw.worlds.length)),ns[x.child].cap[k][j])));
     need(cmp(expected,n.cap[k][j])<=0,"conditional_risk_capital");
    }
    n.actions.push({...a,reserve,atoms});
   }
  }
  need(parents[0]===0&&parents.slice(1).every(x=>x===1),"observable_tree_no_cloning");
  out.prefix.push({stage:"admitted",nodes:nodes.length,actions:actionsTotal,atoms:atomsTotal,laws:K,worlds:N});
  function weights(n,k){const d=mass(laws[k],n.raw.worlds);return n.raw.worlds.map(w=>cmp(d,Z)>0?div(laws[k][w],d):rat(1n,BigInt(n.raw.worlds.length)));}
  function terminal(n,k){const ps=weights(n,k);return sum(n.raw.worlds.map((w,i)=>mul(ps[i],Q(n.raw.terminal.values[w]))));}
  function backup(v,at,vals,k,hat=false){
   if(++W.node_backups>50000)throw Error("backup_cap");
   const n=ns[v],a=n.actions[at],ps=probs(n,a,k);
   return box(sum(a.atoms.map((x,i)=>mul(ps[i],flow(box(vals[x.child]),hat?x.hatTau:x.tau)))));
  }
  function policyOk(p){need(Array.isArray(p)&&p.length===nodes.length,"policy_shape");p.forEach((x,v)=>need(ns[v].terminal?x===null:Number.isInteger(x)&&x>=0&&x<ns[v].actions.length,"same_visible_policy"));}
  function evaluate(p){policyOk(p);return laws.map((_,k)=>{const val=nodes.map(()=>Z);for(let v=nodes.length-1;v>=0;v--)val[v]=ns[v].terminal?terminal(ns[v],k):backup(v,p[v],val,k);return val;});}
  function outcome(p,w){let v=0,trace=[];while(!ns[v].terminal){if(++W.forward_steps>32768)throw Error("forward_step_cap");
   const a=ns[v].actions[p[v]],x=a.atoms.find(x=>x.worlds.includes(w));need(!!x,"world_route");trace.push({node:v,action:a.name,obs:x.obs,next:x.child});v=x.child;}
   return{world:w,terminal:v,trace,state:JSON.parse(JSON.stringify(ns[v].raw.state)),kind:ns[v].raw.terminal.kind,errors:ns[v].raw.terminal.errors[w].slice()};
  }
  const decision=nodes.filter(n=>n.terminal===null).map(n=>n.id),table=nodes.map(n=>n.terminal===null?0:null);
  let count=1;decision.forEach(v=>{count*=ns[v].actions.length;need(count<=256,"policy_table_cap");});
  const results=[];
  for(let serial=0;serial<count;serial++){
   W.policy_tables++;let code=serial;decision.forEach(v=>{table[v]=code%ns[v].actions.length;code=Math.floor(code/ns[v].actions.length);});
   const p=table.slice(),values=evaluate(p),root=values.map(x=>x[0]),worst=root.reduce(min),paths=all.map(w=>outcome(p,w));
   const risk=laws.map(ps=>[0,1].map(j=>sum(paths.map(x=>mul(ps[x.world],Q(String(x.errors[j]-ns[x.terminal].raw.terminal.baseline[x.world][j])))))));
   risk.forEach(row=>row.forEach(x=>need(cmp(x,Z)<=0,"root_risk_check")));
   results.push({serial,policy:p,roots:root,worst,risk,paths});out.prefix.push({stage:"policy_complete",serial});
  }
  let best=results[0];for(const x of results)if(cmp(x.worst,best.worst)>0)best=x;
  const perLaw=laws.map((_,k)=>results.reduce((b,x)=>cmp(x.roots[k],b.roots[k])>0?x:b,results[0]).serial);
  const restricted=input.restricted_serials;
  need(Array.isArray(restricted)&&restricted.length>=1&&restricted.length<=count&&new Set(restricted).size===restricted.length&&restricted.every(i=>Number.isInteger(i)&&i>=0&&i<count),"restricted_catalogue");
  let rb=results[restricted[0]];for(const i of restricted)if(cmp(results[i].worst,rb.worst)>0)rb=results[i];
  const rect=nodes.map(()=>Z);
  for(let v=nodes.length-1;v>=0;v--){
   if(ns[v].terminal)rect[v]=laws.map((_,k)=>terminal(ns[v],k)).reduce(min);
   else rect[v]=ns[v].actions.map((a,at)=>laws.map((_,k)=>backup(v,at,rect,k)).reduce(min)).reduce(max);
  }
  function errorsFor(p,u){
   const allE=[],allRho=[];
   for(let k=0;k<K;k++){const E=nodes.map(()=>Z),rho=nodes.map(()=>Z);
    for(let v=nodes.length-1;v>=0;v--){W.error_nodes++;
     if(ns[v].terminal){E[v]=abs(sub(u[k][v],terminal(ns[v],k)));continue;}
     const a=ns[v].actions[p[v]],ps=probs(ns[v],a,k);
     const L=sum(a.atoms.map((x,i)=>mul(ps[i],add(O,mul(H,x.tau)))));
     const d=sum(a.atoms.map((x,i)=>mul(ps[i],mul(EIGHT,abs(sub(x.tau,x.hatTau))))));
     rho[v]=abs(sub(u[k][v],backup(v,p[v],u[k],k,true)));
     E[v]=add(add(rho[v],d),mul(L,a.atoms.map(x=>E[x.child]).reduce(max)));
    }allE.push(E);allRho.push(rho);
   }return{E:allE,rho:allRho};
  }
  let error=null;
  if(input.improvement!==null){
   const z=input.improvement;
   need(Number.isInteger(z.old_serial)&&Number.isInteger(z.new_serial)&&z.old_serial>=0&&z.new_serial>=0&&z.old_serial<count&&z.new_serial<count,"proposal_serials");
   const pi=results[z.old_serial].policy,sigma=results[z.new_serial].policy,old=evaluate(pi),now=evaluate(sigma);
   function critics(x,truth){if(x===null)return truth.map(r=>r.slice());need(x.length===K,"critic_laws");return x.map(r=>{need(r.length===nodes.length,"critic_nodes");return r.map(t=>box(Q(t)));});}
   const u=critics(z.old_critic,old),un=critics(z.new_critic,now),eo=errorsFor(pi,u),en=errorsFor(sigma,un),rows=[];
   for(let k=0;k<K;k++){
    const ell=nodes.map(()=>Z),gLip=nodes.map(()=>Z),gSigned=nodes.map(()=>Z),gap=nodes.map(()=>Z),wrongM=nodes.map(()=>Z);
    for(let v=nodes.length-1;v>=0;v--){
     if(ns[v].terminal)continue;
     const a=ns[v].actions[sigma[v]],ps=probs(ns[v],a,k);
     const L=sum(a.atoms.map((x,i)=>mul(ps[i],add(O,mul(H,x.tau)))));
     const d=sum(a.atoms.map((x,i)=>mul(ps[i],mul(EIGHT,abs(sub(x.tau,x.hatTau))))));
     const b=backup(v,sigma[v],u[k],k,true),maxE=a.atoms.map(x=>eo.E[k][x.child]).reduce(max);
     ell[v]=sub(sub(sub(sub(b,u[k][v]),d),mul(L,maxE)),eo.E[k][v]);
     gLip[v]=sub(ell[v],mul(L,a.atoms.map(x=>max(Z,neg(gLip[x.child]))).reduce(max)));
     gSigned[v]=add(ell[v],sum(a.atoms.map((x,i)=>{const g=gSigned[x.child],lo=mul(ps[i],sub(O,mul(H,x.tau))),hi=mul(ps[i],add(O,mul(H,x.tau)));return add(mul(lo,max(g,Z)),mul(hi,min(g,Z)));})));
     wrongM[v]=add(ell[v],sum(a.atoms.map((x,i)=>mul(mul(ps[i],sub(O,mul(H,x.tau))),wrongM[x.child]))));
     gap[v]=sub(ns[v].actions.map((_,at)=>backup(v,at,u[k],k,true)).reduce(max),b);
     need(cmp(abs(sub(old[k][v],u[k][v])),eo.E[k][v])<=0,"J17_bound");
     need(cmp(sub(now[k][v],old[k][v]),gLip[v])>=0,"J19_bound");
     need(cmp(sub(now[k][v],old[k][v]),gSigned[v])>=0,"J20_bound");
    }
    const two=sub(sub(sub(un[k][0],u[k][0]),en.E[k][0]),eo.E[k][0]);
    need(cmp(sub(now[k][0],old[k][0]),two)>=0,"J21_bound");
    rows.push({mu:k,actual_gain:text(sub(now[k][0],old[k][0])),E_old:eo.E[k].map(text),E_new:en.E[k].map(text),
     residual_old:eo.rho[k].map(text),ell:ell.map(text),actor_gap:gap.map(text),lower_Lipschitz:gLip.map(text),
     lower_signed:gSigned.map(text),incorrect_use_m_for_negative:wrongM.map(text),two_policy_lower:text(two)});
   }error=rows;
  }
  let ce=null;
  if(input.ce_witness!==null){
   need(Array.isArray(input.ce_witness)&&input.ce_witness.length===K,"moment_witness_laws");
   const ds=input.ce_witness.map(r=>{const old=box(Q(r.old)),next=box(Q(r.next));need(cmp(old,Z)>0&&cmp(next,Z)>0,"positive_moments");return sub(next,old);}),upper=ds.reduce(max);
   ce={finite_mu_difference_upper:text(upper),strict:cmp(upper,Z)<0,
    eta5_CE_lower_if_certified_moments:cmp(upper,Z)<0?text(div(neg(upper),Q("5"))):null,
    scope:"conditional supplied-moment algebra only; no exp/log or numerical moment certificate generated"};
  }
  out.result={policy_count:count,decision_nodes:decision,full_catalogue_best_serial:best.serial,
   full_catalogue_best_values:best.roots.map(text),finite_mu_robust_value:text(best.worst),
   individually_best_serials:perLaw,restricted_best_serial:rb.serial,restricted_best_value:text(rb.worst),
   restricted_gap:text(sub(best.worst,rb.worst)),independent_node_mu_value_NOT_original_problem:text(rect[0]),
   attainable_value_vectors:results.map(x=>({serial:x.serial,policy:x.policy,values:x.roots.map(text),worst:text(x.worst),risk:x.risk.map(r=>r.map(text)),paths:x.paths})),
   improvement:error,J22_conditional:ce,mu_scope:"only explicitly listed finite root laws; shared policy across them",
   infinite_convex_U_solved:false,ridge_parameters_optimized:false,reference_family:"all admitted observable-history tables"};
  out.complete=true;
 }catch(e){out.complete=false;out.first_error={type:e.name||"Error",message:String(e.message||e)};}
 return out;
}
