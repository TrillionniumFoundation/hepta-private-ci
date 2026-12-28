"use strict";
function reviewDag(h,source,actual,previousQ48){
 const R={schema:"hepta.root.Q48-DAG-interval-review.v1",complete:false,checks:0,first_error:null,graphs:0,tables:0,nodes:0,service_values:0,choice_values:0,transport_views:0,exact_exp_profiles:0,new_H:0,new_Rust:0,new_Reader:0,new_model:0,owner_changes:0};
 const ck=(v,s)=>{R.checks++;if(!v)throw Error(s);},same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
 const Q=1n<<32n,S=1n<<48n,D=1n<<38n,G=1n<<96n;
 function rat(n,d=1n){ck(d!==0n,"nonzero rational denominator");if(d<0n){n=-n;d=-d;}let a=n<0n?-n:n,b=d;while(b){[a,b]=[b,a%b];}return {n:n/a,d:d/a};}
 const z=rat(0n),one=rat(1n),four=rat(4n),low=rat(-4n);
 const add=(a,b)=>rat(a.n*b.d+b.n*a.d,a.d*b.d),neg=a=>rat(-a.n,a.d),sub=(a,b)=>add(a,neg(b)),mul=(a,b)=>rat(a.n*b.n,a.d*b.d),div=(a,b)=>rat(a.n*b.d,a.d*b.n),cmp=(a,b)=>a.n*b.d-b.n*a.d;
 const min=(a,b)=>cmp(a,b)<=0n?a:b,max=(a,b)=>cmp(a,b)>=0n?a:b,pack=a=>[a.n.toString(),a.d.toString()];
 const read=a=>{ck(Array.isArray(a)&&a.length===2&&a.every(x=>typeof x==="string"),"rational representation");const r=rat(BigInt(a[0]),BigInt(a[1]));ck(same(pack(r),a),"canonical rational");return r;};
 const eq=(a,b,label)=>ck(cmp(a,b)===0n,label),saved=(a,b,label)=>eq(read(a),b,label);
 const floor=a=>a.n>=0n?a.n/a.d:-((-a.n+a.d-1n)/a.d),ceil=a=>-floor(neg(a)),up=(n,d)=>n/d+(n%d===0n?0n:1n);
 const width=a=>sub(a[1],a[0]),pair=a=>a.map(read),packed=a=>a.map(pack);
 const checkPair=(a,b,label)=>{saved(a[0],b[0],label+" lower");saved(a[1],b[1],label+" upper");};
 const contains=(a,b)=>cmp(a[0],b[0])<=0n&&cmp(b[1],a[1])<=0n;
 const round=(a,grid)=>[rat(floor(mul(a[0],rat(grid))),grid),rat(ceil(mul(a[1],rat(grid))),grid)];
 const flow=(e,y)=>div(mul(mul(four,e),y),add(four,mul(sub(one,e),y)));
 function members(b){const m={};for(const f of b.payloads){ck(typeof f.content==="string"&&h.utf8(f.content).length===f.bytes&&h.sha256(f.content)===f.sha256,"full member pin "+f.name);ck(m[f.name]===undefined,"unique member");m[f.name]=f.content;}return m;}
 const exponentials=new Map();
 function exponential(n){
  const key=JSON.stringify([n.P,n.duration]);if(exponentials.has(key))return exponentials.get(key);
  const U=(4n*Q-BigInt(n.P[0])-BigInt(n.P[1]))*BigInt(n.duration);
  ck(U>=0n&&U<=54n*Q,"fixed exponential domain");let l=S,u=S,sl=S,su=S;
  if(U){for(let k=1n;k<=40n;k++){l=l*U/(k*D);u=up(u*U,k*D);sl+=l;su+=u;}su+=up(u*U*42n,41n*(42n*D-U));}
  function exactTaylor(N){let total=z,p=1n,den=1n,f=1n,term=one;
   for(let k=0;k<=N;k++){if(k){p*=U;den*=D;f*=BigInt(k);}term=rat(p,den*f);total=add(total,term);}
   const x=rat(U,D),tail=div(div(mul(term,x),rat(BigInt(N+1))),sub(one,div(x,rat(BigInt(N+2)))));
   return [total,add(total,tail)];}
  const e48=exactTaylor(48),e64=exactTaylor(64);
  ck(contains([rat(sl,S),rat(su,S)],e64)&&contains(e48,e64),"integer and exact exponential enclosures");
  ck(su-sl<=54n&&su<3n*S,"Q48 finite profile bound");
  const out={q:[sl,su],exact:e48,independent:e64};exponentials.set(key,out);R.exact_exp_profiles++;return out;
 }
 function decision(actions){
  const winners=[];actions.forEach((v,i)=>{if(actions.every((w,j)=>i===j||cmp(v[0],w[1])>0n))winners.push(i);});
  ck(winners.length<=1,"strict winner uniqueness");
  const lower=actions.map(v=>v[0]).reduce(max),contenders=[];
  actions.forEach((v,i)=>{if(cmp(v[1],lower)>=0n)contenders.push(i);});
  return {selected:winners.length?winners[0]:null,status:winners.length?"strict_local_choice":"ambiguity",contenders};
 }
 try{
  const sm=members(source),am=members(actual);
  for(const k of Object.keys(sm))ck(sm[k]===am[k],"frozen source identical "+k);
  ck(sm["source/ORIGINAL_Q48_REFERENCE.js"]===previousQ48,"accepted Q48 core byte identity");
  const p=JSON.parse(am["FIXED_PLAN.json"]),x=JSON.parse(am["actual/RESULT.json"]),ex=JSON.parse(am["actual/EXECUTION.json"]);
  ck(source.actual===null&&ex.source.entry_attempts===0&&ex.entry_attempts===1&&actual.actual.entry_attempts===1&&actual.actual.complete,"one original reference entry");
  ck(x.complete&&x.status==="all_fixed_checks_passed"&&x.first_error===null,"original reference complete");
  const actualPin=actual.actual.result;ck(actualPin.bytes===h.utf8(am["actual/RESULT.json"]).length&&actualPin.sha256===h.sha256(am["actual/RESULT.json"]),"original result pin");
  for(const name of ["H","Reader","model","Rust_calls","owner_changes","new_parameters"])ck(x.scope[name]===0,"zero target execution "+name);
  ck(x.scope.Q96_production_admitted===false&&p.graphs.length===5&&x.graphs.length===5,"fixed five graph scope");
  const all={},tables={},expectedCache=new Set();let inputNodes=0,inputEdges=0;
  for(let gi=0;gi<p.graphs.length;gi++){
   const g=p.graphs[gi],out=x.graphs[gi],order=[],col={},keys={};inputNodes+=Object.keys(g.nodes).length;
   ck(out.name===g.name,"fixed graph ordering");
   function visit(id){ck(Object.hasOwn(g.nodes,id),"known child");if(col[id]===2)return;ck(col[id]!==1,"acyclic");col[id]=1;const n=g.nodes[id];
    ck(n.context.profile==="Riccati-original-v1"&&n.context.law_version===g.name&&BigInt(n.context.cumulative_fee_Q32)>=0n,"full context");
    const children=n.kind==="service"?n.edges.map(e=>e[0]):n.kind==="choice"?n.actions:[];
    children.forEach(child=>{inputEdges++;visit(child);ck(g.nodes[child].context.clock===n.context.clock+(n.kind==="service"?n.duration:0),"completion clock");});
    if(n.kind==="choice"){ck(n.actions.length===5&&n.action_labels.length===5&&new Set(n.action_labels).size===5,"complete five action menu");const sig=JSON.stringify(n.action_labels);ck(keys[n.public_key]===undefined||keys[n.public_key]===sig,"compatible public action key");keys[n.public_key]=sig;}
    col[id]=2;order.push(id);
   }
   visit(g.root);ck(order.length===Object.keys(g.nodes).length,"all declared nodes reachable");
   all[g.name]={g,out};tables[g.name]={};
   for(const name of ["coarse","fine","coarse_policy","fine_policy"]){
    const t=out[name],fixed=name.endsWith("_policy"),coarse=name.startsWith("coarse"),vals={};
    ck(t.graph===g.name&&t.fixed===fixed&&same(t.order,order),"table identity/order");
    ck(t.backend===(coarse?"Q48_exp_Q32_value":"existing_exact_Taylor_Q96_reference"),"precision identity");
    for(const id of order){
     const n=g.nodes[id],v=t.nodes[id];let value,B,beta,kappa=one,actions=null,d=null;
     if(n.kind==="terminal"){
      value=[rat(BigInt(n.lo_raw),Q),rat(BigInt(n.hi_raw),Q)];B=beta=width(value);ck(n.terminal_fee_already_included===true,"net terminal declared");
     }else if(n.kind==="service"){
      const E=exponential(n);ck(same(v.E_Q48,E.q.map(String)),"Q48 exponent bytes");
      let mass=0n,mean=[z,z],weighted=z;
      for(const [child,count]of n.edges){const c=BigInt(count),cv=vals[child];mass+=c;mean=mean.map((y,j)=>add(y,mul(rat(c),cv.value[j])));weighted=add(weighted,mul(rat(c),cv.B));}
      ck(mass>=1n&&mass<=64n,"complete conditional mass");mean=mean.map(y=>div(y,rat(mass)));
      checkPair(v.conditional_mean,mean,"unrounded mean");
      const ee=coarse?E.q.map(e=>rat(e,S)):E.exact;
      const numeric=round([flow(ee[1],mean[0]),flow(ee[0],mean[1])],coarse?Q:G);
      checkPair(v.numeric_interval,numeric,"independent outward Mobius");
      const tighter=[flow(E.independent[1],mean[0]),flow(E.independent[0],mean[1])];
      ck(contains(numeric,tighter),"contains independent 64-term exact endpoints");
      kappa=rat(E.q[1],S);const radius=rat(up(4n*E.q[1]*BigInt(n.law_tv_Q32),S),Q);
      value=[max(low,sub(numeric[0],radius)),min(z,add(numeric[1],radius))];
      beta=add(add(rat(E.q[1]-E.q[0],S),rat(2n,coarse?Q:G)),mul(rat(2n),radius));
      B=add(beta,mul(kappa,div(weighted,rat(mass))));
      saved(v.law_radius,radius,"TV radius");
      if(coarse){const raw=v.original_Q48_return;ck(BigInt(raw.M)===mass&&raw.children.length===n.edges.length,"original integer-law return");
       n.edges.forEach(([child,c],i)=>{const cv=vals[child].value;ck(raw.children[i][0]===String(c),"original count");cv.forEach((y,j)=>{ck((y.n*Q)%y.d===0n&&BigInt(raw.children[i][j+1])===y.n*Q/y.d,"original exact Q32 endpoint");});});
       ck(same(raw.value,numeric.map(y=>(y.n*Q/y.d).toString())),"original kernel value");}
      else ck(v.original_Q48_return===null,"reference not Rust return");
      const cache=[g.name,id,n.context,n.P,n.duration,t.backend,n.edges.map(([child,c])=>[child,c,packed(vals[child].value)]),n.law_tv_Q32];
      expectedCache.add(JSON.stringify(cache));R.service_values++;
     }else{
      actions=n.actions.map(child=>vals[child].value);const selected=g.policy[n.public_key];ck(Number.isSafeInteger(selected)&&selected>=0&&selected<5,"fixed policy");
      value=fixed?actions[selected]:[actions.map(a=>a[0]).reduce(max),actions.map(a=>a[1]).reduce(max)];
      B=fixed?vals[n.actions[selected]].B:n.actions.map(child=>vals[child].B).reduce(max);beta=z;
      ck(same(v.actions,actions.map(packed)),"all action intervals");
      if(fixed)ck(v.selected===selected&&v.decision.status==="existing_compatible_policy","fixed public policy");
      else{d=decision(actions);ck(v.decision.status===d.status&&v.decision.selected===d.selected&&same(v.decision.contenders,d.contenders),"strict selection/abstention");}
      R.choice_values++;
     }
     checkPair(v.value,value,"node interval");saved(v.width,width(value),"actual width");saved(v.width_bound,B,"end-to-end width bound");saved(v.local_width_defect,beta,"local defect");saved(v.kappa,kappa,"local Lipschitz bound");
     ck(cmp(width(value),B)<=0n&&cmp(low,value[0])<=0n&&cmp(value[0],value[1])<=0n&&cmp(value[1],z)<=0n,"valid bounded enclosure");
     vals[id]={value,B,beta,kappa,actions,d};R.nodes++;
    }
    tables[g.name][name]=vals;R.tables++;
   }
   for(const level of ["coarse","fine"]){
    const fixed=tables[g.name][level+"_policy"],opt=tables[g.name][level],weights={};order.forEach(id=>weights[id]=z);weights[g.root]=one;
    for(const id of order.slice().reverse()){
     const n=g.nodes[id],w=weights[id];
     if(n.kind==="choice"){const ch=n.actions[g.policy[n.public_key]];weights[ch]=add(weights[ch],w);}
     if(n.kind==="service"){const mass=n.edges.reduce((a,e)=>a+e[1],0);for(const [ch,c]of n.edges)weights[ch]=add(weights[ch],mul(mul(w,fixed[id].kappa),rat(BigInt(c),BigInt(mass))));}
    }
    let total=z;const st=out[level+"_transport"];
    order.forEach(id=>{saved(st.weights[id],weights[id],"all incoming weights");total=add(total,mul(weights[id],fixed[id].beta));});
    saved(st.sum_defects,total,"forward defect sum");eq(total,fixed[g.root].B,"forward/backward identity");R.transport_views++;
    const rr=out[level+"_regret"],upper=max(z,sub(opt[g.root].value[1],fixed[g.root].value[0]));saved(rr.root_gap_upper,upper,"root policy gap bound");
    if(Object.values(g.nodes).some(n=>n.kind==="service"&&BigInt(n.law_tv_Q32)>0n)){ck(rr.transport_upper===null,"uncertain-law same-law transport disabled");}
    else{
     const bound={};for(const id of order){const n=g.nodes[id];
      if(n.kind==="terminal")bound[id]=z;
      else if(n.kind==="service"){let total=z,m=0n;for(const [ch,c]of n.edges){m+=BigInt(c);total=add(total,mul(rat(BigInt(c)),bound[ch]));}bound[id]=mul(opt[id].kappa,div(total,rat(m)));}
      else{const selected=g.policy[n.public_key],o=opt[id],delta=o.d.selected===selected?z:max(z,sub(o.actions.map(a=>a[1]).reduce(max),o.actions[selected][0]));saved(rr.local_regret_upper[id],delta,"policy local regret bound");bound[id]=add(delta,bound[n.actions[selected]]);}
     }
     saved(rr.transport_upper,bound[g.root],"same-law regret propagation");saved(rr.valid_minimum,min(upper,bound[g.root]),"two valid regret upper bounds");
    }
   }
   if(g.nodes[g.root].kind==="choice"){const ref=out.refinement;ck(ref.owner_mutations===0&&ref.history.length===2,"bounded no-commit refinement");
    const ca=tables[g.name].coarse[g.root].actions,fa=tables[g.name].fine[g.root].actions;ca.forEach((a,i)=>ck(contains(a,fa[i]),"same-input nested precision"));
    ref.history.forEach((r,i)=>{const d=decision(i?fa:ca);ck(r.decision.status===d.status&&r.decision.selected===d.selected&&r.production_admitted===(i===0),"reference backend cannot become production admission");});
    ck(ref.status===(decision(fa).selected===null?"ambiguity_at_refinement_cap":"strict_at_declared_mathematical_level"),"honest finite refinement outcome");}
   R.graphs++;
  }
  ck(inputNodes===31&&inputEdges===31,"full fixed input graph inventory");
  ck(expectedCache.size===24&&same([...expectedCache].sort(),x.cache_inventory.service_keys.slice().sort()),"cache key full exact graph/context/precision/law/value identity");
  ck(x.cache_inventory.exp_keys.length===2,"two actual kernel exponent profiles");
  const chain=tables.six_service_rounding_chain.coarse.s6.value;
  saved(x.special.chain_coarse_Q32_width,mul(width(chain),rat(Q)),"multi-step rounding counterexample");
  eq(mul(width(chain),rat(Q)),rat(7n),"six-step width seven ticks");
  const directE=exponential({P:["0","0"],duration:6}),direct=round([flow(directE.exact[1],rat(-1n)),flow(directE.exact[0],rat(-1n))],G);
  checkPair(x.special.chain_independent_reference,direct,"independent semigroup flow");ck(contains(chain,direct),"coarse repeated enclosure contains independent semigroup");
  saved(all.shared_child_diamond.out.coarse_transport.weights.leaf,one,"diamond leaf incoming total one");
  ck(cmp(rat(2n,3n*Q),width(tables.shared_child_diamond.coarse.root.value))<0n,"overwrite incoming mass is invalid");
  const close=tables.five_action_refinable_overlap;eq(close.fine.root.actions[0][0],rat(-64n*Q-1n,64n*Q),"sub-tick best action");
  eq(close.fine.root.actions[1][0],rat(-64n*Q-2n,64n*Q),"sub-tick incumbent");saved(x.special.close_exact_gap,rat(1n,64n*Q),"positive true gap below Q32");
  ck(close.coarse.root.d.selected===null&&close.fine.root.d.selected===0,"strict order resolves only at finer mathematical level");
  ck(tables.five_action_exact_tie.fine.root.d.selected===null,"exact tie stays unresolved");
  checkPair(all.five_action_intrinsic_law_overlap.out.fine.nodes.uncertain.value,[rat(-33n,16n),rat(-31n,16n)],"intrinsic law uncertainty survives precision");
  ck(tables.five_action_intrinsic_law_overlap.fine.root.d.selected===null,"ambiguous law stays unresolved");
  const w=x.actual_work;ck(w.core.admissions===5&&w.core.evaluations===20&&w.core.fixed_views===10&&w.core.service_cache_entries===24&&w.core.service_cache_hits===24,"original bounded work counters");
  ck(w.production_kernel.exp_calls===2&&w.production_kernel.term_steps===40&&w.production_kernel.mean_calls===12&&w.production_kernel.select_calls===0,"no old four-slot selector");
  ck(w.exact.flow_calls===13&&w.exact.flow_returns===13&&w.exact.conditional_atoms===16&&w.checker.assertions===1143,"original reference/checker counts preserved");
  for(const row of Object.values(w))ck(row.first_error===null,"no suppressed original error");
  R.input_graph_nodes=inputNodes;R.input_graph_edges=inputEdges;R.local_two_tick_is_global_bound=false;R.Q96_production_admitted=false;
  R.interface_cost_correction="Unresolved forbids new task commit; actual solver/check/refinement/transport costs remain charged.";
  R.complete=true;
 }catch(e){R.first_error=String(e.message);}
 return R;
}
return {reviewDag};
