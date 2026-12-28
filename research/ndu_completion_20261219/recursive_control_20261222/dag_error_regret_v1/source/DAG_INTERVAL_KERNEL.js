"use strict";
function createDagIntervalKernel(A,K) {
  const Q=1n<<32n,S=1n<<48n,zero=A.zero,one=A.one,minusFour=A.rat(-4n);
  const work={admissions:0,evaluations:0,fixed_views:0,exp_cache_hits:0,service_cache_hits:0,
    service_cache_entries:0,decision_calls:0,transport_edges:0,refinement_requests:0,first_error:null};
  const admitted=new Map(),expCache=new Map(),serviceCache=new Map();
  let pending=null;
  function need(v,s){A.need(v,s);}
  function integer(s){need(typeof s==="string"&&s.length<=42&&/^-?(0|[1-9][0-9]*)$/.test(s)&&s!=="-0","DAG integer");return BigInt(s);}
  const same=(x,y)=>A.equal(x[0],y[0])&&A.equal(x[1],y[1]);
  const pack=A.packInterval;
  const width=v=>A.sub(v[1],v[0]);
  const ceilPositive=x=>x.n/x.d+(x.n%x.d===0n?0n:1n);
  function admit(g) {
    const serial=JSON.stringify(g),old=admitted.get(g.name);
    if(old){need(old.serial===serial,"immutable graph version");return old;}
    need(typeof g.name==="string"&&g.name.length<=96,"graph name");
    need(admitted.size<5,"graph count cap");
    const ids=Object.keys(g.nodes);need(ids.length>=1&&ids.length<=32,"node cap");
    const colour=new Map(),order=[],keys=new Map();let edges=0;
    function visit(id,depth){
      need(depth<=16&&Object.hasOwn(g.nodes,id),"depth and child existence");
      if(colour.get(id)===2)return;
      need(colour.get(id)!==1,"acyclic graph");colour.set(id,1);
      const n=g.nodes[id];
      need(n.context&&Number.isSafeInteger(n.context.clock)&&n.context.clock>=0&&n.context.clock<=9,"complete clock context");
      need(integer(n.context.cumulative_fee_Q32)>=0n&&n.context.profile==="Riccati-original-v1"&&n.context.law_version===g.name&&typeof n.context.public_state==="string","full cost/law/profile state key");
      if(n.kind==="terminal"){
        const lo=integer(n.lo_raw),hi=integer(n.hi_raw);
        need(lo>=-4n*Q&&lo<=hi&&hi<=0n&&n.terminal_fee_already_included===true,"complete terminal net value");
      }else if(n.kind==="service"){
        need(Array.isArray(n.P)&&n.P.length===2&&n.P.map(integer).every(p=>p>=-Q&&p<=Q),"held P");
        need(Number.isSafeInteger(n.duration)&&n.duration>=0&&n.duration<=9,"integer common clock");
        const tv=integer(n.law_tv_Q32);need(tv>=0n&&tv<=Q,"declared law TV");
        need(Array.isArray(n.edges)&&n.edges.length>=1&&n.edges.length<=64,"positive edge menu");
        let M=0;
        for(const [child,count] of n.edges){
          need(Number.isSafeInteger(count)&&count>=1&&count<=64,"positive conditional multiplicity");
          M+=count;edges++;visit(child,depth+1);
          need(g.nodes[child].context.clock===n.context.clock+n.duration,"fixed edge common clock");
        }
        need(M<=64,"conditional total mass");
      }else if(n.kind==="choice"){
        need(typeof n.public_key==="string"&&Array.isArray(n.actions)&&n.actions.length>=1&&n.actions.length<=8,"finite public action menu");
        need(Array.isArray(n.action_labels)&&n.action_labels.length===n.actions.length&&new Set(n.action_labels).size===n.actions.length,"semantic action labels");
        const signature=JSON.stringify(n.action_labels);
        need(!keys.has(n.public_key)||keys.get(n.public_key)===signature,"shared-key action compatibility");
        keys.set(n.public_key,signature);
        for(const child of n.actions){edges++;visit(child,depth+1);need(g.nodes[child].context.clock===n.context.clock,"zero-time choice edge");}
        const selected=g.policy[n.public_key];
        need(Number.isSafeInteger(selected)&&selected>=0&&selected<n.actions.length,"complete compatible incumbent table");
      }else need(false,"node kind");
      colour.set(id,2);order.push(id);
    }
    visit(g.root,0);need(order.length===ids.length&&edges<=64,"complete graph and edge cap");
    const admittedRow={serial,order,edges};admitted.set(g.name,admittedRow);work.admissions++;
    return admittedRow;
  }
  function getE(n) {
    const key=JSON.stringify([n.P,n.duration]);
    if(expCache.has(key)){work.exp_cache_hits++;return expCache.get(key);}
    const row=K.exponential(n.P,n.duration);expCache.set(key,row);return row;
  }
  function strictDecision(intervals) {
    work.decision_calls++;need(intervals.length>=1&&intervals.length<=8,"finite K admission");
    const lower=intervals.map(v=>v[0]).reduce(A.max);
    const contenders=[];
    intervals.forEach((v,i)=>{if(A.cmp(v[1],lower)>=0)contenders.push(i);});
    if(contenders.length!==1)return {status:"ambiguity",selected:null,contenders,
      intervals:intervals.map(pack),reason:"overlapping_declared_bounds"};
    const selected=contenders[0],others=intervals.filter((v,i)=>i!==selected);
    const gap=others.length?A.sub(intervals[selected][0],others.map(v=>v[1]).reduce(A.max)):null;
    need(gap===null||A.cmp(gap,zero)>0,"strict lower beats all other uppers");
    return {status:"strict_local_choice",selected,contenders,intervals:intervals.map(pack),gap:gap===null?null:A.pack(gap)};
  }
  function service(g,id,n,values,backend) {
    const Erow=getE(n),elo=integer(Erow.E[0]),ehi=integer(Erow.E[1]),kappa=A.rat(ehi,S);
    const key=JSON.stringify([g.name,id,n.context,n.P,n.duration,backend,n.edges.map(([child,count])=>[child,count,pack(values[child].value)]),n.law_tv_Q32]);
    let returned=serviceCache.get(key);
    if(returned)work.service_cache_hits++;
    else{
      let numeric,original=null,meanInterval=null;
      if(backend==="Q48_exp_Q32_value"){
        const children=n.edges.map(([child,count])=>{
          const v=values[child].value;
          need((v[0].n*Q)%v[0].d===0n&&(v[1].n*Q)%v[1].d===0n,"Q32 endpoint admission");
          return [String(count),(v[0].n*Q/v[0].d).toString(),(v[1].n*Q/v[1].d).toString()];
        });
        original=K.meanFlow(Erow,children);numeric=original.value.map(s=>A.rat(integer(s),Q));
        meanInterval=original.Z.map(z=>A.rat(-integer(z),integer(original.M)*Q));
      }else{
        need(backend==="existing_exact_Taylor_Q96_reference","declared mathematical backend");
        const children=n.edges.map(([child,count])=>[count,values[child].value]);
        meanInterval=A.mean(children);numeric=A.flow(n.P.map(Number),n.duration,meanInterval);
      }
      if(pending)pending.last_returned_numerical={id,backend,value:pack(numeric),original_Q48_return:original};
      const tv=integer(n.law_tv_Q32),lawRaw=ceilPositive(A.rat(4n*ehi*tv,S)),lawRadius=A.rat(lawRaw,Q);
      const value=[A.max(minusFour,A.sub(numeric[0],lawRadius)),A.min(zero,A.add(numeric[1],lawRadius))];
      A.readInterval(pack(value));
      const grid=backend==="Q48_exp_Q32_value"?Q:(1n<<96n);
      const beta=A.add(A.add(A.rat(ehi-elo,S),A.rat(2n,grid)),A.mul(A.rat(2n),lawRadius));
      returned={value,kappa,beta,lawRadius,Erow,numeric,original,meanInterval};
      serviceCache.set(key,returned);work.service_cache_entries++;
    }
    let M=0,total=zero;
    for(const [child,count] of n.edges){M+=count;total=A.add(total,A.mul(A.integer(count),values[child].bound));}
    const bound=A.add(returned.beta,A.mul(returned.kappa,A.div(total,A.integer(M))));
    return {...returned,bound,M};
  }
  function evaluate(g,backend,fixed=false) {
    const {order}=admit(g);work.evaluations++;if(fixed)work.fixed_views++;
    need(work.evaluations<=20,"evaluation cap");
    const values={};pending={kind:"DAG_evaluation",graph:g.name,backend,fixed,completed:[]};
    for(const id of order){
      const n=g.nodes[id];let row;
      if(n.kind==="terminal"){
        const value=[A.rat(integer(n.lo_raw),Q),A.rat(integer(n.hi_raw),Q)];
        row={value,bound:width(value),beta:width(value),kappa:one};
      }else if(n.kind==="service")row=service(g,id,n,values,backend);
      else{
        const actions=n.actions.map(child=>values[child].value);
        const selected=fixed?g.policy[n.public_key]:null;
        const value=fixed?actions[selected]:[actions.map(v=>v[0]).reduce(A.max),actions.map(v=>v[1]).reduce(A.max)];
        const bound=fixed?values[n.actions[selected]].bound:n.actions.map(child=>values[child].bound).reduce(A.max);
        row={value,bound,beta:zero,kappa:one,actions,selected,
          decision:fixed?{status:"existing_compatible_policy",selected}:strictDecision(actions)};
      }
      need(A.cmp(width(row.value),row.bound)<=0,"end-to-end interval width bound");
      values[id]=row;pending.completed.push({id,value:pack(row.value),width_bound:A.pack(row.bound)});
    }
    pending=null;return {graph:g.name,backend,fixed,order,values};
  }
  function packed(table) {
    const nodes={};
    for(const [id,v] of Object.entries(table.values))nodes[id]={value:pack(v.value),width:A.pack(width(v.value)),
      width_bound:A.pack(v.bound),local_width_defect:A.pack(v.beta),kappa:A.pack(v.kappa),
      law_radius:v.lawRadius?A.pack(v.lawRadius):null,E_Q48:v.Erow?v.Erow.E:null,
      actions:v.actions?v.actions.map(pack):null,selected:v.selected??null,decision:v.decision??null,
      original_Q48_return:v.original??null,
      numeric_interval:v.numeric?pack(v.numeric):null,conditional_mean:v.meanInterval?pack(v.meanInterval):null};
    return {graph:table.graph,backend:table.backend,fixed:table.fixed,order:table.order,nodes};
  }
  function transport(g,fixed) {
    const weights={};fixed.order.forEach(id=>weights[id]=zero);weights[g.root]=one;
    for(const id of fixed.order.slice().reverse()){
      const n=g.nodes[id],v=fixed.values[id],w=weights[id];
      if(n.kind==="terminal")continue;
      if(n.kind==="choice"){
        const child=n.actions[g.policy[n.public_key]];weights[child]=A.add(weights[child],w);work.transport_edges++;
      }else{
        const M=n.edges.reduce((a,e)=>a+e[1],0);
        for(const [child,count] of n.edges){
          const increment=A.mul(A.mul(w,v.kappa),A.rat(BigInt(count),BigInt(M)));
          weights[child]=A.add(weights[child],increment);work.transport_edges++;
        }
      }
    }
    let sum=zero;for(const id of fixed.order)sum=A.add(sum,A.mul(weights[id],fixed.values[id].beta));
    need(A.equal(sum,fixed.values[g.root].bound),"all-incoming defect identity");
    return {weights:Object.fromEntries(Object.entries(weights).map(([id,w])=>[id,A.pack(w)])),sum_defects:A.pack(sum)};
  }
  function regret(g,optimal,fixed) {
    const upper=A.max(zero,A.sub(optimal.values[g.root].value[1],fixed.values[g.root].value[0]));
    if(Object.values(g.nodes).some(n=>n.kind==="service"&&integer(n.law_tv_Q32)>0n))
      return {root_gap_upper:A.pack(upper),transport_upper:null,reason:"uncertain_law_use_robust_root_intervals"};
    const bounds={},local={};
    for(const id of optimal.order){
      const n=g.nodes[id];
      if(n.kind==="terminal"){bounds[id]=zero;continue;}
      if(n.kind==="service"){
        let sum=zero,M=0;for(const [child,count] of n.edges){M+=count;sum=A.add(sum,A.mul(A.integer(count),bounds[child]));}
        bounds[id]=A.mul(optimal.values[id].kappa,A.div(sum,A.integer(M)));continue;
      }
      const v=optimal.values[id],selected=g.policy[n.public_key];
      const delta=v.decision.status==="strict_local_choice"&&v.decision.selected===selected?zero:
        A.max(zero,A.sub(v.actions.map(x=>x[1]).reduce(A.max),v.actions[selected][0]));
      local[id]=A.pack(delta);bounds[id]=A.add(delta,bounds[n.actions[selected]]);
    }
    return {root_gap_upper:A.pack(upper),transport_upper:A.pack(bounds[g.root]),
      valid_minimum:A.pack(A.min(upper,bounds[g.root])),local_regret_upper:local};
  }
  function refine(g,coarse,fine) {
    if(g.nodes[g.root].kind!=="choice")return null;
    const history=[];let previous=null;
    for(const table of [coarse,fine]){
      need(work.refinement_requests<10,"finite refinement request cap");work.refinement_requests++;
      const actions=table.values[g.root].actions;
      if(previous)actions.forEach((v,i)=>need(A.cmp(v[0],previous[i][0])>=0&&A.cmp(v[1],previous[i][1])<=0,"same-input nested refinement"));
      const decision=strictDecision(actions);history.push({backend:table.backend,decision,production_admitted:table.backend==="Q48_exp_Q32_value"});
      previous=actions;if(decision.status==="strict_local_choice")return {status:"strict_at_declared_mathematical_level",history,owner_mutations:0};
    }
    return {status:"ambiguity_at_refinement_cap",history,owner_mutations:0,
      reason:"Two declared levels exhausted; no fallback action or claim of policy equivalence."};
  }
  return {admit,evaluate,packed,transport,regret,refine,snapshot:()=>({...work}),cacheInventory:()=>({exp_keys:[...expCache.keys()],service_keys:[...serviceCache.keys()]}),failurePrefix:()=>({pending})};
}
return {createDagIntervalKernel};
