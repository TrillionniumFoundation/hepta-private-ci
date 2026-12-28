function verifyBudget() {
  const Q = 16777216n;
  function gcd(a, b) { while (b) [a, b] = [b, a % b]; return a; }
  function r(n, d) { if (d <= 0n || n < 0n) throw Error("invalid nonnegative rational"); const g = gcd(n, d); return [n / g, d / g]; }
  const add = (a,b) => r(a[0]*b[1]+b[0]*a[1],a[1]*b[1]);
  const sub = (a,b) => r(a[0]*b[1]-b[0]*a[1],a[1]*b[1]);
  const mul = (a,b) => r(a[0]*b[0],a[1]*b[1]);
  const div = (a,b) => r(a[0]*b[1],a[1]*b[0]);
  const g=r(17n,128n),R0=div(r(197n,4n*Q),g);
  const K=add(div(r(5n,1n),g),div(r(4n,1n),mul(g,g)));
  const R=add(R0,mul(K,r(200n,Q))),E0=r(1n,2n),tau=r(1n,16n);
  const show=x=>`${x[0]}/${x[1]}`;
  const interval=x=>{const scale=10n**12n;const lo=x[0]*scale/x[1];return [lo.toString(),(lo+1n).toString(),scale.toString()];};
  const horizons=[14n,15n].map(k=>{const a=r(111n**k,128n**k),b=add(R,mul(a,sub(E0,R)));return {k:k.toString(),bound:show(b),decimal_interval_scaled:interval(b),below_tau:b[0]*16n<b[1],above_tau:b[0]*16n>b[1]};});
  const a=r(111n**15n,128n**15n);
  const cap=div(sub(tau,mul(a,E0)),sub(r(1n,1n),a));
  const budget=mul(div(sub(cap,R0),K),r(Q,1n));
  const expected=r(1267552966965463718501120170040696587n,5026069915817058947672294028163284n);
  return {kind:"exact_algebraic_substitution",R:show(R),R_matches:R[0]===480949n&&R[1]===151519232n,K:show(K),horizons,drift_cap_times_Q:show(budget),budget_matches:show(budget)===show(expected),budget_decimal_interval_scaled:interval(budget),proof_block_transitions:4,fifteen_blocks_transitions:60,new_model_calls:0,new_state_transitions:0};
}
