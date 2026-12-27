"use strict";
return function checkJoint96TrainingWeights(input,candidate_utf8,H){
  const caps={guards:1000000,arithmetic:100000,gcd_steps:4000000,node_visits:4096,
    arc_visits:8192,graph_walk_steps:20000,row_visits:240,public_words:192000,
    teacher_pairs:1920,output_pairs:4096,input_bytes:9437184,output_bytes:4194304,
    max_integer_bits:2048,wall_ms:60000};
  const pins={
    graph_utf8:{bytes:6376475,sha256:"72ac930cb95684b97b782b80093c4a7b2b4072950cd2797a42981e2dceacb859"},
    teacher_utf8:{bytes:1063257,sha256:"8d32f661ac593197583f76a5c0a4b579b3ebdde813820dc924347eb19aa6c135"},
    policy_utf8:{bytes:1465478,sha256:"8dff4c2527de9d82645137bffd3b3c7975ce97a087e0524787f0df71a07b9756"}
  };
  const t0=Date.now(),work={guards:0,arithmetic:0,gcd_steps:0,node_visits:0,arc_visits:0,
    graph_walk_steps:0,row_visits:0,public_words:0,teacher_pairs:0,output_pairs:0,
    input_bytes:0,output_bytes:0,max_integer_bits:0};
  const result={schema:"hepta.FIT64.joint96.training-weight-independent-check.v1",
    complete:false,first_error:null,phase:"input",current_row:null,source_pins:pins,
    method:"Independent common-dyadic-grid integers and cross-multiplied equations; no constructor arithmetic reused.",
    checked_rows:0,common_grid_exponent:null,group_slots:null,Lambda:null,epsilon_numerical:null,
    scientific_calls:{fit:0,head:0,model:0,flow:0,exp:0,graph_construction:0},
    work,caps};
  function fail(s){throw Error(s);}
  function count(k,n=1){work[k]+=n;if(work[k]>caps[k])fail("checker work cap "+k);}
  function ok(b,s){count("guards");if(!b)fail(s);
    if(work.guards%256===0&&Date.now()-t0>caps.wall_ms)fail("checker wall budget");}
  function stable(x){
    if(Array.isArray(x))return "["+x.map(stable).join(",")+"]";
    if(x&&typeof x==="object")return "{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+stable(x[k])).join(",")+"}";
    return JSON.stringify(x);}
  function equal(a,b,s){ok(stable(a)===stable(b),s);}
  function bounded(n){const b=(n<0n?-n:n).toString(2).length;
    work.max_integer_bits=Math.max(work.max_integer_bits,b);ok(b<=2048,"checker bit bound");return n;}
  function plus(a,b){count("arithmetic");return bounded(a+b);}
  function product(a,b){count("arithmetic");ok((a<0n?-a:a).toString(2).length+
    (b<0n?-b:b).toString(2).length<=2048,"checker product prebound");return bounded(a*b);}
  function gcd(n,d){n=n<0n?-n:n;while(d){count("gcd_steps");const r=n%d;n=d;d=r;}return n;}
  function pair(x,kind){
    count(kind);ok(Array.isArray(x)&&x.length===2&&x.every(s=>typeof s==="string"&&s.length<=618
      &&/^-?(0|[1-9][0-9]*)$/.test(s)),"exact candidate rational wire");
    const n=bounded(BigInt(x[0])),d=bounded(BigInt(x[1]));
    ok(n.toString()===x[0]&&d.toString()===x[1]&&d>0n&&gcd(n,d)===1n,"canonical rational");
    return [n,d];}
  function equation(x,n,d,label){
    const [a,b]=pair(x,"output_pairs");
    ok(product(a,d)===product(n,b),label);}
  function original(raw,key){
    ok(typeof raw==="string","input raw text");const bytes=H.utf8(raw);count("input_bytes",bytes.length);
    ok(bytes.length===pins[key].bytes&&H.sha256(bytes)===pins[key].sha256,"original input "+key);
    return JSON.parse(raw,(key,v)=>{if(typeof v==="number")ok(Number.isSafeInteger(v),"safe original numeric");return v;});}
  function members(n){ok(Array.isArray(n.support)&&n.support.length>=1&&n.support.length<=2
    &&n.support.every(w=>typeof w==="string"&&w.length<=64)
    &&new Set(n.support).size===n.support.length,"support domain");return n.support;}
  function begin(n){const x=n.kind==="service"?n.started_state?.t:n.state?.t;
    ok(Number.isSafeInteger(x)&&x>=0&&x<=9,"begin clock");return x;}
  function seteq(a,b,label){equal([...a].sort(),[...b].sort(),label);}
  try{
    equal(Object.keys(input).sort(),Object.keys(pins).sort(),"three input fields");
    const G=original(input.graph_utf8,"graph_utf8"),T=original(input.teacher_utf8,"teacher_utf8"),
      P=original(input.policy_utf8,"policy_utf8");
    ok(typeof candidate_utf8==="string","candidate original JSON");
    count("output_bytes",H.utf8(candidate_utf8).length);
    const W=JSON.parse(candidate_utf8,(key,v)=>{if(typeof v==="number")ok(Number.isSafeInteger(v),"safe candidate numeric");return v;});
    ok(JSON.stringify(W)+"\n"===candidate_utf8,"candidate lossless canonical serialization");
    ok(W.schema==="hepta.FIT64.joint96.ndu-training-weights.v1"&&W.complete===true
      &&W.first_error===null&&W.current_phase==="complete"&&W.current_row===null,"completed constructor candidate");
    equal(W.theory,{commit:"20185d6f10923d1b577df05042c9e0a6faed4ce4",
      sha256:"96c6b978c42ad14b6a5a5a323ab9ce2f423131627bad779a2e47abafb886d46f",
      scope:"Sections1,2,5,6 only; no pilot, gradient, actor, risk admission or deployment"},"fixed definition lineage");
    equal(W.source_pins,pins,"candidate input bindings");
    equal(W.scientific_calls,{flow:0,exp:0,head:0,fit:0,graph_construction:0,model:0},"zero science calls");
    equation(W.profile.sensitivity_upper,3n,1n,"sensitivity factor3");
    equation(W.profile.prefix_exponent,1n,8n,"prefix exponent");
    equation(W.profile.postprefix_exponent_upper,27n,32n,"postprefix exponent");
    equation(W.profile.cumulative_exponent_upper,31n,32n,"full exponent");
    ok(W.profile.root_denominator===64&&W.profile.group_sampling_q===null
      &&W.profile.support_is_offline_audit_only===true
      &&W.profile.fixed_grouping==="target slot 0,1,2,3; exclude empty or zero-lambda groups","law/role scope");
    equal(W.profile.teacher_value_box,[["-4","1"],["0","1"]],"original value box");
    result.phase="independent_support_check";
    ok(G.complete===true&&T.complete===true&&P.complete===true&&G.root_denominator===64,
      "complete originals");
    ok(Object.keys(G.nodes).length===3368&&Object.keys(T.nodes).length===3368,"full inventories");
    const queried=new Set(Object.keys(G.nodes).filter(id=>G.nodes[id].program==="queried")),
      roots=G.roots.queried,worlds=new Set(),rootIds=new Set(),adj=new Map();
    ok(queried.size===1960&&roots.length===32,"registered queried graph");
    for(const [id,mass] of roots){
      ok(queried.has(id)&&!rootIds.has(id),"unique queried root");rootIds.add(id);
      const s=members(G.nodes[id]);ok(mass===s.length&&begin(G.nodes[id])===0,"root mass/time");
      for(const w of s){ok(!worlds.has(w),"root disjoint support");worlds.add(w);}}
    ok(worlds.size===64,"root world count");
    const prefix=T.prefix_nodes.queried;
    equal(prefix.P0_held,[0,0],"prefix held P");
    ok(prefix.duration_units===2&&prefix.episode_deadline===11&&prefix.postprefix_deadline===9
      &&prefix.no_controller_during_common_prefix===true&&prefix.prefix_fees_already_in_terminal_G_not_charged_twice===true,
      "same prefix fee and timing semantics");
    for(const [name,left,right] of [["prefix_L",0,1],["prefix_R",1,2]]){
      ok(Array.isArray(prefix[name])&&prefix[name].length<=64,"prefix cell count");
      let sum=0;for(const c of prefix[name]){ok(c.start_T===left&&c.end_T===right
        &&Number.isSafeInteger(c.mass)&&c.mass>0&&c.mass<=64,"prefix exact time/mass");sum+=c.mass;}
      ok(sum===64,"prefix total law");}
    equal(prefix.prefix_R.flatMap(x=>x.children).sort((a,b)=>Number(a[0])-Number(b[0])),
      roots.slice().sort((a,b)=>Number(a[0])-Number(b[0])),"prefix-root children");
    const kinds={choice:0,service:0,terminal:0},indeg=new Map([...queried].map(id=>[id,0]));
    for(const id of queried){
      count("node_visits");const n=G.nodes[id],s=members(n),edges=[];
      ok(n.complete===true&&n.id===id&&s.every(w=>worlds.has(w)),"node original support");
      ok(["choice","service","terminal"].includes(n.kind),"node kind");kinds[n.kind]++;
      const start=begin(n);ok(Number.isSafeInteger(n.state.t)&&n.state.t===start,"stored input clock");
      let finish=start;
      if(n.kind==="choice"){
        ok(n.legal.length===4&&n.legal.every(v=>typeof v==="boolean")&&n.legal.some(Boolean)
          &&n.edges.length===0,"choice menu");
        equal(Object.keys(n.actions).sort(),n.legal.map((b,a)=>b?String(a):null).filter(x=>x!==null),"complete legal actions");
        for(const child of Object.values(n.actions)){
          ok(queried.has(child),"choice target scope");seteq(members(G.nodes[child]),s,"choice support conservation");edges.push(child);}
      }else if(n.kind==="service"){
        ok(Number.isSafeInteger(n.duration)&&n.duration>=0&&n.duration<=9&&start+n.duration<=9,
          "service clock increment");finish=start+n.duration;
        ok(n.held_p.length===2&&n.held_p.every(v=>Number.isSafeInteger(v)&&Math.abs(v)<=4294967296),"held P range");
        ok(n.edges.length>=1&&n.edges.length<=2&&Object.keys(n.actions).length===0,"finite service children");
        const merged=new Set();
        for(const [child,mass] of n.edges){
          ok(queried.has(child),"service target scope");const ss=members(G.nodes[child]);
          ok(mass===ss.length&&Number.isSafeInteger(mass),"conditional support mass");
          for(const w of ss){ok(s.includes(w)&&!merged.has(w),"disjoint service support");merged.add(w);}edges.push(child);}
        seteq(merged,s,"exhaustive service support");
      }else ok(n.edges.length===0&&Object.keys(n.actions).length===0,"terminal absorbing");
      for(const child of edges){count("arc_visits");ok(begin(G.nodes[child])===finish,"clock path equality");
        indeg.set(child,indeg.get(child)+1);}
      adj.set(id,edges);
    }
    equal(kinds,{choice:240,service:1216,terminal:504},"queried node counts");
    seteq([...queried].filter(id=>indeg.get(id)===0),rootIds,"registered no-parent states");
    const colors=new Map(),stack=[...rootIds].reverse().map(id=>[id,false]);let finished=0;
    while(stack.length){
      count("graph_walk_steps");ok(stack.length<=16384,"bounded DFS frontier");const [id,leave]=stack.pop(),c=colors.get(id)||0;
      if(leave){if(c===1){colors.set(id,2);finished++;}continue;}
      if(c===2)continue;ok(c!==1,"no cycle");colors.set(id,1);stack.push([id,true]);
      const children=adj.get(id);for(let a=children.length-1;a>=0;a--)stack.push([children[a],false]);
    }
    ok(finished===queried.size,"all original queried nodes reachable");
    equal(W.occupancy_admission,{complete:true,root_worlds:64,roots:32,queried_nodes:1960,
      choices:240,services:1216,terminals:504,arcs:work.arc_visits,
      conditional_service_support_partition:true,choice_support_preserved:true,
      acyclic:true,clock_horizon:9,prefix_units:2,
      conclusion:"Any legal policy reaches each node at most once, only on its support; d_pi(s)<=|support|/64."},
      "candidate support proof scope");
    result.phase="common_dyadic_grid";
    ok(P.rows.length===240&&W.rows.length===240&&P.unique_public_keys===240,"240 weight rows");
    const all=[],ids=new Set(),keys=new Set();let D=1n;
    for(let i=0;i<240;i++){
      count("row_visits");result.current_row=i;
      const r=P.rows[i],id=String(r.audit_new_gid),n=G.nodes[id],t=T.nodes[id];
      ok(queried.has(id)&&n.kind==="choice"&&!ids.has(id)&&!keys.has(r.canonical_public_key),"unique actual choice keys");
      ids.add(id);keys.add(r.canonical_public_key);
      const pub=JSON.parse(r.canonical_public_key);equal(pub,[n.query_input_q24,n.legal],"unchanged public800/mask");
      ok(pub[0].length===800,"public feature dimension");
      for(const x of pub[0]){count("public_words");ok(Number.isSafeInteger(x)&&Math.abs(x)<=16777216,"public normalized word");}
      ok(t.q_interval.length===4,"four original Q columns");const qs=[];
      for(let a=0;a<4;a++){
        if(!n.legal[a]){ok(t.q_interval[a]===null,"illegal Q null");qs.push(null);continue;}
        const interval=t.q_interval[a];ok(interval.length===2,"source Q interval");
        const endpoints=interval.map(x=>{
          const p=pair(x,"teacher_pairs");
          ok(p[1]<=(1n<<256n)&&(p[1]&(p[1]-1n))===0n&&p[0]>=-4n*p[1]&&p[0]<=0n,
            "source canonical dyadic bounded Q");
          if(p[1]>D)D=p[1];return p;});
        ok(product(endpoints[0][0],endpoints[1][1])<=product(endpoints[1][0],endpoints[0][1]),
          "source interval nonempty");qs.push(endpoints);}
      all.push({id,n,t,r,qs});
    }
    result.common_grid_exponent=D.toString(2).length-1;
    const denominator=product(64n,D),lambdaNumerators=[],epsNumerators=[],groupNumerators=[0n,0n,0n,0n],
      groupRows=[[],[],[],[]];let total=0n,numTotal=0n;
    for(let i=0;i<240;i++){
      result.current_row=i;const z=all[i],n=z.n,row=W.rows[i];
      const qint=z.qs.map(xs=>xs===null?null:xs.map(([v,d])=>product(v,D/d)));
      let a0=null,U=null,L=null;
      for(let a=0;a<4;a++)if(qint[a]){
        if(a0===null||qint[a][0]>qint[a0][0])a0=a;
        U=U===null||qint[a][1]>U?qint[a][1]:U;L=L===null||qint[a][0]<L?qint[a][0]:L;}
      ok(a0===z.r.selected_slot&&P.by_gid[z.id]===a0,"independent max-lower label");
      const eps=plus(U,-qint[a0][0]),gap=plus(U,-L),m=BigInt(n.support.length),
        ln=product(product(3n,m),gap),en=product(product(3n,m),eps);
      ok(0n<=eps&&eps<=gap&&gap<=4n*D,"epsilon/G domain");
      equal({index:row.index,id:row.audit_new_gid,key:row.canonical_public_key,
        legal:row.legal_mask,actions:row.action_map,target:row.target_slot,qs:row.teacher_q_interval,
        support:row.support_audit_only,mass:row.support_mass,group:row.group_slot},
        {index:i,id:z.id,key:z.r.canonical_public_key,legal:n.legal,actions:n.action_map,
        target:a0,qs:z.t.q_interval,support:n.support,mass:n.support.length,group:a0},"unaltered teacher training row");
      equation(row.occupancy_upper,m,64n,"occupancy upper");
      equation(row.upper_max,U,D,"max upper");equation(row.lower_min,L,D,"min lower");
      equation(row.target_lower,qint[a0][0],D,"target lower");equation(row.epsilon,eps,D,"epsilon");
      equation(row.G,gap,D,"G");equation(row.lambda,ln,denominator,"lambda");
      equation(row.numerical_contribution,en,denominator,"numeric contribution");
      lambdaNumerators.push(ln);epsNumerators.push(en);groupNumerators[a0]=plus(groupNumerators[a0],ln);
      groupRows[a0].push(i);total=plus(total,ln);numTotal=plus(numTotal,en);result.checked_rows++;
    }
    result.phase="normalizations";equation(W.Lambda,total,denominator,"Lambda sum");
    equation(W.epsilon_numerical,numTotal,denominator,"total numerical term");
    ok(numTotal<=total&&total<=90n*denominator,"conservative global bound");
    ok(W.groups.length===4,"four registered slots with explicit excluded groups");
    const active=[];for(let a=0;a<4;a++){
      const g=W.groups[a],gn=groupNumerators[a],members=groupRows[a],enabled=gn>0n&&members.length>0;
      ok(g.slot===a&&g.row_count===members.length&&g.active===enabled&&g.optimized_sampling_q===null,"fixed group role");
      equal(g.row_indices,members,"group original row membership");
      ok(g.excluded_reason===(enabled?null:members.length===0?"empty":"zero_weight"),"explicit excluded-group reason");
      equation(g.lambda_sum,gn,denominator,"group lambda sum");
      if(total>0n)equation(g.training_group_weight,gn,total,"group training law");
      else ok(g.training_group_weight===null,"zero total has no normalized group law");
      if(enabled)active.push(a);
      for(const i of members){
        if(total>0n)equation(W.rows[i].training_target_weight,lambdaNumerators[i],total,"row target law");
        else ok(W.rows[i].training_target_weight===null,"zero total row normalization absent");
        if(enabled)equation(W.rows[i].within_group_weight,lambdaNumerators[i],gn,"within group law");
        else ok(W.rows[i].within_group_weight===null,"inactive group conditional law absent");
      }
    }
    equal(W.active_group_slots,active,"<=4 active slots exactly");
    ok(W.normalization_status===(total>0n?"positive_total_lambda":"zero_total_lambda"),"zero branch semantics");
    result.group_slots=active;result.Lambda=W.Lambda;result.epsilon_numerical=W.epsilon_numerical;
    result.current_row=null;result.phase="complete";result.complete=true;
  }catch(e){result.first_error={name:e.name,message:e.message,phase:result.phase,row:result.current_row};}
  work.elapsed_ms=Date.now()-t0;
  return result;
};