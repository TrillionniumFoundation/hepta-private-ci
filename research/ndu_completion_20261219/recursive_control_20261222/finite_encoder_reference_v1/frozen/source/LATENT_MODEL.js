"use strict";
return function makeLatentModel(Q, W) {
  const costs = Object.freeze([1,1,1,2]);
  const weights = Object.freeze([Object.freeze([14,4,6,4]),Object.freeze([4,6,4,14])]);
  const nums = Object.freeze([Object.freeze([6,4,4,2]),Object.freeze([2,4,4,6])]);
  const names = Object.freeze(["text","sound","image","video"]);
  const label = a => a === -1 ? "stop" : names[a];
  const duration = (cfg,a) => cfg.scene === "slow" && a === 3 ? 3 : [1,1,2,2][a];
  const key = s => s.join(",");
  const profile = cfg => cfg.scene+"/"+cfg.N;
  function valid(s,cfg) {
    Q.work();
    if (!["normal","slow"].includes(cfg.scene) || !Number.isInteger(cfg.N)
        || cfg.N<0 || cfg.N>3 || s.length!==5 || !s.every(Number.isInteger)
        || s[0]<0 || s[0]>1 || s[1]<0 || s[1]>cfg.N
        || s[2]<0 || s[2]>3 || s[3]<0 || s[3]>3 || s[4]<0 || s[4]>15)
      Q.fail("LatentStateDomain", {s,cfg});
  }
  function legal(s,cfg) {
    valid(s,cfg); const out=[-1];
    if (s[1]<cfg.N) for(let a=0;a<4;a++) {
      Q.work(); if(costs[a]<=s[2] && duration(cfg,a)<=s[3]) out.push(a);
    }
    return out;
  }
  function stop(s,kind) {
    Q.work(4); const ws=kind==="nominal"?[9,5,5,9]:weights[s[0]];
    let missing=0; for(let a=0;a<4;a++) if(!(s[4]&(1<<a))) missing+=ws[a];
    return Q.q(-(missing+3-s[2]),8);
  }
  function numerator(s,a,x) {
    const priority=x===0?0:3;
    return nums[x][a]+((s[4]&(1<<priority)) && a!==priority ? 1 : 0);
  }
  function probability(s,a,kind) {
    Q.work();
    if(kind==="nominal") return [numerator(s,a,0)+numerator(s,a,1),16];
    const n=numerator(s,a,s[0]);
    return kind==="approx"?[128*n+1,1024]:[n,8];
  }
  function next(s,a,success,nuisance,cfg) {
    Q.work();
    if(!legal(s,cfg).includes(a) || a===-1 || ![0,1].includes(success)
       || ![0,1].includes(nuisance)) Q.fail("OnlineUpdateDomain",{s,a,success,nuisance,cfg});
    const out=Object.freeze([s[0],s[1]+1,s[2]-costs[a],s[3]-duration(cfg,a),
      s[4]|(success<<a)]);
    valid(out,cfg); return out;
  }
  function kernel(s,a,kind,cfg) {
    const [n,d]=probability(s,a,kind);
    if(n<=0 || n>=d) Q.fail("ProbabilityDomain",{s,a,kind,n,d});
    const rows=[];
    for(const success of [0,1]) for(const nuisance of [0,1]) {
      W.bump("branches"); rows.push({success,nuisance,p:Q.q(success?n:d-n,2*d),
        child:next(s,a,success,nuisance,cfg)});
    }
    return rows;
  }
  function encode(h,cfg) {
    Q.work();
    if(![0,1].includes(h.x) || !Array.isArray(h.events) || h.events.length>cfg.N)
      Q.fail("HistoryDomain",{h,cfg});
    let spent=0, elapsed=0, mask=0;
    for(const event of h.events) {
      Q.work(); const [a,success,nuisance]=event;
      if(event.length!==3 || ![0,1,2,3].includes(a) || ![0,1].includes(success)
         || ![0,1].includes(nuisance)) Q.fail("HistoryEvent",{event});
      spent+=costs[a]; elapsed+=duration(cfg,a); if(success) mask|=1<<a;
      if(spent>3 || elapsed>3) Q.fail("HistoryResource",{h,cfg});
    }
    const s=Object.freeze([h.x,h.events.length,3-spent,3-elapsed,mask]);
    valid(s,cfg); return s;
  }
  function aggregate(rows) {
    const out=new Map();
    for(const row of rows) {
      Q.work(); const k=key(row.child);
      out.set(k,Q.add(out.get(k)||Q.zero,row.p));
    }
    return out;
  }
  return Object.freeze({costs,names,label,duration,key,profile,valid,legal,stop,
    probability,kernel,next,encode,aggregate,
    exponent:(cfg,a,kind)=>kind==="latency"?1:2**duration(cfg,a)});
};
