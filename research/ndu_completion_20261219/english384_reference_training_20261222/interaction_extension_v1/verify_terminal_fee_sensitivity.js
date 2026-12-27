(function verifyTerminalFeeSensitivity(graph, policy, originalCUpper, oldPolicyLower) {
  "use strict";
  const need = (ok, message) => { if (!ok) throw Error(message); };
  const gcd = (a,b) => { a=a<0n?-a:a; while(b) [a,b]=[b,a%b]; return a; };
  const f = (n,d=1n) => { n=BigInt(n); d=BigInt(d); need(d!==0n,"nonzero denominator");
    if(d<0n){n=-n;d=-d;} const g=gcd(n,d); return[n/g,d/g]; };
  const add=(a,b)=>f(a[0]*b[1]+b[0]*a[1],a[1]*b[1]);
  const mul=(a,b)=>f(a[0]*b[0],a[1]*b[1]);
  const div=(a,b)=>f(a[0]*b[1],a[1]*b[0]);
  const paths=Object.entries(policy.nodes).filter(([,n])=>n.kind==="terminal")
    .map(([gid,n])=>({gid,mass:n.mass,t:graph.nodes[gid].state.t,
      queries:graph.nodes[gid].state.counts.router+graph.nodes[gid].state.counts.critic}));
  need(paths.length===56&&paths.reduce((s,p)=>s+p.mass,0)===64,"original complete terminal support");
  need(paths.every(p=>p.t<=6&&p.queries===2),"original clock and two queries on every path");
  // Common prefix: two units with P=(0,0), hence 4a=1/16.
  // Subsequent at most six units, with original 4a<=3/32.
  const exponent=add(f(2,16),f(18,32));
  need(exponent[0]===11n&&exponent[1]===16n,"whole-path exponent");
  let term=f(1),total=f(1);
  for(let i=1;i<=48;i++){term=mul(term,div(exponent,f(i)));total=add(total,term);}
  const next=mul(term,div(exponent,f(49)));
  const remainder=div(next,add(f(1),mul(f(-1),div(exponent,f(50)))));
  const upper=add(total,remainder);
  need(upper[0]<2n*upper[1],"strict exp(11/16)<2");
  need(remainder[0]*(2n**192n)<remainder[1],"small exact positive tail");
  const delta=add(f(...oldPolicyLower),mul(f(-1),f(...originalCUpper)));
  const sufficientFee=div(delta,f(4));
  need(delta[0]>0n,"old policy lower strictly exceeds original C upper");
  return {schema:"hepta.root.cross-terminal-fee-sensitivity-check.v1",
    terminal_paths:paths,maximum_exponent:exponent.map(String),
    exp_lower:total.map(String),exp_upper:upper.map(String),tail_upper:remainder.map(String),
    strict_exp_upper_lt_two:true,nominal_gap:delta.map(String),
    sufficient_fee_exclusive_upper:sufficientFee.map(String),
    scope:"Same actions, information, service clock and outcomes; each of the two queries incurs additive excess terminal fee kappa. 0<=kappa<=1/2. No physical tariff or latency acceptance.",
    proof_terms:48,new_oracle:0,new_H:0};
})
