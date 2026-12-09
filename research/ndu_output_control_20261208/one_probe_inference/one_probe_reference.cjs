"use strict";
const {chooseOneProbe}=require("./one_probe_choice.cjs");

function runExactReference(){
  const gcd=(a,b)=>b===0n?(a>=0n?a:-a):gcd(b,a%b);
  class Q {
    constructor(n,d=1n){n=BigInt(n);d=BigInt(d);if(!d)throw Error("zero denominator");if(d<0n){n=-n;d=-d}const c=gcd(n,d);this.n=n/c;this.d=d/c;}
    add(b){return new Q(this.n*b.d+this.d*b.n,this.d*b.d)}
    sub(b){return new Q(this.n*b.d-this.d*b.n,this.d*b.d)}
    mul(b){return new Q(this.n*b.n,this.d*b.d)}
    div(b){return new Q(this.n*b.d,this.d*b.n)}
    cmp(b){const k=this.n*b.d-b.n*this.d;return k>0n?1:k<0n?-1:0}
    str(){return this.n+"/"+this.d}
  }
  const q=(n,d=1)=>new Q(n,d),Z=q(0),O=q(1),H=q(1,2);
  const assert=(ok,why)=>{if(!ok)throw Error(why)};
  const same=(a,b)=>a.cmp(b)===0, sum=a=>a.reduce((t,x)=>t.add(x),Z);
  const dot=(a,b)=>sum(a.map((x,i)=>x.mul(b[i])));
  const mix=(high,values)=>O.sub(high).div(values[0]).add(high.div(values[1]));
  // Transition probabilities of the high successor, indexed by time, state, action.
  const high=[[[q(1,4),q(3,4)],[q(7,8),q(1,8)]],[[q(1,8),q(5,8)],[q(3,4),q(1,4)]]];
  const initial=[[[q(2,5),q(3,5)],[q(1,3),q(2,3)]],[[q(1,2),q(1,2)],[q(3,5),q(2,5)]]];
  const evaluate=(policy,optimal=false)=>{
    const values=[[],[],[O,q(2)]], cost=[[],[]];
    for(let t=1;t>=0;t--)for(let s=0;s<2;s++){
      const costs=high[t][s].map(p=>mix(p,values[t+1]));cost[t][s]=costs;
      const m=optimal?(costs[0].cmp(costs[1])<0?costs[0]:costs[1]):dot(policy[t][s],costs);
      values[t][s]=H.add(H.div(m));
    }
    return {values,cost};
  };
  // Enumerate candidate, censored bit and fresh fallback. The fallback may equal the candidate.
  const enumeration=(pi,cost,miss)=>{
    const distribution=[Z,Z];
    for(let a=0;a<2;a++){
      const retain=O.sub(cost[a]).sub(miss[a]);
      assert(retain.cmp(Z)>=0,"invalid failure mass");
      for(let f=0;f<2;f++)for(const [status,bit,mass] of [
          ["complete",false,retain],["complete",true,cost[a]],["primitive_cap",null,miss[a]]]){
        const roles=[], events=[];
        const action=chooseOneProbe({legal:["0","1"],capacity:8,stateId:()=>"fixed",
          draw:(_id,role)=>{roles.push(role);return String(role==="candidate"?a:f);},
          probe:()=>({status,bit,used:status==="primitive_cap"?8:3,receipt:"scripted-identity"}),
          record:e=>events.push(e)});
        assert(roles.length===(bit===false?1:2)&&events.length===4,"owned role accounting");
        const index=Number(action);
        distribution[index]=distribution[index].add(pi[a].mul(mass).mul(pi[f]));
      }
    }
    return distribution;
  };
  let pi=initial, local=0, capped=0;
  const optimum=evaluate(initial,true),iterations=[];
  for(let k=0;k<4;k++){
    const old=evaluate(pi), next=[[],[]];
    for(let t=0;t<2;t++)for(let s=0;s<2;s++){
      const p=pi[t][s],cost=old.cost[t][s],bar=dot(p,cost);
      const variance=sum(p.map((v,a)=>v.mul(cost[a].sub(bar)).mul(cost[a].sub(bar))));
      const law=enumeration(p,cost,[Z,Z]);
      assert(same(sum(law),O)&&law.every((v,a)=>same(v,p[a].mul(O.add(bar).sub(cost[a])))),"fresh-choice law");
      assert(same(dot(law,cost),bar.sub(variance)),"variance improvement");
      next[t][s]=law;local++;
      // This is an additional abstract censoring law, not the actual neural/floor-tree law.
      const miss=[O.sub(cost[0]).div(q(64)),O.sub(cost[1]).div(q(128))];
      const tau=q(1,64),mb=dot(p,miss);
      const cov=sum(p.map((v,a)=>v.mul(cost[a].sub(bar)).mul(miss[a].sub(mb))));
      const withCap=enumeration(p,cost,miss);
      assert(same(dot(withCap,cost),bar.sub(variance).sub(cov)),"censored moment");
      assert(dot(withCap,cost).sub(bar).cmp(tau.mul(tau).div(q(16)))<=0,"censored bound");capped++;
    }
    const updated=evaluate(next);
    for(let t=0;t<2;t++)for(let s=0;s<2;s++){
      assert(updated.values[t][s].cmp(old.values[t][s])>=0,"dynamic value fell");
      assert(updated.values[t][s].cmp(optimum.values[t][s])<=0,"Bellman upper bound");
    }
    iterations.push({iteration:k+1,root_values:updated.values[0].map(v=>v.str())});pi=next;
  }
  // Reusing the probed transition biases the delivered high/low state even with only one action:
  // a fair high/low probe has failure probability 1/2 on high, zero on low.
  const badReuseHigh=q(1,2).mul(q(1,2)).add(q(3,4).mul(q(1,2)));
  assert(same(badReuseHigh,q(5,8))&&!same(badReuseHigh,q(1,2)),"probe/real future reuse witness");
  const tail=R=>q(1n,3n*4n**BigInt(Math.floor((R-1)/2)));
  const tau8=tail(8),tau64=tail(64);
  assert(same(tau8,q(1,192))&&same(tau64,q(1n,3n*4n**31n)),"H2 candidate query failure tail");
  return {schema:"hepta.one-probe-choice.exact-check.v1",status:"passed",scope:"one two-state, two-action, two-stage fixed-half model; four exact implicit policy iterations, not four neural updates",initial_root:evaluate(initial).values[0].map(v=>v.str()),bellman_optimal_root:optimum.values[0].map(v=>v.str()),iterations,local_uncapped_checks:local,local_censored_checks:capped,all_dynamic_values_nondecreasing_and_bounded_by_bellman:true,censoring_law_is_abstract_not_native:true,reuse_witness_high:badReuseHigh.str(),registered_high:q(1,2).str(),tau8:tau8.str(),tau64:tau64.str(),R8_reciprocal_worst_degradation:tau8.mul(tau8).div(q(16)).str(),neural_calls:0,random_draws:0,provider_calls:0};
}

if (typeof module !== "undefined") {
  module.exports = {runExactReference};
  if (require.main === module) process.stdout.write(JSON.stringify(runExactReference(), null, 2) + "\n");
}
