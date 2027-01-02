function createAnalysis() {
"use strict";
const EVENTS = ["start","candidate","missing","ambiguous","verified","no_effect","uncertain","tick","cancel"];
const OUTPUTS = ["observe","act","verify","complete","stop","wait"];
const STATES = ["armed","pending","done","failed"];
const assert = (ok, message) => { if (!ok) throw new Error(message); };
const equal = (a,b) => JSON.stringify(a) === JSON.stringify(b);
const integer = (x,lo,hi) => typeof x === "number" && Number.isInteger(x) && x >= lo && x <= hi;
function utf8(text) {
  const bytes=[];
  for (const ch of text) {
    const c=ch.codePointAt(0);
    assert(!(c>=0xd800 && c<=0xdfff),"unpaired surrogate");
    if(c<0x80) bytes.push(c);
    else if(c<0x800) bytes.push(0xc0|(c>>6),0x80|(c&63));
    else if(c<0x10000) bytes.push(0xe0|(c>>12),0x80|((c>>6)&63),0x80|(c&63));
    else bytes.push(0xf0|(c>>18),0x80|((c>>12)&63),0x80|((c>>6)&63),0x80|(c&63));
  }
  return bytes;
}
function sha256(value) {
  const b=typeof value==="string"?utf8(value):value.slice(), size=b.length*8;
  const k=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
    0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
    0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
    0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
    0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
    0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
    0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
    0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
  const h=[0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19];
  b.push(128); while(b.length%64!==56) b.push(0);
  const high=Math.floor(size/4294967296), low=size>>>0;
  for(let i=3;i>=0;i--) b.push((high>>>(i*8))&255);
  for(let i=3;i>=0;i--) b.push((low>>>(i*8))&255);
  const rr=(x,n)=>(x>>>n)|(x<<(32-n));
  for(let base=0;base<b.length;base+=64) {
    const w=new Array(64);
    for(let i=0;i<16;i++) w[i]=(b[base+4*i]<<24)|(b[base+4*i+1]<<16)|(b[base+4*i+2]<<8)|b[base+4*i+3];
    for(let i=16;i<64;i++) {
      const x=w[i-15],y=w[i-2],s0=rr(x,7)^rr(x,18)^(x>>>3),s1=rr(y,17)^rr(y,19)^(y>>>10);
      w[i]=(w[i-16]+s0+w[i-7]+s1)>>>0;
    }
    let [a,c,d,e,f,g,j,l]=h;
    for(let i=0;i<64;i++) {
      const t1=(l+(rr(f,6)^rr(f,11)^rr(f,25))+((f&g)^(~f&j))+k[i]+w[i])>>>0;
      const t2=((rr(a,2)^rr(a,13)^rr(a,22))+((a&c)^(a&d)^(c&d)))>>>0;
      l=j;j=g;g=f;f=(e+t1)>>>0;e=d;d=c;c=a;a=(t1+t2)>>>0;
    }
    [a,c,d,e,f,g,j,l].forEach((x,i)=>h[i]=(h[i]+x)>>>0);
  }
  return h.map(x=>x.toString(16).padStart(8,"0")).join("");
}
function canonical(value) {
  if(value===null || typeof value!=="object") return JSON.stringify(value);
  if(Array.isArray(value)) return "["+value.map(canonical).join(",")+"]";
  return "{"+Object.keys(value).sort().map(k=>JSON.stringify(k)+":"+canonical(value[k])).join(",")+"}";
}
const bits = (n,width=4) => Array.from({length:width},(_,i)=>(n>>>i)&1);
const pack = values => values.reduce((n,v,i)=>n+(v<<i),0);
const terminal = state => (state&12)!==0;
const outputNames = mask => OUTPUTS.filter((_,i)=>(mask>>>i)&1);
function validateProgram(w) {
  assert(w.schema==="hepta.program-cell.numeric.v1","numeric schema");
  assert(w.state_width===4 && w.event_width===9 && w.output_width===6 && integer(w.rule_count,1,128),"dimensions");
  const r=w.rule_count;
  const checks=[["initial_state",4,0,1],["guard_weights",r*13,-1,1],["guard_bias",r,-4,0],
                ["update_weights",4*r,-1,1],["output_weights",6*r,0,1]];
  for(const [name,length,lo,hi] of checks) assert(Array.isArray(w[name]) && w[name].length===length &&
    w[name].every(x=>integer(x,lo,hi)),name);
  for(let i=0;i<r;i++) {
    const row=w.guard_weights.slice(i*13,(i+1)*13),ev=row.slice(4);
    assert(ev.every(x=>x===0||x===1) && ev.reduce((a,b)=>a+b,0)===1,"one event per guard");
    assert(w.guard_bias[i]===-row.slice(0,4).filter(x=>x===1).length,"canonical conjunction bias");
  }
}
function loadModel(raw,expected) {
  assert(sha256(raw)===expected,"model file identity");
  const m=JSON.parse(raw); validateProgram(m.program);
  assert(m.schema==="hepta.object-task.model.v1" && /^[0-9a-f]{80}$/.test(m.point_f32_le),"model schema/point bytes");
  assert(canonical(m)+"\n"===raw,"canonical model encoding");
  const point=Array.from({length:40},(_,i)=>parseInt(m.point_f32_le.slice(2*i,2*i+2),16));
  assert(sha256(utf8(canonical(m.program)+"\n").concat(point))===m.identity,"model content identity");
  return m;
}
function booleanStep(w,state,event) {
  const s=bits(state),r=w.rule_count,guards=[];
  for(let i=0;i<r;i++) {
    const row=w.guard_weights.slice(i*13,(i+1)*13);
    guards.push(Number(row[4+event]===1 && row.slice(0,4).every((x,j)=>x===0||(x===1?s[j]===1:s[j]===0))));
  }
  const active=guards.indexOf(1);
  if(active<0) return {state,output:0,active,guards};
  const next=s.map((v,j)=>w.update_weights[j*r+active]===0?v:Number(w.update_weights[j*r+active]===1));
  const output=Array.from({length:6},(_,j)=>w.output_weights[j*r+active]);
  return {state:pack(next),output:pack(output),active,guards};
}
function explore(initial,transitions,limit=512) {
  const graph=new Map(),parents=new Map([[initial,null]]),queue=[initial];
  for(let i=0;i<queue.length;i++) {
    const node=queue[i],edges=transitions(node);
    assert(edges.length<=32,"edge capacity");graph.set(node,edges);
    for(const e of edges) if(!parents.has(e.to)) {
      assert(parents.size<limit,"state capacity");
      parents.set(e.to,{from:node,edge:e});queue.push(e.to);
    }
  }
  return {graph,parents,initial};
}
const rec = (node,e) => ({from:node,...e});
function path(parents,node) {
  const result=[];
  while(parents.get(node)!==null) {
    const p=parents.get(node); assert(p,"missing predecessor");result.push(rec(p.from,p.edge));node=p.from;
  }
  return result.reverse();
}
function firstViolation(g,predicate) {
  const parents=new Map([[g.initial,null]]),queue=[g.initial];
  for(let i=0;i<queue.length;i++) for(const e of g.graph.get(queue[i])) {
    const node=queue[i];
    if(predicate(node,e)) return path(parents,node).concat([rec(node,e)]);
    if(!parents.has(e.to)) {parents.set(e.to,{from:node,edge:e});queue.push(e.to);}
  }
  return null;
}
function components(g) {
  const ix=new Map(),low=new Map(),stack=[],active=new Set(),result=[];
  function visit(n) {
    ix.set(n,ix.size);low.set(n,ix.get(n));stack.push(n);active.add(n);
    for(const e of g.graph.get(n)) {
      if(!ix.has(e.to)) {visit(e.to);low.set(n,Math.min(low.get(n),low.get(e.to)));}
      else if(active.has(e.to)) low.set(n,Math.min(low.get(n),ix.get(e.to)));
    }
    if(low.get(n)===ix.get(n)) {
      const group=[];let last;do {last=stack.pop();active.delete(last);group.push(last);} while(last!==n);
      result.push(group.sort((a,b)=>a-b));
    }
  }
  for(const n of [...g.graph.keys()].sort((a,b)=>a-b)) if(!ix.has(n)) visit(n);
  return result.sort((a,b)=>a[0]-b[0]);
}
function lasso(g,allowed,required=()=>true,edgeAllowed=()=>true) {
  if(!allowed(g.initial)) return null;
  const sub=explore(g.initial,n=>g.graph.get(n).filter(e=>allowed(e.to)&&edgeAllowed(e)),g.graph.size);
  for(const group of components(sub)) {
    const set=new Set(group);
    for(const n of group) for(const e of sub.graph.get(n)) if(set.has(e.to)&&required(n,e)) {
      const back=explore(e.to,k=>sub.graph.get(k).filter(x=>set.has(x.to)),group.length);
      if(back.parents.has(n)) return {prefix:path(sub.parents,n),cycle:[rec(n,e),...path(back.parents,n)],component:group};
    }
  }
  return null;
}
function canReach(g,goal) {
  const reverse=new Map([...g.graph.keys()].map(n=>[n,[]])),seen=new Set(),queue=[];
  for(const [n,edges] of g.graph) {
    if(goal(n)) {seen.add(n);queue.push(n);}
    for(const e of edges) reverse.get(e.to).push(n);
  }
  for(let i=0;i<queue.length;i++) for(const n of reverse.get(queue[i])) if(!seen.has(n)) {seen.add(n);queue.push(n);}
  return seen;
}
const graphRows = g => [...g.graph].sort((a,b)=>a[0]-b[0]).map(([node,edges])=>({node,edges}));
const coreEdges = table => state => EVENTS.map((label,event)=>({label,to:table[state][event].state,out:table[state][event].output,event}));
function coreSummary(table,initial) {
  const g=explore(initial,coreEdges(table),16),states=[...g.graph.keys()].sort((a,b)=>a-b);
  const violations=[],nonstationary=[],acts=[];
  for(let s=0;s<16;s++) if(terminal(s)) for(let e=0;e<9;e++) {
    const x=table[s][e],r={state:bits(s),event:EVENTS[e],next_state:bits(x.state),output:outputNames(x.output)};
    if(!terminal(x.state)) violations.push(r);
    if(s!==x.state) nonstationary.push(r);
    if(x.output&2) acts.push(r);
  }
  const reachableNonstationary=nonstationary.filter(x=>g.graph.has(pack(x.state)));
  return {reachable_states:states.map(s=>bits(s)),reachable_count:states.length,terminal_states:states.filter(terminal).map(s=>bits(s)),
    all_domain_terminal_predicate_violations:violations,all_domain_terminal_nonstationary:nonstationary,
    reachable_terminal_nonstationary:reachableNonstationary,actions_from_any_terminal:acts,
    every_reachable_state_can_reach_terminal:canReach(g,terminal).size===g.graph.size,
    nonterminal_lasso:lasso(g,s=>!terminal(s)),action_lasso:lasso(g,s=>!terminal(s),(s,e)=>(e.out&2)!==0),
    graph:graphRows(g)};
}
function sessionGraph(table,maximum) {
  const encode=(q,a,p)=>(q*(maximum+1)+a)*2+Number(p);
  const decode=n=>({q:Math.floor(n/2/(maximum+1)),a:Math.floor(n/2)%(maximum+1),p:(n%2)!==0});
  const initial=encode(table[0][0].state,0,false);
  const g=explore(initial,n=>{
    const {q,a,p}=decode(n),edges=[];
    for(const kind of ["candidate","missing","ambiguous","stale"]) {
      const event=(p||kind==="stale")?"tick":(kind==="candidate"&&a>=maximum)?"cancel":kind;
      const x=table[q][EVENTS.indexOf(event)];let na=a,np=p;
      if(x.output&2) {
        if(event!=="candidate"||p||terminal(q)||a>=maximum||x.output!==2) continue;
        na=a+1;np=true;
      }
      edges.push({label:"observe_"+kind,to:encode(x.state,na,np),out:x.output,proposed:Boolean(x.output&2)});
    }
    if(p) for(const event of ["verified","no_effect","uncertain"]) {
      const x=table[q][EVENTS.indexOf(event)];
      if(!(x.output&2)) edges.push({label:"feedback_"+event,to:encode(x.state,a,false),out:x.output,proposed:false});
    }
    edges.push({label:"metadata_or_rejected_call",to:n,out:0,proposed:false});
    return edges;
  },16*(maximum+1)*2);
  const failures=[],terminalChanges=[];
  for(const [n,edges] of g.graph) {
    const s=decode(n);
    if(s.a<0||s.a>maximum||Boolean(s.q&2)!==s.p) failures.push({node:n,reason:"bound/pending invariant"});
    for(const e of edges) {
      const t=decode(e.to);
      if(t.a<s.a||t.a>maximum||(e.proposed?t.a!==s.a+1:t.a!==s.a)) failures.push({node:n,edge:e,reason:"proposal rank"});
      if(terminal(s.q)&&e.to!==n) terminalChanges.push({node:n,edge:e});
    }
  }
  const saturated=[...g.graph.keys()].filter(n=>{const s=decode(n);return s.a===maximum&&!s.p&&!terminal(s.q);});
  return {maximum,reachable_count:g.graph.size,max_attempts_reached:Math.max(...[...g.graph.keys()].map(n=>decode(n).a)),
    invariant_failures:failures,terminal_control_changes:terminalChanges,
    action_cycle:lasso(g,()=>true,(n,e)=>e.proposed),
    abstract_nonterminal_lasso:lasso(g,n=>!terminal(decode(n).q),()=>true,e=>e.label!=="metadata_or_rejected_call"),
    saturated_nonterminal_without_pending:saturated.map(n=>({control:decode(n),prefix:path(g.parents,n)})),
    states:[...g.graph.keys()].sort((a,b)=>a-b).map(n=>({node:n,...decode(n),state:bits(decode(n).q)})),graph:graphRows(g)};
}
function controls() {
  const checks=[],check=(name,condition)=>{checks.push({name,passed:Boolean(condition)});assert(condition,name);};
  check("sha256_empty",sha256("")==="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
  check("sha256_abc",sha256("abc")==="ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
  const edges={0:[{label:"a",to:1,out:0},{label:"b",to:3,out:0}],1:[{label:"c",to:2,out:1}],
    2:[{label:"d",to:1,out:0},{label:"finish",to:3,out:0}],3:[{label:"stay",to:3,out:0}]};
  const g=explore(0,n=>edges[n],4);
  check("bfs_complete",g.graph.size===4);
  check("shortest_path",path(g.parents,3).map(x=>x.label).join(",")==="b");
  check("shortest_first_violation",firstViolation(g,(n,e)=>e.out===1).map(x=>x.label).join(",")==="a,c");
  check("tarjan_components",equal(components(g),[[0],[1,2],[3]]));
  check("existential_terminal_reachability",canReach(g,n=>n===3).size===4);
  const cycle=lasso(g,n=>n!==3,(n,e)=>e.out===1);
  check("nonterminal_action_lasso",cycle!==null&&cycle.cycle.length===2&&cycle.cycle[0].from===cycle.cycle[1].to);
  check("terminal_root_has_no_nonterminal_lasso",lasso(explore(3,n=>edges[n]),n=>n!==3)===null);
  const dag=explore(0,n=>n===0?[{label:"end",to:1,out:0}]:[],2);
  check("acyclic_graph_has_no_lasso",lasso(dag,()=>true)===null);
  let refused=false;try{explore(0,n=>edges[n],2);}catch(e){refused=true;}check("capacity_refusal",refused);
  return checks;
}
function run(input) {
  const parent=loadModel(input.parent_raw,input.expected.parent_sha256),child=loadModel(input.child_raw,input.expected.child_sha256);
  assert(sha256(input.contract_raw)===input.expected.contract_sha256,"contract identity");
  const contract=JSON.parse(input.contract_raw),t=contract.target;
  assert(parent.identity===contract.parent_model_id,"parent/contract identity");
  const p=parent.program,c=child.program;
  assert(equal(p.initial_state,[0,0,0,0])&&equal(c.initial_state,p.initial_state),"declared initial state");
  assert(parent.point_f32_le===child.point_f32_le,"point bytes protected");
  const pt=Array.from({length:16},(_,s)=>EVENTS.map((_,e)=>booleanStep(p,s,e)));
  const ct=Array.from({length:16},(_,s)=>EVENTS.map((_,e)=>booleanStep(c,s,e)));
  const targetState=pack(t.state),differences=[];
  for(let s=0;s<16;s++) for(let e=0;e<9;e++) if(!equal(pt[s][e],ct[s][e])) differences.push({state:bits(s),event:EVENTS[e],event_index:e,parent:pt[s][e],child:ct[s][e]});
  const protection= differences.every(x=>pack(x.state)===targetState&&x.event_index===t.event);
  const targetMatches=ct[targetState][t.event].state===pack(t.next_state)&&ct[targetState][t.event].output===pack(t.output);
  const product=explore(0,n=>{const a=Math.floor(n/16),b=n%16;return EVENTS.map((label,e)=>({
    label,to:pt[a][e].state*16+ct[b][e].state,out:[pt[a][e].output,ct[b][e].output],event:e}));},256);
  const firstFull=firstViolation(product,(n,e)=>{
    const a=Math.floor(n/16),b=n%16;return !equal(pt[a][e.event],ct[b][e.event]);});
  const firstOutput=firstViolation(product,(n,e)=>e.out[0]!==e.out[1]);
  const laterProtected=firstViolation(product,(n,e)=>{
    const a=Math.floor(n/16),b=n%16;return a!==b&&!(a===targetState&&e.event===t.event)&&
      !(b===targetState&&e.event===t.event)&&e.out[0]!==e.out[1];});
  const ps=coreSummary(pt,0),cs=coreSummary(ct,0),post=coreSummary(ct,ct[targetState][t.event].state);
  const postGraph=explore(ct[targetState][t.event].state,coreEdges(ct),16);
  post.edited_transition_lasso=lasso(postGraph,s=>!terminal(s),(s,e)=>s===targetState&&e.event===t.event);
  const session={parent:[],child:[]};
  for(let m=1;m<=8;m++) {session.parent.push(sessionGraph(pt,m));session.child.push(sessionGraph(ct,m));}
  const allSession=[...session.parent,...session.child];
  const hardChecks={equal_outside_target:protection,target_contract_matches:targetMatches,
    reachable_terminal_controls_stationary:[ps,cs].every(x=>x.reachable_terminal_nonstationary.length===0),
    terminal_predicate_absorbing:[ps,cs].every(x=>x.all_domain_terminal_predicate_violations.length===0),
    no_action_from_terminal:[ps,cs].every(x=>x.actions_from_any_terminal.length===0),
    session_budget_and_pending:allSession.every(x=>x.invariant_failures.length===0),
    session_terminal_control_absorption:allSession.every(x=>x.terminal_control_changes.length===0),
    no_session_action_cycle:allSession.every(x=>x.action_cycle===null)};
  return {schema:"hepta.program-cell.finite-liveness-reference.v1",runtime:"functions V8 isolate; independent Boolean interpreter",
    input_sha256:input.expected,model_ids:{parent:parent.identity,child:child.identity},semantic_names:{STATES,EVENTS,OUTPUTS},
    boolean_transition_evaluations:288,native_calls:0,application_calls:0,weight_edits:0,
    hard_checks:hardChecks,failed_checks:Object.entries(hardChecks).filter(([,v])=>!v).map(([k])=>k),
    equal_state_differences:differences,product:{reachable_count:product.graph.size,graph:graphRows(product),first_full_trace_divergence:firstFull,
      first_output_divergence:firstOutput,after_divergence_both_inputs_protected_output_difference:laterProtected},
    core:{parent:ps,child:cs,child_after_edit:post},session_overapproximation:session,
    transition_tables:{parent:pt,child:ct},
    claims:{arbitrary_environment_success:false,session_feedback_authentication:false,open_rsi:false,python_execution:false}};
}
return {sha256,utf8,canonical,controls,run};
}
