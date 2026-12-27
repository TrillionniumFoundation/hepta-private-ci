"use strict";
function createFiniteGraphAudit(A,H) {
  const {need,read,pack,integer,add,sub,mul,cmp,equal,zero,one}=A;
  const canonical=v=>Array.isArray(v)?"["+v.map(canonical).join(",")+"]":
    v&&typeof v==="object"?"{"+Object.keys(v).sort().map(k=>JSON.stringify(k)+":"+canonical(v[k])).join(",")+"}":JSON.stringify(v);
  const same=(a,b,s)=>need(canonical(a)===canonical(b),s);
  const setSame=(a,b,s)=>same([...a].sort(),[...b].sort(),s);
  function response(value,risk=null,utility=null){return {value,risk,utility};}
  function packed(r){return {value:A.packInterval(r.value),risk:r.risk===null?null:r.risk.map(pack),
    mean_terminal_utility:r.utility===null?null:pack(r.utility)};}
  function checkResponse(r,saved,label){
    A.sameInterval(r.value,A.readInterval(saved.value),label+" value");
    same(r.risk===null?null:r.risk.map(pack),saved.risk,label+" risk");
    same(r.utility===null?null:pack(r.utility),saved.mean_terminal_utility,label+" utility");
  }
  function meanResponse(items){
    const value=A.mean(items.map(([m,r])=>[m,r.value]));
    const risk=items.some(([,r])=>r.risk===null)?null:[0,1].map(j=>A.meanScalar(items.map(([m,r])=>[m,r.risk[j]])));
    const utility=items.some(([,r])=>r.utility===null)?null:A.meanScalar(items.map(([m,r])=>[m,r.utility]));
    return response(value,risk,utility);
  }
  function serviceResponse(p,d,items){
    const r=meanResponse(items);r.value=A.flow(p,d,r.value);return r;
  }
  function terminal(n){
    const risk=n.risk.map(read),cost=read(n.terminal_cost),utility=read(n.mean_terminal_utility);
    need(risk.length===2&&risk.every(r=>cmp(zero,r)<=0&&cmp(r,one)<=0),"terminal risk box "+n.id);
    const counts=n.state.counts;
    const wanted=add(add(A.rat(BigInt(counts.encoder),32n),A.rat(BigInt(counts.head),1024n)),
      A.rat(BigInt(counts.router+counts.critic+counts.preference),4096n));
    need(equal(cost,wanted),"terminal fee from original counters "+n.id);
    need(equal(utility,sub(sub(A.neg(cost),risk[0]),risk[1])),"terminal assessment payoff "+n.id);
    for(let j=0;j<2;j++){
      need(mul(risk[j],integer(n.support.length)).d===1n,"integer terminal error mass "+n.id);
      if(!(n.state.completed_mask&(1<<j)))need(equal(risk[j],one),"missing output error one");
    }
    const value=[utility,utility];A.sameInterval(value,A.readInterval(n.value),"terminal stored value "+n.id);
    return response(value,risk,utility);
  }
  function state(n){
    const s=n.state;
    need(Number.isSafeInteger(s.t)&&s.t>=0&&s.t<=9,"state postprefix clock "+n.id);
    same(s.program,n.program==="queried"?"queried":"fixed","program state "+n.id);
    const histories=["[]","[0]","[1]","[0,1]","[1,0]"];
    need(histories.includes(JSON.stringify(s.history)),"public history "+n.id);
    for(const k of ["used","held","remaining"])need(Array.isArray(s[k])&&s[k].length===5&&s[k].every(v=>Number.isSafeInteger(v)&&v>=0),"ledger "+n.id);
    [4,2,24,12,2].forEach((cap,i)=>need(s.used[i]+s.held[i]+s.remaining[i]===cap,"ledger conservation "+n.id));
    const c=s.counts;
    need(Object.values(c).every(v=>Number.isSafeInteger(v)&&v>=0),"counts "+n.id);
    same(s.used.map((v,i)=>v+s.held[i]),[c.encoder,c.head,8*(c.router+c.critic),4*(c.router+c.critic),c.preference],"reserved counts "+n.id);
    need(c.router<=1&&c.router+c.critic<=3,"original query cap "+n.id);
    need(Number.isSafeInteger(s.paid_mask)&&Number.isSafeInteger(s.completed_mask)&&s.paid_mask>=0&&s.paid_mask<=3&&
      s.completed_mask>=0&&s.completed_mask<=3&&(s.completed_mask&~s.paid_mask)===0,"paid/done masks "+n.id);
    need(Array.isArray(s.outputs)&&s.outputs.length===2,"output pair "+n.id);
    s.outputs.forEach((v,j)=>need(s.completed_mask&(1<<j)?(v===0||v===1):v===null,"returned output "+n.id));
    A.coefficient(s.true_p);A.coefficient(s.p_hat);
    need(s.p_hat_at>=0&&s.p_hat_at<=s.t,"preference age "+n.id);
    if(n.kind==="terminal")need(s.status==="terminal"&&s.held.every(x=>x===0),"settled terminal "+n.id);
  }
  function structure(g,policy){
    need(g.complete===true&&g.first_error===null&&g.nominal_failure_law===null,"fixed complete nominal graph");
    need(g.root_denominator===64&&Object.keys(g.nodes).length===3368,"frozen graph size/law");
    const counts={service:0,choice:0,terminal:0},parentCount={},rootIDs=new Set(),worlds=new Set(),publicKeys=new Set();
    const eventValues=Object.values(g.events).map(canonical);
    need(new Set(eventValues).size===eventValues.length,"events do not split identical payloads");
    let edges=0;
    for(const [id,n] of Object.entries(g.nodes)){
      need(id===n.id&&n.complete===true&&Object.hasOwn(counts,n.kind),"node identity");
      counts[n.kind]++;
      need(Array.isArray(n.support)&&n.support.length>=1&&n.support.length<=2&&new Set(n.support).size===n.support.length,"positive atom support "+id);
      need(n.support.every(x=>typeof x==="string"&&x.length>=1&&x.length<=128),"audit IDs bounded");
      need(n.events.length>=3&&n.events.every(e=>Object.hasOwn(g.events,e)),"observed events "+id);
      const initial=g.events[n.events[0]];
      need(initial[0]==="I0_prefix_texts"&&initial[1].length===2,"retained I0 "+id);
      initial[1].forEach((x,j)=>need(x[0]===j&&typeof x[1]==="string","raw prefix side/text "+id));
      state(n);
      let arcs=[];
      if(n.kind==="service"){
        need(n.duration===1&&["router","critic","refine","head","preference"].includes(n.service),"one registered service");
        same(n.held_p,n.state.true_p,"held preference "+id);
        need(n.edges.length>=1&&n.edges.length<=2&&Object.keys(n.actions).length===0,"service arc set");
        const combined=[];
        for(const [child,mass] of n.edges){
          const c=g.nodes[child];need(c!==undefined&&mass===c.support.length,"service fixed mass "+id);
          need(c.state.t===n.state.t+1,"service clock increment "+id);
          combined.push(...c.support);arcs.push(child);
        }
        need(new Set(combined).size===combined.length,"disjoint service atoms "+id);
        setSame(combined,n.support,"service partition "+id);
      }else if(n.kind==="choice"){
        need(n.program==="queried"&&n.state.status==="select"&&n.state.paid_mask===0,"paid queried choice "+id);
        need(Array.isArray(n.legal)&&n.legal.length===4&&n.legal.every(x=>typeof x==="boolean"),"legal mask "+id);
        const legal=n.state.history.length===0?[true,true,true,true]:
          [true,!n.state.history.includes(0),!n.state.history.includes(1),true];
        same(n.legal,legal,"full original legal menu "+id);
        same(n.action_map,[n.state.history.length===0?"charged_compiled_LR":"EmitPair","RefineLeft","RefineRight","Abstain"],"original action meaning "+id);
        same(Object.keys(n.actions).sort(),n.legal.map((v,i)=>v?String(i):null).filter(x=>x!==null).sort(),"all legal successors "+id);
        need(n.edges.length===0&&n.query_input_q24.length===800&&
          n.query_input_q24.every(x=>Number.isSafeInteger(x)&&Math.abs(x)<=16777216),"public 800 input "+id);
        const key=JSON.stringify([n.query_input_q24,n.legal]);
        need(!publicKeys.has(key),"distinct deployed public key");publicKeys.add(key);
        for(const child of Object.values(n.actions)){
          const c=g.nodes[child];need(c!==undefined&&c.state.t===n.state.t,"zero-time choice "+id);
          same(c.support,n.support,"choice identical mass "+id);arcs.push(child);
        }
      }else need(n.edges.length===0&&Object.keys(n.actions).length===0,"terminal leaf "+id);
      for(const child of arcs){
        const c=g.nodes[child];need(c.program===n.program,"same complete program");
        need(c.events.length>=n.events.length&&n.events.every((e,i)=>c.events[i]===e),"history only extends");
        parentCount[child]=(parentCount[child]||0)+1;edges++;
      }
    }
    need(Object.keys(g.roots).length===11,"eleven precommitted programs");
    for(const [program,roots] of Object.entries(g.roots)){
      need(roots.length===32,"32 I0 cells");
      const mass=[];
      for(const [id,count] of roots){
        const n=g.nodes[id];need(n!==undefined&&n.program===program&&count===2&&count===n.support.length,"root mass");
        need(n.events.length===3&&n.state.t===0,"postprefix root");
        same(n.state.used,[2,0,0,0,0],"common prefix resource debit once");
        same(n.state.held,[0,0,0,0,0],"settled common prefix");
        same(n.state.remaining,[2,2,24,12,2],"same postprefix resource budget");
        same(n.state.true_p,[0,0],"initial held preference");
        for(let side=0;side<2;side++){
          const event=g.events[n.events[side+1]],raw=g.events[n.events[0]][1][side];
          need(event[0]==="encoder_return"&&event[1]===side&&event[2]===0&&event[3]===raw[1]&&event[4].length===384,"common deterministic prefix");
        }
        need(!rootIDs.has(id),"unique program root");rootIDs.add(id);mass.push(...n.support);
      }
      need(new Set(mass).size===64&&mass.length===64,"each program covers 64 worlds once");
      if(worlds.size===0)mass.forEach(x=>worlds.add(x));else setSame(mass,[...worlds],"same original law");
    }
    for(const id of Object.keys(g.nodes))need((parentCount[id]||0)===(rootIDs.has(id)?0:1),"full finite forest "+id);
    same(counts,{service:2144,choice:240,terminal:984},"kind counts");
    need(edges===3016&&rootIDs.size===352,"all structural arcs/roots");
    need(policy.complete&&policy.rows.length===240&&policy.unique_public_keys===240,"public policy complete");
    const rowIDs=new Set();
    for(const row of policy.rows){
      const n=g.nodes[row.audit_new_gid];
      need(n?.kind==="choice"&&!rowIDs.has(n.id),"one public policy row per choice");rowIDs.add(n.id);
      same(row.canonical_public_key,JSON.stringify([n.query_input_q24,n.legal]),"actual public-only key");
      need(n.legal[row.selected_slot]===true&&policy.by_gid[n.id]===row.selected_slot,"legal shared binding");
    }
    need(Object.keys(policy.by_gid).length===240,"complete binding map");
    return {counts,edges,worlds:[...worlds].sort(),public_keys:publicKeys.size,root_count:rootIDs.size};
  }
  function bellman(g,t,policy){
    need(t.complete&&t.first_error===null&&t.mode==="scalar_utility_oracle"&&!t.constrained_risk_optimum,"scalar teacher scope");
    need(Object.keys(t.nodes).length===3368,"complete original teacher");
    const values={},visiting=new Set(),choices=[];
    function visit(id,depth=0){
      need(depth<=32,"DAG depth cap");if(values[id])return values[id];
      need(!visiting.has(id),"acyclic graph");visiting.add(id);
      const n=g.nodes[id];let r;
      if(n.kind==="terminal")r=terminal(n);
      else if(n.kind==="service")r=serviceResponse(n.held_p,n.duration,n.edges.map(([c,m])=>[m,visit(c,depth+1)]));
      else{
        const actions=Object.keys(n.actions).map(Number).sort((a,b)=>a-b);
        const q=actions.map(a=>({a,r:visit(n.actions[a],depth+1)}));
        r=response(A.maximum(q.map(x=>x.r.value)));
        for(let a=0;a<4;a++){
          if(n.legal[a])A.sameInterval(values[n.actions[String(a)]].value,A.readInterval(t.nodes[id].q_interval[a]),"teacher action interval "+id+"/"+a);
          else need(t.nodes[id].q_interval[a]===null,"illegal Q slot null");
        }
        let chosen=q[0];for(const x of q.slice(1))if(cmp(x.r.value[0],chosen.r.value[0])>0)chosen=x;
        need(chosen.a===policy.by_gid[id],"exact max-lower public table "+id);
        const other=q.filter(x=>x.a!==chosen.a).map(x=>x.r.value[1]).reduce(A.max);
        const gap=sub(chosen.r.value[0],other);
        choices.push({gid:id,selected:chosen.a,selected_lower:pack(chosen.r.value[0]),
          other_upper:pack(other),strict_dominance_margin:pack(gap),strict:cmp(gap,zero)>0});
      }
      values[id]=r;visiting.delete(id);checkResponse(r,t.nodes[id],"teacher node "+id);return r;
    }
    for(const roots of Object.values(g.roots))for(const [id] of roots)visit(id);
    need(Object.keys(values).length===3368,"all graph nodes recomputed");
    return {values,choices};
  }
  function prefixes(g,program,values,savedPrefix,savedPost,savedEpisode){
    const roots=g.roots[program],groupsR=new Map(),groupsL=new Map();
    for(const [id,mass] of roots){
      const visible=g.nodes[id].events.slice(0,2),key=JSON.stringify(visible);
      if(!groupsR.has(key))groupsR.set(key,{visible,children:[]});
      groupsR.get(key).children.push([id,mass]);
    }
    const computedR=[];
    for(const x of groupsR.values()){
      const mass=x.children.reduce((s,y)=>s+y[1],0);
      const result=serviceResponse([0,0],1,x.children.map(([id,m])=>[m,values[id]]));
      const item={...x,mass,result};computedR.push(item);
      const visible=x.visible.slice(0,1),key=JSON.stringify(visible);
      if(!groupsL.has(key))groupsL.set(key,{visible,children:[]});
      groupsL.get(key).children.push([mass,result]);
    }
    const computedL=[...groupsL.values()].map(x=>({visible:x.visible,
      mass:x.children.reduce((s,y)=>s+y[0],0),result:serviceResponse([0,0],1,x.children)}));
    const post=meanResponse(roots.map(([id,m])=>[m,values[id]]));
    const episode=meanResponse(computedL.map(x=>[x.mass,x.result]));
    function match(rows,saved,isRight){
      need(rows.length===saved.length,"prefix group count");
      const seen=new Set();
      for(const row of saved){
        const key=JSON.stringify(row.visible);need(!seen.has(key),"prefix unique group");seen.add(key);
        const got=rows.find(x=>JSON.stringify(x.visible)===key);need(got!==undefined&&got.mass===row.mass,"prefix same information/mass");
        if(isRight)same(got.children,row.children,"prefix R exact children");
        checkResponse(got.result,row.result,"prefix "+program+key);
        if(Object.hasOwn(row,"start_T")){
          need(row.start_T===(isRight?1:0)&&row.end_T===(isRight?2:1),"prefix actual clock");
          const before=isRight?1:0,after=before+1;
          same(row.ledger_before,{used:[before,0,0,0,0],held:[0,0,0,0,0],remaining:[4-before,2,24,12,2]},"prefix prior ledger");
          same(row.ledger_pending,{used:[before,0,0,0,0],held:[1,0,0,0,0],remaining:[4-after,2,24,12,2]},"prefix reservation ledger");
          same(row.ledger_after,{used:[after,0,0,0,0],held:[0,0,0,0,0],remaining:[4-after,2,24,12,2]},"prefix settled ledger");
        }
      }
    }
    match(computedR,savedPrefix.prefix_R,true);match(computedL,savedPrefix.prefix_L,false);
    checkResponse(post,savedPost,"postprefix "+program);checkResponse(episode,savedEpisode,"episode "+program);
    return {postprefix:post,episode,prefix_L:computedL,prefix_R:computedR};
  }
  return {canonical,same,setSame,packed,response,checkResponse,meanResponse,serviceResponse,
    terminal,structure,bellman,prefixes};
}
return {createFiniteGraphAudit};
