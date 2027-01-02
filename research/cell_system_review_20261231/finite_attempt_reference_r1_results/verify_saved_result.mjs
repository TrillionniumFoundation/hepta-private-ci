export function verifySavedAttemptResult(result, protocol) {
  let checks=0;
  const ok=(p,label)=>{checks++;if(!p)throw new Error(label);};
  const gcd=(a,b)=>{while(b){const r=a%b;a=b;b=r;}return a<0n?-a:a;};
  const f=x=>{ok(Array.isArray(x)&&x.length===2&&x.every(Number.isSafeInteger),"fraction shape");const n=BigInt(x[0]),d=BigInt(x[1]);ok(d>0n&&gcd(n,d)===1n,"canonical fraction");return [n,d];};
  const sub=(a,b)=>[a[0]*b[1]-b[0]*a[1],a[1]*b[1]];
  const mul=(a,b)=>[a[0]*b[0],a[1]*b[1]];
  const cmp=(a,b)=>{const v=a[0]*b[1]-b[0]*a[1];return v<0n?-1:v>0n?1:0;};
  const eq=(a,b)=>cmp(a,b)===0;
  const one=[1n,1n],zero=[0n,1n];
  const key=(law,state)=>JSON.stringify([law,state]);
  ok(result.status==="passed","status");
  for(const [k,v] of Object.entries(protocol.expected_completed_counts))ok(result.counts[k]===v,"count "+k);
  ok(result.counts.inflight===null,"inflight");
  ok(result.rows.length===1800&&result.exhaustive.length===54,"saved lengths");
  const index=new Map();
  for(const row of result.rows){
    const [b,p,eta,c]=row.law.map(f),[h,a]=row.state;
    const k=key(row.law,row.state);ok(!index.has(k),"duplicate root");index.set(k,row);
    const dp=row.posterior,ref=row.reference,vd=f(dp.value),vr=f(ref.value);
    ok(eq(vd,vr)&&dp.action===ref.action,"DP/reference value/action");
    const terminal=h===0||a===0;
    ok((dp.q_observe===null)===terminal&&(ref.q_observe===null)===terminal,"terminal Q");
    let best=cmp(sub(one,b),b)>=0?sub(one,b):b;
    let action=cmp(sub(one,b),b)>=0?"stop_zero":"stop_one";
    if(!terminal){const q=f(dp.q_observe);ok(eq(q,f(ref.q_observe)),"independent Q");if(cmp(q,best)>0){best=q;action="observe";}}
    ok(eq(vd,best)&&dp.action===action,"optimal root action/tie");
    const n=f(ref.attempts),success=f(ref.observations),reward=f(ref.reward);
    ok(eq(success,mul(eta,n)),"expected success versus attempts");
    ok(eq(vr,sub(reward,mul(c,n))),"reward minus paid attempts");
    ok(cmp(n,zero)>=0&&cmp(n,[BigInt(a),1n])<=0,"attempt bound");
    ok(cmp(success,zero)>=0&&cmp(success,[BigInt(h),1n])<=0,"success bound");
    const stop=cmp(sub(one,b),b)>=0?sub(one,b):b;
    ok(cmp(vr,stop)>=0&&cmp(vr,one)<=0,"value bounds");
  }
  for(const b of protocol.grid.b)for(const p of protocol.grid.p)for(const eta of protocol.grid.eta)for(const c of protocol.grid.cost)
  for(const h of protocol.grid_states.h)for(const a of protocol.grid_states.a)
    ok(index.has(key([b,p,eta,c],[h,a])),"complete frozen grid");
  for(const row of result.rows){
    const [h,a]=row.state,v=f(row.posterior.value);
    ok(eq(v,f(index.get(key(row.law,[Math.min(h,a),a])).posterior.value)),"h saturation");
    if(h<3)ok(cmp(v,f(index.get(key(row.law,[h+1,a])).posterior.value))<=0,"h monotonicity");
    if(a<4)ok(cmp(v,f(index.get(key(row.law,[h,a+1])).posterior.value))<=0,"a monotonicity");
  }
  let policies=0,nodes=0;const seen=new Set();
  for(const row of result.exhaustive){
    const k=key(row.law,row.state);ok(!seen.has(k),"duplicate exhaustive root");seen.add(k);
    const main=index.get(k);ok(!!main,"enumeration grid membership");
    ok(eq(f(row.reference.value),f(main.posterior.value)),"full-policy optimum");
    const i=protocol.full_policy_enumeration.states.findIndex(s=>JSON.stringify(s)===JSON.stringify(row.state));
    ok(i>=0&&row.reference.enumerated_policies===protocol.full_policy_enumeration.policy_counts_per_state[i],"exact policy count");
    policies+=row.reference.enumerated_policies;nodes+=row.reference.visited_nodes;
  }
  ok(policies===18972&&nodes===result.counts.policy_visited_nodes,"enumeration totals");
  for(const b of protocol.full_policy_enumeration.grid.b)for(const p of protocol.full_policy_enumeration.grid.p)
  for(const eta of protocol.full_policy_enumeration.grid.eta)for(const c of protocol.full_policy_enumeration.grid.cost)
  for(const s of protocol.full_policy_enumeration.states)ok(seen.has(key([b,p,eta,c],s)),"complete enumeration grid");
  const actual=index.get(key([[1,2],[3,4],[1,2],[1,5]],[1,1]));
  const wrong=index.get(key([[1,2],[3,4],[1,1],[1,5]],[1,1]));
  ok(eq(f(actual.posterior.q_observe),[17n,40n])&&actual.posterior.action==="stop_zero","failure-cost counterexample");
  ok(eq(f(wrong.posterior.q_observe),[11n,20n])&&wrong.posterior.action==="observe","incorrect eta-one comparison");
  return {status:"passed",checks,rows:result.rows.length,exhaustive_roots:seen.size,complete_policies_in_original_result:policies,original_policy_nodes:nodes,new_candidate_imports:0,new_solver_calls:0,new_physical_attempts:0,scope:"exact BigInt checks of original saved results; not a new experiment or proof of source calibration"};
}
