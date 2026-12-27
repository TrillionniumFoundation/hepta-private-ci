"use strict";
return function constructJoint96TrainingWeights(input,H){
  const LIMIT={raw_bytes:9437184,output_bytes:4194304,row_bytes:12288,
    guards:1000000,arithmetic:100000,gcd_steps:4000000,node_visits:4096,
    arc_visits:8192,row_visits:240,public_words:192000,wire_rationals:1920,
    integer_bits:2048,teacher_denominator_exponent:256,wall_ms:60000};
  const PINS={
    graph_utf8:{bytes:6376475,sha256:"72ac930cb95684b97b782b80093c4a7b2b4072950cd2797a42981e2dceacb859"},
    teacher_utf8:{bytes:1063257,sha256:"8d32f661ac593197583f76a5c0a4b579b3ebdde813820dc924347eb19aa6c135"},
    policy_utf8:{bytes:1465478,sha256:"8dff4c2527de9d82645137bffd3b3c7975ce97a087e0524787f0df71a07b9756"}
  };
  const start=Date.now(),work={guards:0,arithmetic:0,gcd_steps:0,node_visits:0,
    arc_visits:0,row_visits:0,public_words:0,wire_rationals:0,hash_bytes:0,
    maximum_integer_bits:0,emitted_row_bytes:0,elapsed_ms:0};
  const out={schema:"hepta.FIT64.joint96.ndu-training-weights.v1",complete:false,
    first_error:null,current_phase:"input",current_row:null,source_pins:PINS,
    theory:{commit:"20185d6f10923d1b577df05042c9e0a6faed4ce4",
      sha256:"96c6b978c42ad14b6a5a5a323ab9ce2f423131627bad779a2e47abafb886d46f",
      scope:"Sections1,2,5,6 only; no pilot, gradient, actor, risk admission or deployment"},
    profile:{root_denominator:64,sensitivity_upper:["3","1"],
      prefix_exponent:["1","8"],postprefix_exponent_upper:["27","32"],
      cumulative_exponent_upper:["31","32"],teacher_value_box:[["-4","1"],["0","1"]],
      fixed_grouping:"target slot 0,1,2,3; exclude empty or zero-lambda groups",
      support_is_offline_audit_only:true,group_sampling_q:null},
    occupancy_admission:null,rows:[],groups:[],active_group_slots:[],
    Lambda:null,epsilon_numerical:null,normalization_status:null,
    scientific_calls:{flow:0,exp:0,head:0,fit:0,graph_construction:0,model:0},
    work,limits:LIMIT};
  function stop(message){throw new Error(message);}
  function bump(name,n=1){work[name]+=n;if(work[name]>LIMIT[name])stop("work cap: "+name);
    if((work.guards+work.arithmetic+work.gcd_steps)%256===0&&Date.now()-start>LIMIT.wall_ms)
      stop("constructor wall budget");}
  function need(ok,label){bump("guards");if(!ok)stop(label);}
  function same(a,b){return JSON.stringify(a)===JSON.stringify(b);}
  function integer(x){need(Number.isSafeInteger(x),"safe integer metadata");return x;}
  function bounded(x){const b=(x<0n?-x:x).toString(2).length;
    work.maximum_integer_bits=Math.max(work.maximum_integer_bits,b);
    need(b<=LIMIT.integer_bits,"BigInt intermediate bound");return x;}
  function addi(a,b){bump("arithmetic");return bounded(a+b);}
  function muli(a,b){bump("arithmetic");
    need((a<0n?-a:a).toString(2).length+(b<0n?-b:b).toString(2).length<=2048,
      "multiply preallocation bound");return bounded(a*b);}
  function gcd(a,b){a=a<0n?-a:a;while(b){bump("gcd_steps");const t=a%b;a=b;b=t;}return a;}
  function q(n,d=1n){bounded(n);bounded(d);need(d>0n,"positive rational denominator");
    if(n===0n)return [0n,1n];const g=gcd(n,d);bump("arithmetic",2);return [n/g,d/g];}
  function add(a,b){return q(addi(muli(a[0],b[1]),muli(b[0],a[1])),muli(a[1],b[1]));}
  function sub(a,b){return add(a,[-b[0],b[1]]);}
  function mul(a,b){return q(muli(a[0],b[0]),muli(a[1],b[1]));}
  function div(a,b){need(b[0]>0n,"division by positive weight");
    return q(muli(a[0],b[1]),muli(a[1],b[0]));}
  function compare(a,b){const x=muli(a[0],b[1]),y=muli(b[0],a[1]);
    bump("arithmetic");return x<y?-1:x>y?1:0;}
  function wire(a){return [a[0].toString(),a[1].toString()];}
  function fromWire(a){bump("wire_rationals");
    need(Array.isArray(a)&&a.length===2&&a.every(s=>typeof s==="string"
      &&s.length<=80&&/^-?(0|[1-9][0-9]*)$/.test(s)),"bounded exact teacher rational");
    const n=bounded(BigInt(a[0])),d=bounded(BigInt(a[1]));
    need(d>0n&&(d&(d-1n))===0n&&d<=(1n<<256n),"fixed dyadic teacher profile");
    need(n<=0n&&n>=-4n*d,"teacher continuation box");
    const r=q(n,d);need(same(wire(r),a),"canonical original teacher fraction");return r;}
  function parse(raw,name){need(typeof raw==="string","raw UTF8 string");
    const b=H.utf8(raw);work.hash_bytes+=b.length;need(work.hash_bytes<=LIMIT.raw_bytes,"input byte cap");
    need(b.length===PINS[name].bytes&&H.sha256(b)===PINS[name].sha256,"fixed original pin: "+name);
    return JSON.parse(raw,(key,value)=>{
      if(typeof value==="number")need(Number.isSafeInteger(value),"integer-only frozen JSON");return value;});}
  function stateTime(n){const s=n.kind==="service"?n.started_state:n.state;
    need(s&&Number.isSafeInteger(s.t)&&s.t>=0&&s.t<=9,"postprefix clock");return s.t;}
  function support(n){need(Array.isArray(n.support)&&n.support.length>=1&&n.support.length<=2,
    "nonempty I0 support <=2");need(n.support.every(s=>typeof s==="string"&&s.length<=64)
      &&new Set(n.support).size===n.support.length,"unique support strings");return n.support;}
  function sorted(a){return [...a].sort();}
  try{
    need(input&&same(Object.keys(input).sort(),Object.keys(PINS).sort()),"exact three input fields");
    const G=parse(input.graph_utf8,"graph_utf8"),T=parse(input.teacher_utf8,"teacher_utf8"),
      P=parse(input.policy_utf8,"policy_utf8");
    out.current_phase="support_clock";
    need(G.complete===true&&T.complete===true&&P.complete===true&&G.root_denominator===64,
      "complete fixed graph teacher table");
    need(Object.keys(G.nodes).length===3368&&Object.keys(T.nodes).length===3368,
      "full source inventories");
    const ids=Object.keys(G.nodes).filter(id=>G.nodes[id].program==="queried");
    need(ids.length===1960,"queried program node count");
    const idset=new Set(ids),successors=new Map(),degree=new Map(ids.map(id=>[id,0])),
      roots=G.roots.queried,worlds=new Set(),rootIds=new Set();
    need(Array.isArray(roots)&&roots.length===32,"32 original I0 cells");
    for(const edge of roots){need(Array.isArray(edge)&&edge.length===2,"root pair");
      const [id,mass]=edge;need(idset.has(id)&&!rootIds.has(id),"distinct queried root");rootIds.add(id);
      const s=support(G.nodes[id]);need(integer(mass)===s.length&&stateTime(G.nodes[id])===0,
        "uniform original root mass and clock");
      for(const w of s){need(!worlds.has(w),"root law disjoint");worlds.add(w);}}
    need(worlds.size===64,"64 root worlds exactly");
    const pf=T.prefix_nodes.queried;
    need(pf&&same(pf.P0_held,[0,0])&&pf.duration_units===2&&pf.episode_deadline===11
      &&pf.postprefix_deadline===9&&pf.no_controller_during_common_prefix===true
      &&pf.prefix_fees_already_in_terminal_G_not_charged_twice===true,"same paid common prefix");
    for(const [name,t0,t1] of [["prefix_L",0,1],["prefix_R",1,2]]){
      need(Array.isArray(pf[name])&&pf[name].length<=64,"bounded prefix cells");
      let mass=0;for(const r of pf[name]){need(r.start_T===t0&&r.end_T===t1
        &&Number.isSafeInteger(r.mass)&&r.mass>=1&&r.mass<=64,"prefix time/mass");mass+=r.mass;}
      need(mass===64,"prefix original law mass");}
    const prefixChildren=pf.prefix_R.flatMap(r=>r.children);
    need(same(prefixChildren.slice().sort((a,b)=>Number(a[0])-Number(b[0])),
      roots.slice().sort((a,b)=>Number(a[0])-Number(b[0]))),"common prefix to original roots");
    let choices=0,services=0,terminals=0;
    for(const id of ids){
      bump("node_visits");const n=G.nodes[id],s=support(n),outs=[];
      need(n.id===id&&n.complete===true&&s.every(w=>worlds.has(w)),"node identity/support");
      const begin=stateTime(n);need(n.state&&Number.isSafeInteger(n.state.t)
        &&n.state.t===begin&&n.state.t<=9,"stored input clock");
      let finish=begin;
      if(n.kind==="service"){
        services++;need(Number.isSafeInteger(n.duration)&&n.duration>=0&&n.duration<=9
          &&begin+n.duration<=9,"service exact clock increment");
        finish=begin+n.duration;
        need(Array.isArray(n.held_p)&&n.held_p.length===2
          &&n.held_p.every(x=>Number.isSafeInteger(x)&&Math.abs(x)<=4294967296),
          "held P coefficient domain");
        need(Array.isArray(n.edges)&&n.edges.length>=1&&n.edges.length<=2
          &&Object.keys(n.actions).length===0,"finite service outcomes");
        const union=[];
        for(const [child,mass] of n.edges){
          need(idset.has(child),"service stays in queried program");
          const childSupport=support(G.nodes[child]);
          need(Number.isSafeInteger(mass)&&mass===childSupport.length,"conditional mass from support");
          for(const w of childSupport){need(s.includes(w)&&!union.includes(w),"service partition");union.push(w);}
          outs.push(child);
        }
        need(same(sorted(union),sorted(s)),"complete service partition");
      }else if(n.kind==="choice"){
        choices++;need(Array.isArray(n.legal)&&n.legal.length===4&&n.legal.every(x=>typeof x==="boolean")
          &&n.legal.some(Boolean)&&Array.isArray(n.edges)&&n.edges.length===0,"complete legal menu");
        const keys=Object.keys(n.actions).sort();
        need(same(keys,n.legal.map((v,a)=>v?String(a):null).filter(x=>x!==null)),"exact action map");
        for(const child of Object.values(n.actions)){
          need(idset.has(child)&&same(sorted(support(G.nodes[child])),sorted(s)),
            "control preserves hidden root support");outs.push(child);}
      }else{
        need(n.kind==="terminal"&&Array.isArray(n.edges)&&n.edges.length===0
          &&Object.keys(n.actions).length===0,"absorbing assessment");terminals++;}
      for(const child of outs){bump("arc_visits");need(stateTime(G.nodes[child])===finish,"clock edge join");
        degree.set(child,degree.get(child)+1);}
      successors.set(id,outs);
    }
    need(choices===240&&services===1216&&terminals===504,"queried node kinds");
    const queue=ids.filter(id=>degree.get(id)===0),order=[];
    need(same(sorted(queue),sorted(rootIds)),"all no-parent states are registered roots");
    for(let cursor=0;cursor<queue.length;cursor++){
      const id=queue[cursor];order.push(id);
      for(const child of successors.get(id)){const d=degree.get(child)-1;degree.set(child,d);if(d===0)queue.push(child);}
    }
    need(order.length===ids.length,"finite acyclic graph without hidden unreachable component");
    out.occupancy_admission={complete:true,root_worlds:64,roots:32,queried_nodes:1960,
      choices,services,terminals,arcs:work.arc_visits,conditional_service_support_partition:true,
      choice_support_preserved:true,acyclic:true,clock_horizon:9,prefix_units:2,
      conclusion:"Any legal policy reaches each node at most once, only on its support; d_pi(s)<=|support|/64."};
    out.current_phase="row_weights";
    need(Array.isArray(P.rows)&&P.rows.length===240&&P.unique_public_keys===240,
      "all240 immutable public rows");
    const seenIds=new Set(),seenKeys=new Set(),rowInternals=[],zero=q(0n),three=q(3n),four=q(4n);
    let Lambda=zero,numerical=zero;
    for(let i=0;i<P.rows.length;i++){
      bump("row_visits");const r=P.rows[i],id=String(r.audit_new_gid),n=G.nodes[id],t=T.nodes[id];
      out.current_row={index:i,audit_new_gid:id};
      need(idset.has(id)&&n.kind==="choice"&&!seenIds.has(id),"distinct public choice");
      need(typeof r.canonical_public_key==="string"&&r.canonical_public_key.length<=12288
        &&!seenKeys.has(r.canonical_public_key),"bounded unique public key");
      seenIds.add(id);seenKeys.add(r.canonical_public_key);
      const key=JSON.parse(r.canonical_public_key);
      need(same(key,[n.query_input_q24,n.legal])&&key[0].length===800,"original public feature and mask");
      for(const x of key[0]){bump("public_words");need(Number.isSafeInteger(x)&&Math.abs(x)<=16777216,
        "original normalized Q24 public word");}
      need(Array.isArray(t.q_interval)&&t.q_interval.length===4,"all original Q columns");
      const legal=n.legal.map((v,a)=>v?a:-1).filter(a=>a>=0),qs=[];
      let target=null,U=null,minL=null;
      for(let a=0;a<4;a++){
        const z=t.q_interval[a];
        if(!n.legal[a]){need(z===null,"illegal teacher Q null");qs.push(null);continue;}
        need(Array.isArray(z)&&z.length===2,"teacher interval");
        const lo=fromWire(z[0]),hi=fromWire(z[1]);need(compare(lo,hi)<=0,"nonempty teacher interval");
        qs.push([lo,hi]);if(target===null||compare(lo,qs[target][0])>0)target=a;
        if(U===null||compare(hi,U)>0)U=hi;if(minL===null||compare(lo,minL)<0)minL=lo;
      }
      need(target===r.selected_slot&&P.by_gid[id]===target,"max-lower original label with smallest-index tie");
      const eps=sub(U,qs[target][0]),gap=sub(U,minL),dbar=q(BigInt(n.support.length),64n),
        lambda=mul(mul(three,dbar),gap),num=mul(mul(three,dbar),eps);
      need(compare(zero,eps)<=0&&compare(eps,gap)<=0&&compare(gap,four)<=0,"epsilon/G bounds");
      const row={index:i,audit_new_gid:id,canonical_public_key:r.canonical_public_key,
        legal_mask:n.legal.slice(),action_map:n.action_map.slice(),target_slot:target,
        teacher_q_interval:t.q_interval,support_audit_only:n.support.slice(),
        support_mass:n.support.length,occupancy_upper:wire(dbar),
        upper_max:wire(U),lower_min:wire(minL),target_lower:wire(qs[target][0]),
        epsilon:wire(eps),G:wire(gap),lambda:wire(lambda),numerical_contribution:wire(num),
        training_target_weight:null,group_slot:target,within_group_weight:null};
      need(H.utf8(JSON.stringify(row)).length<=LIMIT.row_bytes,"bounded row serialization");
      rowInternals.push({lambda,target});out.rows.push(row);Lambda=add(Lambda,lambda);numerical=add(numerical,num);
    }
    need(seenIds.size===choices,"entire choice set labeled");
    out.current_row=null;out.current_phase="group_weights";
    out.Lambda=wire(Lambda);out.epsilon_numerical=wire(numerical);
    need(compare(Lambda,q(90n))<=0&&compare(numerical,Lambda)<=0,"global conservative <=90 envelope");
    out.normalization_status=Lambda[0]===0n?"zero_total_lambda":"positive_total_lambda";
    for(let a=0;a<4;a++){
      const members=[],weights=[];let mass=zero;
      for(let i=0;i<rowInternals.length;i++)if(rowInternals[i].target===a){
        members.push(i);weights.push(rowInternals[i].lambda);mass=add(mass,rowInternals[i].lambda);}
      const active=members.length>0&&mass[0]>0n;
      const group={slot:a,row_indices:members,row_count:members.length,lambda_sum:wire(mass),
        active,excluded_reason:active?null:members.length===0?"empty":"zero_weight",
        training_group_weight:Lambda[0]>0n?wire(div(mass,Lambda)):null,
        optimized_sampling_q:null,within_group_rule:"lambda_s / group_lambda; only active groups sampled"};
      out.groups.push(group);if(active)out.active_group_slots.push(a);
      for(const i of members){
        out.rows[i].training_target_weight=Lambda[0]>0n?wire(div(rowInternals[i].lambda,Lambda)):null;
        out.rows[i].within_group_weight=active?wire(div(rowInternals[i].lambda,mass)):null;
      }
    }
    need(out.active_group_slots.length<=4,"unchanged N<=4 group solver interface");
    for(const row of out.rows)need(H.utf8(JSON.stringify(row)).length<=LIMIT.row_bytes,
      "complete normalized row serialization");
    work.emitted_row_bytes=H.utf8(JSON.stringify(out.rows)).length;
    need(work.emitted_row_bytes<=3145728,"complete row prefix <=3MiB");
    out.current_phase="complete";out.complete=true;
  }catch(e){out.complete=false;out.first_error={name:e.name,message:e.message,
    phase:out.current_phase,row:out.current_row};}
  work.elapsed_ms=Date.now()-start;
  const original_utf8=JSON.stringify(out)+"\n";
  if(H.utf8(original_utf8).length>LIMIT.output_bytes)throw new Error("bounded output serialization failed; no completed artifact");
  return {record:out,original_utf8};
};