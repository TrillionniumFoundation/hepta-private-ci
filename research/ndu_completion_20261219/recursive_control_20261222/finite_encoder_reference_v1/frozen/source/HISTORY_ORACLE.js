"use strict";
return function makeHistoryOracle(Q, W) {
  // This recursion reads the complete public history; it never calls encode,
  // latent transition, latent probability, or the latent Bellman evaluator.
  const weights=[[14,4,6,4],[4,6,4,14]], nums=[[6,4,4,2],[2,4,4,6]];
  const cost=[1,1,1,2];
  const duration=(cfg,a)=>a===3 && cfg.scene==="slow"?3:[1,1,2,2][a];
  const id=(cfg,h)=>cfg.scene+"/"+cfg.N+"/"+h.x+":"+h.events.map(e=>e.join("")).join(".");
  const nodes=new Map(), evaluations=new Map();
  function facts(h,cfg) {
    Q.work(1+h.events.length);
    if(![0,1].includes(h.x) || h.events.length>cfg.N) Q.fail("OracleHistory",{h,cfg});
    let spent=0,elapsed=0; const done=[false,false,false,false];
    for(const [a,s,r] of h.events) {
      if(![0,1,2,3].includes(a) || ![0,1].includes(s) || ![0,1].includes(r))
        Q.fail("OracleEvent",{a,s,r});
      spent+=cost[a]; elapsed+=duration(cfg,a); if(s) done[a]=true;
      if(spent>3 || elapsed>3) Q.fail("OracleResource",{h,cfg});
    }
    return {spent,elapsed,done,k:h.events.length};
  }
  function legal(h,cfg) {
    const f=facts(h,cfg), out=[-1];
    if(f.k<cfg.N) for(let a=0;a<4;a++) {
      Q.work(); if(f.spent+cost[a]<=3 && f.elapsed+duration(cfg,a)<=3) out.push(a);
    }
    return out;
  }
  function stop(h,cfg) {
    const f=facts(h,cfg); Q.work(4);
    let lost=f.spent;
    for(let a=0;a<4;a++) if(!f.done[a]) lost+=weights[h.x][a];
    return Q.q(-lost,8);
  }
  function append(h,a,s,r) {
    Q.work(h.events.length+1);
    return Object.freeze({x:h.x,events:Object.freeze([...h.events,Object.freeze([a,s,r])])});
  }
  function kernel(h,a,cfg) {
    if(a===-1 || !legal(h,cfg).includes(a)) Q.fail("OracleIllegalAction",{h,a,cfg});
    const f=facts(h,cfg), priority=h.x===0?0:3;
    const n=nums[h.x][a]+(f.done[priority] && a!==priority?1:0), rows=[];
    for(const success of [0,1]) for(const nuisance of [0,1]) {
      W.bump("branches"); rows.push({success,nuisance,
        p:Q.q(success?n:8-n,16),child:append(h,a,success,nuisance)});
    }
    return rows;
  }
  function oracle(h,cfg) {
    const k=id(cfg,h); if(nodes.has(k)) return nodes.get(k);
    W.bump("history_nodes"); W.context({phase:"history_oracle",cfg,h});
    const actions=[{a:-1,value:stop(h,cfg)}];
    let best=actions[0];
    for(const a of legal(h,cfg).slice(1)) {
      let m=Q.zero;
      for(const row of kernel(h,a,cfg)) m=Q.add(m,Q.mul(row.p,oracle(row.child,cfg).value));
      const value=Q.flow(2**duration(cfg,a),m), candidate={a,value};
      actions.push(candidate); if(Q.cmp(value,best.value)>0) best=candidate;
    }
    const result=Object.freeze({h,cfg,actions:Object.freeze(actions),a:best.a,value:best.value});
    nodes.set(k,result); return result;
  }
  function evaluate(h,cfg,policy,choose) {
    const k=policy+"|"+id(cfg,h); if(evaluations.has(k)) return evaluations.get(k);
    W.bump("evaluated_histories"); W.context({phase:"history_policy",policy,cfg,h});
    const menu=legal(h,cfg), a=choose(h,cfg,menu);
    if(!menu.includes(a)) Q.fail("InfeasibleLift",{policy,h,cfg,a,menu});
    let value;
    if(a===-1) value=stop(h,cfg);
    else {
      let m=Q.zero;
      for(const row of kernel(h,a,cfg))
        m=Q.add(m,Q.mul(row.p,evaluate(row.child,cfg,policy,choose)));
      value=Q.flow(2**duration(cfg,a),m);
    }
    evaluations.set(k,value); return value;
  }
  return Object.freeze({id,nodes,evaluations,facts,legal,stop,kernel,oracle,evaluate,duration});
};
