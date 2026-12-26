"use strict";
function riskPortfolioOracle(input) {
 const W={integer:0,rational:0,gcd_iterations:0,comparisons:0,guards:0,atoms:0,policies:0,backups:0,forward_steps:0,capital_nodes:0,lp_bases:0,gauss_pivots:0,max_bits:0};
 const out={schema:"hepta.risk-policy-portfolio.result.v1",complete:false,first_error:null,phase:"admission",work:W,prefix:[],columns:[],result:null};
 const CAPS={integer:20000000,rational:2000000,gcd_iterations:20000000,comparisons:1000000,guards:2000000,atoms:256,policies:4,backups:50000,forward_steps:65536,capital_nodes:50000,lp_bases:1365,gauss_pivots:20000};
 let basisLimit=1365;
 function count(k){if(W[k]>=CAPS[k])throw Error(k+"_cap");W[k]++;}
 function need(b,s){count("guards");if(!b)throw Error(s);}
 function bit(x){const n=(x<0n?-x:x).toString(2).length;W.max_bits=Math.max(W.max_bits,n);need(n<=256,"integer_256bit_cap");return x;}
 function io(f,a,b){count("integer");return bit(f(a,b));}
 const ai=(a,b)=>io((x,y)=>x+y,a,b),mi=(a,b)=>io((x,y)=>x*y,a,b);
 function rat(n,d=1n){count("rational");bit(n);bit(d);need(d>0n,"positive_denominator");let a=n<0n?-n:n,b=d;
  while(b){count("gcd_iterations");const t=io((x,y)=>x%y,a,b);a=b;b=t;}
  return[io((x,y)=>x/y,n,a),io((x,y)=>x/y,d,a)];
 }
 function Q(s){need(typeof s==="string"&&s.length<=156&&/^-?(0|[1-9][0-9]*)(\/[1-9][0-9]*)?$/.test(s),"rational_input");const z=s.split("/");return rat(BigInt(z[0]),z.length===1?1n:BigInt(z[1]));}
 const Z=[0n,1n],O=[1n,1n],H=[1n,2n];
 const neg=x=>[bit(-x[0]),x[1]],add=(a,b)=>rat(ai(mi(a[0],b[1]),mi(b[0],a[1])),mi(a[1],b[1])),sub=(a,b)=>add(a,neg(b)),mul=(a,b)=>rat(mi(a[0],b[0]),mi(a[1],b[1]));
 function div(a,b){need(b[0]!==0n,"division_zero");return b[0]>0n?rat(mi(a[0],b[1]),mi(a[1],b[0])):rat(bit(-mi(a[0],b[1])),bit(-mi(a[1],b[0])));}
 function cmp(a,b){count("comparisons");const x=mi(a[0],b[1]),y=mi(b[0],a[1]);return x<y?-1:x>y?1:0;}
 const sum=x=>x.reduce(add,Z),min=(a,b)=>cmp(a,b)<=0?a:b,max=(a,b)=>cmp(a,b)>=0?a:b;
 const text=x=>x[1]===1n?String(x[0]):String(x[0])+"/"+String(x[1]);
 function box(x){need(cmp(x,Z)>=0&&cmp(x,O)<=0,"common_value_box");return x;}
 function integer(s){const x=Q(s);need(x[1]===1n&&x[0]>=0n,"nonnegative_integer");return x;}
 function vec(x){need(Array.isArray(x)&&x.length===3,"resource_shape");return x.map(integer);}
 function flow(y,dt,driver){if(driver==="zero")return y;const drift=mul(H,sub(mul(y,y),y));return add(y,mul(dt,driver==="convex"?drift:neg(drift)));}
 function gaussian(A,b){const n=A.length,a=A.map((r,i)=>r.slice().concat([b[i]]));
  for(let c=0;c<n;c++){let p=c;while(p<n&&cmp(a[p][c],Z)===0)p++;if(p===n)return null;
   count("gauss_pivots");if(p!==c){const r=a[p];a[p]=a[c];a[c]=r;}
   const pivot=a[c][c];for(let j=c;j<=n;j++)a[c][j]=div(a[c][j],pivot);
   for(let r=0;r<n;r++)if(r!==c&&cmp(a[r][c],Z)!==0){const f=a[r][c];for(let j=c;j<=n;j++)a[r][j]=sub(a[r][j],mul(f,a[c][j]));}
  }return a.map(r=>r[n]);
 }
 const dot=(a,b)=>sum(a.map((x,i)=>mul(x,b[i])));
 try {
  need(input&&input.schema==="hepta.risk-policy-portfolio.input.v1","input_schema");
  need(input.subject==="Episode"&&input.preference_profile==="frozen_no_update","subject_preference_profile");
  if(input.mode==="timing_witness"){
   const w=box(Q(input.weight)),v=sub(O,w),psi=y=>flow(y,O,"concave");
   const early=H,late=mul(H,add(psi(w),psi(v))),bonus=mul(H,mul(w,v));
   need(cmp(sub(late,early),bonus)===0,"timing_identity");
   out.result={mode:"timing_witness",weight:text(w),early:text(early),late:text(late),false_linear_column_value:text(early),difference:text(bonus),
    same_terminal_joint_masses:[mul(H,w),mul(H,v),mul(H,v),mul(H,w)].map(text),
    optimization_claim:"This compares different seed-revelation filtrations; it is not policy improvement in a fixed information contract.",
    infinite_convex_U_solved:false};
   out.phase="complete";out.complete=true;return out;
  }
  need(input.mode==="portfolio","mode");
  const seed=input.seed;
  need(seed&&seed.timing==="before_policy"&&seed.visible===true&&seed.aggregator==="affine_expectation"&&seed.independent_of_world_and_mu===true,"seed_profile_not_linear");
  need(seed.cost_mode==="resource_only"&&seed.physical_price===null,"seed_cost_scope");
  const seedCost=vec(seed.debit);need(cmp(seedCost[0],Z)===0&&cmp(seedCost[1],Z)===0&&cmp(seedCost[2],Z)>0,"explicit_seed_charge");
  need(Number.isInteger(input.lp_basis_limit)&&input.lp_basis_limit>=0&&input.lp_basis_limit<=1365,"lp_budget_profile");basisLimit=input.lp_basis_limit;
  const m=input.model,N=m.world_count,K=m.laws.length;
  need(Number.isInteger(N)&&N>=1&&N<=8&&K>=1&&K<=3,"finite_sizes");
  const limit=vec(m.limit),deadline=Q(m.deadline);need(cmp(deadline,Z)>=0,"deadline");
  const laws=m.laws.map((r,k)=>{need(r.id==="mu"+k&&Array.isArray(r.weights)&&r.weights.length===N,"law_shape");const p=r.weights.map(Q);need(p.every(x=>cmp(x,Z)>=0)&&cmp(sum(p),O)===0,"normalized_law");return p;});
  need(Array.isArray(m.utility_by_error)&&m.utility_by_error.length===4,"fixed_utility_table");const utility=m.utility_by_error.map(x=>box(Q(x)));
  need(Array.isArray(m.baseline_errors)&&m.baseline_errors.length===N,"baseline_shape");
  m.baseline_errors.forEach(r=>need(Array.isArray(r)&&r.length===2&&r.every(x=>x===0||x===1),"baseline_binary"));
  const nodes=m.nodes;need(Array.isArray(nodes)&&nodes.length>=1&&nodes.length<=64&&nodes.every((n,i)=>n.id===i),"canonical_nodes");
  const all=Array.from({length:N},(_,i)=>i),parents=nodes.map(()=>0),history=new Set();
  const eqset=(a,b)=>JSON.stringify(a.slice().sort((x,y)=>x-y))===JSON.stringify(b.slice().sort((x,y)=>x-y));
  const ns=nodes.map(n=>{
   need(Number.isInteger(n.rank)&&n.rank>=0&&n.rank<=8,"rank");
   need(Array.isArray(n.worlds)&&n.worlds.length>=1&&n.worlds.length<=N&&new Set(n.worlds).size===n.worlds.length&&n.worlds.every(w=>Number.isInteger(w)&&w>=0&&w<N),"structural_support");
   need(Array.isArray(n.history)&&n.history.length===n.rank&&n.history.every(s=>typeof s==="string"&&s.length<=48),"history_shape");
   const key=JSON.stringify(n.history);need(!history.has(key),"duplicate_visible_history");history.add(key);
   const used=vec(n.state.used),held=vec(n.state.held),remaining=vec(n.state.remaining),clock=Q(n.state.clock);
   need(Number.isInteger(n.state.paid)&&n.state.paid>=0&&n.state.paid<=3,"paid_mask");
   need(Number.isInteger(n.state.completed)&&n.state.completed>=0&&n.state.completed<=3&&(n.state.completed&~n.state.paid)===0,"completion_mask");
   need(Array.isArray(n.state.cursors)&&n.state.cursors.length===2&&n.state.cursors.every(x=>Number.isInteger(x)&&x>=0&&x<=8),"cursors");
   for(let j=0;j<3;j++)need(cmp(add(add(used[j],held[j]),remaining[j]),limit[j])===0,"resource_conservation");
   need(cmp(clock,Z)>=0&&cmp(clock,deadline)<=0,"clock_bounds");
   const terminal=n.terminal!==null;
   need(Array.isArray(n.actions)&&(terminal?n.actions.length===0:n.actions.length>=1&&n.actions.length<=3),"action_menu");
   if(terminal){need(n.worlds.length===1,"terminal_joint_atom");need(["success","failure","deadline"].includes(n.terminal.kind),"terminal_kind");
    need(Array.isArray(n.terminal.errors)&&n.terminal.errors.length===N,"terminal_error_shape");
    for(const w of n.worlds)need(Array.isArray(n.terminal.errors[w])&&n.terminal.errors[w].length===2&&n.terminal.errors[w].every(x=>x===0||x===1),"terminal_binary");
    if(n.terminal.kind==="success")need(n.state.paid===3&&n.state.completed===3,"unpaid_or_incomplete_success");
   }
   return{raw:n,terminal,used,held,remaining,clock,actions:[]};
  });
  need(eqset(nodes[0].worlds,all)&&nodes[0].rank===0,"root_support");
  for(let j=0;j<3;j++)need(cmp(ns[0].used[j],seedCost[j])===0&&cmp(ns[0].held[j],Z)===0,"seed_cost_state");
  need(cmp(ns[0].clock,Z)===0&&nodes[0].state.paid===0&&nodes[0].state.completed===0&&nodes[0].state.cursors.every(x=>x===0),"initial_execution_state");
  let actions=0;
  for(let v=nodes.length-1;v>=0;v--){const n=ns[v];if(n.terminal)continue;
   need(new Set(n.raw.actions.map(a=>a.name)).size===n.raw.actions.length,"distinct_actions");
   for(let at=0;at<n.raw.actions.length;at++){const a=n.raw.actions[at];
    need(a.id===at&&typeof a.name==="string"&&a.name.length<=24,"action_identity");
    need(++actions<=128&&Array.isArray(a.atoms)&&a.atoms.length>=1&&a.atoms.length<=8,"atom_shape");
    need(["observe","refine","flow","emit","head"].includes(a.kind)&&["zero","convex","concave"].includes(a.driver),"action_profile");
    if(a.kind==="head"||a.kind==="emit")need(a.side===0||a.side===1,"action_side");
    if(a.kind==="head")need((n.raw.state.paid&(1<<a.side))!==0,"head_requires_paid");
    const reserve=vec(a.reserve);for(let j=0;j<3;j++)need(cmp(reserve[j],n.remaining[j])<=0,"action_reserve");
    let cover=[];const grouped=new Map(),observed=new Map();
    const atoms=a.atoms.map(x=>{count("atoms");
     need(Number.isInteger(x.child)&&x.child>v&&x.child<nodes.length,"topological_child");const c=ns[x.child];
     need(c.raw.rank===n.raw.rank+1,"adjacent_rank");
     need(typeof x.obs==="string"&&x.obs.length<=24&&JSON.stringify(c.raw.history)===JSON.stringify(n.raw.history.concat(a.name+":"+x.obs)),"observable_transition");
     need(!observed.has(x.obs)||observed.get(x.obs)===x.child,"hidden_atom_policy_leak");observed.set(x.obs,x.child);
     need(Array.isArray(x.worlds)&&x.worlds.length>0&&x.worlds.length<=N&&x.worlds.every(w=>n.raw.worlds.includes(w)),"atom_support");
     cover=cover.concat(x.worlds);grouped.set(x.child,(grouped.get(x.child)||[]).concat(x.worlds));
     const debit=vec(x.debit),release=vec(x.release),dt=Q(x.dt);need(cmp(dt,Z)>=0&&cmp(dt,O)<=0,"duration_profile");
     need(cmp(c.clock,add(n.clock,dt))===0,"joint_clock");
     need(Number.isInteger(x.paid_add)&&x.paid_add>=0&&x.paid_add<=3&&(x.paid_add&n.raw.state.paid)===0&&c.raw.state.paid===(n.raw.state.paid|x.paid_add),"paid_once");
     need(Number.isInteger(x.complete_add)&&x.complete_add>=0&&x.complete_add<=3&&(x.complete_add&n.raw.state.completed)===0&&c.raw.state.completed===(n.raw.state.completed|x.complete_add),"completion_once");
     need(Array.isArray(x.advance)&&x.advance.length===2&&x.advance.every(q=>Number.isInteger(q)&&q>=0&&q<=8),"cursor_advance");
     for(let j=0;j<2;j++)need(c.raw.state.cursors[j]===n.raw.state.cursors[j]+x.advance[j],"cursor_transition");
     need(cmp(debit[0],Q(String(x.advance[0]+x.advance[1])))===0,"cursor_debit");
     const bits=(x.paid_add&1?1:0)+(x.paid_add&2?1:0);
     need(cmp(debit[1],Q(String(bits)))===0&&(a.kind==="emit"?x.paid_add===(1<<a.side):bits===0),"paid_debit");
     for(let j=0;j<3;j++){
      need(cmp(add(debit[j],release[j]),reserve[j])<=0,"debit_release_reserve");
      need(cmp(c.used[j],add(n.used[j],debit[j]))===0,"used_prefix");
      need(cmp(c.held[j],sub(add(n.held[j],reserve[j]),add(debit[j],release[j])))===0,"held_prefix");
     }
     return{...x,dt};
    });
    need(eqset(cover,n.raw.worlds)&&new Set(cover).size===cover.length,"complete_joint_partition");
    for(const [child,ws] of grouped){need(eqset(ws,ns[child].raw.worlds),"child_information_cell");parents[child]++;}
    n.actions.push({...a,reserve,atoms});
   }
  }
  need(parents[0]===0&&parents.slice(1).every(n=>n===1),"observable_tree");
  out.prefix.push({stage:"admitted",nodes:nodes.length,actions,atoms:W.atoms,laws:K,worlds:N,seed_debit:seedCost.map(text)});
  function mass(p,ws){return sum(ws.map(w=>p[w]));}
  function probabilities(v,a,k){const n=ns[v],d=mass(laws[k],n.raw.worlds);return a.atoms.map(x=>cmp(d,Z)>0?div(mass(laws[k],x.worlds),d):rat(BigInt(x.worlds.length),BigInt(n.raw.worlds.length)));}
  function terminal(v,k){const n=ns[v],d=mass(laws[k],n.raw.worlds);
   return sum(n.raw.worlds.map(w=>mul(cmp(d,Z)>0?div(laws[k][w],d):rat(1n,BigInt(n.raw.worlds.length)),utility[n.raw.terminal.errors[w][0]+2*n.raw.terminal.errors[w][1]])));
  }
  function evaluate(p,k){const val=nodes.map(()=>Z),cap=nodes.map(()=>[Z,Z]);
   for(let v=nodes.length-1;v>=0;v--){const n=ns[v];count("capital_nodes");
    if(n.terminal){val[v]=terminal(v,k);for(let j=0;j<2;j++)cap[v][j]=div(sum(n.raw.worlds.map(w=>mul(mul(Q(String(N)),laws[k][w]),Q(String(n.raw.terminal.errors[w][j]))))),Q(String(n.raw.worlds.length)));}
    else{count("backups");const a=n.actions[p[v]],ps=probabilities(v,a,k);
     val[v]=box(sum(a.atoms.map((x,i)=>mul(ps[i],flow(box(val[x.child]),x.dt,a.driver)))));
     for(let j=0;j<2;j++)cap[v][j]=sum(a.atoms.map(x=>mul(rat(BigInt(x.worlds.length),BigInt(n.raw.worlds.length)),cap[x.child][j])));
    }
   }return{val,cap};
  }
  function outcome(p,w){let v=0;const trace=[];while(!ns[v].terminal){count("forward_steps");const a=ns[v].actions[p[v]],x=a.atoms.find(a=>a.worlds.includes(w));need(!!x,"world_route");
    trace.push({node:v,action:a.name,observation:x.obs,next:x.child});v=x.child;}
   return{world:w,terminal:v,kind:ns[v].raw.terminal.kind,errors:ns[v].raw.terminal.errors[w].slice(),state:{used:ns[v].raw.state.used.slice(),held:ns[v].raw.state.held.slice(),remaining:ns[v].raw.state.remaining.slice(),clock:ns[v].raw.state.clock,paid:ns[v].raw.state.paid,completed:ns[v].raw.state.completed,cursors:ns[v].raw.state.cursors.slice()},trace};
  }
  const decisions=nodes.filter(n=>n.terminal===null).map(n=>n.id),table=nodes.map(n=>n.terminal===null?0:null);
  let number=1;for(const v of decisions){number*=ns[v].actions.length;need(number<=4,"policy_catalogue_cap");}
  need(Number.isInteger(input.baseline_serial)&&input.baseline_serial>=0&&input.baseline_serial<number,"baseline_serial");
  need(Array.isArray(input.restricted_serials)&&input.restricted_serials.length>=1&&input.restricted_serials.length<=number&&new Set(input.restricted_serials).size===input.restricted_serials.length&&input.restricted_serials.every(i=>Number.isInteger(i)&&i>=0&&i<number),"restricted_catalogue");
  const baseline= laws.map(p=>[0,1].map(j=>sum(all.map(w=>mul(p[w],Q(String(m.baseline_errors[w][j])))))));
  out.phase="policy_enumeration";const columns=[];
  for(let serial=0;serial<number;serial++){count("policies");let code=serial;for(const v of decisions){table[v]=code%ns[v].actions.length;code=Math.floor(code/ns[v].actions.length);}
   const policy=table.slice(),evaluated=laws.map((_,k)=>evaluate(policy,k)),paths=all.map(w=>outcome(policy,w));
   if(serial===input.baseline_serial)need(paths.every(p=>JSON.stringify(p.errors)===JSON.stringify(m.baseline_errors[p.world])),"same_world_baseline");
   const values=evaluated.map(x=>x.val[0]),risks=evaluated.map(x=>x.cap[0]),difference=risks.map((r,k)=>r.map((x,j)=>sub(x,baseline[k][j])));
   for(let k=0;k<K;k++)for(let j=0;j<2;j++)need(cmp(risks[k][j],sum(paths.map(x=>mul(laws[k][x.world],Q(String(x.errors[j]))))))===0,"capital_root_direct_join");
   const column={serial,policy,values,risks,difference,worst:values.reduce(min),paths,capital:evaluated.map(x=>x.cap)};
   columns.push(column);out.columns.push({serial,policy,values:values.map(text),worst:text(column.worst),root_capital:risks.map(r=>r.map(text)),risk_difference:difference.map(r=>r.map(text)),paths,conditional_capital:column.capital.map(row=>row.map(r=>r.map(text)))});
   out.prefix.push({stage:"policy_complete",serial});
  }
  const feasiblePure=columns.filter(c=>c.difference.every(r=>r.every(x=>cmp(x,Z)<=0)));need(feasiblePure.length>0,"baseline_feasibility");
  const better=(a,b)=>cmp(a.worst,b.worst)>=0?a:b;
  const bestPure=feasiblePure.reduce(better),restricted=feasiblePure.filter(c=>input.restricted_serials.includes(c.serial)),bestRestricted=restricted.length?restricted.reduce(better):null;
  out.phase="LP";const d=number,last=number-1,rows=[];
  function row(name,a,b){need(a.length===d,"LP_row_shape");rows.push({name,a,b});}
  for(let i=0;i<last;i++){const a=Array.from({length:d},()=>Z);a[i]=neg(O);row("weight_nonnegative_"+i,a,Z);}
  row("last_weight_nonnegative",Array.from({length:d},(_,i)=>i<last?O:Z),O);
  const lower=Array.from({length:d},()=>Z);lower[last]=neg(O);row("value_lower",lower,Z);
  const upper=Array.from({length:d},()=>Z);upper[last]=O;row("value_upper",upper,O);
  for(let k=0;k<K;k++)for(let j=0;j<2;j++)row("risk_mu"+k+"_output"+j,Array.from({length:d},(_,i)=>i<last?sub(columns[i].difference[k][j],columns[last].difference[k][j]):Z),neg(columns[last].difference[k][j]));
  for(let k=0;k<K;k++)row("value_mu"+k,Array.from({length:d},(_,i)=>i<last?neg(sub(columns[i].values[k],columns[last].values[k])):O),columns[last].values[k]);
  need(rows.length<=15&&d<=4,"LP_size");
  const objective=Array.from({length:d},(_,i)=>i===last?O:Z);
  let best=null,certificate=null,feasibleVertices=0,singular=0;const optimalWeights=new Set(),basis=[];
  function weights(x){const w=x.slice(0,last);return w.concat([sub(O,sum(w))]);}
  function visitBasis(){need(W.lp_bases<basisLimit,"lp_basis_cap");count("lp_bases");
   const indices=basis.slice(),A=indices.map(i=>rows[i].a),b=indices.map(i=>rows[i].b),x=gaussian(A,b);
   if(x===null){singular++;out.prefix.push({stage:"LP_basis",basis:indices,status:"singular"});return;}
   if(!rows.every(r=>cmp(dot(r.a,x),r.b)<=0)){out.prefix.push({stage:"LP_basis",basis:indices,status:"infeasible"});return;}
   feasibleVertices++;const w=weights(x),value=x[last],key=JSON.stringify(w.map(text));
   need(w.every(t=>cmp(t,Z)>=0)&&cmp(sum(w),O)===0,"simplex_reconstruction");
   if(best===null||cmp(value,best.value)>0){best={x,w,value,basis:indices};optimalWeights.clear();optimalWeights.add(key);}
   else if(cmp(value,best.value)===0)optimalWeights.add(key);
   const trans=A.map((_,j)=>A.map(r=>r[j])),y=gaussian(trans,objective);
   need(y!==null,"nonsingular_transpose");
   if(y.every(t=>cmp(t,Z)>=0)){
    const bound=dot(b,y);need(cmp(bound,value)===0,"LP_dual_equality");
    const full=rows.map(()=>Z);indices.forEach((i,j)=>full[i]=y[j]);certificate={multipliers:full,objective:bound,basis:indices};
   }
   out.prefix.push({stage:"LP_basis",basis:indices,status:"feasible",value:text(value)});
  }
  function choose(start){if(basis.length===d){visitBasis();return;}for(let i=start;i<=rows.length-(d-basis.length);i++){basis.push(i);choose(i+1);basis.pop();}}
  choose(0);
  need(best!==null&&certificate!==null,"LP_primal_dual_missing");need(cmp(best.value,certificate.objective)===0,"LP_optimality_gap");
  const rootCapital=laws.map((_,k)=>[0,1].map(j=>sum(columns.map((c,i)=>mul(best.w[i],c.risks[k][j])))));
  const residual=rootCapital.map((r,k)=>r.map((x,j)=>sub(x,baseline[k][j])));
  need(residual.every(r=>r.every(x=>cmp(x,Z)<=0)),"portfolio_root_risk");
  const lawValues=laws.map((_,k)=>sum(columns.map((c,i)=>mul(best.w[i],c.values[k]))));need(cmp(lawValues.reduce(min),best.value)===0,"robust_value_join");
  out.phase="seed_representation";let seedDen=1n;
  for(const w of best.w){let a=seedDen,b=w[1];while(b){count("gcd_iterations");const t=io((x,y)=>x%y,a,b);a=b;b=t;}seedDen=mi(io((x,y)=>x/y,seedDen,a),w[1]);}
  const seedCounts=best.w.map(w=>{const n=mi(seedDen,w[0]);need(io((x,y)=>x%y,n,w[1])===0n,"seed_integral_count");return io((x,y)=>x/y,n,w[1]);});
  let cursor=0n;const cuts=seedCounts.map(n=>{cursor=ai(cursor,n);return String(cursor);});need(cursor===seedDen,"seed_ticket_mass");
  const lowerDen=io((x,y)=>x-y,seedDen,1n),dyadic=io((x,y)=>x&y,seedDen,lowerDen)===0n,bits=seedDen.toString(2).length-1;
  const seedPlan={denominator:String(seedDen),counts:seedCounts.map(String),exclusive_upper_cuts:cuts,
   uniform_bit_width:dyadic?bits:null,direct_uniform_u64_profile:dyadic&&bits<=64,
   uniform_source_and_cost_realization:"External premise, not generated or benchmarked by this mathematical oracle.",
   selector:"Given an exact uniform ticket 0<=ticket<denominator, choose first exclusive_upper_cut>ticket; at most4 integer comparisons."};
  out.result={
   policy_count:number,baseline_serial:input.baseline_serial,decision_nodes:decisions,
   best_deterministic:{serial:bestPure.serial,value:text(bestPure.worst)},
   individually_feasible_serials:feasiblePure.map(c=>c.serial),
   randomized_minus_best_deterministic:text(sub(best.value,bestPure.worst)),
   best_restricted:bestRestricted?{serial:bestRestricted.serial,value:text(bestRestricted.worst)}:null,
   baseline_risk:baseline.map(r=>r.map(text)),root_capital:rootCapital.map(r=>r.map(text)),risk_residuals:residual.map(r=>r.map(text)),
   seed_plan:seedPlan,
   seed_capital:{reference_world_probability:"1/"+N,shared_weights_across_mu:true,before_seed:rootCapital.map(r=>r.map(text)),after_seed:columns.map((c,i)=>({serial:i,weight:text(best.w[i]),capital:c.risks.map(r=>r.map(text))}))},
   per_mu_pure_upper_relaxation:laws.map((_,k)=>text(columns.map(c=>c.values[k]).reduce(max))),
   lp:{dimension:d,rows:rows.map(r=>({name:r.name,a:r.a.map(text),b:text(r.b)})),objective:objective.map(text),
    x:best.x.map(text),weights:best.w.map(text),value:text(best.value),values_by_mu:lawValues.map(text),
    basis:best.basis,dual:{multipliers:certificate.multipliers.map(text),objective:text(certificate.objective),basis:certificate.basis},
    feasible_bases:feasibleVertices,singular_bases:singular,unique_weights:optimalWeights.size===1,optimal_weight_vertices:Array.from(optimalWeights).map(x=>JSON.parse(x))},
   capital_profile:"Conditional martingale under uniform reference worlds with density N*mu_k(world); seed root capital is the shared-weight mean. No preassigned capital-labelled action filter.",
   objective_profile:"Early public independent seed, affine zero-flow seed aggregator, nonlinear y-only backups inside each policy.",
   subject:"Episode",preference_profile:"frozen_no_update",finite_mu_catalogue_only:true,infinite_convex_U_solved:false,randomized_class_enlarges_deterministic:true,
   physical_price:null,performance_claim:false
  };
  out.phase="complete";out.complete=true;
 }catch(e){out.complete=false;out.first_error={type:e.name||"Error",message:String(e.message||e),phase:out.phase};}
 return out;
}
